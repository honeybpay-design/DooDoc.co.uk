"""Operations hardening: origin lock, secrets kept out of logs, telemetry switch."""
import logging
import sys
import types

import pytest
from fastapi.testclient import TestClient

from app import logsafe, origin, telemetry
from app.main import app

c = TestClient(app)
SECRET = "o" * 48
BODY = {"revenue": "1000", "expenses": "0"}


def test_lock_is_off_without_a_secret():
    assert origin.check({}) is None
    assert c.post("/v1/tax/calculate", json=BODY).status_code == 200


def test_enforce_mode_blocks_direct_access_but_not_probes_or_front_door(monkeypatch):
    monkeypatch.setenv("ORIGIN_SECRET", SECRET)
    monkeypatch.setenv("FRONT_DOOR_ID", "fd-1")
    fd = {"X-Azure-FDID": "fd-1"}
    assert c.get("/v1/health").status_code == 200                                              # platform probes stay open
    assert c.post("/v1/tax/calculate", json=BODY).status_code == 403                           # no headers at all
    # the Front Door id is public, so on its own it no longer gets anyone in
    assert c.post("/v1/tax/calculate", json=BODY, headers=fd).status_code == 403
    assert c.post("/v1/tax/calculate", json=BODY, headers={**fd, "X-Origin-Verify": "wrong"}).status_code == 403
    assert c.post("/v1/tax/calculate", json=BODY, headers={**fd, "X-Origin-Verify": SECRET[:-1]}).status_code == 403
    assert c.post("/v1/tax/calculate", json=BODY, headers={**fd, "X-Origin-Verify": SECRET}).status_code == 200


def test_the_secret_alone_is_not_enough_when_the_front_door_id_is_also_required(monkeypatch):
    monkeypatch.setenv("ORIGIN_SECRET", SECRET)
    monkeypatch.setenv("FRONT_DOOR_ID", "fd-1")
    assert c.post("/v1/tax/calculate", json=BODY, headers={"X-Origin-Verify": SECRET}).status_code == 403


def test_report_mode_never_blocks_and_says_what_it_saw(monkeypatch):
    monkeypatch.setenv("ORIGIN_SECRET", SECRET)
    monkeypatch.setenv("ORIGIN_LOCK", "report")
    for headers, seen in (({}, "missing"), ({"X-Origin-Verify": "nope"}, "bad"), ({"X-Origin-Verify": SECRET}, "ok")):
        r = c.post("/v1/tax/calculate", json=BODY, headers=headers)
        assert r.status_code == 200 and r.headers["x-origin-check"] == seen


def test_rejections_are_logged_once_a_minute_not_per_request(monkeypatch, caplog):
    monkeypatch.setenv("ORIGIN_SECRET", SECRET)
    monkeypatch.setattr(origin, "_last_warning", 0.0)
    with caplog.at_level("WARNING", logger="doodoc.origin"):
        for _ in range(5):
            c.post("/v1/tax/calculate", json=BODY)
    assert caplog.text.count("origin verification header missing") == 1


def test_urls_with_secrets_are_masked_in_logs():
    assert logsafe.redact("GET /v1/billing/restore/confirm?token=abc.DEF-123%7Cx HTTP/1.1") == \
        "GET /v1/billing/restore/confirm?token=[redacted] HTTP/1.1"
    assert logsafe.redact("/v1/billing/success?session_id=cs_live_a1b2&x=1") == "/v1/billing/success?session_id=[redacted]&x=1"
    assert logsafe.redact("/v1/academy/lessons?track=core") == "/v1/academy/lessons?track=core"


def test_uvicorn_access_records_are_redacted_through_the_installed_filter():
    logsafe.install()
    logsafe.install()  # idempotent
    lg = logging.getLogger("uvicorn.access")
    assert sum(isinstance(f, logsafe.RedactQuerySecrets) for f in lg.filters) == 1
    rec = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d',
                            ("1.2.3.4:5", "GET", "/v1/billing/restore/confirm?token=SECRET", "1.1", 303), None)
    for f in lg.filters:
        f.filter(rec)
    assert "SECRET" not in rec.getMessage() and "[redacted]" in rec.getMessage()


def test_telemetry_is_off_locally_and_without_a_connection_string(monkeypatch):
    monkeypatch.setenv("APPLICATIONINSIGHTS_CONNECTION_STRING", "InstrumentationKey=x")
    monkeypatch.setenv("ENVIRONMENT", "local")
    assert telemetry.configure() is False
    monkeypatch.setenv("ENVIRONMENT", "prod")
    monkeypatch.delenv("APPLICATIONINSIGHTS_CONNECTION_STRING")
    assert telemetry.configure() is False


def fake_distro(monkeypatch, fn):
    pkg = types.ModuleType("azure.monitor.opentelemetry")
    pkg.configure_azure_monitor = fn
    for name in ("azure", "azure.monitor"):
        monkeypatch.setitem(sys.modules, name, sys.modules.get(name) or types.ModuleType(name))
    monkeypatch.setitem(sys.modules, "azure.monitor.opentelemetry", pkg)


def test_telemetry_starts_in_production_without_collecting_outgoing_calls(monkeypatch):
    seen = {}
    fake_distro(monkeypatch, lambda **kw: seen.update(kw))
    monkeypatch.setenv("ENVIRONMENT", "prod")
    monkeypatch.setenv("APPLICATIONINSIGHTS_CONNECTION_STRING", "InstrumentationKey=x")
    monkeypatch.delenv("OTEL_PYTHON_FASTAPI_EXCLUDED_URLS", raising=False)
    assert telemetry.configure() is True
    opts = seen["instrumentation_options"]
    for lib in ("requests", "urllib", "urllib3"):      # Stripe URLs contain customer email addresses
        assert opts[lib] == {"enabled": False}
    import os
    excluded = os.environ["OTEL_PYTHON_FASTAPI_EXCLUDED_URLS"]
    for path in ("v1/billing/success", "v1/billing/restore", "v1/health"):
        assert path in excluded
    monkeypatch.delenv("OTEL_PYTHON_FASTAPI_EXCLUDED_URLS")
    monkeypatch.delenv("OTEL_SERVICE_NAME", raising=False)


def test_a_telemetry_failure_does_not_stop_the_app(monkeypatch, caplog):
    def boom(**kw): raise RuntimeError("bad connection string")
    fake_distro(monkeypatch, boom)
    monkeypatch.setenv("ENVIRONMENT", "prod")
    monkeypatch.setenv("APPLICATIONINSIGHTS_CONNECTION_STRING", "InstrumentationKey=x")
    with caplog.at_level("ERROR", logger="doodoc.telemetry"):
        assert telemetry.configure() is False
    assert "telemetry could not be started: RuntimeError" in caplog.text
    monkeypatch.delenv("OTEL_PYTHON_FASTAPI_EXCLUDED_URLS", raising=False)
