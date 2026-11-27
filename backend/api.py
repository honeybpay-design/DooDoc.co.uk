"""Minimal authenticated API boundary for the PostgreSQL migration.

This module intentionally fails closed when OIDC or database configuration is
missing. It never accepts an owner_id from the request body and sets the
database identity only inside the current transaction.
"""

from __future__ import annotations

import os
from functools import lru_cache

import httpx
import jwt
import psycopg
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from pydantic import BaseModel


app = FastAPI(title="DooDoc API", version="0.1.0")
bearer = HTTPBearer(auto_error=False)


class AuthenticatedUser(BaseModel):
    subject: str
    email: str | None = None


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
        with psycopg.connect(database_url) as connection:
            with connection.transaction():
                row = connection.execute(
                    "SELECT id, email, display_name FROM doodoc.members WHERE external_subject = %s",
                    (user.subject,),
                ).fetchone()
                if row is None:
                    raise HTTPException(status_code=403, detail="Account is not provisioned")
                connection.execute("SELECT set_config('app.user_id', %s, true)", (str(row[0]),))
                return {"subject": user.subject, "email": row[1], "display_name": row[2]}
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Database is unavailable") from exc


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "8000")))
