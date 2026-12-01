"""Consolidated health reporting for the automated source-governance workflow."""
from __future__ import annotations
import json
import os
from typing import Any

def write_step_outputs(values: dict[str, Any]) -> None:
    """Publish scalar step outputs without exposing source content or secrets."""
    path = os.getenv("GITHUB_OUTPUT")
    if not path:
        return
    with open(path, "a", encoding="utf-8") as handle:
        for key, value in values.items():
            if not key.replace("_", "").isalnum() or "\n" in str(value) or "\r" in str(value):
                raise ValueError("GitHub step outputs must use safe scalar values.")
            handle.write(f"{key}={value}\n")

def _integer(value: Any) -> int:
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0

def build_monitoring_health_report(*, credentials_configured: bool, step_outcomes: dict[str, str], refresh_status: str | None = None, refresh_counts: dict[str, Any] | None = None, freshness_metrics: dict[str, Any] | None = None, governance_metrics: dict[str, Any] | None = None) -> dict[str, Any]:
    """Classify the complete daily run; source warnings are not execution failures."""
    expected = ("refresh", "governance", "freshness")
    missing, warnings = [], []
    counts, freshness, governance = refresh_counts or {}, freshness_metrics or {}, governance_metrics or {}
    if not credentials_configured:
        status = "incomplete"
        missing.append("SUPABASE_DATABASE_URL is not configured; database-backed monitors did not run.")
    else:
        failed = [name for name in expected if step_outcomes.get(name) in {"failure", "cancelled", "timed_out"}]
        skipped = [name for name in expected if step_outcomes.get(name) != "success" and name not in failed]
        if failed:
            status = "failed"
            missing.extend(f"{name} step outcome: {step_outcomes.get(name, 'missing')}" for name in failed)
        elif skipped:
            status = "incomplete"
            missing.extend(f"{name} step outcome: {step_outcomes.get(name, 'missing')}" for name in skipped)
        else:
            required = {"refresh status": refresh_status, "freshness flagged-source count": freshness.get("flagged_source_count"), "governance integrity status": governance.get("integrity_status"), "governance high-priority count": governance.get("high_priority_count"), "governance elevated-priority count": governance.get("elevated_priority_count")}
            missing.extend(f"{name} output is missing" for name, value in required.items() if value is None or value == "")
            status = "incomplete" if missing else "healthy"
    refresh_value = str(refresh_status or "unknown")
    failure_count, held_count, excluded_count = (_integer(counts.get(k)) for k in ("failure_count", "held_count", "excluded_count"))
    flagged_count = _integer(freshness.get("flagged_source_count"))
    high_count, elevated_count = (_integer(governance.get(k)) for k in ("high_priority_count", "elevated_priority_count"))
    integrity = str(governance.get("integrity_status") or "unknown")
    if refresh_value == "partial" or failure_count or held_count or excluded_count:
        warnings.append("Source refresh reported partial results or source exceptions.")
    if flagged_count:
        warnings.append(f"{flagged_count} source(s) have freshness or refresh-schedule flags.")
    if integrity != "healthy" and credentials_configured and step_outcomes.get("governance") == "success":
        warnings.append(f"Governance data integrity is {integrity}; treat the trend report as incomplete.")
    if high_count or elevated_count:
        warnings.append(f"Risk priorities: {high_count} high and {elevated_count} elevated source(s).")
    if status == "healthy" and warnings:
        status = "warning"
    lines = ["## Consolidated source-governance health", "", f"- Overall daily health: {status.upper()}", f"- Database credentials configured: {'yes' if credentials_configured else 'no'}", "", "### Monitoring execution", "", "| Component | Outcome |", "|---|---|"]
    for name in expected:
        lines.append(f"| {name.title()} | {step_outcomes.get(name, 'not_run')} |")
    lines += ["", "### Source refresh", "", f"- Runner status: {refresh_value}", f"- Fetch failures: {failure_count}", f"- Assessment holds: {held_count}", f"- Exclusions: {excluded_count}", f"- Activations: {_integer(counts.get('activated_count'))}", f"- Recovered exceptions: {_integer(counts.get('recovered_exception_count'))}", "", "### Freshness monitoring", "", f"- Sources monitored: {_integer(freshness.get('monitored_count'))}", f"- Sources with flags: {flagged_count}", f"- Total freshness flags: {_integer(freshness.get('flag_count'))}", "", "### Governance intelligence", "", f"- Data integrity: {integrity}", f"- High-priority sources: {high_count}", f"- Elevated-priority sources: {elevated_count}", f"- Watch-priority sources: {_integer(governance.get('watch_priority_count'))}", "", "### Warnings and incomplete components", ""]
    lines.extend(f"- WARNING: {item}" for item in warnings)
    lines.extend(f"- INCOMPLETE: {item}" for item in missing)
    if not warnings and not missing:
        lines.append("- No warnings detected by the configured monitors.")
    lines += ["", "Source holds, exclusions, fetch failures, freshness flags and risk scores are operational signals; they do not independently approve, deactivate, or change retrieval eligibility. This report does not change source records or live retrieval.", ""]
    return {"status": status, "warnings": warnings, "missing_components": missing, "report": "\n".join(lines), "counts": {"refresh_failure_count": failure_count, "refresh_held_count": held_count, "refresh_excluded_count": excluded_count, "freshness_flagged_source_count": flagged_count, "governance_high_priority_count": high_count, "governance_elevated_priority_count": elevated_count}}

def main() -> int:
    configured = os.getenv("CREDENTIALS_CONFIGURED", "false").lower() == "true"
    outcomes = {"refresh": os.getenv("REFRESH_OUTCOME", "not_run"), "governance": os.getenv("GOVERNANCE_OUTCOME", "not_run"), "freshness": os.getenv("FRESHNESS_OUTCOME", "not_run")}
    result = build_monitoring_health_report(credentials_configured=configured, step_outcomes=outcomes, refresh_status=os.getenv("REFRESH_STATUS"), refresh_counts={"failure_count": os.getenv("REFRESH_FAILURE_COUNT"), "held_count": os.getenv("REFRESH_HELD_COUNT"), "excluded_count": os.getenv("REFRESH_EXCLUDED_COUNT"), "activated_count": os.getenv("REFRESH_ACTIVATED_COUNT"), "recovered_exception_count": os.getenv("REFRESH_RECOVERED_EXCEPTION_COUNT")}, freshness_metrics={"monitored_count": os.getenv("FRESHNESS_MONITORED_COUNT"), "flagged_source_count": os.getenv("FRESHNESS_FLAGGED_SOURCE_COUNT"), "flag_count": os.getenv("FRESHNESS_FLAG_COUNT")}, governance_metrics={"integrity_status": os.getenv("GOVERNANCE_INTEGRITY_STATUS"), "high_priority_count": os.getenv("GOVERNANCE_HIGH_PRIORITY_COUNT"), "elevated_priority_count": os.getenv("GOVERNANCE_ELEVATED_PRIORITY_COUNT"), "watch_priority_count": os.getenv("GOVERNANCE_WATCH_PRIORITY_COUNT")})
    summary_path = os.getenv("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as handle:
            handle.write(result["report"])
    print(json.dumps({key: value for key, value in result.items() if key != "report"}, sort_keys=True))
    return 1 if result["status"] in {"failed", "incomplete"} else 0

if __name__ == "__main__":
    raise SystemExit(main())
