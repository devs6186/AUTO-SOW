"""In-process metrics counters exposed via /metrics endpoint."""
import time
from collections import defaultdict
from contextlib import contextmanager
from threading import Lock
from typing import Generator

_lock = Lock()
_counters: dict[str, int] = defaultdict(int)
_latencies: dict[str, list[float]] = defaultdict(list)


# ── Counter helpers ────────────────────────────────────────────────────────────


def increment(name: str, value: int = 1) -> None:
    with _lock:
        _counters[name] += value


def record_latency(name: str, ms: float) -> None:
    with _lock:
        _latencies[name].append(ms)


@contextmanager
def timed(name: str) -> Generator[None, None, None]:
    """Context manager that records elapsed time in milliseconds."""
    start = time.monotonic()
    try:
        yield
    finally:
        elapsed_ms = (time.monotonic() - start) * 1000
        record_latency(name, elapsed_ms)


def get_snapshot() -> dict:
    """Return a snapshot of all counters and latency p50/p95/p99."""
    with _lock:
        snap: dict = {"counters": dict(_counters), "latencies": {}}
        for name, values in _latencies.items():
            if not values:
                continue
            sorted_vals = sorted(values)
            n = len(sorted_vals)
            snap["latencies"][name] = {
                "count": n,
                "p50_ms": sorted_vals[int(n * 0.50)],
                "p95_ms": sorted_vals[int(n * 0.95)],
                "p99_ms": sorted_vals[min(int(n * 0.99), n - 1)],
                "mean_ms": sum(sorted_vals) / n,
            }
        return snap


def reset() -> None:
    """Clear all metrics (useful in tests)."""
    with _lock:
        _counters.clear()
        _latencies.clear()


# ── Named metric constants ─────────────────────────────────────────────────────

MEETINGS_PROCESSED = "meetings_processed"
MEETINGS_FAILED = "meetings_failed"
PIPELINE_FAILURES = "pipeline_failures"
ASR_LATENCY = "asr_latency"
OCR_LATENCY = "ocr_latency"
LLM_LATENCY = "llm_latency"
DOCUMENTS_GENERATED = "documents_generated"
