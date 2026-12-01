from datetime import datetime, timezone

import pytest

from app.retrieval_contracts import EvidencePassage, SourceClass, SourceRecord, SourceStatus
from app.retrieval_planning import (
    MAX_ADDITIONAL_PASSES,
    QuestionPlan,
    assess_evidence_sufficiency,
    build_question_plan,
    merge_evidence_by_subquestion,
)

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)


def make_evidence(text, *, source_class=SourceClass.APPROVED_AUTHORITATIVE, status=SourceStatus.ACTIVE, url="https://pngcir.gov.pg/nid"):
    source = SourceRecord(
        institution="PNGCIR",
        title="Public registration guidance",
        url=url,
        source_class=source_class,
        status=status,
        last_fetched_at=NOW,
        last_reviewed_at=NOW,
    )
    return EvidencePassage(
        source=source,
        document_id="document-1",
        document_url=url,
        document_content_hash="a" * 64,
        passage_index=0,
        section_path=("Registration",),
        text=text,
        retrieved_at=NOW,
    )


def test_question_plan_splits_explicit_independent_clauses_and_detects_high_impact():
    plan = build_question_plan("What documents do I need and where do I apply for a passport fee waiver?")
    assert len(plan.subquestions) == 2
    assert plan.high_impact is True
    assert plan.additional_queries
    assert len(plan.additional_queries) <= 3
    assert MAX_ADDITIONAL_PASSES == 1


def test_question_plan_preserves_explicit_jurisdiction_without_guessing():
    png = build_question_plan("What are the PNG business registration requirements?")
    unspecified = build_question_plan("What are the business registration requirements?")
    assert png.jurisdiction == "Papua New Guinea"
    assert unspecified.jurisdiction == "Papua New Guinea"
    assert unspecified.jurisdiction_explicit is False


def test_question_plan_resolves_follow_up_using_only_prior_user_question():
    plan = build_question_plan(
        "What about the fees?",
        history=[
            {"role": "user", "content": "How do I apply for a PNG passport?"},
            {"role": "assistant", "content": "Here is the process."},
        ],
    )
    assert "passport" in plan.retrieval_query.lower()
    assert plan.subquestions == (plan.retrieval_query,)
    assert plan.high_impact is True
    assert "follow_up_context_missing" not in plan.ambiguity_flags


def test_ambiguous_follow_up_without_context_requires_clarification():
    plan = build_question_plan("What about that?")
    assert plan.ambiguity_flags
    result = assess_evidence_sufficiency(plan, {})
    assert result.status == "insufficient"
    assert "question_follow_up_context_missing" in result.reason_codes


def test_question_plan_rejects_empty_non_text_and_overlong_requests():
    with pytest.raises(ValueError, match="text"):
        build_question_plan(None)
    with pytest.raises(ValueError, match="empty"):
        build_question_plan("   ")
    with pytest.raises(ValueError, match="request limit"):
        build_question_plan("x" * 1201)


def test_question_plan_schema_rejects_more_than_three_subquestions():
    with pytest.raises(ValueError, match="one to three"):
        QuestionPlan(
            original_question="one two three four",
            retrieval_query="one two three four",
            jurisdiction=None,
            subquestions=("one", "two", "three", "four"),
            additional_queries=(),
            high_impact=False,
        )


def test_active_class_a_evidence_satisfies_a_direct_single_part_query():
    plan = build_question_plan("How do I apply for a PNG passport?")
    # The exact plan clause is the key used by the retrieval orchestration.
    clause = plan.subquestions[0]
    evidence = make_evidence("PNG passport application instructions and application process.")
    result = assess_evidence_sufficiency(plan, {clause: [evidence]})
    assert result.status == "sufficient"
    assert result.covered_subquestions == (clause,)
    assert result.eligible_evidence == (evidence,)


def test_class_b_can_support_routine_information_but_not_high_impact_claims():
    routine = build_question_plan("How do I find the agency contact office?")
    routine_evidence = make_evidence(
        "Agency contact office information and service location.",
        source_class=SourceClass.RECOGNISED_INSTITUTIONAL,
        url="https://agency.gov.pg/contact",
    )
    assert assess_evidence_sufficiency(routine, {routine.subquestions[0]: [routine_evidence]}).status == "sufficient"

    high_impact = build_question_plan("What are the passport application fees?")
    class_b = make_evidence(
        "Passport application fees and payment amounts.",
        source_class=SourceClass.RECOGNISED_INSTITUTIONAL,
        url="https://agency.gov.pg/passport-fees",
    )
    assert assess_evidence_sufficiency(high_impact, {high_impact.subquestions[0]: [class_b]}).status == "insufficient"


