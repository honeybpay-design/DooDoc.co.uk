"""accounts, sessions, subscriptions, webhook dedupe, saved invoices

Tenant-owned tables (subscriptions, invoices) get the same deny-by-default row-level security as 0002.
users, sessions, billing_customers and webhook_events are looked up before a workspace is known (sign-in, webhooks),
so they are not tenant-scoped; they hold no customer content (a session stores only a hash of its token).

Revision ID: 0003
Revises: 0002
"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

CHECK = "current_setting('app.tenant_id', true)"
TENANT_TABLES = ["subscriptions", "invoices"]


def upgrade() -> None:
    with op.batch_alter_table("users") as b:
        b.add_column(sa.Column("default_tenant_id", sa.String(36), nullable=True))
        b.create_foreign_key("fk_users_default_tenant", "organisations", ["default_tenant_id"], ["id"])
    op.create_table(
        "sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False, index=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "billing_customers",
        sa.Column("stripe_customer_id", sa.String(64), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("organisations.id"), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "subscriptions",
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("organisations.id"), primary_key=True),
        sa.Column("stripe_customer_id", sa.String(64), nullable=False),
        sa.Column("stripe_subscription_id", sa.String(64), nullable=False),
        sa.Column("plan", sa.String(10), nullable=False),
        sa.Column("interval", sa.String(5), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("current_period_end", sa.DateTime(timezone=True)),
        sa.Column("cancel_at_period_end", sa.Boolean, nullable=False),
        sa.Column("last_event_at", sa.BigInteger, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "webhook_events",
        sa.Column("event_id", sa.String(80), primary_key=True),
        sa.Column("event_type", sa.String(80), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "invoices",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("number", sa.String(60), nullable=False),
        sa.Column("client_name", sa.String(200), nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("total_pence", sa.BigInteger, nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("data", sa.JSON, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('draft','sent','paid')", name="ck_invoice_status"),
    )
    op.create_index("ix_invoice_tenant_updated", "invoices", ["tenant_id", "updated_at"])
    if op.get_bind().dialect.name != "postgresql":
        return
    for t in TENANT_TABLES:
        op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY tenant_isolation ON {t} USING (tenant_id = {CHECK}) WITH CHECK (tenant_id = {CHECK})")


def downgrade() -> None:
    for t in ("invoices", "webhook_events", "subscriptions", "billing_customers", "sessions"):
        op.drop_table(t)
    with op.batch_alter_table("users") as b:
        b.drop_constraint("fk_users_default_tenant", type_="foreignkey")
        b.drop_column("default_tenant_id")
