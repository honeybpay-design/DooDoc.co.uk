import os

import pytest

os.environ.setdefault("ENVIRONMENT", "local")
os.environ.setdefault("UPDATES_POLL", "0")
os.environ.setdefault("REMINDERS_POLL", "0")
os.environ.pop("ORIGIN_SECRET", None)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app import db
    from app.main import app

    monkeypatch.setenv("ENVIRONMENT", "local")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 't.db'}")
    db.reset_engine()
    db.Base.metadata.create_all(db.get_engine())
    yield TestClient(app)
    db.reset_engine()
