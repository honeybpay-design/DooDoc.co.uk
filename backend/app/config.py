"""Central environment configuration and commercial plan catalog for DooDoc API."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any


PLANS: dict[str, dict[str, Any]] = {
    "free": {
        "code": "free",
        "name": "Free",
        "monthly_gbp": "0.00",
        "blurb": "Academy, basic dashboard, calculator and saving goals.",
        "features": [
            "DooDoc Academy (all 14 UK tax & finance lessons)",
            "Basic financial dashboard & remaining cash",
            "Personal tax calculator & saving goals",
            "Receipt & invoice storage",
        ],
    },
    "plus": {
        "code": "plus",
        "name": "Plus",
        "monthly_gbp": "9.99",
        "popular": True,
        "blurb": "Document AI, reports, coach and personal tax planning.",
        "features": [
            "Everything in Free",
            "Multi-class Document AI & provenance review",
            "Bounded AI Financial & Tax Coach",
            "Personal tax planning & P&L / CSV / PDF / ZIP reports",
        ],
    },
    "pro": {
        "code": "pro",
        "name": "Pro",
        "monthly_gbp": "19.99",
        "blurb": "Self-employed, advanced planning and return preparation.",
        "features": [
            "Everything in Plus",
            "Self Assessment (SA100/SA103/SA105) preparation & validation",
            "MTD quarterly update preparation & threshold tracking",
            "Tax refund intelligence & invoice PDFs",
        ],
    },
    "business": {
        "code": "business",
        "name": "Business",
        "monthly_gbp": "39.99",
        "blurb": "Business finance and Corporation Tax planning.",
        "features": [
            "Everything in Pro",
            "Separate business workspaces & ledger isolation",
            "Corporation Tax (CT600) & EV 100% FYA planning",
            "VAT return preparation & evidence audit pack",
        ],
    },
    "accountant": {
        "code": "accountant",
        "name": "Accountant",
        "monthly_gbp": "99.99",
        "blurb": "Multi-client workspace and evidence review.",
        "features": [
            "Everything in Business",
            "Multi-client workspace switcher",
            "Evidence verification review queue & sign-off",
            "Practice-wide compliance & export bundles",
        ],
    },
}

ONE_OFF_SERVICES = [
    {"code": "sa_prep", "name": "One-off Self Assessment preparation", "price_gbp": "49.99"},
    {"code": "sa_filing", "name": "Self Assessment filing (when HMRC access authorised)", "price_gbp": "79.99"},
    {"code": "ltd_return", "name": "Limited company tax return (from)", "price_gbp": "149.00"},
]

DEFAULT_FEATURE_FLAGS: dict[str, bool] = {
    "hmrc_live_filing": False,
    "open_banking_live": False,
    "stripe_billing": True,
    "ai_coach": True,
    "mtd_prepare": True,
    "business_workspaces": True,
}


@dataclass(frozen=True)
class Settings:
    environment: str
    database_url: str
    auth_mode: str
    jwt_secret: str
    oidc_issuer: str
    oidc_audience: str
    oidc_jwks_url: str
    cors_allowed_origins: list[str]
    document_storage_dir: str
    azure_storage_connection_string: str
    azure_storage_container: str
    doc_intel_endpoint: str
    doc_intel_key: str
    foundry_project_endpoint: str
    foundry_model: str
    stripe_secret_key: str
    stripe_webhook_secret: str
    hmrc_base_url: str
    hmrc_client_id: str
    hmrc_client_secret: str
    app_base_url: str


def get_settings() -> Settings:
    raw_origins = os.environ.get("CORS_ALLOWED_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173")
    return Settings(
        environment=os.environ.get("ENVIRONMENT", "development").strip().lower(),
        database_url=os.environ.get("DATABASE_URL", ""),
        auth_mode=os.environ.get("AUTH_MODE", "entra").lower(),
        jwt_secret=os.environ.get("JWT_SECRET", ""),
        oidc_issuer=os.environ.get("OIDC_ISSUER", ""),
        oidc_audience=os.environ.get("OIDC_AUDIENCE", ""),
        oidc_jwks_url=os.environ.get("OIDC_JWKS_URL", ""),
        cors_allowed_origins=[o.strip() for o in raw_origins.split(",") if o.strip()],
        document_storage_dir=os.path.abspath(os.environ.get("DOCUMENT_STORAGE_DIR", ".local-storage/documents")),
        azure_storage_connection_string=os.environ.get("AZURE_STORAGE_CONNECTION_STRING", ""),
        azure_storage_container=os.environ.get("AZURE_STORAGE_CONTAINER", "doodoc-documents"),
        doc_intel_endpoint=os.environ.get("AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT", ""),
        doc_intel_key=os.environ.get("AZURE_DOCUMENT_INTELLIGENCE_KEY", ""),
        foundry_project_endpoint=os.environ.get("FOUNDRY_PROJECT_ENDPOINT", ""),
        foundry_model=os.environ.get("FOUNDRY_MODEL", "gpt-6-astra"),
        stripe_secret_key=os.environ.get("STRIPE_SECRET_KEY", ""),
        stripe_webhook_secret=os.environ.get("STRIPE_WEBHOOK_SECRET", ""),
        hmrc_base_url=os.environ.get("HMRC_BASE_URL", "https://test-api.service.hmrc.gov.uk"),
        hmrc_client_id=os.environ.get("HMRC_CLIENT_ID", ""),
        hmrc_client_secret=os.environ.get("HMRC_CLIENT_SECRET", ""),
        app_base_url=os.environ.get("APP_BASE_URL", "http://127.0.0.1:5173"),
    )


def validate_production_settings(settings: Settings) -> list[str]:
    """Return a list of configuration problems that must block a production start.

    Only enforced when ENVIRONMENT=production so local development stays easy.
    """
    if settings.environment != "production":
        return []
    problems: list[str] = []
    if not settings.database_url:
        problems.append("DATABASE_URL is required")
    if settings.auth_mode != "entra":
        problems.append("AUTH_MODE must be 'entra' in production (local auth is development-only)")
    else:
        for name, value in (
            ("OIDC_ISSUER", settings.oidc_issuer),
            ("OIDC_AUDIENCE", settings.oidc_audience),
            ("OIDC_JWKS_URL", settings.oidc_jwks_url),
        ):
            if not value:
                problems.append(f"{name} is required when AUTH_MODE=entra")
    origins = settings.cors_allowed_origins
    if not origins:
        problems.append("CORS_ALLOWED_ORIGINS must list the production frontend origin")
    for origin in origins:
        if origin == "*" or "localhost" in origin or "127.0.0.1" in origin:
            problems.append(f"CORS_ALLOWED_ORIGINS must not contain {origin!r} in production")
        elif not origin.startswith("https://"):
            problems.append(f"CORS_ALLOWED_ORIGINS entry {origin!r} must use https")
    if not settings.app_base_url.startswith("https://"):
        problems.append("APP_BASE_URL must use https in production")
    if DEFAULT_FEATURE_FLAGS["stripe_billing"]:
        if not settings.stripe_secret_key:
            problems.append("STRIPE_SECRET_KEY is required while stripe_billing is enabled")
        if not settings.stripe_webhook_secret:
            problems.append("STRIPE_WEBHOOK_SECRET is required while stripe_billing is enabled")
    if not settings.azure_storage_connection_string:
        problems.append("AZURE_STORAGE_CONNECTION_STRING is required: local document storage is not durable")
    return problems
