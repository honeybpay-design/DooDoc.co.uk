"""Authentication, OIDC/local JWT verification, RBAC & GDPR privacy routes."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any, Literal
from uuid import UUID, uuid4

import httpx
import jwt
import psycopg
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from pydantic import BaseModel, Field

from ..config import get_settings
from ..db import log_audit, member_transaction, raw_transaction, require_database_url

router = APIRouter(tags=["auth-identity"])
bearer = HTTPBearer(auto_error=False)


class AuthenticatedUser(BaseModel):
    subject: str
    email: str | None = None


class SignupInput(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=256)
    jurisdiction: Literal["england_wales_ni", "scotland"] = "england_wales_ni"


class LoginInput(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=256)


class PasswordResetRequestInput(BaseModel):
    email: str = Field(min_length=3, max_length=320)


class PasswordResetConfirmInput(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    code: str = Field(min_length=6, max_length=12)
    password: str = Field(min_length=8, max_length=256)


class MemberUpdateInput(BaseModel):
    vat_registered: bool | None = None
    jurisdiction: Literal["england_wales_ni", "scotland"] | None = None
    mfa_enabled: bool | None = None
    onboarding_completed: bool | None = None
    display_name: str | None = Field(default=None, min_length=1, max_length=200)


class TaxProfileInput(BaseModel):
    tax_year: str = "2026-27"
    residence_status: Literal["uk_resident", "scottish_taxpayer", "non_resident"] = "uk_resident"
    jurisdiction: Literal["england_wales_ni", "scotland"] = "england_wales_ni"
    employment_status: Literal["employed", "self_employed", "both", "landlord", "director", "student"] = "self_employed"
    has_employment: bool = False
    has_self_employment: bool = True
    has_property: bool = False
    has_dividends: bool = False
    has_savings_interest: bool = False
    has_pensions: bool = False
    has_overseas: bool = False
    student_loan_plan: Literal["none", "plan_1", "plan_2", "plan_4", "plan_5", "postgraduate"] = "none"
    marriage_allowance_role: Literal["none", "transferor", "recipient"] = "none"
    gift_aid_annual_gbp: float = Field(default=0, ge=0)
    pension_contributions_annual_gbp: float = Field(default=0, ge=0)
    accounting_basis: Literal["cash", "accruals"] = "cash"


class ConsentInput(BaseModel):
    purpose: str = Field(min_length=1, max_length=120)
    lawful_basis: Literal["consent", "contract", "legal_obligation", "legitimate_interest"] = "consent"
    granted: bool


class DataRightsInput(BaseModel):
    request_type: Literal["export", "correction", "deletion"]
    details: str = Field(default="", max_length=2000)


def local_auth_enabled() -> bool:
    return get_settings().auth_mode == "local"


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


def _hash_reset_code(email: str, code: str) -> str:
    return hashlib.sha256(f"{email.lower()}::{code}".encode("utf-8")).hexdigest()


def issue_local_token(subject: str, email: str) -> str:
    secret = get_settings().jwt_secret
    if not secret:
        raise HTTPException(status_code=503, detail="Local auth is not configured")
    now = int(time.time())
    return jwt.encode({"sub": subject, "email": email, "iat": now, "exp": now + 3600}, secret, algorithm="HS256")


def local_token_user(token: str) -> AuthenticatedUser:
    secret = get_settings().jwt_secret
    if not secret:
        raise HTTPException(status_code=503, detail="Local auth is not configured")
    try:
        claims = jwt.decode(token, secret, algorithms=["HS256"])
        return AuthenticatedUser(subject=claims["sub"], email=claims.get("email"))
    except (jwt.PyJWTError, KeyError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid access token") from exc


@lru_cache(maxsize=1)
def jwks_client() -> PyJWKClient:
    url = get_settings().oidc_jwks_url
    if not url:
        raise RuntimeError("OIDC_JWKS_URL is not configured")
    return PyJWKClient(url)


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> AuthenticatedUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    if local_auth_enabled():
        return local_token_user(credentials.credentials)
    settings = get_settings()
    if not settings.oidc_issuer or not settings.oidc_audience:
        raise HTTPException(status_code=503, detail="Identity provider is not configured")
    try:
        signing_key = jwks_client().get_signing_key_from_jwt(credentials.credentials)
        claims = jwt.decode(
            credentials.credentials,
            signing_key.key,
            algorithms=["RS256"],
            issuer=settings.oidc_issuer,
            audience=settings.oidc_audience,
            options={"require": ["exp", "iat", "iss", "sub"]},
        )
    except (jwt.PyJWTError, RuntimeError, httpx.HTTPError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid access token") from exc
    return AuthenticatedUser(subject=claims["sub"], email=claims.get("email") or claims.get("preferred_username"))


def require_staff(
    allowed_roles: tuple[str, ...] = ("admin", "tax_reviewer", "security_officer"),
):
    def _dep(user: AuthenticatedUser = Depends(current_user)) -> tuple[AuthenticatedUser, dict[str, Any]]:
        with member_transaction(user.subject) as (conn, member):
            if member.get("role") not in allowed_roles:
                raise HTTPException(status_code=403, detail="Staff permissions required")
            return user, member

    return _dep


def _local_auth_guard() -> None:
    if not local_auth_enabled():
        raise HTTPException(status_code=404, detail="Not found")


@router.post("/v1/auth/signup", status_code=status.HTTP_201_CREATED)
def signup(payload: SignupInput) -> dict[str, Any]:
    _local_auth_guard()
    email = payload.email.strip().lower()
    display_name = payload.name.strip()
    member_id = uuid4()
    subject = f"local:{member_id}"
    try:
        with psycopg.connect(require_database_url(), row_factory=dict_row) as connection:
            with connection.transaction():
                connection.execute("SELECT set_config('app.user_id', %s, true)", (str(member_id),))
                connection.execute("SELECT set_config('app.external_subject', %s, true)", (subject,))
                connection.execute(
                    """INSERT INTO doodoc.members (id, external_subject, email, display_name, jurisdiction)
                       VALUES (%s, %s, %s, %s, %s)""",
                    (member_id, subject, email, display_name, payload.jurisdiction),
                )
                connection.execute(
                    "INSERT INTO doodoc.credentials (member_id, email, password_hash) VALUES (%s, %s, %s)",
                    (member_id, email, password_hash(payload.password)),
                )
                connection.execute(
                    "INSERT INTO doodoc.subscriptions (id, owner_id, plan_code, status) VALUES (%s, %s, 'free', 'active')",
                    (uuid4(), member_id),
                )
                log_audit(
                    connection,
                    owner_id=member_id,
                    actor_id=str(member_id),
                    actor_role="customer",
                    action="auth.signup",
                    resource_type="member",
                    resource_id=str(member_id),
                )
        return {
            "access_token": issue_local_token(subject, email),
            "token_type": "bearer",
            "id": str(member_id),
            "email": email,
            "display_name": display_name,
            "role": "customer",
            "plan": "free",
            "jurisdiction": payload.jurisdiction,
            "onboarding_completed": False,
        }
    except psycopg.errors.UniqueViolation as exc:
        raise HTTPException(status_code=409, detail="An account with that email already exists") from exc
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Database is unavailable") from exc


@router.post("/v1/auth/login")
def login(payload: LoginInput) -> dict[str, Any]:
    _local_auth_guard()
    email = payload.email.strip().lower()
    with raw_transaction() as connection:
        credential = connection.execute(
            "SELECT member_id, password_hash FROM doodoc.credentials WHERE lower(email) = lower(%s)",
            (email,),
        ).fetchone()
        if credential is None or not password_matches(payload.password, credential["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid email or password")
        connection.execute("SELECT set_config('app.user_id', %s, true)", (str(credential["member_id"]),))
        member = connection.execute(
            """SELECT external_subject, email, display_name, role, plan, jurisdiction, vat_registered, onboarding_completed
               FROM doodoc.members WHERE id = %s""",
            (credential["member_id"],),
        ).fetchone()
        log_audit(
            connection,
            owner_id=credential["member_id"],
            actor_id=str(credential["member_id"]),
            actor_role=member["role"],
            action="auth.login",
            resource_type="member",
            resource_id=str(credential["member_id"]),
        )
    return {
        "access_token": issue_local_token(member["external_subject"], member["email"]),
        "token_type": "bearer",
        "id": str(credential["member_id"]),
        "email": member["email"],
        "display_name": member["display_name"],
        "role": member["role"],
        "plan": member["plan"],
        "jurisdiction": member["jurisdiction"],
        "vat_registered": member["vat_registered"],
        "onboarding_completed": member["onboarding_completed"],
    }


@router.post("/v1/auth/password-reset/request")
def request_password_reset(payload: PasswordResetRequestInput) -> dict[str, str]:
    """Cryptographic 6-digit password reset (replaces legacy Math.random hook)."""
    _local_auth_guard()
    email = payload.email.strip().lower()
    code = f"{secrets.randbelow(1_000_000):06d}"
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)
    with raw_transaction() as connection:
        cred = connection.execute(
            "SELECT member_id FROM doodoc.credentials WHERE lower(email) = lower(%s)",
            (email,),
        ).fetchone()
        if cred:
            connection.execute(
                """INSERT INTO doodoc.password_reset_codes (id, member_id, email, code_hash, expires_at)
                   VALUES (%s, %s, %s, %s, %s)""",
                (uuid4(), cred["member_id"], email, _hash_reset_code(email, code), expires_at),
            )
            connection.execute(
                """INSERT INTO doodoc.notifications (id, owner_id, kind, title, body)
                   VALUES (%s, %s, 'security', 'Password reset requested', 'A 6-digit verification code was generated and expires in 15 minutes.')""",
                (uuid4(), cred["member_id"]),
            )
            log_audit(
                connection,
                owner_id=cred["member_id"],
                actor_id=str(cred["member_id"]),
                actor_role="customer",
                action="auth.password_reset_requested",
                resource_type="credential",
                resource_id=str(cred["member_id"]),
            )
    # Never expose whether email exists or reveal reset codes in production responses
    return {"status": "if_account_exists_code_sent"}


@router.post("/v1/auth/password-reset/confirm")
def confirm_password_reset(payload: PasswordResetConfirmInput) -> dict[str, str]:
    _local_auth_guard()
    email = payload.email.strip().lower()
    clean_code = payload.code.replace(" ", "")
    if not clean_code.isdigit() or len(clean_code) != 6:
        raise HTTPException(status_code=422, detail="Enter a valid 6-digit code")
    expected_hash = _hash_reset_code(email, clean_code)
    now = datetime.now(timezone.utc)
    with raw_transaction() as connection:
        row = connection.execute(
            """SELECT id, member_id, code_hash, attempts, expires_at, used_at
               FROM doodoc.password_reset_codes
               WHERE lower(email) = lower(%s) AND used_at IS NULL
               ORDER BY created_at DESC LIMIT 1""",
            (email,),
        ).fetchone()
        if not row or row["expires_at"] < now or row["attempts"] >= 5:
            raise HTTPException(status_code=400, detail="Reset code expired or invalid")
        if not hmac.compare_digest(row["code_hash"], expected_hash):
            connection.execute(
                "UPDATE doodoc.password_reset_codes SET attempts = attempts + 1 WHERE id = %s",
                (row["id"],),
            )
            raise HTTPException(status_code=400, detail="Reset code expired or invalid")
        connection.execute(
            "UPDATE doodoc.password_reset_codes SET used_at = %s WHERE id = %s",
            (now, row["id"]),
        )
        connection.execute(
            "UPDATE doodoc.credentials SET password_hash = %s WHERE member_id = %s",
            (password_hash(payload.password), row["member_id"]),
        )
        log_audit(
            connection,
            owner_id=row["member_id"],
            actor_id=str(row["member_id"]),
            actor_role="customer",
            action="auth.password_reset_confirmed",
            resource_type="credential",
            resource_id=str(row["member_id"]),
        )
    return {"status": "password_updated"}


@router.get("/v1/me")
def me(user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        sub = conn.execute(
            "SELECT plan_code, status, current_period_end FROM doodoc.subscriptions WHERE owner_id = %s",
            (member["id"],),
        ).fetchone()
        return {
            "id": str(member["id"]),
            "subject": user.subject,
            "email": member["email"],
            "display_name": member["display_name"],
            "name": member["display_name"],
            "vat_registered": member["vat_registered"],
            "role": member["role"],
            "plan": sub["plan_code"] if sub else member["plan"],
            "subscription_status": sub["status"] if sub else "active",
            "jurisdiction": member["jurisdiction"],
            "mfa_enabled": member["mfa_enabled"],
            "onboarding_completed": member["onboarding_completed"],
        }


@router.put("/v1/me")
def update_me(payload: MemberUpdateInput, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        updates = {}
        if payload.vat_registered is not None:
            updates["vat_registered"] = payload.vat_registered
        if payload.jurisdiction is not None:
            updates["jurisdiction"] = payload.jurisdiction
        if payload.mfa_enabled is not None:
            updates["mfa_enabled"] = payload.mfa_enabled
        if payload.onboarding_completed is not None:
            updates["onboarding_completed"] = payload.onboarding_completed
        if payload.display_name is not None:
            updates["display_name"] = payload.display_name.strip()
        if not updates:
            return {"vat_registered": member["vat_registered"], "jurisdiction": member["jurisdiction"]}
        set_clause = ", ".join(f"{col} = %s" for col in updates)
        params = list(updates.values()) + [member["id"]]
        row = conn.execute(
            f"""UPDATE doodoc.members SET {set_clause}
                WHERE id = %s
                RETURNING id, email, display_name, vat_registered, jurisdiction, mfa_enabled, onboarding_completed""",
            params,
        ).fetchone()
        log_audit(
            conn,
            owner_id=member["id"],
            actor_id=str(member["id"]),
            actor_role=member["role"],
            action="member.updated",
            resource_type="member",
            resource_id=str(member["id"]),
            metadata={"fields": list(updates.keys())},
        )
        return dict(row)


@router.get("/v1/onboarding/profile")
def get_tax_profile(tax_year: str = "2026-27", user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        row = conn.execute(
            "SELECT * FROM doodoc.tax_profiles WHERE owner_id = %s AND tax_year = %s",
            (member["id"], tax_year),
        ).fetchone()
        if row:
            return dict(row)
        return {
            "owner_id": str(member["id"]),
            "tax_year": tax_year,
            "residence_status": "uk_resident",
            "jurisdiction": member["jurisdiction"],
            "employment_status": "self_employed",
            "has_employment": False,
            "has_self_employment": True,
            "has_property": False,
            "has_dividends": False,
            "has_savings_interest": False,
            "has_pensions": False,
            "has_overseas": False,
            "student_loan_plan": "none",
            "marriage_allowance_role": "none",
            "gift_aid_annual_pence": 0,
            "pension_contributions_annual_pence": 0,
            "accounting_basis": "cash",
        }


@router.put("/v1/onboarding/profile")
def upsert_tax_profile(payload: TaxProfileInput, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        gift_aid_pence = int(round(payload.gift_aid_annual_gbp * 100))
        pension_pence = int(round(payload.pension_contributions_annual_gbp * 100))
        row = conn.execute(
            """INSERT INTO doodoc.tax_profiles (
                 id, owner_id, tax_year, residence_status, jurisdiction, employment_status,
                 has_employment, has_self_employment, has_property, has_dividends,
                 has_savings_interest, has_pensions, has_overseas, student_loan_plan,
                 marriage_allowance_role, gift_aid_annual_pence, pension_contributions_annual_pence, accounting_basis
               ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
               ON CONFLICT (owner_id, tax_year) DO UPDATE SET
                 residence_status = EXCLUDED.residence_status,
                 jurisdiction = EXCLUDED.jurisdiction,
                 employment_status = EXCLUDED.employment_status,
                 has_employment = EXCLUDED.has_employment,
                 has_self_employment = EXCLUDED.has_self_employment,
                 has_property = EXCLUDED.has_property,
                 has_dividends = EXCLUDED.has_dividends,
                 has_savings_interest = EXCLUDED.has_savings_interest,
                 has_pensions = EXCLUDED.has_pensions,
                 has_overseas = EXCLUDED.has_overseas,
                 student_loan_plan = EXCLUDED.student_loan_plan,
                 marriage_allowance_role = EXCLUDED.marriage_allowance_role,
                 gift_aid_annual_pence = EXCLUDED.gift_aid_annual_pence,
                 pension_contributions_annual_pence = EXCLUDED.pension_contributions_annual_pence,
                 accounting_basis = EXCLUDED.accounting_basis,
                 updated_at = now()
               RETURNING *""",
            (
                uuid4(), member["id"], payload.tax_year, payload.residence_status, payload.jurisdiction,
                payload.employment_status, payload.has_employment, payload.has_self_employment,
                payload.has_property, payload.has_dividends, payload.has_savings_interest,
                payload.has_pensions, payload.has_overseas, payload.student_loan_plan,
                payload.marriage_allowance_role, gift_aid_pence, pension_pence, payload.accounting_basis,
            ),
        ).fetchone()
        conn.execute(
            "UPDATE doodoc.members SET jurisdiction = %s, onboarding_completed = true WHERE id = %s",
            (payload.jurisdiction, member["id"]),
        )
        log_audit(
            conn,
            owner_id=member["id"],
            actor_id=str(member["id"]),
            actor_role=member["role"],
            action="onboarding.profile_saved",
            resource_type="tax_profile",
            resource_id=str(row["id"]),
        )
        return dict(row)


@router.get("/v1/privacy/consents")
def list_consents(user: AuthenticatedUser = Depends(current_user)) -> list[dict[str, Any]]:
    with member_transaction(user.subject) as (conn, member):
        rows = conn.execute(
            "SELECT * FROM doodoc.consent_records WHERE owner_id = %s ORDER BY granted_at DESC",
            (member["id"],),
        ).fetchall()
        return [dict(r) for r in rows]


@router.post("/v1/privacy/consents", status_code=status.HTTP_201_CREATED)
def record_consent(payload: ConsentInput, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        row = conn.execute(
            """INSERT INTO doodoc.consent_records (id, owner_id, purpose, lawful_basis, granted, revoked_at)
               VALUES (%s, %s, %s, %s, %s, %s)
               RETURNING *""",
            (
                uuid4(),
                member["id"],
                payload.purpose.strip(),
                payload.lawful_basis,
                payload.granted,
                None if payload.granted else datetime.now(timezone.utc),
            ),
        ).fetchone()
        return dict(row)


@router.get("/v1/privacy/requests")
def list_data_rights(user: AuthenticatedUser = Depends(current_user)) -> list[dict[str, Any]]:
    with member_transaction(user.subject) as (conn, member):
        rows = conn.execute(
            "SELECT * FROM doodoc.data_rights_requests WHERE owner_id = %s ORDER BY created_at DESC",
            (member["id"],),
        ).fetchall()
        return [dict(r) for r in rows]


@router.post("/v1/privacy/requests", status_code=status.HTTP_201_CREATED)
def submit_data_rights(payload: DataRightsInput, user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    with member_transaction(user.subject) as (conn, member):
        status_val = "completed" if payload.request_type == "export" else "submitted"
        completed_at = datetime.now(timezone.utc) if payload.request_type == "export" else None
        row = conn.execute(
            """INSERT INTO doodoc.data_rights_requests (id, owner_id, request_type, status, details, completed_at)
               VALUES (%s, %s, %s, %s, %s, %s)
               RETURNING *""",
            (uuid4(), member["id"], payload.request_type, status_val, payload.details.strip(), completed_at),
        ).fetchone()
        log_audit(
            conn,
            owner_id=member["id"],
            actor_id=str(member["id"]),
            actor_role=member["role"],
            action=f"privacy.{payload.request_type}_requested",
            resource_type="data_rights_request",
            resource_id=str(row["id"]),
        )
        return dict(row)


@router.get("/v1/privacy/export")
def export_all_user_data(user: AuthenticatedUser = Depends(current_user)) -> dict[str, Any]:
    """UK GDPR Article 20 Subject Access / Data Portability export."""
    with member_transaction(user.subject) as (conn, member):
        oid = member["id"]
        bundle = {
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "member": {k: (str(v) if isinstance(v, UUID) else v) for k, v in member.items() if k != "stripe_customer_id"},
            "tax_profiles": [dict(r) for r in conn.execute("SELECT * FROM doodoc.tax_profiles WHERE owner_id = %s", (oid,)).fetchall()],
            "documents": [dict(r) for r in conn.execute("SELECT * FROM doodoc.documents WHERE owner_id = %s", (oid,)).fetchall()],
            "transactions": [dict(r) for r in conn.execute("SELECT * FROM doodoc.transactions WHERE owner_id = %s", (oid,)).fetchall()],
            "invoices": [dict(r) for r in conn.execute("SELECT * FROM doodoc.invoices WHERE owner_id = %s", (oid,)).fetchall()],
            "savings_goals": [dict(r) for r in conn.execute("SELECT * FROM doodoc.savings_goals WHERE owner_id = %s", (oid,)).fetchall()],
            "tax_returns": [dict(r) for r in conn.execute("SELECT * FROM doodoc.tax_returns WHERE owner_id = %s", (oid,)).fetchall()],
            "consents": [dict(r) for r in conn.execute("SELECT * FROM doodoc.consent_records WHERE owner_id = %s", (oid,)).fetchall()],
        }
        return json.loads(json.dumps(bundle, default=str))
