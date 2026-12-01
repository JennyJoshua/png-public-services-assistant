"""Read-only monitoring of source refresh schedules and evidence-date freshness.

This monitor reports policy signals only. It does not update registry rows,
activate/deactivate sources, or alter live retrieval.
"""
from __future__ import annotations

import asyncio
import json
import os
from datetime import date, datetime, timedelta, timezone
from typing import Any

from psycopg.rows import dict_row

from app.source_store import close_source_store, get_source_pool
from app.source_monitoring_health import write_step_outputs

FRESHNESS_WINDOW_DAYS = 1825  # Matches source_verification.verify_temporal_signals.
APPROACHING_EXPIRY_DAYS = 90
APPROACHING_REFRESH_HOURS = 6

_MONITOR_SQL = """
select
    s.source_key,
    s.status,
    s.source_class,
    s.last_attempt_at,
    s.last_success_at,
    s.next_refresh_at,
    v.fetched_at,
    v.publication_date,
    v.effective_date,
    v.metadata
from private.source_registry as s
left join private.source_versions as v
  on v.id = s.active_version_id
where s.status <> 'superseded'
order by s.source_key
"""


def _as_aware_datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None or value.utcoffset() is None:
            return None
        return value.astimezone(timezone.utc)
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            return None
        return parsed.astimezone(timezone.utc)
    return None


def _as_date(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None
    return None


def _evidence_date(row: dict[str, Any]) -> date | None:
    """Use only explicit document dates already stored with the immutable version."""
    candidates = [
        _as_date(row.get("effective_date")),
        _as_date(row.get("publication_date")),
    ]
    metadata = row.get("metadata")
    if isinstance(metadata, dict):
        candidates.extend([
            _as_date(metadata.get("modified_date")),
            _as_date(metadata.get("publication_date")),
        ])
    dates = [value for value in candidates if value is not None]
    return max(dates) if dates else None


def classify_source_freshness(
    row: dict[str, Any],
    *,
    now: datetime,
    freshness_window_days: int = FRESHNESS_WINDOW_DAYS,
    approaching_expiry_days: int = APPROACHING_EXPIRY_DAYS,
    approaching_refresh_hours: int = APPROACHING_REFRESH_HOURS,
) -> dict[str, Any]:
    """Return stable, non-mutating status codes for one registry row."""
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    current = now.astimezone(timezone.utc)
    status = str(row.get("status") or "unknown")
    next_refresh = _as_aware_datetime(row.get("next_refresh_at"))
    fetched_at = _as_aware_datetime(row.get("fetched_at"))
    explicit_date = _evidence_date(row)
    flags: list[str] = []

    if next_refresh is None:
        flags.append("refresh_schedule_missing")
    elif next_refresh <= current:
        flags.append("refresh_overdue")
    elif next_refresh <= current + timedelta(hours=approaching_refresh_hours):
        flags.append("refresh_due_soon")

    if status == "active":
        if fetched_at is None:
            flags.append("active_version_fetch_timestamp_missing")
        elif fetched_at > current + timedelta(minutes=5):
            flags.append("active_version_fetch_timestamp_in_future")
        if explicit_date is None:
            flags.append("document_date_unknown_revalidation_required")
        else:
            age_days = (current.date() - explicit_date).days
            if age_days < -2:
                flags.append("document_date_in_future_revalidation_required")
            elif age_days > freshness_window_days:
                flags.append("evidence_date_expired")
            elif age_days >= freshness_window_days - approaching_expiry_days:
                flags.append("evidence_date_approaching_expiry")
    elif status in {"pending_review", "broken", "excluded"}:
        flags.append("source_not_active")

    if status == "active" and row.get("last_success_at") is None:
        flags.append("active_source_success_timestamp_missing")

    if not flags:
        flags.append("within_monitoring_thresholds")

    return {
        "source_key": str(row.get("source_key") or "unknown"),
        "registry_status": status,
        "source_class": str(row.get("source_class") or "unknown"),
        "flags": flags,
        "explicit_evidence_date": explicit_date.isoformat() if explicit_date else None,
        "next_refresh_at": next_refresh.isoformat() if next_refresh else None,
    }


def build_freshness_report(items: list[dict[str, Any]]) -> str:
    """Build a compact report without raw URLs, content, or database diagnostics."""
    counts: dict[str, int] = {}
    for item in items:
        for flag in item["flags"]:
            counts[flag] = counts.get(flag, 0) + 1
    lines = [
        "## Automated source freshness and expiry monitor",
        "",
        f"- **Registered sources monitored:** {len(items)}",
        f"- **Refresh overdue:** {counts.get('refresh_overdue', 0)}",
        f"- **Refresh due within 6 hours:** {counts.get('refresh_due_soon', 0)}",
        f"- **Evidence dates approaching five-year limit:** {counts.get('evidence_date_approaching_expiry', 0)}",
        f"- **Evidence dates beyond five-year limit:** {counts.get('evidence_date_expired', 0)}",
        f"- **Missing/unknown evidence dates:** {counts.get('document_date_unknown_revalidation_required', 0)}",
        "",
        "| Source key | Registry status | Evidence date | Monitoring flags |",
        "|---|---|---|---|",
    ]
    if not items:
        lines.append("| — | — | — | No registry sources found |")
    for item in items:
        flags = ", ".join(item["flags"])
        lines.append(
            f"| {item['source_key'].replace('|', '_')[:80]} "
            f"| {item['registry_status']} "
            f"| {item['explicit_evidence_date'] or 'unknown'} "
            f"| {flags} |"
        )
    lines += [
        "",
        "This is a read-only monitoring report. It does not approve, deactivate,",
        "exclude, or change retrieval eligibility for any source. Five years is",
        "the existing temporal-verification window; it is a freshness signal,",
        "not proof of legal validity.",
    ]
    return "\n".join(lines) + "\n"


async def run_source_freshness_monitor() -> dict[str, Any]:
    """Read registry state and publish a report; never write to Supabase."""
    pool = await get_source_pool()
    try:
        async with pool.connection(timeout=10) as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(_MONITOR_SQL)
                rows = await cursor.fetchall()
        now = datetime.now(timezone.utc)
        items = [classify_source_freshness(row, now=now) for row in rows]
        report = build_freshness_report(items)
        flagged_items = [item for item in items if item["flags"] != ["within_monitoring_thresholds"]]
        write_step_outputs({"freshness_monitored_count": len(items), "freshness_flagged_source_count": len(flagged_items), "freshness_flag_count": sum(len(item["flags"]) for item in flagged_items)})
        summary_path = os.getenv("GITHUB_STEP_SUMMARY")
        if summary_path:
            with open(summary_path, "a", encoding="utf-8") as handle:
                handle.write(report)
        return {"monitored_count": len(items), "items": items, "report": report}
    finally:
        await close_source_store()


async def _main() -> None:
    summary = await run_source_freshness_monitor()
    print(json.dumps(
        {"monitored_count": summary["monitored_count"], "items": summary["items"]},
        sort_keys=True,
    ))


if __name__ == "__main__":
    asyncio.run(_main())
