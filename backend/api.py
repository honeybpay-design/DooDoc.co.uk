"""Minimal authenticated API boundary for the PostgreSQL migration.

This module intentionally fails closed when OIDC or database configuration is
missing. It never accepts an owner_id from the request body and sets the
database identity only inside the current transaction.
"""

from __future__ import annotations

import os
import base64
import hashlib
import hmac
import secrets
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
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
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


class SignupInput(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=256)


class LoginInput(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=256)


class MemberUpdate(BaseModel):
    vat_registered: bool


class EnquiryInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=320)
    message: str = Field(min_length=1, max_length=5000)


def local_auth_enabled() -> bool:
    return os.environ.get("AUTH_MODE", "entra").lower() == "local"


def password_hash(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**15, r=8, p=1, maxmem=128 * 1024 * 1024)
    return "scrypt$32768$8$1${}${}".format(
        base64.urlsafe_b64encode(salt).decode("ascii"),
        base64.urlsafe_b64encode(digest).decode("ascii"),
    )


def password_matches(password: str, encoded: str) -> bool:
    try:
        scheme, n, r, p, salt_text, digest_text = encoded.split("$", 5)
        if scheme != "scrypt":
            return False
        salt = base64.urlsafe_b64decode(salt_text.encode("ascii"))
        expected = base64.urlsafe_b64decode(digest_text.encode("ascii"))
        actual = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=int(n), r=int(r), p=int(p), maxmem=128 * 1024 * 1024)
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def issue_local_token(subject: str, email: str) -> str:
    secret = os.environ.get("JWT_SECRET")
    if not secret:
        raise HTTPException(status_code=503, detail="Local auth is not configured")
    return jwt.encode({"sub": subject, "email": email, "iat": int(__import__("time").time()), "exp": int(__import__("time").time()) + 3600}, secret, algorithm="HS256")


def local_token_user(token: str) -> AuthenticatedUser:
    secret = os.environ.get("JWT_SECRET")
    if not secret:
        raise HTTPException(status_code=503, detail="Local auth is not configured")
    try:
        claims = jwt.decode(token, secret, algorithms=["HS256"])
        return AuthenticatedUser(subject=claims["sub"], email=claims.get("email"))
    except (jwt.PyJWTError, KeyError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid access token") from exc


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
    if local_auth_enabled():
        return local_token_user(credentials.credentials)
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


def database_url() -> str:
    value = os.environ.get("DATABASE_URL")
    if not value:
        raise HTTPException(status_code=503, detail="Database is not configured")
    return value


def local_auth_guard() -> None:
    if not local_auth_enabled():
        raise HTTPException(status_code=404, detail="Not found")


@app.post("/v1/auth/signup", status_code=status.HTTP_201_CREATED)
def signup(payload: SignupInput) -> dict[str, str | None]:
    local_auth_guard()
    email = payload.email.strip().lower()
    member_id = uuid4()
    subject = f"local:{member_id}"
    try:
        with psycopg.connect(database_url(), row_factory=dict_row) as connection:
            with connection.transaction():
                connection.execute("SELECT set_config('app.user_id', %s, true)", (str(member_id),))
                connection.execute("SELECT set_config('app.external_subject', %s, true)", (subject,))
                connection.execute(
                    "INSERT INTO doodoc.members (id, external_subject, email, display_name) VALUES (%s, %s, %s, %s)",
                    (member_id, subject, email, payload.name.strip()),
                )
                connection.execute(
                    "INSERT INTO doodoc.credentials (member_id, email, password_hash) VALUES (%s, %s, %s)",
                    (member_id, email, password_hash(payload.password)),
                )
        return {"access_token": issue_local_token(subject, email), "token_type": "bearer", "id": str(member_id), "email": email, "display_name": payload.name.strip()}
    except psycopg.errors.UniqueViolation as exc:
        raise HTTPException(status_code=409, detail="An account with that email already exists") from exc
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Database is unavailable") from exc


@app.post("/v1/auth/login")
def login(payload: LoginInput) -> dict[str, str | None]:
    local_auth_guard()
    email = payload.email.strip().lower()
    try:
        with psycopg.connect(database_url(), row_factory=dict_row) as connection:
            with connection.transaction():
                credential = connection.execute(
                    "SELECT member_id, password_hash FROM doodoc.credentials WHERE lower(email) = lower(%s)",
                    (email,),
                ).fetchone()
                if credential is None or not password_matches(payload.password, credential["password_hash"]):
                    raise HTTPException(status_code=401, detail="Invalid email or password")
                connection.execute("SELECT set_config('app.user_id', %s, true)", (str(credential["member_id"]),))
                member = connection.execute(
                    "SELECT external_subject, email, display_name FROM doodoc.members WHERE id = %s",
                    (credential["member_id"],),
                ).fetchone()
        return {"access_token": issue_local_token(member["external_subject"], member["email"]), "token_type": "bearer", "id": str(credential["member_id"]), "email": member["email"], "display_name": member["display_name"]}
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Database is unavailable") from exc


@contextmanager
def user_transaction(user: AuthenticatedUser) -> Iterator[tuple[psycopg.Connection, UUID]]:
    try:
        with psycopg.connect(database_url(), row_factory=dict_row) as connection:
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


def list_records(connection: psycopg.Connection, table: Literal["documents", "transactions", "invoices"], limit: int, offset: int, owner_id: UUID) -> list[dict]:
    columns = {
        "documents": "id, owner_id, name, storage_key, original_filename, content_type, size_bytes, created_at",
        "transactions": "id, owner_id, document_id, type, transaction_date, description, amount, vat, category, status, created_at, updated_at",
        "invoices": "id, owner_id, number, from_name, client, description, amount, issue_date, due_date, status, created_at, updated_at",
    }[table]
    rows = connection.execute(
        f"SELECT {columns} FROM doodoc.{table} WHERE owner_id = %s ORDER BY created_at DESC, id LIMIT %s OFFSET %s",
        (owner_id, limit, offset),
    ).fetchall()
    return [dict(row) for row in rows]


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "service": "doodoc-api"}


