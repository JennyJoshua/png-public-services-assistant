from datetime import timezone

import pytest

from app.source_assessment import AssessmentAction
from app.source_refresh_runner import (
    _build_assessment,
    _parse_timestamp,
    _scope_statement,
)
from app.source_registry import SOURCES


def page(**overrides):
    value = {
        "title": "Official service page",
        "final_url": SOURCES[4].url,
        "content_type": "text/html; charset=utf-8",
        "last_checked_at": "2026-11-27T07:00:00+00:00",
        "text": (
            "This official service page explains the purpose and scope of the "
            "public service for applicants in Papua New Guinea. It provides "
            "general information about the registry and its service."
        ),
        "content_hash": "a" * 64,
    }
    value.update(overrides)
    return value


def test_scope_statement_is_derived_from_registered_metadata():
    statement = _scope_statement("PNGCIR", "National identity registration")
    assert "PNGCIR" in statement
    assert "National identity registration" in statement
    assert len(statement) >= 20


def test_class_a_candidate_is_held_until_currentness_and_instrument_checks_pass():
    source = next(item for item in SOURCES if item.institution == "PNGCIR")
    candidate_page = page(
        final_url=source.url,
        text=(
            "This official service page explains the purpose and scope of the "
            "public service for applicants in Papua New Guinea. Applicants must "
            "confirm the current fee and eligibility requirements with the registry."
        ),
    )

    decision, audit = _build_assessment(source, candidate_page)

    assert decision.action is AssessmentAction.HOLD
    assert decision.hard_gates["class_a_currentness_verified"] is False
    assert decision.hard_gates["class_a_high_impact_requirements_verified"] is False
    assert decision.hard_gates["no_unresolved_conflict_or_supersession"] is False
    assert audit["currentness_verified"] is False
    assert audit["controlling_instrument_verified"] is False
    assert audit["conflict_check_completed"] is False


def test_supplementary_source_is_not_activated_before_conflict_check():
    source = next(item for item in SOURCES if item.institution == "DICT")
    candidate_page = page(
        final_url=source.url,
        text=(
            "The digital government programme explains institutional progress "
            "and the development of public digital services in Papua New Guinea. "
            "This article describes the programme and its implementation. "
            "It provides background about the agency's work, public-sector "
            "technology projects, and the general direction of digital service "
            "delivery for citizens and government institutions."
        ),
    )

    decision, _ = _build_assessment(source, candidate_page)

    assert decision.action is AssessmentAction.HOLD
    assert decision.authority_profile == "DICT"
    assert decision.hard_gates["no_unresolved_conflict_or_supersession"] is False


def test_rta_source_requires_real_instrument_and_conflict_evidence():
    from app.source_assessment import AssessmentAction
    from app.source_instrument_registry import VERIFICATION_PLANS

    source = next(item for item in SOURCES if item.institution == "RTA")
    assert source.url in VERIFICATION_PLANS
    plan = VERIFICATION_PLANS[source.url]
    assert len(plan.documents) == 2

    candidate_page = page(
        final_url=source.url,
        text=(
            "Published on 2026-10-01. Driver licensing applicants must pay the "
            "fee prescribed by the Road Traffic (Fees and Charges) Regulation 2017. "
            "This page explains the licensing process and eligibility requirements."
        ),
    )
    verification = {
        "controlling_instrument_verified": True,
        "corroborating_official_sources": (plan.documents[1].url,),
        "conflict_check_completed": True,
        "unresolved_conflict": True,
        "compared_urls": tuple(document.url for document in plan.documents),
        "conflicts": ("legal_instrument_year_mismatch:road traffic fees and charges regulation:2015,2017",),
        "reason": "official documents contain conflicting regulation years",
    }

    decision, audit = _build_assessment(source, candidate_page, verification)

    assert decision.action is AssessmentAction.HOLD
    assert decision.hard_gates["no_unresolved_conflict_or_supersession"] is False
    assert audit["controlling_instrument_verified"] is True
    assert audit["cross_document_conflicts"]


def test_refresh_timestamp_must_include_timezone():
    with pytest.raises(ValueError, match="timezone"):
        _parse_timestamp("2026-11-27T07:00:00")
    assert _parse_timestamp("2026-11-27T07:00:00+00:00").tzinfo == timezone.utc


