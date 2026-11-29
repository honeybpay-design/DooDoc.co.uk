from __future__ import annotations

import os
from pathlib import Path

import psycopg


ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"
if not MIGRATIONS.is_dir():
    MIGRATIONS = ROOT / "backend" / "migrations"


def main() -> None:
    database_url = os.environ["DATABASE_URL"]
    with psycopg.connect(database_url, autocommit=True) as connection:
        for filename in ("001_records.sql", "002_identity.sql", "003_identity_integrity.sql", "004_local_auth.sql", "005_enquiries.sql"):
            connection.execute((MIGRATIONS / filename).read_text(encoding="utf-8-sig"))
            print(f"APPLIED {filename}")
        row = connection.execute("SELECT current_database(), current_user").fetchone()
        print(f"VERIFIED database={row[0]} user={row[1]}")


if __name__ == "__main__":
    main()
