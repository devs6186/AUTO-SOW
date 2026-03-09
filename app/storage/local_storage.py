"""Local filesystem storage backend."""
from pathlib import Path

from app.storage.base import StorageBackend
from config import settings


class LocalStorage(StorageBackend):
    """Stores files in a local directory tree."""

    def __init__(self) -> None:
        self._base = Path(settings.storage_base_path)
        self._base.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        resolved = (self._base / key).resolve()
        # Guard against path traversal
        if not str(resolved).startswith(str(self._base.resolve())):
            raise ValueError(f"Path traversal detected for key: {key!r}")
        return resolved

    def save(self, data: bytes, key: str) -> str:
        dest = self._path(key)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return str(dest)

    def load(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def delete(self, key: str) -> None:
        p = self._path(key)
        if p.exists():
            p.unlink()

    def exists(self, key: str) -> bool:
        return self._path(key).exists()

    def public_url(self, key: str) -> str:
        return str(self._path(key))
