"""Tests for the storage abstraction layer."""
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest


class TestLocalStorage:
    def test_save_and_load(self, tmp_path):
        with patch("app.storage.local_storage.settings") as mock_settings:
            mock_settings.storage_base_path = str(tmp_path)
            from app.storage.local_storage import LocalStorage

            storage = LocalStorage()
            storage.save(b"hello world", "test/file.txt")
            data = storage.load("test/file.txt")
            assert data == b"hello world"

    def test_exists(self, tmp_path):
        with patch("app.storage.local_storage.settings") as mock_settings:
            mock_settings.storage_base_path = str(tmp_path)
            from app.storage.local_storage import LocalStorage

            storage = LocalStorage()
            assert not storage.exists("nonexistent.txt")
            storage.save(b"data", "nonexistent.txt")
            assert storage.exists("nonexistent.txt")

    def test_delete(self, tmp_path):
        with patch("app.storage.local_storage.settings") as mock_settings:
            mock_settings.storage_base_path = str(tmp_path)
            from app.storage.local_storage import LocalStorage

            storage = LocalStorage()
            storage.save(b"data", "to_delete.txt")
            storage.delete("to_delete.txt")
            assert not storage.exists("to_delete.txt")

    def test_path_traversal_blocked(self, tmp_path):
        with patch("app.storage.local_storage.settings") as mock_settings:
            mock_settings.storage_base_path = str(tmp_path)
            from app.storage.local_storage import LocalStorage

            storage = LocalStorage()
            with pytest.raises(ValueError, match="traversal"):
                storage.save(b"evil", "../../etc/passwd")
