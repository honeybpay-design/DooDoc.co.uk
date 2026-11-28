"""Minimal authenticated API boundary for the PostgreSQL migration.

This module intentionally fails closed when OIDC or database configuration is
missing. It never accepts an owner_id from the request body and sets the
database identity only inside the current transaction.
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from functools import lru_cache
from typing import Iterator, Literal
from uuid import UUID, uuid4

import httpx
import jwt
import psycopg
from psycopg.rows import dict_row
from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from pydantic import BaseModel, Field


app = FastAPI(title="DooDoc API", version="0.1.0")
bearer = HTTPBearer(auto_error=False)


def allowed_origins() -> list[str]:
    raw = os.environ.get("CORS_ALLOWED_ORIGINS", "")
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


class AuthenticatedUser(BaseModel):
    subject: str
    email: str | None = None


class DocumentInput(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    storage_key: str = Field(min_length=1, max_length=512)
    original_filename: str = Field(min_length=1, max_length=255)
    content_type: Literal["application/pdf", "image/jpeg", "image/png"]
    size_bytes: int = Field(gt=0, le=10_485_760)


class TransactionInput(BaseModel):
    document_id: UUID | None = None
    type: Literal["income", "expense"]
    transaction_date: date
    description: str = Field(min_length=1, max_length=200)
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    vat: Decimal = Field(default=Decimal("0"), ge=0, max_digits=14, decimal_places=2)
    category: str = Field(min_length=1, max_length=100)
    status: Literal["confirmed", "review"]


class InvoiceInput(BaseModel):
    number: str = Field(min_length=1, max_length=100)
    from_name: str = Field(default="", max_length=200)
    client: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    issue_date: date
    due_date: date
    status: Literal["paid", "unpaid"]


@lru_cache(maxsize=1)
def jwks_client() -> PyJWKClient:
    url = os.environ.get("OIDC_JWKS_URL")
    if not url:
        raise RuntimeError("OIDC_JWKS_URL is not configured")
    return PyJWKClient(url)


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> AuthenticatedUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    issuer = os.environ.get("OIDC_ISSUER")
    audience = os.environ.get("OIDC_AUDIENCE")
    if not issuer or not audience:
        raise HTTPException(status_code=503, detail="Identity provider is not configured")
    try:
        signing_key = jwks_client().get_signing_key_from_jwt(credentials.credentials)
        claims = jwt.decode(
            credentials.credentials,
            signing_key.key,
            algorithms=["RS256"],
            issuer=issuer,
            audience=audience,
            options={"require": ["exp", "iat", "iss", "sub"]},
        )
    except (jwt.PyJWTError, RuntimeError, httpx.HTTPError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid access token") from exc
    return AuthenticatedUser(subject=claims["sub"], email=claims.get("email") or claims.get("preferred_username"))


@contextmanager
def user_transaction(user: AuthenticatedUser) -> Iterator[tuple[psycopg.Connection, UUID]]:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise HTTPException(status_code=503, detail="Database is not configured")
    try:
        with psycopg.connect(database_url, row_factory=dict_row) as connection:
            with connection.transaction():
                connection.execute(
                    "SELECT set_config('app.external_subject', %s, true)",
                    (user.subject,),
                )
                row = connection.execute(
                    "SELECT id FROM doodoc.members WHERE external_subject = %s",
                    (user.subject,),
                ).fetchone()
                if row is None:
                    raise HTTPException(status_code=403, detail="Account is not provisioned")
                owner_id = row["id"]
                connection.execute("SELECT set_config('app.user_id', %s, true)", (str(owner_id),))
                yield connection, owner_id
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Database is unavailable") from exc


def list_records(connection: psycopg.Connection, table: Literal["documents", "transactions", "invoices"], limit: int, offset: int) -> list[dict]:
    columns = {
        "documents": "id, owner_id, name, storage_key, original_filename, content_type, size_bytes, created_at",
        "transactions": "id, owner_id, document_id, type, transaction_date, description, amount, vat, category, status, created_at, updated_at",
        "invoices": "id, owner_id, number, from_name, client, description, amount, issue_date, due_date, status, created_at, updated_at",
    }[table]
    rows = connection.execute(
        f"SELECT {columns} FROM doodoc.{table} ORDER BY created_at DESC, id LIMIT %s OFFSET %s",
        (limit, offset),
    ).fetchall()
    return [dict(row) for row in rows]


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "service": "doodoc-api"}


@app.get("/readyz")
def readyz() -> dict[str, str]:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise HTTPException(status_code=503, detail="Database is not configured")
    try:
        with psycopg.connect(database_url, connect_timeout=3) as connection:
            connection.execute("SELECT 1")
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Database is unavailable") from exc
    return {"status": "ready"}


@app.get("/v1/me")
def me(user: AuthenticatedUser = Depends(current_user)) -> dict[str, str | None]:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise HTTPException(status_code=503, detail="Database is not configured")
    try:
        with psycopg.connect(database_url, row_factory=dict_row) as connection:
            with connection.transaction():
                # The subject was validated by current_user. Keep the lookup
                # transaction-local so it cannot leak through a pooled session.
                connection.execute(
                    "SELECT set_config('app.external_subject', %s, true)",
                    (user.subject,),
                )
                row = connection.execute(
                    "SELECT id, email, display_name FROM doodoc.members WHERE external_subject = %s",
                    (user.subject,),
                ).fetchone()
                if row is None:
                    raise HTTPException(status_code=403, detail="Account is not provisioned")
                connection.execute("SELECT set_config('app.user_id', %s, true)", (str(row["id"]),))
                return {"subject": user.subject, "email": row["email"], "display_name": row["display_name"]}
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Database is unavailable") from exc


@app.get("/v1/documents")
def documents(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user: AuthenticatedUser = Depends(current_user),
) -> list[dict]:
    with user_transaction(user) as (connection, _):
        return list_records(connection, "documents", limit, offset)


@app.post("/v1/documents", status_code=status.HTTP_201_CREATED)
def create_document(payload: DocumentInput, user: AuthenticatedUser = Depends(current_user)) -> dict:
    with user_transaction(user) as (connection, owner_id):
        row = connection.execute(
            """INSERT INTO doodoc.documents
               (id, owner_id, name, storage_key, original_filename, content_type, size_bytes)
               VALUES (%s, %s, %s, %s, %s, %s, %s)
               RETURNING id, owner_id, name, storage_key, original_filename, content_type, size_bytes, created_at""",
            (uuid4(), owner_id, payload.name, payload.storage_key, payload.original_filename, payload.content_type, payload.size_bytes),
        ).fetchone()
        return dict(row)


@app.put("/v1/documents/{record_id}")
def update_document(record_id: UUID, payload: DocumentInput, user: AuthenticatedUser = Depends(current_user)) -> dict:
    with user_transaction(user) as (connection, _):
        row = connection.execute(
            """UPDATE doodoc.documents
               SET name = %s, storage_key = %s, original_filename = %s,
                   content_type = %s, size_bytes = %s
               WHERE id = %s
               RETURNING id, owner_id, name, storage_key, original_filename, content_type, size_bytes, created_at""",
            (payload.name, payload.storage_key, payload.original_filename, payload.content_type, payload.size_bytes, record_id),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Document not found")
        return dict(row)


@app.delete("/v1/documents/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(record_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> None:
    with user_transaction(user) as (connection, _):
        row = connection.execute("DELETE FROM doodoc.documents WHERE id = %s RETURNING id", (record_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Document not found")


@app.get("/v1/transactions")
def transactions(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user: AuthenticatedUser = Depends(current_user),
) -> list[dict]:
    with user_transaction(user) as (connection, _):
        return list_records(connection, "transactions", limit, offset)


@app.post("/v1/transactions", status_code=status.HTTP_201_CREATED)
def create_transaction(payload: TransactionInput, user: AuthenticatedUser = Depends(current_user)) -> dict:
    with user_transaction(user) as (connection, owner_id):
        row = connection.execute(
            """INSERT INTO doodoc.transactions
               (id, owner_id, document_id, type, transaction_date, description, amount, vat, category, status)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
               RETURNING id, owner_id, document_id, type, transaction_date, description, amount, vat, category, status, created_at, updated_at""",
            (uuid4(), owner_id, payload.document_id, payload.type, payload.transaction_date, payload.description,
             payload.amount, payload.vat, payload.category, payload.status),
        ).fetchone()
        return dict(row)


@app.put("/v1/transactions/{record_id}")
def update_transaction(record_id: UUID, payload: TransactionInput, user: AuthenticatedUser = Depends(current_user)) -> dict:
    with user_transaction(user) as (connection, _):
        row = connection.execute(
            """UPDATE doodoc.transactions
               SET document_id = %s, type = %s, transaction_date = %s,
                   description = %s, amount = %s, vat = %s, category = %s, status = %s
               WHERE id = %s
               RETURNING id, owner_id, document_id, type, transaction_date, description, amount, vat, category, status, created_at, updated_at""",
            (payload.document_id, payload.type, payload.transaction_date, payload.description, payload.amount,
             payload.vat, payload.category, payload.status, record_id),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Transaction not found")
        return dict(row)


@app.delete("/v1/transactions/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(record_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> None:
    with user_transaction(user) as (connection, _):
        row = connection.execute("DELETE FROM doodoc.transactions WHERE id = %s RETURNING id", (record_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Transaction not found")


@app.get("/v1/invoices")
def invoices(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user: AuthenticatedUser = Depends(current_user),
) -> list[dict]:
    with user_transaction(user) as (connection, _):
        return list_records(connection, "invoices", limit, offset)


@app.post("/v1/invoices", status_code=status.HTTP_201_CREATED)
def create_invoice(payload: InvoiceInput, user: AuthenticatedUser = Depends(current_user)) -> dict:
    if payload.due_date < payload.issue_date:
        raise HTTPException(status_code=422, detail="due_date must not precede issue_date")
    with user_transaction(user) as (connection, owner_id):
        row = connection.execute(
            """INSERT INTO doodoc.invoices
               (id, owner_id, number, from_name, client, description, amount, issue_date, due_date, status)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
               RETURNING id, owner_id, number, from_name, client, description, amount, issue_date, due_date, status, created_at, updated_at""",
            (uuid4(), owner_id, payload.number, payload.from_name, payload.client, payload.description, payload.amount,
             payload.issue_date, payload.due_date, payload.status),
        ).fetchone()
        return dict(row)


@app.put("/v1/invoices/{record_id}")
def update_invoice(record_id: UUID, payload: InvoiceInput, user: AuthenticatedUser = Depends(current_user)) -> dict:
    if payload.due_date < payload.issue_date:
        raise HTTPException(status_code=422, detail="due_date must not precede issue_date")
    with user_transaction(user) as (connection, _):
        row = connection.execute(
            """UPDATE doodoc.invoices
               SET number = %s, from_name = %s, client = %s, description = %s,
                   amount = %s, issue_date = %s, due_date = %s, status = %s
               WHERE id = %s
               RETURNING id, owner_id, number, from_name, client, description, amount, issue_date, due_date, status, created_at, updated_at""",
            (payload.number, payload.from_name, payload.client, payload.description, payload.amount,
             payload.issue_date, payload.due_date, payload.status, record_id),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Invoice not found")
        return dict(row)


@app.delete("/v1/invoices/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_invoice(record_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> None:
    with user_transaction(user) as (connection, _):
        row = connection.execute("DELETE FROM doodoc.invoices WHERE id = %s RETURNING id", (record_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Invoice not found")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "8000")))
