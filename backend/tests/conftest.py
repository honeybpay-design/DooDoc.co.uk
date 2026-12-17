import sys
from pathlib import Path

import pytest

# The API imports `backend.*` and `integrations.*`, so the repo root must be importable.
ROOT = str(Path(__file__).resolve().parents[2])
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

_ENV_KEYS = [
    "ENVIRONMENT", "DATABASE_URL", "AUTH_MODE", "JWT_SECRET", "OIDC_ISSUER", "OIDC_AUDIENCE",
    "OIDC_JWKS_URL", "CORS_ALLOWED_ORIGINS", "APP_BASE_URL", "STRIPE_SECRET_KEY",
    "STRIPE_WEBHOOK_SECRET", "AZURE_STORAGE_CONNECTION_STRING", "DOCUMENT_STORAGE_DIR",
]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    """Each test starts from an empty DooDoc environment."""
    for key in _ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


@pytest.fixture
def production_env(monkeypatch):
    """A complete, valid production configuration."""
    values = {
        "ENVIRONMENT": "production",
        "DATABASE_URL": "postgresql://u:p@db.example/doodoc",
        "AUTH_MODE": "entra",
        "OIDC_ISSUER": "https://login.example/tenant/v2.0",
        "OIDC_AUDIENCE": "api://doodoc",
        "OIDC_JWKS_URL": "https://login.example/tenant/keys",
        "CORS_ALLOWED_ORIGINS": "https://app.doodoc.co.uk",
        "APP_BASE_URL": "https://app.doodoc.co.uk",
        "STRIPE_SECRET_KEY": "sk_live_x",
        "STRIPE_WEBHOOK_SECRET": "whsec_x",
        "AZURE_STORAGE_CONNECTION_STRING": "UseDevelopmentStorage=true",
    }
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    return values