@app.get("/readyz")
def readyz() -> dict[str, str]:
    try:
        with psycopg.connect(database_url(), connect_timeout=3) as connection:
            connection.execute("SELECT 1")
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Database is unavailable") from exc
    return {"status": "ready"}


@app.get("/v1/me")
def me(user: AuthenticatedUser = Depends(current_user)) -> dict[str, str | bool | None]:
    try:
        with psycopg.connect(database_url(), row_factory=dict_row) as connection:
            with connection.transaction():
                # The subject was validated by current_user. Keep the lookup
                # transaction-local so it cannot leak through a pooled session.
                connection.execute(
                    "SELECT set_config('app.external_subject', %s, true)",
                    (user.subject,),
                )
                row = connection.execute(
                    "SELECT id, email, display_name, vat_registered FROM doodoc.members WHERE external_subject = %s",
                    (user.subject,),
                ).fetchone()
                if row is None:
                    raise HTTPException(status_code=403, detail="Account is not provisioned")
                connection.execute("SELECT set_config('app.user_id', %s, true)", (str(row["id"]),))
                return {"id": str(row["id"]), "subject": user.subject, "email": row["email"], "display_name": row["display_name"], "name": row["display_name"], "vat_registered": row["vat_registered"]}
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Database is unavailable") from exc


@app.put("/v1/me")
def update_me(payload: MemberUpdate, user: AuthenticatedUser = Depends(current_user)) -> dict[str, bool]:
    with user_transaction(user) as (connection, owner_id):
        row = connection.execute(
            "UPDATE doodoc.members SET vat_registered = %s WHERE id = %s RETURNING vat_registered",
            (payload.vat_registered, owner_id),
        ).fetchone()
        return {"vat_registered": row["vat_registered"]}


@app.post("/v1/documents/upload", status_code=status.HTTP_201_CREATED)
async def upload_document(
    name: str = Form(...),
    file: UploadFile = File(...),
    user: AuthenticatedUser = Depends(current_user),
) -> dict:
    allowed = {"application/pdf", "image/jpeg", "image/png"}
    if file.content_type not in allowed:
        raise HTTPException(status_code=415, detail="Only PDF, JPG and PNG files are supported")
    storage_dir = os.path.abspath(os.environ.get("DOCUMENT_STORAGE_DIR", ".local-storage/documents"))
    os.makedirs(storage_dir, exist_ok=True)
    document_id = uuid4()
    storage_key = f"{document_id}{os.path.splitext(file.filename or '')[1].lower()}"
    target = os.path.join(storage_dir, storage_key)
    size = 0
    try:
        with open(target, "wb") as output:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > 10_485_760:
                    raise HTTPException(status_code=413, detail="File is larger than 10 MB")
                output.write(chunk)
        with user_transaction(user) as (connection, owner_id):
            row = connection.execute(
                """INSERT INTO doodoc.documents
                   (id, owner_id, name, storage_key, original_filename, content_type, size_bytes)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)
                   RETURNING id, owner_id, name, storage_key, original_filename, content_type, size_bytes, created_at""",
                (document_id, owner_id, name.strip()[:200] or (file.filename or "Document")[:200], storage_key, file.filename or storage_key, file.content_type, size),
            ).fetchone()
            return dict(row)
    except HTTPException:
        if os.path.exists(target):
            os.remove(target)
        raise


