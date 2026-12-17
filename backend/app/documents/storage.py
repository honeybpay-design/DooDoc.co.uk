"""Document binary storage: local disk for development, Azure Blob for production.

Containers have ephemeral disks, so production MUST use the blob backend
(see ``validate_production_settings``). Keys are server-generated
(``<uuid><ext>``) and are re-validated here so a bad key can never escape the
storage root.
"""

from __future__ import annotations

import os
import re
from functools import lru_cache
from typing import Protocol

from ..config import get_settings

_KEY_RE = re.compile(r"^[0-9a-fA-F-]{36}\.(pdf|jpg|jpeg|png|csv|bin)$")


class StorageError(RuntimeError):
    """Raised when the storage backend fails for a reason other than a missing object."""


class InvalidStorageKey(StorageError):
    """The key is not one this service could have generated."""


class DocumentStorage(Protocol):
    def put(self, key: str, data: bytes, content_type: str) -> None: ...

    def get(self, key: str) -> bytes | None:
        """Return the object bytes, or None when it does not exist."""

    def delete(self, key: str) -> None:
        """Delete the object; deleting a missing object is not an error."""


def _check_key(key: str) -> str:
    if not _KEY_RE.match(key):
        raise InvalidStorageKey("Invalid storage key")
    return key


class LocalDocumentStorage:
    def __init__(self, root: str) -> None:
        self.root = os.path.abspath(root)

    def _path(self, key: str) -> str:
        target = os.path.abspath(os.path.join(self.root, _check_key(key)))
        if os.path.commonpath([self.root, target]) != self.root:
            raise InvalidStorageKey("Invalid storage key")
        return target

    def put(self, key: str, data: bytes, content_type: str) -> None:
        os.makedirs(self.root, exist_ok=True)
        with open(self._path(key), "wb") as output:
            output.write(data)

    def get(self, key: str) -> bytes | None:
        path = self._path(key)
        if not os.path.isfile(path):
            return None
        with open(path, "rb") as source:
            return source.read()

    def delete(self, key: str) -> None:
        path = self._path(key)
        if os.path.isfile(path):
            os.remove(path)


class AzureBlobDocumentStorage:
    def __init__(self, connection_string: str, container: str) -> None:
        try:
            from azure.storage.blob import BlobServiceClient
        except ImportError as exc:  # pragma: no cover - dependency is in requirements.txt
            raise StorageError("azure-storage-blob is not installed") from exc
        service = BlobServiceClient.from_connection_string(connection_string)
        self._container = service.get_container_client(container)

    def put(self, key: str, data: bytes, content_type: str) -> None:
        from azure.core.exceptions import AzureError
        from azure.storage.blob import ContentSettings

        try:
            self._container.upload_blob(
                name=_check_key(key),
                data=data,
                overwrite=False,
                content_settings=ContentSettings(content_type=content_type),
            )
        except AzureError as exc:
            raise StorageError("Document storage is unavailable") from exc

    def get(self, key: str) -> bytes | None:
        from azure.core.exceptions import AzureError, ResourceNotFoundError

        try:
            return self._container.download_blob(_check_key(key)).readall()
        except ResourceNotFoundError:
            return None
        except AzureError as exc:
            raise StorageError("Document storage is unavailable") from exc

    def delete(self, key: str) -> None:
        from azure.core.exceptions import AzureError, ResourceNotFoundError

        try:
            self._container.delete_blob(_check_key(key), delete_snapshots="include")
        except ResourceNotFoundError:
            return
        except AzureError as exc:
            raise StorageError("Document storage is unavailable") from exc


@lru_cache(maxsize=1)
def get_storage() -> DocumentStorage:
    settings = get_settings()
    if settings.azure_storage_connection_string:
        return AzureBlobDocumentStorage(settings.azure_storage_connection_string, settings.azure_storage_container)
    return LocalDocumentStorage(settings.document_storage_dir)
