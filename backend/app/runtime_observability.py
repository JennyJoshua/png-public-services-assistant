"""Privacy-preserving in-memory request metrics; never stores user content or client IPs."""
from __future__ import annotations

from collections import Counter
from threading import Lock


SAFE_PATHS = {
    "/", "/api/v1/health", "/api/v1/ready", "/api/v1/chat",
    "/api/v1/metrics", "/sources-status",
}


def safe_route_label(path: str) -> str:
    return path if path in SAFE_PATHS else "/other"


class RuntimeMetrics:
    def __init__(self) -> None:
        self._lock = Lock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self._request_count = 0
            self._error_count = 0
            self._rate_limited_count = 0
            self._total_latency_ms = 0.0
            self._max_latency_ms = 0.0
            self._status_counts: Counter[str] = Counter()
            self._path_counts: Counter[str] = Counter()

    def record(self, path: str, status_code: int, duration_ms: float) -> None:
        # Only endpoint paths are recorded; query strings, bodies and IPs are excluded.
        safe_path = safe_route_label(path)
        with self._lock:
            self._request_count += 1
            self._error_count += int(status_code >= 500)
            self._rate_limited_count += int(status_code == 429)
            self._total_latency_ms += max(0.0, duration_ms)
            self._max_latency_ms = max(self._max_latency_ms, duration_ms)
            self._status_counts[str(status_code)] += 1
            self._path_counts[safe_path] += 1

    def snapshot(self) -> dict:
        with self._lock:
            count = self._request_count
            return {
                "request_count": count,
                "error_count": self._error_count,
                "rate_limited_count": self._rate_limited_count,
                "average_latency_ms": round(self._total_latency_ms / count, 2) if count else 0.0,
                "max_latency_ms": round(self._max_latency_ms, 2),
                "status_counts": dict(self._status_counts),
                "path_counts": dict(self._path_counts),
                "storage": "in_memory_only",
                "content_logged": False,
                "client_ips_logged": False,
            }


runtime_metrics = RuntimeMetrics()