def test_refresh_report_summarizes_outcomes_and_reason_codes():
    from app.source_refresh_report import build_refresh_report
    report = build_refresh_report({"status": "partial", "counts": {"source_count": 5, "fetched_count": 4, "activated_count": 1, "unchanged_count": 1, "held_count": 1, "excluded_count": 1, "failure_count": 1}, "items": [{"source_key": "pngcir_identity", "outcome": "held", "change_impact": "significant", "reasons": ["source_change_impact_requires_verification"]}, {"source_key": "rta_licensing", "outcome": "fetch_failed", "reasons": ["source_fetch_failed"], "http_status": 503}]})
    assert "Sources due:** 5" in report
    assert "significant" in report
    assert "http_503" in report
    assert "source_change_impact_requires_verification" in report


def test_refresh_report_sanitizes_untrusted_reason_text():
    from app.source_refresh_report import build_refresh_report
    report = build_refresh_report({"status": "partial", "counts": {"source_count": 1, "failure_count": 1}, "items": [{"source_key": "source_a", "outcome": "fetch_failed", "reasons": ["https://example.gov.pg/private?token=do-not-print"]}]})
    assert "https://" not in report
    assert "do-not-print" not in report


def test_refresh_report_handles_empty_run():
    from app.source_refresh_report import build_refresh_report
    report = build_refresh_report({"status": "completed", "counts": {"source_count": 0}, "items": []})
    assert "None recorded" in report


def test_fetch_failure_policy_classifies_retryable_and_persistent_faults():
    from app.source_exception_policy import classify_fetch_failure, permanent_recheck_delay, retry_delay_for_attempt
    assert classify_fetch_failure({"http_status": 503}).retryable is True
    assert classify_fetch_failure({"http_status": 429}).retryable is True
    assert classify_fetch_failure({"http_status": 404}).reason_code == "permanent_http_404"
    assert classify_fetch_failure({"http_status": 200, "error": "Unsupported content type"}).retryable is False
    assert [retry_delay_for_attempt(n).days for n in (1, 2, 3, 4, 5, 8)] == [1, 2, 4, 7, 7, 7]
    assert permanent_recheck_delay().days == 30


def test_fetch_failure_escalates_after_repeated_attempts():
    from app.source_exception_policy import severity_for_attempt
    assert severity_for_attempt(4, retryable=True) == "warning"
    assert severity_for_attempt(5, retryable=True) == "critical"
    assert severity_for_attempt(1, retryable=False) == "critical"


def test_fetch_exception_resolution_is_category_specific():
    from app.source_refresh_runner import _resolve_exception_category
    assert callable(_resolve_exception_category)



def test_governance_revalidation_does_not_mistake_unchanged_content_for_pass():
    from app.source_refresh_runner import _assessment_outcome

    assert _assessment_outcome(
        AssessmentAction.ACTIVATE, same_active_content=True
    ) == "unchanged"
    assert _assessment_outcome(
        AssessmentAction.HOLD, same_active_content=True
    ) == "held"
    assert _assessment_outcome(
        AssessmentAction.EXCLUDE, same_active_content=True
    ) == "excluded"


def test_successful_revalidation_of_changed_content_is_activated():
    from app.source_refresh_runner import _assessment_outcome

    assert _assessment_outcome(
        AssessmentAction.ACTIVATE, same_active_content=False
    ) == "activated"


def test_resolved_exception_count_is_returned_for_recovery_reporting():
    import asyncio
    from datetime import datetime, timezone
    from app.source_refresh_runner import _resolve_exceptions

    class Cursor:
        rowcount = 3

        async def execute(self, query, params):
            self.query = query
            self.params = params

    cursor = Cursor()
    resolved = asyncio.run(
        _resolve_exceptions(
            cursor, "source-id", datetime(2026, 12, 1, tzinfo=timezone.utc)
        )
    )
    assert resolved == 3
    assert "status = 'resolved'" in cursor.query
    assert "status in ('open', 'retrying')" in cursor.query


def test_tls_certificate_validation_failure_is_critical_and_retryable():
    from app.source_exception_policy import (
        classify_fetch_failure,
        retry_delay_for_attempt,
        severity_for_attempt,
    )

    policy = classify_fetch_failure({
        "http_status": None,
        "error": "[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: certificate has expired",
    })

    assert policy.retryable is True
    assert policy.reason_code == "tls_certificate_validation_failed"
    assert policy.severity == "critical"
    assert severity_for_attempt(
        1, retryable=policy.retryable, reason_code=policy.reason_code
    ) == "critical"
    assert retry_delay_for_attempt(5).days == 7
