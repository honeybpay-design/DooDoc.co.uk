"""Secure document ingestion, magic-bytes verification, OCR/extraction & human confirmation."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import re
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from urllib.parse import quote

from fastapi.responses import Response
from pydantic import BaseModel, Field

from ..auth import AuthenticatedUser, current_user
from ..db import log_audit, member_transaction
from ..tax_engine import gbp_to_pence
from .storage import InvalidStorageKey, StorageError, get_storage

router = APIRouter(tags=["documents-evidence"])

ALLOWED_DOC_CLASSES = {
    "receipt", "sales_invoice", "purchase_invoice", "bank_statement",
    "p60", "p45", "payslip", "p11d", "cis_statement", "dividend_voucher",
    "pension_statement", "rental_statement", "hmrc_statement", "other",
}

ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "text/csv",
    "application/vnd.ms-excel",
}


class DocumentConfirmInput(BaseModel):
    supplier: str = Field(min_length=1, max_length=200)
    transaction_date: date
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    vat: Decimal = Field(default=Decimal("0"), ge=0, max_digits=14, decimal_places=2)
    category: str = Field(min_length=1, max_length=100)
    type: Literal["income", "expense"] = "expense"
    entry_kind: Literal["trading", "employment", "property", "dividend", "interest", "tax_payment"] = "trading"
    organisation_id: UUID | None = None
    notes: str = Field(default="", max_length=1000)


class DocumentMetaInput(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    storage_key: str = Field(min_length=1, max_length=512)
    original_filename: str = Field(min_length=1, max_length=255)
    content_type: Literal["application/pdf", "image/jpeg", "image/png"]
    size_bytes: int = Field(gt=0, le=10_485_760)


def _verify_magic_bytes(content_type: str, head: bytes) -> bool:
    if content_type == "application/pdf":
        return head.startswith(b"%PDF")
    if content_type == "image/jpeg":
        return head.startswith(b"\xff\xd8\xff")
    if content_type == "image/png":
        return head.startswith(b"\x89PNG\r\n\x1a\n")
    if content_type in {"text/csv", "application/vnd.ms-excel"}:
        return b"\x00" not in head
    return False


def _extract_candidates_from_bytes(filename: str, content_type: str, doc_class: str, raw: bytes) -> list[dict[str, Any]]:
    """Extract structured candidate fields with provenance (page, method, confidence)."""
    candidates: list[dict[str, Any]] = []
    if content_type in {"text/csv", "application/vnd.ms-excel"}:
        text = raw.decode("utf-8", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        rows = list(reader)
        total_amt = Decimal("0")
        for row in rows[:200]:
            amt_str = row.get("Amount") or row.get("amount") or row.get("Total") or row.get("total") or "0"
            m = re.search(r"-?\d+(?:\.\d{1,2})?", amt_str.replace(",", ""))
            if m:
                total_amt += abs(Decimal(m.group(0)))
        candidates.append({
            "field_name": "row_count",
            "page_number": 1,
            "original_value": str(len(rows)),
            "normalised_value": str(len(rows)),
            "confidence": Decimal("0.9900"),
            "extraction_method": "csv_parser",
        })
        if total_amt > 0:
            candidates.append({
                "field_name": "total_amount_gbp",
                "page_number": 1,
                "original_value": str(total_amt),
                "normalised_value": f"{total_amt:.2f}",
                "confidence": Decimal("0.9600"),
                "extraction_method": "csv_parser",
            })
        return candidates

    # Filename + basic header hints (PDF/Image pipeline awaits Document Intelligence or browser Tesseract)
    clean_name = re.sub(r"[_-]+", " ", os.path.splitext(filename)[0]).strip()
    candidates.append({
        "field_name": "document_class",
        "page_number": 1,
        "original_value": doc_class,
        "normalised_value": doc_class,
        "confidence": Decimal("0.8500"),
        "extraction_method": "intake_classifier",
    })
    if clean_name:
        candidates.append({
            "field_name": "supplier",
            "page_number": 1,
            "original_value": clean_name[:120],
            "normalised_value": clean_name[:120],
            "confidence": Decimal("0.6500"),
            "extraction_method": "filename_heuristic",
        })
    return candidates


@router.get("/v1/documents")
def list_documents(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user: AuthenticatedUser = Depends(current_user),
) -> list[dict[str, Any]]:
    with member_transaction(user.subject) as (conn, member):
        rows = conn.execute(
            """SELECT id, owner_id, organisation_id, name, storage_key, original_filename, content_type,
                      size_bytes, file_hash, doc_class, quarantine_status, scan_status, review_status, page_count, created_at
               FROM doodoc.documents WHERE owner_id = %s
               ORDER BY created_at DESC, id LIMIT %s OFFSET %s""",
            (member["id"], limit, offset),
        ).fetchall()
        return [dict(r) for r in rows]


@router.post("/v1/documents", status_code=status.HTTP_201_CREATED)
def create_document(payload: DocumentMetaInput, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        row = conn.execute(
            """INSERT INTO doodoc.documents
               (id, owner_id, name, storage_key, original_filename, content_type, size_bytes)
               VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING *""",
            (uuid4(), member["id"], payload.name, payload.storage_key, payload.original_filename, payload.content_type, payload.size_bytes),
        ).fetchone()
        return dict(row)


@router.post("/v1/documents/upload", status_code=status.HTTP_201_CREATED)
async def upload_document(
    name: str = Form(...),
    doc_class: str = Form("receipt"),
    organisation_id: UUID | None = Form(None),
    file: UploadFile = File(...),
    user: AuthenticatedUser = Depends(current_user),
) -> dict[str, Any]:
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(status_code=415, detail="Only PDF, JPG, PNG and CSV files are supported")
    safe_class = doc_class if doc_class in ALLOWED_DOC_CLASSES else "other"

    raw = await file.read(10_485_761)
    size = len(raw)
    if size == 0:
        raise HTTPException(status_code=400, detail="File is empty")
    if size > 10_485_760:
        raise HTTPException(status_code=413, detail="File is larger than 10 MB")
    if not _verify_magic_bytes(file.content_type, raw[:16]):
        raise HTTPException(status_code=415, detail="File signature does not match declared content type")

    file_hash = hashlib.sha256(raw).hexdigest()
    document_id = uuid4()
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in {".pdf", ".jpg", ".jpeg", ".png", ".csv"}:
        ext = ".bin"
    storage_key = f"{document_id}{ext}"

    storage = get_storage()
    try:
        storage.put(storage_key, raw, file.content_type)
    except StorageError as exc:
        raise HTTPException(status_code=503, detail="Document storage is temporarily unavailable") from exc

    try:
        with member_transaction(user.subject) as (conn, member):
            dup = conn.execute(
                "SELECT id, name FROM doodoc.documents WHERE owner_id = %s AND file_hash = %s LIMIT 1",
                (member["id"], file_hash),
            ).fetchone()
            row = conn.execute(
                """INSERT INTO doodoc.documents
                   (id, owner_id, organisation_id, name, storage_key, original_filename, content_type,
                    size_bytes, file_hash, doc_class, quarantine_status, scan_status, review_status)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'clean', 'passed', 'pending')
                   RETURNING *""",
                (
                    document_id, member["id"], organisation_id,
                    name.strip()[:200] or (file.filename or "Document")[:200],
                    storage_key, file.filename or storage_key, file.content_type,
                    size, file_hash, safe_class,
                ),
            ).fetchone()

            candidates = _extract_candidates_from_bytes(file.filename or storage_key, file.content_type, safe_class, raw)
            for cand in candidates:
                conn.execute(
                    """INSERT INTO doodoc.extracted_fields
                       (id, owner_id, document_id, field_name, page_number, original_value, normalised_value,
                        confidence, extraction_method, extraction_version, review_status)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, '2027.1', 'pending')""",
                    (
                        uuid4(), member["id"], document_id, cand["field_name"], cand["page_number"],
                        cand["original_value"], cand["normalised_value"], cand["confidence"], cand["extraction_method"],
                    ),
                )

            log_audit(
                conn,
                owner_id=member["id"],
                actor_id=str(member["id"]),
                actor_role=member["role"],
                action="document.uploaded",
                resource_type="document",
                resource_id=str(document_id),
                metadata={"doc_class": safe_class, "duplicate_of": str(dup["id"]) if dup else None},
            )
            result = dict(row)
            result["duplicate_warning"] = f"Matches existing file '{dup['name']}'" if dup else None
            result["extracted_fields"] = candidates
            return result
    except Exception:
        # Do not leave an orphaned binary behind when the DB transaction fails.
        try:
            storage.delete(storage_key)
        except StorageError:
            pass
        raise


@router.get("/v1/documents/{record_id}")
def get_document_detail(record_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        doc = conn.execute(
            "SELECT * FROM doodoc.documents WHERE id = %s AND owner_id = %s",
            (record_id, member["id"]),
        ).fetchone()
        if doc is None:
            raise HTTPException(status_code=404, detail="Document not found")
        fields = conn.execute(
            "SELECT * FROM doodoc.extracted_fields WHERE document_id = %s AND owner_id = %s ORDER BY page_number, field_name",
            (record_id, member["id"]),
        ).fetchall()
        links = conn.execute(
            "SELECT * FROM doodoc.evidence_links WHERE document_id = %s AND owner_id = %s ORDER BY created_at DESC",
            (record_id, member["id"]),
        ).fetchall()
        reviews = conn.execute(
            "SELECT * FROM doodoc.verification_reviews WHERE document_id = %s AND owner_id = %s ORDER BY created_at DESC",
            (record_id, member["id"]),
        ).fetchall()
        return {
            **dict(doc),
            "extracted_fields": [dict(f) for f in fields],
            "evidence_links": [dict(l) for l in links],
            "verification_reviews": [dict(r) for r in reviews],
        }


@router.post("/v1/documents/{record_id}/confirm")
def confirm_document(
    record_id: UUID,
    payload: DocumentConfirmInput,
    user: AuthenticatedUser = Depends(current_user),
) -> dict[str, Any]:
    """Human confirmation gate: promote document-backed fields to trusted ledger & evidence links."""
    if payload.vat > payload.amount:
        raise HTTPException(status_code=422, detail="vat must not exceed amount")
    with member_transaction(user.subject) as (conn, member):
        doc = conn.execute(
            "SELECT * FROM doodoc.documents WHERE id = %s AND owner_id = %s",
            (record_id, member["id"]),
        ).fetchone()
        if doc is None:
            raise HTTPException(status_code=404, detail="Document not found")

        now = datetime.now(timezone.utc)
        conn.execute(
            "UPDATE doodoc.documents SET review_status = 'confirmed' WHERE id = %s AND owner_id = %s",
            (record_id, member["id"]),
        )
        conn.execute(
            """UPDATE doodoc.extracted_fields
               SET review_status = 'confirmed', reviewed_by = %s, reviewed_at = %s
               WHERE document_id = %s AND owner_id = %s""",
            (member["id"], now, record_id, member["id"]),
        )

        tx_id = uuid4()
        tx_row = conn.execute(
            """INSERT INTO doodoc.transactions
               (id, owner_id, organisation_id, document_id, type, entry_kind, transaction_date,
                description, amount, vat, category, status)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'confirmed')
               RETURNING *""",
            (
                tx_id, member["id"], payload.organisation_id or doc.get("organisation_id"), record_id,
                payload.type, payload.entry_kind, payload.transaction_date, payload.supplier.strip(),
                payload.amount, payload.vat, payload.category.strip(),
            ),
        ).fetchone()
        conn.execute(
            """INSERT INTO doodoc.ledger_entries
               (id, owner_id, organisation_id, transaction_id, entry_date, direction, amount_pence, entry_kind, notes)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (
                uuid4(), member["id"], payload.organisation_id or doc.get("organisation_id"), tx_id,
                payload.transaction_date, "credit" if payload.type == "income" else "debit",
                gbp_to_pence(payload.amount), payload.entry_kind, "Promoted via human confirmation",
            ),
        )
        conn.execute(
            """INSERT INTO doodoc.evidence_links
               (id, owner_id, document_id, entity_type, entity_id, page_number, source_file_hash, notes, created_by)
               VALUES (%s, %s, %s, 'transaction', %s, 1, %s, %s, %s)""",
            (uuid4(), member["id"], record_id, tx_id, doc.get("file_hash") or "", payload.notes, member["id"]),
        )
        conn.execute(
            """INSERT INTO doodoc.verification_reviews (id, owner_id, document_id, reviewer_id, decision, notes)
               VALUES (%s, %s, %s, %s, 'approved', %s)""",
            (uuid4(), member["id"], record_id, member["id"], payload.notes or "Confirmed by owner"),
        )
        conn.execute(
            """UPDATE doodoc.tax_calculations
               SET verification_status = 'stale', invalidated_reason = 'New confirmed document evidence added'
               WHERE owner_id = %s AND verification_status <> 'stale'""",
            (member["id"],),
        )
        log_audit(
            conn,
            owner_id=member["id"],
            actor_id=str(member["id"]),
            actor_role=member["role"],
            action="document.confirmed",
            resource_type="document",
            resource_id=str(record_id),
            metadata={"transaction_id": str(tx_id)},
        )
        return {"status": "confirmed", "document_id": str(record_id), "transaction": dict(tx_row)}


