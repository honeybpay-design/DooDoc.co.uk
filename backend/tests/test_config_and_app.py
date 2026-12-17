import pytest
from fastapi.testclient import TestClient

from backend.app.config import get_settings, validate_production_settings
from backend.app.main import create_app


def test_development_is_never_blocked():
    assert validate_production_settings(get_settings()) == []


def test_valid_production_config_passes(production_env):
    assert validate_production_settings(get_settings()) == []


@pytest.mark.parametrize(
    "key,value,expected",
    [
        ("AUTH_MODE", "local", "AUTH_MODE must be 'entra'"),
        ("DATABASE_URL", "", "DATABASE_URL is required"),
        ("OIDC_ISSUER", "", "OIDC_ISSUER is required"),
        ("CORS_ALLOWED_ORIGINS", "*", "must not contain '*'"),
        ("CORS_ALLOWED_ORIGINS", "http://localhost:5173", "must not contain"),
        ("CORS_ALLOWED_ORIGINS", "http://app.doodoc.co.uk", "must use https"),
        ("APP_BASE_URL", "http://app.doodoc.co.uk", "APP_BASE_URL must use https"),
        ("STRIPE_WEBHOOK_SECRET", "", "STRIPE_WEBHOOK_SECRET is required"),
        ("AZURE_STORAGE_CONNECTION_STRING", "", "AZURE_STORAGE_CONNECTION_STRING is required"),
    ],
)
def test_unsafe_production_config_is_reported(production_env, monkeypatch, key, value, expected):
    monkeypatch.setenv(key, value)
    problems = validate_production_settings(get_settings())
    assert any(expected in p for p in problems), problems


def test_app_refuses_to_start_with_unsafe_production_config(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("AUTH_MODE", "local")
    with pytest.raises(RuntimeError, match="Unsafe production configuration"):
        create_app()


def test_production_hides_api_docs_and_sets_security_headers(production_env):
    client = TestClient(create_app())
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "max-age" in response.headers["strict-transport-security"]
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]


def test_development_keeps_docs_available():
    client = TestClient(create_app())
    assert client.get("/docs").status_code == 200


def test_protected_routes_require_authentication():
    client = TestClient(create_app())
    for path in ("/v1/documents", "/v1/transactions", "/v1/invoices"):
        assert client.get(path).status_code == 401, path


def test_cors_rejects_unlisted_origin(production_env):
    client = TestClient(create_app())
    response = client.options(
        "/healthz",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in response.headers
