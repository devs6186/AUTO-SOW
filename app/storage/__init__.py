"""Storage package — factory returns backend based on config."""
from app.storage.base import StorageBackend
from app.storage.local_storage import LocalStorage


def get_storage() -> StorageBackend:
    from config import settings

    if settings.storage_backend == "s3":
        from app.storage.s3_storage import S3Storage
        return S3Storage()
    return LocalStorage()


__all__ = ["StorageBackend", "LocalStorage", "get_storage"]
