from datetime import datetime,timedelta,timezone
import pytest
from app.source_governance_intelligence import analyse_governance_trends,build_governance_intelligence_report,prioritise_source_risks
NOW=datetime(2026,12,1,3,tzinfo=timezone.utc)

def test_detects_recurring_failures_holds_conflicts_recovery_and_age():
 r=analyse_governance_trends(runs=[{"started_at":NOW}],results=[{"source_key":"agency_a","source_class":"approved_authoritative","registry_status":"active","outcome":"fetch_failed","created_at":NOW},{"source_key":"agency_a","source_class":"approved_authoritative","registry_status":"active","outcome":"fetch_failed","created_at":NOW},{"source_key":"agency_b","outcome":"held","created_at":NOW},{"source_key":"agency_b","outcome":"excluded","created_at":NOW}],exceptions=[{"source_key":"agency_a","category":"fetch_failed","exception_status":"resolved","resolved_at":NOW,"first_seen_at":NOW-timedelta(days=4)},{"source_key":"agency_c","category":"assessment_hold","exception_status":"open","first_seen_at":NOW-timedelta(days=9),"severity":"critical","attempt_count":4}],decisions=[{"source_key":"agency_d","action":"hold","decided_at":NOW,"reasons":["unresolved_conflict"],"assessment_input":{"cross_document_conflicts":["fee_mismatch"]}} for _ in range(2)],now=NOW)
 assert r["recurring_failures"]==[{"source_key":"agency_a","failure_count":2}]
 assert r["repeated_holds_or_exclusions"]==[{"source_key":"agency_b","hold_or_exclude_count":2}]
 assert r["repeated_conflicts"]==[{"source_key":"agency_d","conflict_decision_count":2}]
 assert r["recovered_exception_count"]==1 and r["aged_open_exceptions"][0]["age_days"]==9
 assert r["risk_priorities"][0]["source_key"]=="agency_c"
 assert next(x for x in r["risk_priorities"] if x["source_key"]=="agency_a")["priority"]=="watch"

def test_excludes_old_or_undated_events_and_requires_aware_clock():
 r=analyse_governance_trends(runs=[],results=[{"source_key":"old","outcome":"fetch_failed","created_at":NOW-timedelta(days=91)},{"source_key":"unknown","outcome":"fetch_failed"}],exceptions=[{"source_key":"open","category":"fetch_failed","exception_status":"open"}],decisions=[],now=NOW)
 assert r["outcome_counts"]=={} and r["open_exception_counts"]=={"fetch_failed":1}
 with pytest.raises(ValueError,match="timezone"):analyse_governance_trends(runs=[],results=[],exceptions=[],decisions=[],now=datetime(2026,12,1))

def test_risk_priorities_weight_persistence_severity_recurrence_and_exposure():
 m={"severe":{"source_class":"approved_authoritative","registry_status":"active","open_exception_count":2,"max_open_severity":"critical","oldest_open_age_days":35,"max_attempt_count":5,"failure_count":5,"hold_or_exclude_count":2,"conflict_decision_count":2},"minor":{"source_class":"general_web","registry_status":"pending_review","open_exception_count":1,"max_open_severity":"info"}}
 ranked=prioritise_source_risks(source_metrics=m,now=NOW)
 assert ranked[0]["source_key"]=="severe" and ranked[0]["priority"]=="high"
 assert ranked[0]["score"]>ranked[1]["score"] and "open_30_days_or_more+20" in ranked[0]["factors"]
 assert ranked[1]["priority"]=="watch"

def test_thresholds_and_tie_breaking_are_stable():
 assert prioritise_source_risks(source_metrics={"b":{"failure_count":2},"a":{"failure_count":2}},now=NOW)[0]["source_key"]=="a"
 assert prioritise_source_risks(source_metrics={"x":{"open_exception_count":1,"max_open_severity":"warning"}},now=NOW)[0]["priority"]=="watch"
 with pytest.raises(ValueError,match="timezone"):prioritise_source_risks(source_metrics={},now=datetime(2026,12,1))

