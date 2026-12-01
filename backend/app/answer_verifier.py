"""Deterministic citation, material-claim and source-consistency verification."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Mapping, Sequence
from urllib.parse import urlsplit

from app.retrieval_contracts import EvidencePassage, SourceClass, SourceStatus
from app.retrieval_terms import query_tokens
from app.jurisdiction import jurisdiction_matches
from app.source_verification import (
    contains_high_impact_claims,
    verify_cross_document_consistency,
    verify_temporal_signals,
)

_CITATION = re.compile(r"\[(\d+)\]")
_MATERIAL = re.compile(
    r"\b(fee|fees|cost|price|amount|eligible|eligibility|deadline|due date|"
    r"effective date|must|may|should|required|requirement|requirements|"
    r"submit|apply|application|form|document|documents|register|registration|"
    r"office|agency|law|act|regulation|tax|passport|visa|licence|license|"
    r"processing time|days?|weeks?|months?|years?|service available)\b",
    re.IGNORECASE,
)
_NUMBERS = re.compile(r"\b\d+(?:[.,]\d+)?\b")
_FORM_CODES = re.compile(r"\b[A-Z]{1,6}[-/]?\d{1,4}\b")
_AGENCY_ACRONYMS = re.compile(r"\b[A-Z]{2,8}\b")
_COMMON_ACRONYMS = {"PNG", "NID", "TIN", "ID", "PDF", "HTML", "HTTP", "URL"}
_CONDITION_PATTERNS = {
    "obligation": re.compile(r"\b(must|shall|required|have to)\b", re.I),
    "permission": re.compile(r"\b(may|can|permitted|allowed)\b", re.I),
    "prohibition": re.compile(r"\b(must not|cannot|prohibited|not allowed|forbidden)\b", re.I),
    "conditional": re.compile(r"\b(if|unless|provided|subject to|only if|only when)\b", re.I),
    "minimum": re.compile(r"\b(at least|minimum|no less than)\b", re.I),
    "maximum": re.compile(r"\b(at most|maximum|no more than|up to)\b", re.I),
    "temporal": re.compile(r"\b(before|after|within|by|no later than)\b", re.I),
    "eligibility": re.compile(r"\b(eligible|eligibility|qualify|qualified|ineligible)\b", re.I),
}
_HIGH_IMPACT_EXTRA = re.compile(
    r"\b(minimum age|age requirement|at least \d+|must be \d+|"
    r"required document|application form)\b", re.I
)


@dataclass(frozen=True)
class AnswerVerification:
    accepted: bool
    issues: tuple[str, ...]
    warnings: tuple[str, ...]
    checked_claim_count: int
    invalid_citations: tuple[int, ...]
    conflicts: tuple[str, ...]


def build_citation_passage_map(
    evidence: Sequence[EvidencePassage],
) -> dict[int, tuple[EvidencePassage, ...]]:
    """Assign the same stable one-based citation numbering used by the API."""
    by_url: dict[str, list[EvidencePassage]] = {}
    for item in evidence:
        if not isinstance(item, EvidencePassage):
            raise TypeError("Citation mapping requires validated EvidencePassage records.")
        by_url.setdefault(item.source.url, []).append(item)
    return {index: tuple(items) for index, items in enumerate(by_url.values(), start=1)}


def _sentences(answer: str) -> list[str]:
    parts: list[str] = []
    for line in answer.splitlines():
        cleaned = re.sub(r"^\s*(?:[-*]|\d+[.)])\s*", "", line).strip()
        if not cleaned or cleaned.startswith("#"):
            continue
        parts.extend(
            item.strip()
            for item in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", cleaned)
            if item.strip()
        )
    return parts


def _condition_groups(value: str) -> frozenset[str]:
    return frozenset(
        name for name, pattern in _CONDITION_PATTERNS.items()
        if pattern.search(value)
    )


def _fact_values(value: str) -> frozenset[str]:
    clean = _CITATION.sub("", value)
    numbers = {f"number:{item.replace(',', '.')}" for item in _NUMBERS.findall(clean)}
    forms = {f"form:{item.upper()}" for item in _FORM_CODES.findall(clean)}
    return frozenset(numbers | forms)


def _claim_supported_by_passages(
    claim: str,
    passages: Sequence[EvidencePassage],
) -> bool:
    clean_claim = _CITATION.sub("", claim).strip()
    claim_terms = query_tokens(clean_claim)
    if not claim_terms:
        return False
    claim_facts = _fact_values(clean_claim)
    claim_conditions = _condition_groups(clean_claim)
    claim_acronyms = {
        item for item in _AGENCY_ACRONYMS.findall(clean_claim)
        if item not in _COMMON_ACRONYMS
    }

    for passage in passages:
        for source_sentence in re.split(
            r"(?<=[.!?])\s+(?=[A-Z0-9])|\n+", passage.text
        ):
            source_sentence = source_sentence.strip()
            if not source_sentence:
                continue
            source_terms = query_tokens(source_sentence)
            overlap = claim_terms & source_terms
            if len(overlap) < min(2, len(claim_terms)):
                continue
            if not claim_facts.issubset(_fact_values(source_sentence)):
                continue
            if claim_conditions != _condition_groups(source_sentence):
                continue
            source_and_agency = f"{source_sentence} {passage.source.institution}".lower()
            if any(acronym.lower() not in source_and_agency for acronym in claim_acronyms):
                continue
            return True
    return False


def detect_evidence_conflicts(
    evidence: Sequence[EvidencePassage],
) -> tuple[str, ...]:
    """Detect deterministic cross-source conflicts among the bounded evidence pack."""
    by_url: dict[str, list[str]] = {}
    for item in evidence:
        if (
            item.source.status is SourceStatus.ACTIVE
            and item.source.source_class in {
                SourceClass.APPROVED_AUTHORITATIVE,
                SourceClass.RECOGNISED_INSTITUTIONAL,
            }
        ):
            by_url.setdefault(item.source.url, []).append(item.text)
    if len(by_url) < 2:
        return ()
    documents = [(url, "\n".join(texts)) for url, texts in by_url.items()]
    primary_url, primary_text = documents[0]
    expected_hosts = frozenset(
        (urlsplit(url).hostname or "").lower() for url, _ in documents
    )
    result = verify_cross_document_consistency(
        primary_url,
        primary_text,
        documents[1:],
        expected_hosts=expected_hosts,
    )
    return result.conflicts if result.unresolved_conflict else ()


def verify_generated_answer(
    answer: str,
    citation_passages: Mapping[int, Sequence[EvidencePassage]],
    *,
    all_evidence: Sequence[EvidencePassage] | None = None,
    expected_jurisdiction: str | None = None,
) -> AnswerVerification:
    """Verify citations, source class, direct support, facts, conditions and dates."""
    issues: list[str] = []
    warnings: list[str] = []
    invalid: set[int] = set()
    checked = 0
    if not isinstance(answer, str) or not answer.strip():
        return AnswerVerification(False, ("empty_answer",), (), 0, (), ())

    for sentence in _sentences(answer):
        citation_ids = [int(value) for value in _CITATION.findall(sentence)]
        for citation_id in citation_ids:
            if citation_id not in citation_passages:
                invalid.add(citation_id)
        if not _MATERIAL.search(sentence):
            continue
        checked += 1
        if not citation_ids:
            issues.append("material_claim_missing_citation")
            continue
        if any(citation_id not in citation_passages for citation_id in citation_ids):
            issues.append("material_claim_has_invalid_citation")
            continue

        cited = [
            passage
            for citation_id in dict.fromkeys(citation_ids)
            for passage in citation_passages[citation_id]
        ]
        high_impact = (
            contains_high_impact_claims(sentence)
            or bool(_HIGH_IMPACT_EXTRA.search(sentence))
        )
        allowed_classes = (
            {SourceClass.APPROVED_AUTHORITATIVE}
            if high_impact
            else {
                SourceClass.APPROVED_AUTHORITATIVE,
                SourceClass.RECOGNISED_INSTITUTIONAL,
            }
        )
        if any(item.source.source_class not in allowed_classes for item in cited):
            issues.append("cited_source_class_not_permitted_for_claim")
            continue
        if any(item.source.status is not SourceStatus.ACTIVE for item in cited):
            issues.append("cited_source_not_active")
            continue
        if expected_jurisdiction:
            jurisdiction_results = [
                jurisdiction_matches(expected_jurisdiction, item.source.jurisdiction)
                for item in cited
            ]
            if False in jurisdiction_results:
                issues.append("cited_source_jurisdiction_mismatch")
                continue
            if None in jurisdiction_results:
                warnings.append("cited_source_jurisdiction_metadata_unknown")
        if any(
            item.retrieved_at.tzinfo is None
            or item.retrieved_at.utcoffset() is None
            or item.source.last_fetched_at is None
            or item.source.last_fetched_at.tzinfo is None
            or item.source.last_fetched_at.utcoffset() is None
            for item in cited
        ):
            issues.append("cited_source_timestamp_missing")
            continue
        if not _claim_supported_by_passages(sentence, cited):
            issues.append("material_claim_not_supported_by_cited_passage")
            continue

        for item in cited:
            metadata = {}
            date_value = (
                item.publication_date
                or item.source.publication_date
                or item.source.effective_date
            )
            if date_value:
                metadata["datepublished"] = date_value
            temporal = verify_temporal_signals(
                item.text,
                fetched_at=item.retrieved_at,
                metadata=metadata,
            )
            if temporal.superseded or temporal.explicit_conflict_signal:
                issues.append("cited_source_contains_conflict_or_supersession_signal")
            elif any(
                reason in {
                    "document_date_is_in_the_future",
                    "document_date_exceeds_freshness_window",
                }
                for reason in temporal.reasons
            ):
                issues.append("cited_source_is_stale_or_future_dated")
            elif "no_explicit_publication_or_modified_date" in temporal.reasons:
                warnings.append("cited_source_publication_or_effective_date_not_recorded")

    conflicts = detect_evidence_conflicts(all_evidence or [])
    if conflicts:
        issues.append("conflicting_official_evidence")
    return AnswerVerification(
        accepted=not issues and not invalid,
        issues=tuple(dict.fromkeys(issues)),
        warnings=tuple(dict.fromkeys(warnings)),
        checked_claim_count=checked,
        invalid_citations=tuple(sorted(invalid)),
        conflicts=conflicts,
    )
