from app.source_monitoring_health import build_monitoring_health_report

def healthy_inputs(**overrides):
    values = {"credentials_configured": True, "step_outcomes": {"refresh": "success", "governance": "success", "freshness": "success"}, "refresh_status": "completed", "refresh_counts": {"failure_count": 0, "held_count": 0, "excluded_count": 0, "activated_count": 2, "recovered_exception_count": 1}, "freshness_metrics": {"monitored_count": 8, "flagged_source_count": 0, "flag_count": 0}, "governance_metrics": {"integrity_status": "healthy", "high_priority_count": 0, "elevated_priority_count": 0, "watch_priority_count": 1}}
    values.update(overrides)
    return values

def test_complete_clean_monitoring_run_is_healthy():
    result = build_monitoring_health_report(**healthy_inputs())
    assert result["status"] == "healthy" and result["warnings"] == []
    assert "Overall daily health: HEALTHY" in result["report"]

def test_source_exceptions_and_high_risk_priorities_are_warnings_not_execution_failures():
    result = build_monitoring_health_report(**healthy_inputs(refresh_status="partial", refresh_counts={"failure_count": 1, "held_count": 2, "excluded_count": 0}, freshness_metrics={"monitored_count": 8, "flagged_source_count": 3, "flag_count": 5}, governance_metrics={"integrity_status": "healthy", "high_priority_count": 2, "elevated_priority_count": 1}))
    assert result["status"] == "warning" and len(result["warnings"]) == 3
    assert "2 high and 1 elevated" in result["report"]

def test_degraded_integrity_is_visible_as_warning():
    result = build_monitoring_health_report(**healthy_inputs(governance_metrics={"integrity_status": "degraded", "high_priority_count": 0, "elevated_priority_count": 0}))
    assert result["status"] == "warning"
    assert any("integrity is degraded" in item for item in result["warnings"])

def test_failed_monitor_step_marks_daily_run_failed():
    result = build_monitoring_health_report(**healthy_inputs(step_outcomes={"refresh": "success", "governance": "failure", "freshness": "skipped"}))
    assert result["status"] == "failed"
    assert any("governance step outcome: failure" in item for item in result["missing_components"])

def test_skipped_monitor_step_marks_daily_run_incomplete():
    result = build_monitoring_health_report(**healthy_inputs(step_outcomes={"refresh": "success", "governance": "skipped", "freshness": "skipped"}))
    assert result["status"] == "incomplete"

def test_missing_database_secret_marks_daily_run_incomplete():
    result = build_monitoring_health_report(**healthy_inputs(credentials_configured=False))
    assert result["status"] == "incomplete"
    assert "SUPABASE_DATABASE_URL is not configured" in result["missing_components"][0]

def test_successful_steps_with_missing_outputs_are_not_reported_healthy():
    result = build_monitoring_health_report(**healthy_inputs(governance_metrics={"integrity_status": "healthy"}))
    assert result["status"] == "incomplete"
    assert any("high-priority count output is missing" in item for item in result["missing_components"])

def test_empty_step_outputs_are_incomplete_not_zero_or_healthy():
    result = build_monitoring_health_report(**healthy_inputs(
        refresh_status="",
        freshness_metrics={"monitored_count": 8, "flagged_source_count": ""},
        governance_metrics={"integrity_status": "healthy", "high_priority_count": "", "elevated_priority_count": 0},
    ))
    assert result["status"] == "incomplete"
    assert any("refresh status output is missing" in item for item in result["missing_components"])
    assert any("freshness flagged-source count output is missing" in item for item in result["missing_components"])
