"""Modular FastAPI application entrypoint for DooDoc.co.uk 2027."""

from __future__ import annotations

import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .admin.router import router as admin_router
from .agents.router import router as agents_router
from .auth.router import router as auth_router
from .billing.router import router as billing_router
from .businesses.router import router as business_router
from .config import get_settings, validate_production_settings
from .db import require_database_url
from .documents.router import router as documents_router
from .knowledge.router import router as knowledge_router
from .ledger.router import router as ledger_router
from .savings.router import router as savings_router
from .tax_routes import router as tax_router


def create_app() -> FastAPI:
    settings = get_settings()
    problems = validate_production_settings(settings)
    if problems:
        # Fail fast: refuse to serve traffic with an unsafe production configuration.
        raise RuntimeError("Unsafe production configuration:\n - " + "\n - ".join(problems))
    is_production = settings.environment == "production"
    application = FastAPI(
        title="DooDoc.co.uk 2027 API",
        version="2027.1.0",
        description="UK Tax & Financial Intelligence Operating System",
        # Do not publish the API schema/explorer on the public internet.
        docs_url=None if is_production else "/docs",
        redoc_url=None if is_production else "/redoc",
        openapi_url=None if is_production else "/openapi.json",
    )

    @application.middleware("http")
    async def security_headers(request, call_next):  # noqa: ANN001
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if is_production:  # CSP would break the dev-only Swagger UI, which production disables.
            response.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "Stripe-Signature"],
    )

    @application.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok", "service": "doodoc-api", "version": "2027.1.0"}

    @application.get("/readyz")
    def readyz() -> dict[str, str]:
        try:
            with psycopg.connect(require_database_url(), connect_timeout=3) as connection:
                connection.execute("SELECT 1")
        except psycopg.Error as exc:
            raise HTTPException(status_code=503, detail="Database is unavailable") from exc
        return {"status": "ready"}

    for router in (
        auth_router,
        ledger_router,
        documents_router,
        savings_router,
        knowledge_router,
        tax_router,
        business_router,
        billing_router,
        agents_router,
        admin_router,
    ):
        application.include_router(router)

    return application


app = create_app()
