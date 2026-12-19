"""Database set-up, run as a one-off job inside the private network (the database has no public address):

    python -m app.migrate

1. Applies the Alembic migrations as the database owner.
2. Makes sure the low-privilege role the API connects as exists, with the password from APP_DB_PASSWORD, and can read and
   write the tables but not change them. That role is neither superuser nor BYPASSRLS, so row-level security binds it; the
   owner credentials are used only by this job and never given to the web app.

Environment: POSTGRES_HOST, POSTGRES_DB, POSTGRES_ADMIN_USER (default doodocadmin), POSTGRES_ADMIN_PASSWORD, APP_DB_PASSWORD;
optionally APP_DB_USER (default doodoc_app). Or DATABASE_URL for the owner connection instead of the POSTGRES_* values.
"""
import os
import sys

from alembic import command
from alembic.config import Config
from psycopg import sql
from sqlalchemy import create_engine
from sqlalchemy.engine import URL, make_url


def owner_url() -> URL:
    if os.environ.get("DATABASE_URL"):
        return make_url(os.environ["DATABASE_URL"])
    return URL.create("postgresql+psycopg", username=os.environ.get("POSTGRES_ADMIN_USER", "doodocadmin"),
                      password=os.environ["POSTGRES_ADMIN_PASSWORD"], host=os.environ["POSTGRES_HOST"],
                      database=os.environ.get("POSTGRES_DB", "doodoc"), query={"sslmode": "require"})


def ensure_app_role(url: URL, role: str, password: str) -> None:
    engine = create_engine(url, isolation_level="AUTOCOMMIT")
    r, db = sql.Identifier(role), sql.Identifier(url.database)
    with engine.raw_connection() as raw:
        cur = raw.cursor()
        cur.execute(sql.SQL("SELECT 1 FROM pg_roles WHERE rolname = {}").format(sql.Literal(role)))
        verb = "ALTER" if cur.fetchone() else "CREATE"
        cur.execute(sql.SQL("{} ROLE {} LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE PASSWORD {}").format(sql.SQL(verb), r, sql.Literal(password)))
        for stmt in (
            "GRANT CONNECT ON DATABASE {db} TO {r}",
            "GRANT USAGE ON SCHEMA public TO {r}",
            "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {r}",
            "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {r}",
        ):
            cur.execute(sql.SQL(stmt).format(db=db, r=r))
    engine.dispose()


def main() -> int:
    password = os.environ.get("APP_DB_PASSWORD", "")
    if len(password) < 24:
        print("APP_DB_PASSWORD must be set (24+ characters)", file=sys.stderr)
        return 2
    url = owner_url()
    os.environ["DATABASE_URL"] = url.render_as_string(hide_password=False)   # alembic's env.py reads it
    command.upgrade(Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini")), "head")
    ensure_app_role(url, os.environ.get("APP_DB_USER", "doodoc_app"), password)
    print("migrations applied; application role ready")
    return 0


if __name__ == "__main__":
    sys.exit(main())