def test_class_c_and_pending_sources_cannot_satisfy_official_service_evidence():
    plan = build_question_plan("How do I register for a national identity card?")
    class_c = make_evidence(
        "National identity card registration information.",
        source_class=SourceClass.GENERAL_WEB,
        url="https://context.example.org/nid",
    )
    pending = make_evidence(
        "National identity card registration information.",
        status=SourceStatus.PENDING_REVIEW,
    )
    result = assess_evidence_sufficiency(plan, {plan.subquestions[0]: [class_c, pending]})
    assert result.status == "insufficient"
    assert "source_authority_insufficient" in result.reason_codes
    assert "source_not_active" in result.reason_codes


def test_compound_question_reports_partial_coverage_without_inventing_missing_evidence():
    plan = build_question_plan("What documents do I need and where do I apply?")
    assert len(plan.subquestions) == 2
    evidence = make_evidence("Required identity documents for registration.")
    result = assess_evidence_sufficiency(plan, {plan.subquestions[0]: [evidence]})
    assert result.status == "partial"
    assert result.covered_subquestions == (plan.subquestions[0],)
    assert result.missing_subquestions == (plan.subquestions[1],)


def test_evidence_merge_deduplicates_by_stable_evidence_id():
    plan = build_question_plan("How do I apply for a PNG passport?")
    evidence = make_evidence("PNG passport application instructions.")
    merged = merge_evidence_by_subquestion(
        {plan.subquestions[0]: [evidence]},
        {plan.subquestions[0]: [evidence]},
    )
    assert len(merged[plan.subquestions[0]]) == 1


def test_evidence_without_direct_term_overlap_is_not_sufficient():
    plan = build_question_plan("How do I apply for a PNG passport?")
    evidence = make_evidence("The weather is warm during the wet season.")
    result = assess_evidence_sufficiency(plan, {plan.subquestions[0]: [evidence]})
    assert result.status == "insufficient"
    assert "no_direct_passage" in result.reason_codes

def test_compound_plan_keeps_one_retry_query_per_subquestion():
    plan = build_question_plan("What are the office opening hours and what are the fees?")
    assert len(plan.subquestions) == 2
    assert len(plan.additional_queries) == 2
    assert plan.high_impact_subquestions == (plan.subquestions[1],)


def test_mixed_impact_compound_query_uses_class_a_only_for_high_impact_part():
    plan = build_question_plan("What are the office opening hours and what are the passport fees?")
    routine = make_evidence(
        "The agency office opening hours are Monday to Friday.",
        source_class=SourceClass.RECOGNISED_INSTITUTIONAL,
        url="https://agency.gov.pg/hours",
    )
    high_impact = make_evidence(
        "The passport fees are listed in the official schedule.",
        source_class=SourceClass.APPROVED_AUTHORITATIVE,
        url="https://pngcir.gov.pg/passport-fees",
    )
    result = assess_evidence_sufficiency(plan, {
        plan.subquestions[0]: [routine],
        plan.subquestions[1]: [high_impact],
    })
    assert result.status == "sufficient"

def test_short_known_acronym_is_not_rejected_as_empty_context():
    plan = build_question_plan("NID")
    assert plan.ambiguity_flags == ()
    assert plan.subquestions == ("NID",)

def test_explicit_non_png_jurisdiction_is_out_of_scope():
    plan = build_question_plan("What are the passport fees in Fiji?")
    assert plan.jurisdiction == "Fiji"
    assert plan.jurisdiction_explicit is True
    assert "unsupported_jurisdiction" in plan.ambiguity_flags


def test_gulf_province_is_treated_as_a_png_jurisdiction():
    plan = build_question_plan("What are the public service hours in Gulf Province?")
    assert plan.jurisdiction == "Gulf Province, Papua New Guinea"
    assert "unsupported_jurisdiction" not in plan.ambiguity_flags


def test_explicit_jurisdiction_with_unknown_source_metadata_is_reported():
    plan = build_question_plan("How do I find the agency contact office in PNG?")
    item = make_evidence(
        "The agency contact office information and service location.",
        source_class=SourceClass.RECOGNISED_INSTITUTIONAL,
    )
    result = assess_evidence_sufficiency(plan, {plan.subquestions[0]: [item]})
    assert result.status == "sufficient"
    assert "source_jurisdiction_metadata_unknown" in result.warning_codes


def test_known_mismatched_source_jurisdiction_cannot_satisfy_question():
    plan = build_question_plan("How do I find the agency contact office in PNG?")
    source = SourceRecord(
        institution="Recognised Institution",
        title="Contact",
        url="https://agency.gov.fj/contact",
        source_class=SourceClass.RECOGNISED_INSTITUTIONAL,
        status=SourceStatus.ACTIVE,
        jurisdiction="Fiji",
        last_fetched_at=NOW,
        last_reviewed_at=NOW,
    )
    item = EvidencePassage(
        source=source,
        document_id="doc-fiji",
        document_url=source.url,
        document_content_hash="c" * 64,
        passage_index=0,
        section_path=("Contact",),
        text="The agency contact office information and service location.",
        retrieved_at=NOW,
    )
    result = assess_evidence_sufficiency(plan, {plan.subquestions[0]: [item]})
    assert result.status == "insufficient"
    assert "source_jurisdiction_mismatch" in result.reason_codes
