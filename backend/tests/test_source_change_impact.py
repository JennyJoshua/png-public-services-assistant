from app.source_change_impact import classify_source_change
from app.source_refresh_runner import _build_assessment
from app.source_registry import SOURCES


def test_formatting_and_punctuation_only_change_is_unchanged():
    result = classify_source_change("Applicants must submit the form.", "APPLICANTS must submit the form!")
    assert result.category == "unchanged"
    assert result.requires_hold is False


def test_small_non_policy_wording_change_is_routine():
    result = classify_source_change(
        "The office provides information about the registration service.",
        "The office provides guidance about the registration service.",
    )
    assert result.category == "routine"
    assert result.requires_hold is False


def test_fee_change_is_significant_and_requires_evidence():
    result = classify_source_change(
        "Applicants must pay an application fee of K10.",
        "Applicants must pay an application fee of K20.",
    )
    assert result.category == "significant"
    assert "high_impact_service_or_policy_term_changed" in result.risk_signals
    assert "numeric_amount_date_or_period_changed" in result.risk_signals
    assert result.requires_evidence_verification is True
    assert result.requires_hold is True


def test_change_to_required_document_is_significant_even_when_label_is_unchanged():
    result = classify_source_change(
        "Applicants must provide a required document: birth certificate.",
        "Applicants must provide a required document: national identity card.",
    )
    assert result.category == "significant"
    assert "high_impact_service_or_policy_term_changed" in result.risk_signals


def test_deadline_and_eligibility_change_is_significant():
    result = classify_source_change(
        "Applicants must be 18 years old and lodge by 01/01/2026.",
        "Applicants must be 21 years old and lodge by 01/02/2026.",
    )
    assert result.category == "significant"
    assert result.requires_hold is True


def test_legal_instrument_year_change_is_significant():
    result = classify_source_change(
        "The Road Traffic Regulation 2015 applies to this service.",
        "The Road Traffic Regulation 2017 applies to this service.",
    )
    assert result.category == "significant"
    assert "legal_instrument_reference_changed" in result.risk_signals


def test_large_unlabelled_change_is_held_for_exception_review():
    old = " ".join(["This page describes the agency's programme and service history."] * 12)
    new = " ".join(["This page explains the agency's new programme and delivery model."] * 12)
    result = classify_source_change(old, new)
    assert result.category == "review"
    assert result.requires_hold is True


def test_first_version_is_initial_not_a_change():
    result = classify_source_change(None, "A new source page with useful service information.")
    assert result.category == "initial"
    assert result.requires_hold is False


def test_refresh_assessment_records_change_impact_and_holds_unverified_update():
    # Use a non-ICA source: this test covers change-impact holds, not legacy-authority redirects.
    source = next(item for item in SOURCES if item.institution == "PNGCIR")
    previous = (
        "Published on 2026-10-01. " + "The public service provides registration information. " * 12
        + "Applicants must pay an application fee of K10."
    )
    current = previous.replace("K10", "K20")
    page = {
        "last_checked_at": "2026-11-27T00:00:00+00:00",
        "final_url": source.url,
        "title": source.title,
        "content_type": "text/html",
        "text": current,
        "content_hash": "a" * 64,
    }

    decision, audit = _build_assessment(source, page, {}, previous)

    assert audit["change_impact"]["category"] == "significant"
    assert audit["change_impact"]["requires_hold"] is True
    assert decision.action.value == "hold"


def test_last_updated_timestamp_alone_does_not_trigger_high_risk_hold():
    result = classify_source_change(
        "Last updated: 2026-11-28. This page describes the agency's service history.",
        "Last updated: 2026-11-29. This page describes the agency's service history.",
    )
    assert result.category == "routine"
    assert result.requires_hold is False
