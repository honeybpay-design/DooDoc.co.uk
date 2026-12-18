import os

import pytest

os.environ.setdefault("ENVIRONMENT", "local")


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