@app.get("/v1/documents/{record_id}/download")
def download_document(record_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> FileResponse:
    storage_dir = os.path.abspath(os.environ.get("DOCUMENT_STORAGE_DIR", ".local-storage/documents"))
    with user_transaction(user) as (connection, owner_id):
        row = connection.execute(
            "SELECT storage_key, original_filename, content_type FROM doodoc.documents WHERE id = %s AND owner_id = %s",
            (record_id, owner_id),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Document not found")
    target = os.path.abspath(os.path.join(storage_dir, row["storage_key"]))
    if os.path.commonpath([storage_dir, target]) != storage_dir or not os.path.isfile(target):
        raise HTTPException(status_code=404, detail="Document content not found")
    return FileResponse(target, media_type=row["content_type"], filename=row["original_filename"])


@app.post("/v1/public/enquiries", status_code=status.HTTP_201_CREATED)
def create_enquiry(payload: EnquiryInput) -> dict[str, str]:
    try:
        with psycopg.connect(database_url(), row_factory=dict_row) as connection:
            row = connection.execute(
                "INSERT INTO doodoc.enquiries (id, name, email, message) VALUES (%s, %s, %s, %s) RETURNING id",
                (uuid4(), payload.name.strip(), payload.email.strip().lower(), payload.message.strip()),
            ).fetchone()
            connection.commit()
            return {"id": str(row["id"]), "status": "received"}
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Database is unavailable") from exc


@app.get("/v1/documents")
def documents(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user: AuthenticatedUser = Depends(current_user),
) -> list[dict]:
    with user_transaction(user) as (connection, owner_id):
        return list_records(connection, "documents", limit, offset, owner_id)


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
    with user_transaction(user) as (connection, owner_id):
        row = connection.execute(
            """UPDATE doodoc.documents
               SET name = %s, storage_key = %s, original_filename = %s,
                   content_type = %s, size_bytes = %s
               WHERE id = %s AND owner_id = %s
               RETURNING id, owner_id, name, storage_key, original_filename, content_type, size_bytes, created_at""",
            (payload.name, payload.storage_key, payload.original_filename, payload.content_type, payload.size_bytes, record_id, owner_id),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Document not found")
        return dict(row)


@app.delete("/v1/documents/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(record_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> None:
    with user_transaction(user) as (connection, owner_id):
        row = connection.execute("DELETE FROM doodoc.documents WHERE id = %s AND owner_id = %s RETURNING id", (record_id, owner_id)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Document not found")


@app.get("/v1/transactions")
def transactions(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user: AuthenticatedUser = Depends(current_user),
) -> list[dict]:
    with user_transaction(user) as (connection, owner_id):
        return list_records(connection, "transactions", limit, offset, owner_id)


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
    with user_transaction(user) as (connection, owner_id):
        row = connection.execute(
            """UPDATE doodoc.transactions
               SET document_id = %s, type = %s, transaction_date = %s,
                   description = %s, amount = %s, vat = %s, category = %s, status = %s
               WHERE id = %s AND owner_id = %s
               RETURNING id, owner_id, document_id, type, transaction_date, description, amount, vat, category, status, created_at, updated_at""",
            (payload.document_id, payload.type, payload.transaction_date, payload.description, payload.amount,
             payload.vat, payload.category, payload.status, record_id, owner_id),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Transaction not found")
        return dict(row)


@app.delete("/v1/transactions/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(record_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> None:
    with user_transaction(user) as (connection, owner_id):
        row = connection.execute("DELETE FROM doodoc.transactions WHERE id = %s AND owner_id = %s RETURNING id", (record_id, owner_id)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Transaction not found")


@app.get("/v1/invoices")
def invoices(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    user: AuthenticatedUser = Depends(current_user),
) -> list[dict]:
    with user_transaction(user) as (connection, owner_id):
        return list_records(connection, "invoices", limit, offset, owner_id)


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
    with user_transaction(user) as (connection, owner_id):
        row = connection.execute(
            """UPDATE doodoc.invoices
               SET number = %s, from_name = %s, client = %s, description = %s,
                   amount = %s, issue_date = %s, due_date = %s, status = %s
               WHERE id = %s AND owner_id = %s
               RETURNING id, owner_id, number, from_name, client, description, amount, issue_date, due_date, status, created_at, updated_at""",
            (payload.number, payload.from_name, payload.client, payload.description, payload.amount,
             payload.issue_date, payload.due_date, payload.status, record_id, owner_id),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Invoice not found")
        return dict(row)


@app.delete("/v1/invoices/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_invoice(record_id: UUID, user: AuthenticatedUser = Depends(current_user)) -> None:
    with user_transaction(user) as (connection, owner_id):
        row = connection.execute("DELETE FROM doodoc.invoices WHERE id = %s AND owner_id = %s RETURNING id", (record_id, owner_id)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Invoice not found")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "8000")))
