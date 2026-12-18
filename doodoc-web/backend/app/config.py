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
    url = os.environ.get("DATABASE_URL")
    if not url:
        if env != "local":
            # Never fall back to a throwaway database unless local development was asked for explicitly.
            raise RuntimeError("DATABASE_URL must be set unless ENVIRONMENT=local")
        url = "sqlite:///./doodoc_local.db"
    return Settings(environment=env, database_url=url)


def is_local_environment() -> bool:
    """Reads ENVIRONMENT only, so auth gating works even when no database is configured.

    Fails closed: development shortcuts (trusting X-Dev-Tenant, API docs, SQLite) need ENVIRONMENT=local to be
    set explicitly. An unset or misspelled value is treated as production.
    """
    return os.environ.get("ENVIRONMENT", "") == "local"
