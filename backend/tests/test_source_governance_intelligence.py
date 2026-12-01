from datetime import datetime, timedelta, timezone
import pytest
from app.source_governance_intelligence import analyse_governance_trends, build_governance_intelligence_report
NOW=datetime(2026,12,1,3,tzinfo=timezone.utc)

def test_detects_recurring_failures_holds_conflicts_recovery_and_age():
    result=analyse_governance_trends(
      runs=[{"started_at":NOW}],
      results=[{"source_key":"agency_a","outcome":"fetch_failed","created_at":NOW},{"source_key":"agency_a","outcome":"fetch_failed","created_at":NOW},{"source_key":"agency_b","outcome":"held","created_at":NOW},{"source_key":"agency_b","outcome":"excluded","created_at":NOW}],
      exceptions=[{"source_key":"agency_a","category":"fetch_failed","status":"resolved","resolved_at":NOW,"first_seen_at":NOW-timedelta(days=4)},{"source_key":"agency_c","category":"assessment_hold","status":"open","first_seen_at":NOW-timedelta(days=9),"severity":"critical","attempt_count":4}],
      decisions=[{"source_key":"agency_d","action":"hold","decided_at":NOW,"reasons":["unresolved_conflict"],"assessment_input":{"cross_document_conflicts":["fee_mismatch"]}} for _ in range(2)],now=NOW)
    assert result["recurring_failures"]==[{"source_key":"agency_a","failure_count":2}]
    assert result["repeated_holds_or_exclusions"]==[{"source_key":"agency_b","hold_or_exclude_count":2}]
    assert result["repeated_conflicts"]==[{"source_key":"agency_d","conflict_decision_count":2}]
    assert result["recovered_exception_count"]==1
    assert result["aged_open_exceptions"][0]["age_days"]==9

def test_excludes_old_or_undated_events_and_requires_aware_clock():
    result=analyse_governance_trends(runs=[],results=[{"source_key":"old","outcome":"fetch_failed","created_at":NOW-timedelta(days=91)},{"source_key":"unknown","outcome":"fetch_failed"}],exceptions=[{"source_key":"open","category":"fetch_failed","status":"open"}],decisions=[],now=NOW)
    assert result["outcome_counts"]=={}
    assert result["open_exception_counts"]=={"fetch_failed":1}
    with pytest.raises(ValueError,match="timezone"):
        analyse_governance_trends(runs=[],results=[],exceptions=[],decisions=[],now=datetime(2026,12,1))

def test_report_is_read_only_and_omits_raw_urls():
    report=build_governance_intelligence_report({"window_days":90,"run_count":1,"recovered_exception_count":0,"outcome_counts":{"fetch_failed":2},"recurring_failures":[{"source_key":"agency_a","failure_count":2}],"repeated_holds_or_exclusions":[],"repeated_conflicts":[],"persistent_exception_sources":[],"aged_open_exceptions":[]})
    assert "agency_a" in report and "Read-only diagnostics" in report
    assert "https://" not in report
