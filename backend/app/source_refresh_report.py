"""Safe, concise reporting for automated source refresh runs."""
from __future__ import annotations
import re
from typing import Any

def _safe_code(value: Any) -> str:
    text = str(value or "").strip().lower()
    if "://" in text or "?" in text or "@" in text:
        return "untrusted_reason_omitted"
    text = re.sub(r"[^a-z0-9_.:-]+", "_", text)
    return text[:100] or "unspecified"

def build_refresh_report(summary: dict[str, Any]) -> str:
    counts = summary.get("counts", summary)
    rows = [
        "## Automated source registry refresh", "",
        f"- **Run status:** `{_safe_code(summary.get('status', 'unknown'))}`",
        f"- **Sources due:** {int(counts.get('source_count', 0))}",
        f"- **Fetched:** {int(counts.get('fetched_count', 0))}",
        f"- **Activated:** {int(counts.get('activated_count', 0))}",
        f"- **Unchanged:** {int(counts.get('unchanged_count', 0))}",
        f"- **Held for verification:** {int(counts.get('held_count', 0))}",
        f"- **Excluded:** {int(counts.get('excluded_count', 0))}",
        f"- **Fetch/processing failures:** {int(counts.get('failure_count', 0))}",
        f"- **Retries scheduled:** {int(counts.get('retry_scheduled_count', 0))}",
        f"- **Persistent failures (monthly recheck):** {int(counts.get('persistent_failure_count', 0))}",
        f"- **Previously held/excluded exceptions recovered:** {int(counts.get('recovered_exception_count', 0))}", "",
    ]
    exceptions = [item for item in summary.get("items", []) if item.get("outcome") in {"held", "excluded", "fetch_failed", "processing_failed", "identity_mismatch"}]
    if exceptions:
        rows += ["### Exceptions requiring attention", "", "| Source key | Outcome | Change impact | Retry state | Attempts | Reason codes |", "|---|---|---|---|---|---|"]
        for item in exceptions:
            reasons = ", ".join(_safe_code(x) for x in item.get("reasons", []))
            if item.get("http_status") is not None:
                reasons = (reasons + ", " if reasons else "") + "http_" + str(int(item["http_status"]))
            retry_state = "retry scheduled" if item.get("retryable") else ("monthly recheck" if item.get("outcome") == "fetch_failed" else "policy retry")
            attempts = str(int(item.get("attempt_count", 0))) if item.get("attempt_count") is not None else "—"
            rows.append("| `{}` | `{}` | `{}` | {} | {} | {} |".format(_safe_code(item.get("source_key")), _safe_code(item.get("outcome")), _safe_code(item.get("change_impact", "not_assessed")), retry_state, attempts, reasons or "see private audit record"))
    else:
        rows += ["### Exceptions requiring attention", "", "None recorded in this run."]
    rows += ["", "Detailed evidence and full diagnostics remain in the private source registry/audit records."]
    return "\n".join(rows) + "\n"
