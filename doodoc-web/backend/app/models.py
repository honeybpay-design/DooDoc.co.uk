"""Database schema, blueprint section 20 (first slice: tenancy, ledger, evidence, tax, audit).

Rules enforced here:
- money is integer pence with an explicit currency, never float;
- every customer-owned row carries tenant_id;
- ledger rows are immutable: a correction is a new row with corrects_id set;
- document-derived values record hash/page/extraction version/confirmer;
- calculations are pinned to an input snapshot and a tax-rule version.
"""
import uuid
from datetime import UTC, datetime

from sqlalchemy import (JSON, BigInteger, CheckConstraint, DateTime, ForeignKey, Index, Integer,
                        String, Text, UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def _id() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(UTC)


class Tenant(Base):  # "organisations" in the blueprint; one per customer workspace
    __tablename__ = "organisations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    name: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    external_subject: Mapped[str] = mapped_column(String(200), unique=True)  # Entra External ID `sub`
    email: Mapped[str | None] = mapped_column(String(320))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Membership(Base):
    __tablename__ = "memberships"
    __table_args__ = (UniqueConstraint("tenant_id", "user_id"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("organisations.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    role: Mapped[str] = mapped_column(String(20), default="owner")


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint("amount_pence > 0", name="ck_amount_positive"),
        CheckConstraint("kind IN ('income','expense','transfer')", name="ck_kind"),
        CheckConstraint("provenance IN ('self_reported','document_backed','bank_import')",
                        name="ck_provenance"),
        UniqueConstraint("tenant_id", "idempotency_key", name="uq_tx_idempotency"),
        UniqueConstraint("tenant_id", "source_hash", name="uq_tx_source_hash"),
        Index("ix_tx_tenant_date", "tenant_id", "occurred_on"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("organisations.id"))
    occurred_on: Mapped[str] = mapped_column(String(10))  # ISO date
    kind: Mapped[str] = mapped_column(String(10))
    # Transfers and loan proceeds are not trading income (blueprint section 05).
    amount_pence: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = mapped_column(String(3), default="GBP")
    category: Mapped[str | None] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(String(500))
    provenance: Mapped[str] = mapped_column(String(20), default="self_reported")
    idempotency_key: Mapped[str | None] = mapped_column(String(100))
    source_hash: Mapped[str | None] = mapped_column(String(64))  # duplicate detection for imports
    corrects_id: Mapped[str | None] = mapped_column(ForeignKey("transactions.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("organisations.id"), index=True)
    blob_path: Mapped[str] = mapped_column(String(500))
    sha256: Mapped[str] = mapped_column(String(64))
    doc_class: Mapped[str | None] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(20), default="quarantined")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ExtractedField(Base):
    __tablename__ = "extracted_fields"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("organisations.id"), index=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    original_value: Mapped[str] = mapped_column(Text)
    normalised_value: Mapped[str | None] = mapped_column(Text)
    page: Mapped[int | None] = mapped_column(Integer)
    bbox: Mapped[dict | None] = mapped_column(JSON)
    extraction_version: Mapped[str] = mapped_column(String(40))
    review_status: Mapped[str] = mapped_column(String(20), default="pending")
    confirmed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EvidenceLink(Base):
    __tablename__ = "evidence_links"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("organisations.id"), index=True)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("transactions.id"), index=True)
    extracted_field_id: Mapped[str] = mapped_column(ForeignKey("extracted_fields.id"))


class TaxRuleVersion(Base):  # global reference data, not tenant-owned
    __tablename__ = "tax_rule_versions"
    __table_args__ = (UniqueConstraint("rule_key", "version"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    rule_key: Mapped[str] = mapped_column(String(100))  # e.g. UK-IT-PERSONAL-ALLOWANCE
    version: Mapped[str] = mapped_column(String(20))
    tax_year: Mapped[str] = mapped_column(String(7))
    value: Mapped[dict] = mapped_column(JSON)
    source_url: Mapped[str] = mapped_column(String(500))
    effective_from: Mapped[str] = mapped_column(String(10))
    effective_to: Mapped[str | None] = mapped_column(String(10))
    review_status: Mapped[str] = mapped_column(String(20), default="pending")  # AI cannot approve
    approved_by: Mapped[str | None] = mapped_column(String(200))


class TaxCalculation(Base):
    __tablename__ = "tax_calculations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("organisations.id"), index=True)
    tax_year: Mapped[str] = mapped_column(String(7))
    rule_version: Mapped[str] = mapped_column(String(20))
    inputs: Mapped[dict] = mapped_column(JSON)  # input snapshot
    result: Mapped[dict] = mapped_column(JSON)  # intermediate amounts, assumptions, exclusions
    status: Mapped[str] = mapped_column(String(12), default="provisional")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("organisations.id"), index=True)
    actor: Mapped[str] = mapped_column(String(100))
    action: Mapped[str] = mapped_column(String(60))
    entity: Mapped[str] = mapped_column(String(60))
    entity_id: Mapped[str] = mapped_column(String(36))
    detail: Mapped[dict | None] = mapped_column(JSON)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
