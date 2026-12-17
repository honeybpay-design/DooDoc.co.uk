from uuid import uuid4

import pytest

from backend.app.documents.storage import (
    InvalidStorageKey,
    LocalDocumentStorage,
    get_storage,
)


def test_local_storage_roundtrip_and_delete(tmp_path):
    storage = LocalDocumentStorage(str(tmp_path))
    key = f"{uuid4()}.pdf"
    assert storage.get(key) is None
    storage.put(key, b"%PDF-1.7 data", "application/pdf")
    assert storage.get(key) == b"%PDF-1.7 data"
    storage.delete(key)
    assert storage.get(key) is None
    storage.delete(key)  # deleting a missing object is not an error


@pytest.mark.parametrize(
    "key",
    ["../secret.pdf", "..\\secret.pdf", "/etc/passwd", "not-a-uuid.pdf", f"{uuid4()}.exe", f"{uuid4()}.pdf/../x", ""],
)
def test_local_storage_rejects_bad_keys(tmp_path, key):
    storage = LocalDocumentStorage(str(tmp_path))
    with pytest.raises(InvalidStorageKey):
        storage.get(key)
    with pytest.raises(InvalidStorageKey):
        storage.put(key, b"x", "application/pdf")
    with pytest.raises(InvalidStorageKey):
        storage.delete(key)


def test_get_storage_uses_local_without_azure_connection(monkeypatch, tmp_path):
    monkeypatch.setenv("DOCUMENT_STORAGE_DIR", str(tmp_path))
    get_storage.cache_clear()
    try:
        assert isinstance(get_storage(), LocalDocumentStorage)
    finally:
        get_storage.cache_clear()
