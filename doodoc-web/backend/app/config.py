"""Runtime settings, read from the environment (Container Apps injects these)."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    environment: str
    database_url: str

    @property
    def is_local(self) -> bool:
        return self.environment == "local"


def get_settings() -> Settings:
    env = os.environ.get("ENVIRONMENT", "")
    url = os.environ.get("DATABASE_URL") or _url_from_parts()
    if not url:
        if env != "local":
            # Never fall back to a throwaway database unless local development was asked for explicitly.
            raise RuntimeError("DATABASE_URL must be set unless ENVIRONMENT=local")
        url = "sqlite:///./doodoc_local.db"
    return Settings(environment=env, database_url=url)


def _url_from_parts() -> str | None:
    """Container Apps gives the host and database name as plain settings and the password as a Key Vault secret."""
    host, pw = os.environ.get("POSTGRES_HOST"), os.environ.get("POSTGRES_PASSWORD")
    if not (host and pw):
        return None
    from sqlalchemy.engine import URL
    return URL.create("postgresql+psycopg", username=os.environ.get("POSTGRES_USER", "doodocadmin"), password=pw, host=host,
                      database=os.environ.get("POSTGRES_DB", "doodoc"), query={"sslmode": "require"}).render_as_string(hide_password=False)


def public_origin() -> str:
    """The site's public address, e.g. https://doodoc.co.uk. PUBLIC_ORIGIN wins; PUBLIC_BASE_URL is the older name."""
    return (os.environ.get("PUBLIC_ORIGIN") or os.environ.get("PUBLIC_BASE_URL") or "").rstrip("/")


def is_local_environment() -> bool:
    """Reads ENVIRONMENT only, so auth gating works even when no database is configured.

    Fails closed: development shortcuts (trusting X-Dev-Tenant, API docs, SQLite) need ENVIRONMENT=local to be
    set explicitly. An unset or misspelled value is treated as production.
    """
    return os.environ.get("ENVIRONMENT", "") == "local"
