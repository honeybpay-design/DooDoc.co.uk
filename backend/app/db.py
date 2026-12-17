"""Database connection, RLS transaction boundaries, audit logging & idempotency."""

from __future__ import annotations

import json
import re
from contextlib import contextmanager
from typing import Any, Iterator
from uuid import UUID, uuid4

import psycopg
from fastapi import HTTPException
from psycopg.rows import dict_row

from .config import DEFAULT_FEATURE_FLAGS, get_settings

_SECRET_PATTERN = re.compile(r"(sk_(?:live|test)_[A-Za-z0-9]+|whsec_[A-Za-z0-9]+|Bearer\s+[A-Za-z0-9\-._~+/]+=*)")


def redact_text(value: str) -> str:
    return _SECRET_PATTERN.sub("[REDACTED]", value or "")


def redact_dict(data: dict[str, Any] | None) -> dict[str, Any]:
    if not data:
        return {}
    out: dict[str, Any] = {}
    for k, v in data.items():
        lk = str(k).lower()
        if any(tok in lk for tok in ("secret", "password", "token", "key", "authorization")):
            out[k] = "[REDACTED]"
        elif isinstance(v, str):
            out[k] = redact_text(v)
        elif isinstance(v, dict):
            out[k] = redact_dict(v)
        else:
            out[k] = v
    return out


def require_database_url() -> str:
    url = get_settings().database_url
    if not url:
        raise HTTPException(status_code=503, detail="Database is not configured")
    return url


@contextmanager
def raw_transaction() -> Iterator[psycopg.Connection]:
    """Open a PostgreSQL transaction without tenant context (for public/auth/webhook ops)."""
    try:
        with psycopg.connect(require_database_url(), row_factory=dict_row) as connection:
            with connection.transaction():
                yield connection
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Database is unavailable") from exc


@contextmanager
def member_transaction(subject: str) -> Iterator[tuple[psycopg.Connection, dict[str, Any]]]:
    """Resolve authenticated subject inside transaction and enforce RLS via app.user_id."""
    try:
        with psycopg.connect(require_database_url(), row_factory=dict_row) as connection:
            with connection.transaction():
                connection.execute("SELECT set_config('app.external_subject', %s, true)", (subject,))
                row = connection.execute(
                    """SELECT id, external_subject, email, display_name, vat_registered,
                              role, plan, jurisdiction, mfa_enabled, onboarding_completed, stripe_customer_id
                       FROM doodoc.members WHERE external_subject = %s""",
                    (subject,),
                ).fetchone()
                if row is None:
                    raise HTTPException(status_code=403, detail="Account is not provisioned")
                owner_id: UUID = row["id"]
                connection.execute("SELECT set_config('app.user_id', %s, true)", (str(owner_id),))
                yield connection, dict(row)
    except HTTPException:
        raise
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Database is unavailable") from exc


def log_audit(
    connection: psycopg.Connection,
    *,
    owner_id: UUID | None,
    actor_id: str,
    actor_role: str,
    action: str,
    resource_type: str,
    resource_id: str = "",
    trace_id: str = "",
    metadata: dict[str, Any] | None = None,
) -> None:
    """Append an immutable audit record to doodoc.audit_events."""
    connection.execute(
        """INSERT INTO doodoc.audit_events
           (id, owner_id, actor_id, actor_role, action, resource_type, resource_id, trace_id, metadata)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)""",
        (
            uuid4(),
            owner_id,
            actor_id,
            actor_role,
            action,
            resource_type,
            str(resource_id),
            trace_id or str(uuid4()),
            json.dumps(redact_dict(metadata)),
        ),
    )


def get_feature_flag(connection: psycopg.Connection, key: str) -> bool:
    row = connection.execute("SELECT enabled FROM doodoc.feature_flags WHERE key = %s", (key,)).fetchone()
    if row is None:
        return DEFAULT_FEATURE_FLAGS.get(key, False)
    return bool(row["enabled"])


def check_idempotency(
    connection: psycopg.Connection,
    owner_id: UUID,
    idempotency_key: str | None,
    endpoint: str,
) -> dict[str, Any] | None:
    if not idempotency_key:
        return None
    row = connection.execute(
        "SELECT response_body FROM doodoc.idempotency_keys WHERE owner_id = %s AND idempotency_key = %s AND endpoint = %s",
        (owner_id, idempotency_key[:128], endpoint),
    ).fetchone()
    return row["response_body"] if row else None


def save_idempotency(
    connection: psycopg.Connection,
    owner_id: UUID,
    idempotency_key: str | None,
    endpoint: str,
    status_code: int,
    response_body: dict[str, Any],
) -> None:
    if not idempotency_key:
        return
    connection.execute(
        """INSERT INTO doodoc.idempotency_keys (owner_id, idempotency_key, endpoint, response_status, response_body)
           VALUES (%s, %s, %s, %s, %s::jsonb)
           ON CONFLICT (owner_id, idempotency_key, endpoint) DO NOTHING""",
        (owner_id, idempotency_key[:128], endpoint, status_code, json.dumps(response_body, default=str)),
    )
