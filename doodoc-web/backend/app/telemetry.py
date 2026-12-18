"""Application telemetry to Application Insights (Azure Monitor OpenTelemetry), without personal data.

Switched on only outside local development and only when APPLICATIONINSIGHTS_CONNECTION_STRING is set (Container Apps
injects it). Failure to start telemetry never stops the API.

What is collected: incoming request timings and status codes, unhandled exceptions, and our own log messages
(warnings and errors, plus the reminder job's one-line summary). What is deliberately not collected:
- outgoing HTTP calls (requests, urllib, urllib3): the Stripe calls carry customer email addresses in their URLs;
- the sign-in and Stripe-return endpoints and the health probe, whose URLs carry secrets or only add noise.
"""
import logging
import os

from .config import is_local_environment

log = logging.getLogger("doodoc.telemetry")

EXCLUDED_URLS = "v1/health,v1/billing/success,v1/billing/restore"
OFF = {"enabled": False}


def configure() -> bool:
    conn = os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING", "")
    if not conn or is_local_environment():
        return False
    os.environ.setdefault("OTEL_PYTHON_FASTAPI_EXCLUDED_URLS", EXCLUDED_URLS)
    os.environ.setdefault("OTEL_SERVICE_NAME", "doodoc-api")
    try:
        from azure.monitor.opentelemetry import configure_azure_monitor
        configure_azure_monitor(connection_string=conn, instrumentation_options={
            "requests": OFF, "urllib": OFF, "urllib3": OFF, "psycopg2": OFF, "django": OFF, "flask": OFF})
    except Exception as e:  # monitoring must not take the site down
        log.error("telemetry could not be started: %s", type(e).__name__)
        return False
    logging.getLogger("doodoc").setLevel(logging.INFO)  # let our own info lines (reminder summary) reach the exporter
    return True
