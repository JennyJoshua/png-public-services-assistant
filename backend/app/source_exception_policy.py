"""Deterministic retry and escalation policy for source-fetch failures."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

MAX_AUTOMATED_RETRY_DAYS = 7
PERMANENT_RECHECK_DAYS = 30
ESCALATION_ATTEMPTS = 5

@dataclass(frozen=True)
class FetchFailurePolicy:
    retryable: bool
    reason_code: str
    severity: str

def classify_fetch_failure(status: dict[str, Any]) -> FetchFailurePolicy:
    raw_status = status.get("http_status")
    try:
        code = int(raw_status) if raw_status is not None else None
    except (TypeError, ValueError):
        code = None
    error = str(status.get("error") or "").lower()
    if code in {408, 425, 429} or (code is not None and 500 <= code <= 599):
        return FetchFailurePolicy(True, f"transient_http_{code}", "warning")
    if code is not None and 400 <= code <= 499:
        return FetchFailurePolicy(False, f"permanent_http_{code}", "critical")
    if code == 200:
        return FetchFailurePolicy(False, "permanent_content_error", "critical")
    # TLS validation failures are security-critical, but retryable: a site
    # owner may renew or repair the certificate chain between scheduled runs.
    # Never turn these into an insecure request or disable certificate checks.
    if any(term in error for term in (
        "certificate_verify_failed",
        "certificate verify failed",
        "ssl: certificate",
        "tls certificate",
    )):
        return FetchFailurePolicy(True, "tls_certificate_validation_failed", "critical")
    if any(term in error for term in ("timeout", "timed out", "connect", "network", "temporarily unavailable")):
        return FetchFailurePolicy(True, "transient_network_error", "warning")
    if any(term in error for term in ("redirect destination", "unsupported content type", "no usable text", "download exceeded")):
        return FetchFailurePolicy(False, "permanent_content_error", "critical")
    return FetchFailurePolicy(True, "transient_fetch_error", "warning")

def retry_delay_for_attempt(attempt_count: int) -> timedelta:
    attempt = max(1, int(attempt_count))
    return timedelta(days=min(2 ** (attempt - 1), MAX_AUTOMATED_RETRY_DAYS))

def severity_for_attempt(
    attempt_count: int, *, retryable: bool, reason_code: str | None = None
) -> str:
    if reason_code == "tls_certificate_validation_failed":
        return "critical"
    return "critical" if (not retryable or int(attempt_count) >= ESCALATION_ATTEMPTS) else "warning"

def permanent_recheck_delay() -> timedelta:
    return timedelta(days=PERMANENT_RECHECK_DAYS)
