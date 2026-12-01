from datetime import date, datetime, timedelta, timezone

import pytest

from app.source_freshness_monitor import (
    FRESHNESS_WINDOW_DAYS,
    build_freshness_report,
    classify_source_freshness,
)

NOW = datetime(2026, 12, 1, 3, 0, tzinfo=timezone.utc)


def row(**overrides):
    value = {
        "source_key": "pngcir_identity",
        "status": "active",
        "source_class": "approved_authoritative",
        "last_success_at": NOW - timedelta(hours=1),
        "next_refresh_at": NOW + timedelta(hours=12),
        "fetched_at": NOW - timedelta(hours=1),
        "publication_date": date(2026, 1, 1),
        "effective_date": None,
        "metadata": {},
    }
    value.update(overrides)
    return value


def test_current_source_is_within_monitoring_thresholds():
    result = classify_source_freshness(row(), now=NOW)
    assert result["flags"] == ["within_monitoring_thresholds"]


def test_refresh_overdue_and_approaching_are_distinguished():
    overdue = classify_source_freshness(
        row(next_refresh_at=NOW - timedelta(seconds=1)), now=NOW
    )
    soon = classify_source_freshness(
        row(next_refresh_at=NOW + timedelta(hours=5, minutes=59)), now=NOW
    )
    assert "refresh_overdue" in overdue["flags"]
    assert "refresh_due_soon" in soon["flags"]


def test_evidence_date_approaching_five_year_window_is_flagged():
    evidence_date = NOW.date() - timedelta(days=FRESHNESS_WINDOW_DAYS - 30)
    result = classify_source_freshness(
        row(publication_date=evidence_date), now=NOW
    )
    assert "evidence_date_approaching_expiry" in result["flags"]


def test_evidence_date_past_five_year_window_is_flagged_expired():
    evidence_date = NOW.date() - timedelta(days=FRESHNESS_WINDOW_DAYS + 1)
    result = classify_source_freshness(
        row(publication_date=evidence_date), now=NOW
    )
    assert "evidence_date_expired" in result["flags"]


def test_missing_explicit_date_requires_revalidation_signal():
    result = classify_source_freshness(
        row(publication_date=None, effective_date=None, metadata={}), now=NOW
    )
    assert "document_date_unknown_revalidation_required" in result["flags"]


def test_modified_date_from_immutable_version_metadata_is_used():
    result = classify_source_freshness(
        row(publication_date=date(2010, 1, 1), metadata={"modified_date": "2026-11-30"}),
        now=NOW,
    )
    assert result["explicit_evidence_date"] == "2026-11-30"
    assert "evidence_date_expired" not in result["flags"]


def test_future_document_date_is_not_treated_as_fresh():
    result = classify_source_freshness(
        row(publication_date=NOW.date() + timedelta(days=10)), now=NOW
    )
    assert "document_date_in_future_revalidation_required" in result["flags"]


def test_non_active_source_is_reported_without_changing_its_status():
    result = classify_source_freshness(row(status="broken"), now=NOW)
    assert result["registry_status"] == "broken"
    assert "source_not_active" in result["flags"]


def test_monitor_requires_timezone_aware_clock():
    with pytest.raises(ValueError, match="timezone"):
        classify_source_freshness(row(), now=datetime(2026, 12, 1, 3, 0))


def test_report_counts_and_explains_policy_boundary():
    report = build_freshness_report([
        {
            "source_key": "source_a",
            "registry_status": "active",
            "explicit_evidence_date": None,
            "flags": ["refresh_overdue", "document_date_unknown_revalidation_required"],
        }
    ])
    assert "Refresh overdue:** 1" in report
    assert "Missing/unknown evidence dates:** 1" in report
    assert "read-only monitoring report" in report
