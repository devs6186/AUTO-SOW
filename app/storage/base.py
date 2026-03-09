"""Abstract storage backend interface."""
from abc import ABC, abstractmethod
from pathlib import Path


class StorageBackend(ABC):
    """Provider-agnostic file storage interface."""

    @abstractmethod
    def save(self, data: bytes, key: str) -> str:
        """Persist *data* under *key*; return the resolved path/URI."""

    @abstractmethod
    def load(self, key: str) -> bytes:
        """Load and return raw bytes for *key*."""

    @abstractmethod
    def delete(self, key: str) -> None:
        """Remove the object at *key*."""

    @abstractmethod
    def exists(self, key: str) -> bool:
        """Return True if *key* exists in the backend."""

    @abstractmethod
    def public_url(self, key: str) -> str:
        """Return a publicly accessible URL (or local path) for *key*."""
