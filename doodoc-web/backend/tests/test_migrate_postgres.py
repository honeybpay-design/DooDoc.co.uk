"""app.migrate on a real PostgreSQL: migrations, the low-privilege role, and that the role is bound by row-level security."""
import os
import time

import pytest
from sqlalchemy import create_engine, text

ADMIN = os.environ.get("TEST_PG_ADMIN_URL")
pytestmark = pytest.mark.skipif(not ADMIN, reason="TEST_PG_ADMIN_URL not set")


def test_migrate_job_creates_a_role_that_row_level_security_binds(monkeypatch):
    from sqlalchemy.engine import make_url

    from app import migrate
    name = f"mig_{int(time.time())}"
    admin = create_engine(ADMIN, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f"CREATE DATABASE {name}"))
    try:
        url = make_url(ADMIN).set(database=name)
        monkeypatch.setenv("DATABASE_URL", url.render_as_string(hide_password=False))
        monkeypatch.setenv("APP_DB_PASSWORD", "a-long-random-password-for-the-test")
        monkeypatch.setenv("APP_DB_USER", "doodoc_job_app")
        assert migrate.main() == 0
        assert migrate.main() == 0            # safe to run again (deploys run it every time)
        app = create_engine(url.set(username="doodoc_job_app", password="a-long-random-password-for-the-test"))
        with app.begin() as c:
            assert c.execute(text("SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname = current_user")).scalar() is False
            assert c.execute(text("SELECT count(*) FROM invoices")).scalar() == 0
            with pytest.raises(Exception, match="must be owner|permission denied"):
                c.execute(text("DROP TABLE invoices"))
        for table in ("subscriptions", "invoices", "organisations"):
            with app.begin() as c:   # inserting with no tenant bound is refused by the policy
                with pytest.raises(Exception, match="row-level security|violates"):
                    if table == "organisations":
                        c.execute(text("INSERT INTO organisations (id, name, created_at) VALUES ('x','y',now())"))
                    elif table == "invoices":
                        c.execute(text("INSERT INTO invoices (id,tenant_id,number,client_name,status,total_pence,currency,data,created_at,updated_at) "
                                       "VALUES ('i','t','n','c','draft',0,'GBP','{}',now(),now())"))
                    else:
                        c.execute(text("INSERT INTO subscriptions (tenant_id,stripe_customer_id,stripe_subscription_id,plan,interval,status,cancel_at_period_end,last_event_at,updated_at) "
                                       "VALUES ('t','c','s','standard','month','active',false,0,now())"))
        app.dispose()
    finally:
        with admin.connect() as c:
            c.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))
            c.execute(text("DROP ROLE IF EXISTS doodoc_job_app"))
