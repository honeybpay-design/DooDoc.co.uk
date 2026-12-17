from __future__ import annotations

import os
from pathlib import Path

import psycopg


ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"
if not MIGRATIONS.is_dir():
    MIGRATIONS = ROOT / "backend" / "migrations"

BOOTSTRAP_CHECKS = {
    "001_records.sql": "SELECT to_regclass('doodoc.documents') IS NOT NULL",
    "002_identity.sql": "SELECT to_regclass('doodoc.members') IS NOT NULL",
    "003_identity_integrity.sql": "SELECT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'documents_owner_fk')",
    "004_local_auth.sql": "SELECT to_regclass('doodoc.credentials') IS NOT NULL",
    "005_enquiries.sql": "SELECT to_regclass('doodoc.enquiries') IS NOT NULL",
    "006_rls_policies.sql": "SELECT EXISTS (SELECT 1 FROM pg_policies WHERE schemaname = 'doodoc' AND tablename = 'members' AND policyname = 'members_self')",
    "007_blueprint_schema.sql": "SELECT to_regclass('doodoc.tax_rule_versions') IS NOT NULL",
    "008_seed_tax_rules_and_knowledge.sql": "SELECT EXISTS (SELECT 1 FROM doodoc.tax_years WHERE id = '2026-27')",
}


def _print_rls_status(connection) -> None:
    try:
        rows = connection.execute(
            "SELECT tablename, rowsecurity, forcerowsecurity FROM pg_tables WHERE schemaname = 'doodoc' ORDER BY tablename"
        ).fetchall()
        for row in rows:
            print(f"RLS {row[0]}: enabled={row[1]} forced={row[2]}")
        policies = connection.execute(
            "SELECT tablename, policyname FROM pg_policies WHERE schemaname = 'doodoc' ORDER BY tablename, policyname"
        ).fetchall()
        for tablename, policyname in policies:
            print(f"POLICY {tablename}: {policyname}")
    except Exception as exc:  # noqa: BLE001 - diagnostics must not fail migrations
        print(f"RLS status unavailable: {exc}")


def main() -> None:
    if not MIGRATIONS.is_dir():
        raise SystemExit(f"Migrations directory not found: {MIGRATIONS}")
    database_url = os.environ["DATABASE_URL"]
    with psycopg.connect(database_url, autocommit=True) as connection:
        connection.execute("CREATE SCHEMA IF NOT EXISTS doodoc")
        connection.execute(
            "CREATE TABLE IF NOT EXISTS doodoc.schema_migrations ("
            "filename TEXT PRIMARY KEY, "
            "applied_at TIMESTAMPTZ NOT NULL DEFAULT now()"
            ")"
        )
        _print_rls_status(connection)
        for path in sorted(MIGRATIONS.glob("*.sql")):
            filename = path.name
            recorded = connection.execute(
                "SELECT 1 FROM doodoc.schema_migrations WHERE filename = %s",
                (filename,),
            ).fetchone()
            if recorded is not None:
                print(f"SKIPPED {filename}")
                continue
            check = BOOTSTRAP_CHECKS.get(filename)
            if check is not None:
                already_applied = connection.execute(check).fetchone()[0]
                if already_applied:
                    connection.execute(
                        "INSERT INTO doodoc.schema_migrations (filename) VALUES (%s) ON CONFLICT (filename) DO NOTHING",
                        (filename,),
                    )
                    print(f"SKIPPED {filename}")
                    continue
            connection.execute(path.read_text(encoding="utf-8-sig"))
            connection.execute(
                "INSERT INTO doodoc.schema_migrations (filename) VALUES (%s) ON CONFLICT (filename) DO NOTHING",
                (filename,),
            )
            print(f"APPLIED {filename}")
        row = connection.execute("SELECT current_database(), current_user").fetchone()

        print(f"VERIFIED database={row[0]} user={row[1]}")


if __name__ == "__main__":
    main()
