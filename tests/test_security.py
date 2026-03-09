"""Tests for JWT auth and RBAC utilities."""
import pytest
from unittest.mock import patch

from app.utils.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_token,
)


class TestPasswordHashing:
    def test_hash_and_verify(self):
        hashed = hash_password("my-secret-password")
        assert hashed != "my-secret-password"
        assert verify_password("my-secret-password", hashed)

    def test_wrong_password_fails(self):
        hashed = hash_password("correct")
        assert not verify_password("wrong", hashed)


class TestJWT:
    def test_create_and_decode(self):
        token_resp = create_access_token(
            user_id="user-001",
            org_id="org-001",
            role="admin",
        )
        assert token_resp.access_token
        assert token_resp.token_type == "bearer"

        decoded = decode_token(token_resp.access_token)
        assert decoded.sub == "user-001"
        assert decoded.org == "org-001"
        assert decoded.role == "admin"

    def test_invalid_token_raises(self):
        from fastapi import HTTPException

        with pytest.raises(HTTPException) as exc_info:
            decode_token("not-a-valid-token")
        assert exc_info.value.status_code == 401


class TestMetrics:
    def setup_method(self):
        from app.utils.metrics import reset
        reset()

    def test_increment_and_snapshot(self):
        from app.utils.metrics import increment, get_snapshot

        increment("test_counter", 3)
        snap = get_snapshot()
        assert snap["counters"]["test_counter"] == 3

    def test_record_latency(self):
        from app.utils.metrics import record_latency, get_snapshot

        for v in [10.0, 20.0, 30.0]:
            record_latency("test_latency", v)
        snap = get_snapshot()
        assert "test_latency" in snap["latencies"]
        assert snap["latencies"]["test_latency"]["count"] == 3
        assert snap["latencies"]["test_latency"]["mean_ms"] == 20.0

    def test_timed_context_manager(self):
        import time
        from app.utils.metrics import timed, get_snapshot

        with timed("timed_test"):
            time.sleep(0.01)  # 10ms

        snap = get_snapshot()
        assert "timed_test" in snap["latencies"]
        assert snap["latencies"]["timed_test"]["mean_ms"] >= 5.0  # allow variance
