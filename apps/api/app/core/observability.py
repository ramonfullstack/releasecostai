from __future__ import annotations

import threading
import time
import uuid
from collections import Counter
from contextvars import ContextVar

correlation_id_var: ContextVar[str] = ContextVar("correlation_id", default="-")

BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0)

_lock = threading.Lock()
_requests: Counter[tuple[str, str, str]] = Counter()
_latency_buckets: Counter[tuple[str, str, float]] = Counter()
_latency_sum: Counter[tuple[str, str]] = Counter()
_latency_count: Counter[tuple[str, str]] = Counter()


def get_correlation_id() -> str:
    return correlation_id_var.get()


def set_correlation_id(value: str | None) -> str:
    cid = value or str(uuid.uuid4())
    correlation_id_var.set(cid)
    return cid


def observe_request(method: str, path: str, status: int, duration: float) -> None:
    key = (method.upper(), path, str(status))
    with _lock:
        _requests[key] += 1
        for bucket in BUCKETS:
            if duration <= bucket:
                _latency_buckets[(method.upper(), path, bucket)] += 1
        _latency_sum[(method.upper(), path)] += duration
        _latency_count[(method.upper(), path)] += 1


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def render_metrics() -> str:
    lines = [
        "# HELP http_requests_total Total HTTP requests.",
        "# TYPE http_requests_total counter",
    ]
    with _lock:
        requests_snapshot = dict(_requests)
        buckets_snapshot = dict(_latency_buckets)
        sum_snapshot = dict(_latency_sum)
        count_snapshot = dict(_latency_count)

    for (method, path, status), count in sorted(requests_snapshot.items()):
        lines.append(
            f'http_requests_total{{method="{_escape(method)}",path="{_escape(path)}",'
            f'status="{_escape(status)}"}} {count}'
        )

    lines += [
        "# HELP http_request_duration_seconds HTTP request duration.",
        "# TYPE http_request_duration_seconds histogram",
    ]
    for (method, path), count in sorted(count_snapshot.items()):
        for bucket in BUCKETS:
            bucket_count = buckets_snapshot.get((method, path, bucket), 0)
            lines.append(
                f'http_request_duration_seconds_bucket{{method="{_escape(method)}",'
                f'path="{_escape(path)}",le="{bucket}"}} {bucket_count}'
            )
        lines.append(
            f'http_request_duration_seconds_bucket{{method="{_escape(method)}",'
            f'path="{_escape(path)}",le="+Inf"}} {count}'
        )
        lines.append(
            f'http_request_duration_seconds_sum{{method="{_escape(method)}",'
            f'path="{_escape(path)}"}} {sum_snapshot[(method, path)]:.6f}'
        )
        lines.append(
            f'http_request_duration_seconds_count{{method="{_escape(method)}",'
            f'path="{_escape(path)}"}} {count}'
        )

    return "\n".join(lines) + "\n"


def reset_metrics() -> None:
    """Test helper."""
    with _lock:
        _requests.clear()
        _latency_buckets.clear()
        _latency_sum.clear()
        _latency_count.clear()


def timer() -> float:
    return time.perf_counter()
