"""Document router <-> storage behaviour, with the database layer faked (no PostgreSQL needed)."""

from contextlib import contextmanager
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend.app.auth import AuthenticatedUser, current_user
from backend.app.documents import router as docs
from backend.app.documents.storage import LocalDocumentStorage, StorageError
from backend.app.main import create_app

MEMBER = {"id": uuid4(), "role": "member"}


class FakeResult:
    def __init__(self, row):
        self._row = row

    def fetchone(self):
        return self._row


class FakeConn:
    def __init__(self, row):
        self.row = row
        self.audit = []

    def execute(self, sql, params=None):
        return FakeResult(self.row)


@pytest.fixture
def harness(monkeypatch, tmp_path):
    state = {"row": None, "conn": None}

    @contextmanager
    def fake_member_transaction(subject):
        state["conn"] = FakeConn(state["row"])
        yield state["conn"], MEMBER

    audited = []
    monkeypatch.setattr(docs, "member_transaction", fake_member_transaction)
    monkeypatch.setattr(docs, "log_audit", lambda conn, **kw: audited.append(kw["action"]))
    storage = LocalDocumentStorage(str(tmp_path))
    monkeypatch.setattr(docs, "get_storage", lambda: storage)
    app = create_app()
    app.dependency_overrides[current_user] = lambda: AuthenticatedUser(subject="s", email="a@b.test")
    return TestClient(app), state, storage, audited


def test_download_returns_bytes_with_safe_headers(harness):
    client, state, storage, _ = harness
    key = f"{uuid4()}.pdf"
    storage.put(key, b"%PDF-data", "application/pdf")
    state["row"] = {"storage_key": key, "original_filename": "Receipt £5.pdf", "content_type": "application/pdf"}
    response = client.get(f"/v1/documents/{uuid4()}/download")
    assert response.status_code == 200
    assert response.content == b"%PDF-data"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["content-disposition"].startswith("attachment; filename*=UTF-8''Receipt%20%C2%A35")


def test_download_missing_or_invalid_key_is_404(harness):
    client, state, _, _ = harness
    state["row"] = None
    assert client.get(f"/v1/documents/{uuid4()}/download").status_code == 404
    state["row"] = {"storage_key": "../../etc/passwd", "original_filename": "x.pdf", "content_type": "application/pdf"}
    assert client.get(f"/v1/documents/{uuid4()}/download").status_code == 404
    state["row"] = {"storage_key": f"{uuid4()}.pdf", "original_filename": "x.pdf", "content_type": "application/pdf"}
    assert client.get(f"/v1/documents/{uuid4()}/download").status_code == 404


def test_delete_removes_binary_and_audits(harness):
    client, state, storage, audited = harness
    key = f"{uuid4()}.pdf"
    storage.put(key, b"x", "application/pdf")
    state["row"] = {"id": uuid4(), "storage_key": key}
    assert client.delete(f"/v1/documents/{uuid4()}").status_code == 204
    assert storage.get(key) is None
    assert audited == ["document.deleted"]


def test_delete_unknown_document_is_404(harness):
    client, state, _, audited = harness
    state["row"] = None
    assert client.delete(f"/v1/documents/{uuid4()}").status_code == 404
    assert audited == []


def test_storage_outage_returns_503_not_silent_success(harness, monkeypatch):
    client, state, _, audited = harness

    class Broken:
        def get(self, key):
            raise StorageError("down")

        def delete(self, key):
            raise StorageError("down")

        def put(self, key, data, content_type):
            raise StorageError("down")

    monkeypatch.setattr(docs, "get_storage", lambda: Broken())
    key = f"{uuid4()}.pdf"
    state["row"] = {"id": uuid4(), "storage_key": key, "original_filename": "x.pdf", "content_type": "application/pdf"}
    assert client.get(f"/v1/documents/{uuid4()}/download").status_code == 503
    assert client.delete(f"/v1/documents/{uuid4()}").status_code == 503
    assert audited == []  # the failed delete must not be audited as done
    upload = client.post(
        "/v1/documents/upload",
        data={"name": "r"},
        files={"file": ("r.pdf", b"%PDF-1.7 hello", "application/pdf")},
    )
    assert upload.status_code == 503