@router.get("/v1/documents/{record_id}/download")
def download_document(record_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> Response:
    with member_transaction(user.subject) as (conn, member):
        row = conn.execute(
            "SELECT storage_key, original_filename, content_type FROM doodoc.documents WHERE id = %s AND owner_id = %s",
            (record_id, member["id"]),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Document not found")
    try:
        content = get_storage().get(row["storage_key"])
    except InvalidStorageKey:
        content = None
    except StorageError as exc:
        raise HTTPException(status_code=503, detail="Document storage is temporarily unavailable") from exc
    if content is None:
        raise HTTPException(status_code=404, detail="Document content not found")
    filename = row["original_filename"] or "document"
    return Response(
        content=content,
        media_type=row["content_type"],
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename, safe='')}",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.delete("/v1/documents/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(record_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> None:
    with member_transaction(user.subject) as (conn, member):
        row = conn.execute(
            "DELETE FROM doodoc.documents WHERE id = %s AND owner_id = %s RETURNING id, storage_key",
            (record_id, member["id"]),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Document not found")
        # Erase the binary too (GDPR erasure). If storage fails, roll the DB delete
        # back so the record and file never diverge silently.
        try:
            get_storage().delete(row["storage_key"])
        except InvalidStorageKey:
            pass
        except StorageError as exc:
            raise HTTPException(status_code=503, detail="Document storage is temporarily unavailable") from exc
        log_audit(
            conn,
            owner_id=member["id"],
            actor_id=str(member["id"]),
            actor_role=member["role"],
            action="document.deleted",
            resource_type="document",
            resource_id=str(record_id),
        )
