"""Bounded, provider-neutral question planning and evidence sufficiency rules."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import timezone
from typing import Mapping, Sequence

from app.retrieval_contracts import EvidencePassage, SourceClass, SourceStatus
from app.retrieval_terms import query_tokens
from app.jurisdiction import jurisdiction_matches

MAX_QUESTION_CHARS = 1200
MAX_SUBQUESTIONS = 3
MAX_ADDITIONAL_PASSES = 1
DEFAULT_JURISDICTION = "Papua New Guinea"

_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "could",
    "do", "does", "for", "from", "how", "i", "in", "is", "it", "me",
    "my", "of", "on", "or", "please", "the", "to", "what", "when",
    "where", "which", "who", "with", "would", "you", "your",
}
_HIGH_IMPACT = re.compile(
    r"\b(fee|fees|cost|price|amount|eligibility|eligible|deadline|due date|"
    r"effective date|commencement|law|legal|act|regulation|penalty|fine|"
    r"threshold|required document|requirements|must submit|application form|"
    r"form number|payment|lodgement|expires|expiry)\b",
    re.IGNORECASE,
)
_FOLLOW_UP_START = re.compile(
    r"^(?:and\s+)?(?:what about|how about|what if|then|also|does that|"
    r"can i do that|where do i do that|how do i do that)\b",
    re.IGNORECASE,
)
_UNRESOLVED_REFERENCE = re.compile(
    r"\b(it|that|this|they|them|those|these|there)\b", re.IGNORECASE
)
_QUESTION_LEADS = (
    "how ", "what ", "where ", "when ", "who ", "which ",
    "can ", "could ", "do ", "does ", "is ", "are ", "should ", "must ",
)
_GENERIC_EXPANSIONS = {
    "apply": ("application",),
    "application": ("apply",),
    "register": ("registration",),
    "registration": ("register",),
    "renew": ("renewal",),
    "renewal": ("renew",),
    "fee": ("fees", "cost"),
    "fees": ("fee", "cost"),
    "cost": ("fee", "charges"),
    "documents": ("requirements", "forms"),
    "document": ("requirements", "form"),
    "requirements": ("documents", "forms"),
    "deadline": ("due date", "time limit"),
    "where": ("office", "contact"),
}


def _normalise(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _content_terms(value: str) -> set[str]:
    return query_tokens(value)


def _split_compound_question(value: str) -> tuple[list[str], bool]:
    """Split explicit independent clauses; do not split ordinary noun lists."""
    clauses = [_normalise(part) for part in re.split(r"[;?]+", value) if _normalise(part)]
    expanded: list[str] = []
    for clause in clauses:
        parts = re.split(
            r"\s+(?:and also|as well as)\s+|\s+and\s+(?=(?:how|what|where|when|who|which|can|could|do|does|is|are|should|must)\s)",
            clause,
            flags=re.IGNORECASE,
        )
        if len(parts) == 1 and " and " in clause.lower():
            candidate_parts = re.split(r"\s+and\s+", clause, maxsplit=1, flags=re.IGNORECASE)
            if len(candidate_parts) == 2 and all(len(_content_terms(part)) >= 3 for part in candidate_parts):
                parts = candidate_parts
        expanded.extend(_normalise(part) for part in parts if _normalise(part))
    too_many = len(expanded) > MAX_SUBQUESTIONS
    return expanded[:MAX_SUBQUESTIONS], too_many


def _expand_query(value: str) -> str:
    terms = _content_terms(value)
    additions: list[str] = []
    for term in sorted(terms):
        additions.extend(_GENERIC_EXPANSIONS.get(term, ()))
    if not additions:
        return value
    return _normalise(f"{value} {' '.join(dict.fromkeys(additions))}")


def _jurisdiction(value: str) -> str | None:
    lowered = value.lower()
    for phrase, label in (
        ("gulf province", "Gulf Province, Papua New Guinea"),
        ("papua new guinea", "Papua New Guinea"),
        ("png", "Papua New Guinea"),
        ("fiji", "Fiji"),
        ("solomon islands", "Solomon Islands"),
        ("vanuatu", "Vanuatu"),
        ("australia", "Australia"),
        ("new zealand", "New Zealand"),
        ("indonesia", "Indonesia"),
        ("philippines", "Philippines"),
        ("singapore", "Singapore"),
        ("samoa", "Samoa"),
        ("tonga", "Tonga"),
        ("nauru", "Nauru"),
        ("kiribati", "Kiribati"),
        ("tuvalu", "Tuvalu"),
        ("palau", "Palau"),
        ("micronesia", "Micronesia"),
        ("timor-leste", "Timor-Leste"),
    ):
        if re.search(rf"\b{re.escape(phrase)}\b", lowered):
            return label
    return None


@dataclass(frozen=True)
class QuestionPlan:
    original_question: str
    retrieval_query: str
    jurisdiction: str | None
    subquestions: tuple[str, ...]
    additional_queries: tuple[str, ...]
    high_impact: bool
    high_impact_subquestions: tuple[str, ...] = ()
    jurisdiction_explicit: bool = False
    ambiguity_flags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.original_question.strip() or len(self.original_question) > MAX_QUESTION_CHARS:
            raise ValueError("original_question must be non-empty and within the request limit.")
        if not self.retrieval_query.strip() or len(self.retrieval_query) > MAX_QUESTION_CHARS * 2:
            raise ValueError("retrieval_query must be non-empty and bounded.")
        if not 1 <= len(self.subquestions) <= MAX_SUBQUESTIONS:
            raise ValueError("QuestionPlan must contain one to three subquestions.")
        if any(not item.strip() or len(item) > MAX_QUESTION_CHARS for item in self.subquestions):
            raise ValueError("Every subquestion must be non-empty and bounded.")
        if len(self.additional_queries) > MAX_SUBQUESTIONS:
            raise ValueError("QuestionPlan exceeds the bounded additional-query limit.")
        if any(not item.strip() or len(item) > MAX_QUESTION_CHARS * 2 for item in self.additional_queries):
            raise ValueError("Additional queries must be non-empty and bounded.")
        if len(set(self.subquestions)) != len(self.subquestions):
            raise ValueError("QuestionPlan subquestions must be unique.")
        if not set(self.high_impact_subquestions).issubset(set(self.subquestions)):
            raise ValueError("High-impact subquestions must belong to the plan.")
        if self.jurisdiction_explicit and not self.jurisdiction:
            raise ValueError("An explicit jurisdiction must be present.")


@dataclass(frozen=True)
class EvidenceSufficiency:
    status: str
    covered_subquestions: tuple[str, ...]
    missing_subquestions: tuple[str, ...]
    eligible_evidence: tuple[EvidencePassage, ...]
    reason_codes: tuple[str, ...]
    warning_codes: tuple[str, ...] = ()


def build_question_plan(
    question: str,
    history: Sequence[dict] | None = None,
) -> QuestionPlan:
    """Build a deterministic plan; no LLM, provider call or unbounded loop is used."""
    if not isinstance(question, str):
        raise ValueError("Question must be text.")
    original = _normalise(question)
    if not original:
        raise ValueError("Question must not be empty.")
    if len(original) > MAX_QUESTION_CHARS:
        raise ValueError("Question exceeds the configured request limit.")

    previous_user = next(
        (
            _normalise(str(item.get("content", "")))[:MAX_QUESTION_CHARS]
            for item in reversed(list(history or []))
            if isinstance(item, dict)
            and item.get("role") == "user"
            and _normalise(str(item.get("content", "")))
        ),
        "",
    )
    follow_up = bool(_FOLLOW_UP_START.search(original))
    retrieval_query = _normalise(f"{previous_user} {original}") if follow_up and previous_user else original
    if follow_up and previous_user:
        # Keep prior context attached to the current follow-up as one retrieval
        # target; do not mistake the previous turn for another requested answer.
        clauses, too_many = [retrieval_query], False
    else:
        clauses, too_many = _split_compound_question(retrieval_query)
    if not clauses:
        clauses = [retrieval_query]

    flags: list[str] = []
    if follow_up and not previous_user:
        flags.append("follow_up_context_missing")
    if _UNRESOLVED_REFERENCE.search(original) and not previous_user and follow_up:
        flags.append("unresolved_reference")
    if len(_content_terms(retrieval_query)) == 0:
        flags.append("insufficient_question_context")
    if too_many:
        flags.append("too_many_subquestions")

    explicit_jurisdiction = _jurisdiction(retrieval_query)
    jurisdiction = explicit_jurisdiction or DEFAULT_JURISDICTION
    if explicit_jurisdiction and explicit_jurisdiction not in {
        "Papua New Guinea", "Gulf Province, Papua New Guinea"
    }:
        flags.append("unsupported_jurisdiction")

    if len(clauses) > 1:
        # One retry query per independent subquestion, including unchanged
        # clauses; this preserves positional mapping during the single retry pass.
        additional = tuple(_expand_query(clause) for clause in clauses)
    else:
        expanded = _expand_query(clauses[0])
        additional = (expanded,) if expanded != clauses[0] else ()
    high_impact_subquestions = tuple(
        clause for clause in clauses if _HIGH_IMPACT.search(clause)
    )
    return QuestionPlan(
        original_question=original,
        retrieval_query=retrieval_query,
        jurisdiction=jurisdiction,
        subquestions=tuple(clauses),
        additional_queries=additional[:MAX_SUBQUESTIONS],
        high_impact=bool(_HIGH_IMPACT.search(retrieval_query)),
        high_impact_subquestions=high_impact_subquestions,
        jurisdiction_explicit=explicit_jurisdiction is not None,
        ambiguity_flags=tuple(dict.fromkeys(flags)),
    )


def merge_evidence_by_subquestion(
    *groups: Mapping[str, Sequence[EvidencePassage]],
) -> dict[str, tuple[EvidencePassage, ...]]:
    """Merge retrieval passes and deduplicate by stable evidence ID."""
    merged: dict[str, dict[str, EvidencePassage]] = {}
    for group in groups:
        for question, passages in group.items():
            bucket = merged.setdefault(question, {})
            for passage in passages:
                if not isinstance(passage, EvidencePassage):
                    raise TypeError("Only validated EvidencePassage records may be merged.")
                bucket.setdefault(passage.evidence_id, passage)
    return {question: tuple(items.values()) for question, items in merged.items()}


def assess_evidence_sufficiency(
    plan: QuestionPlan,
    evidence_by_subquestion: Mapping[str, Sequence[EvidencePassage]],
) -> EvidenceSufficiency:
    """Require direct passages from active, suitably classified sources.

    The source activation gate is responsible for date/currentness and conflict
    verification. This gate independently requires a real retrieval timestamp,
    an active source and an evidence class suitable for the claim's impact.
    Class C remains supplementary and cannot satisfy an official service claim.
    """
    covered: list[str] = []
    missing: list[str] = []
    eligible: dict[str, EvidencePassage] = {}
    reasons: list[str] = []
    warnings: list[str] = []

    if plan.ambiguity_flags:
        return EvidenceSufficiency(
            "insufficient", (), plan.subquestions, (),
            tuple(f"question_{flag}" for flag in plan.ambiguity_flags),
            (),
        )

    for subquestion in plan.subquestions:
        terms = _content_terms(subquestion)
        candidates = evidence_by_subquestion.get(subquestion, ())
        direct = [
            item for item in candidates
            if terms.intersection(_content_terms(item.text))
        ]
        usable: list[EvidencePassage] = []
        for item in direct:
            source = item.source
            if source.status is not SourceStatus.ACTIVE:
                reasons.append("source_not_active")
                continue
            if plan.jurisdiction_explicit:
                jurisdiction_result = jurisdiction_matches(plan.jurisdiction or "", source.jurisdiction)
                if jurisdiction_result is None:
                    warnings.append("source_jurisdiction_metadata_unknown")
                elif not jurisdiction_result:
                    reasons.append("source_jurisdiction_mismatch")
                    continue
            if item.retrieved_at.tzinfo is None or item.retrieved_at.utcoffset() is None:
                reasons.append("retrieval_timestamp_missing")
                continue
            if (
                source.last_fetched_at is None
                or source.last_fetched_at.tzinfo is None
                or source.last_fetched_at.utcoffset() is None
            ):
                reasons.append("source_freshness_timestamp_missing")
                continue
            subquestion_is_high_impact = (
                subquestion in plan.high_impact_subquestions
                if plan.high_impact_subquestions
                else plan.high_impact
            )
            if subquestion_is_high_impact:
                allowed = source.source_class is SourceClass.APPROVED_AUTHORITATIVE
            else:
                allowed = source.source_class in {
                    SourceClass.APPROVED_AUTHORITATIVE,
                    SourceClass.RECOGNISED_INSTITUTIONAL,
                }
            if not allowed:
                reasons.append("source_authority_insufficient")
                continue
            usable.append(item)
            eligible.setdefault(item.evidence_id, item)

        if usable:
            covered.append(subquestion)
        else:
            missing.append(subquestion)
            if not direct:
                reasons.append("no_direct_passage")
            elif not any(item.source.source_class is SourceClass.APPROVED_AUTHORITATIVE for item in direct):
                reasons.append("supplementary_or_unclassified_evidence_only")

    if not missing:
        status = "sufficient"
    elif covered:
        status = "partial"
    else:
        status = "insufficient"
    return EvidenceSufficiency(
        status=status,
        covered_subquestions=tuple(covered),
        missing_subquestions=tuple(missing),
        eligible_evidence=tuple(eligible.values()),
        reason_codes=tuple(dict.fromkeys(reasons)),
        warning_codes=tuple(dict.fromkeys(warnings)),
    )
