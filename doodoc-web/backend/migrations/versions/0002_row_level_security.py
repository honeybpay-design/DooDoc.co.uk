"""PostgreSQL row-level security for tenant-owned tables (blueprint section 26).

Rows are visible only when app.tenant_id (set per transaction by app.db.set_tenant)
matches tenant_id. If the setting is absent no rows match, so access fails closed.
FORCE applies the policy to the table owner as well. No-op on non-PostgreSQL databases.

Revision ID: 0002
Revises: 0001
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

TENANT_TABLES = ["memberships", "transactions", "documents", "extracted_fields",
                 "evidence_links", "tax_calculations", "audit_events"]
CHECK = "current_setting('app.tenant_id', true)"


def _pg() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def upgrade() -> None:
    if not _pg():
        return
    for t in TENANT_TABLES:
        op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY tenant_isolation ON {t} "
                   f"USING (tenant_id = {CHECK}) WITH CHECK (tenant_id = {CHECK})")
    op.execute("ALTER TABLE organisations ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE organisations FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY tenant_isolation ON organisations "
               f"USING (id = {CHECK}) WITH CHECK (id = {CHECK})")


def downgrade() -> None:
    if not _pg():
        return
    for t in TENANT_TABLES + ["organisations"]:
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation ON {t}")
        op.execute(f"ALTER TABLE {t} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {t} DISABLE ROW LEVEL SECURITY")