def test_report_shows_ranked_priorities_and_explains_limitations():
 report=build_governance_intelligence_report({"window_days":90,"run_count":1,"recovered_exception_count":0,"outcome_counts":{"fetch_failed":2},"risk_priorities":[{"source_key":"agency_a","priority":"high","score":75,"factors":["critical+25"]}],"recurring_failures":[],"repeated_holds_or_exclusions":[],"repeated_conflicts":[],"persistent_exception_sources":[],"aged_open_exceptions":[]})
 assert "Source risk priorities" in report and "agency_a" in report
 assert "do not establish service criticality" in report and "https://" not in report


def test_remediation_recommendations_only_suggest_existing_safe_paths():
 from app.source_governance_intelligence import build_remediation_recommendations
 priorities=[
  {"source_key":"transient","priority":"watch","score":20,"open_exception_count":1},
  {"source_key":"conflict","priority":"high","score":80,"open_exception_count":1},
  {"source_key":"permanent","priority":"elevated","score":45,"open_exception_count":1},
 ]
 metrics={
  "transient":{"open_exception_categories":{"fetch_failed":1},"open_exception_reason_codes":{"transient_http_503":1}},
  "conflict":{"open_exception_categories":{"assessment_hold":1},"open_exception_reason_codes":{"unresolved_conflict":1}},
  "permanent":{"open_exception_categories":{"fetch_failed":1},"open_exception_reason_codes":{"permanent_http_404":1}},
 }
 result=build_remediation_recommendations(source_metrics=metrics,risk_priorities=priorities)
 by_source={item["source_key"]:item for item in result}
 assert "retry_when_existing_schedule_is_due" in by_source["transient"]["actions"]
 assert "keep_conflict_blocked_until_official_documents_resolve_it" in by_source["conflict"]["actions"]
 assert "retain_exception_and_recheck_on_existing_monthly_schedule" in by_source["permanent"]["actions"]
 assert all(item["automatic_state_change"] is False for item in result)


def test_remediation_defaults_to_existing_revalidation_without_open_category():
 from app.source_governance_intelligence import build_remediation_recommendations
 result=build_remediation_recommendations(source_metrics={},risk_priorities=[{"source_key":"a","priority":"low","score":0,"open_exception_count":0}])
 assert result[0]["actions"]==["continue_existing_scheduled_revalidation"]
 assert result[0]["automatic_state_change"] is False

def test_integrity_monitor_detects_sample_truncation_and_missing_metadata():
 from app.source_governance_intelligence import assess_governance_data_integrity
 integrity=assess_governance_data_integrity(runs=[{'id':1,'status':'completed','started_at':NOW,'total_matching_count':6000}],results=[{'source_key':'agency','outcome':'fetch_failed','created_at':NOW,'total_matching_count':1}],exceptions=[{'source_key':'agency','category':'fetch_failed','severity':'critical','exception_status':'open','first_seen_at':NOW,'attempt_count':1,'total_matching_count':1}],decisions=[{'source_key':'agency','action':'hold','decided_at':NOW,'total_matching_count':1}])
 assert integrity['status']=='degraded'
 assert any(x['code']=='sample_truncated' and x['stream']=='runs' for x in integrity['flags'])
 assert integrity['sampled_record_counts']['runs']==1 and integrity['total_matching_counts']['runs']==6000

def test_integrity_monitor_detects_inconsistent_exception_records_and_bad_timestamps():
 from app.source_governance_intelligence import assess_governance_data_integrity
 integrity=assess_governance_data_integrity(runs=[],results=[],exceptions=[{'source_key':'a','category':'fetch_failed','severity':'critical','exception_status':'resolved','first_seen_at':'bad-date','resolved_at':None,'attempt_count':-1,'total_matching_count':1},{'source_key':'b','category':'assessment_hold','severity':'warning','exception_status':'open','first_seen_at':NOW,'resolved_at':NOW,'attempt_count':'bad','total_matching_count':2}],decisions=[])
 codes={x['code'] for x in integrity['flags']}
 assert {'invalid_timestamp','resolved_exception_missing_resolved_at','negative_exception_attempt_count','open_exception_has_resolved_at','invalid_exception_attempt_count'} <= codes

def test_integrity_monitor_reports_healthy_complete_empty_streams():
 from app.source_governance_intelligence import assess_governance_data_integrity
 assert assess_governance_data_integrity(runs=[],results=[],exceptions=[],decisions=[])['status']=='healthy'
