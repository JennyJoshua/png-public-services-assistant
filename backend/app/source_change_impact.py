"""Deterministic classification of source-content changes between refreshes.

This module identifies risk signals; it does not establish legal validity.
High-impact changes require successful mapped evidence verification before
they can pass the refresh assessment. Broad unexplained changes are held.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher


_HIGH_RISK = re.compile(
    r"\b(fee|fees|price|cost|charge|penalty|fine|eligib(?:le|ility)|"
    r"deadline|due date|effective date|commencement|threshold|"
    r"required document|supporting document|must submit|must provide|"
    r"application requirement|payment|lodgement|lodge at|valid for|"
    r"expires|expiry|visa condition|legal requirement|"
    r"address|contact number|phone number|email address|"
    r"responsible agency|administered by|transferred to)\b",
    re.IGNORECASE,
)
_LEGAL_REFERENCE = re.compile(
    r"\b[A-Z][A-Za-z0-9&'()-]*(?:\s+[A-Z][A-Za-z0-9&'()-]*){0,6}"
    r"\s+(?:Act|Regulation|Rules)\s+(?:19|20)\d{2}\b"
)
_NUMBER_OR_DATE = re.compile(
    r"(?:\bK\s*\d+(?:[.,]\d+)?\b|"
    r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|"
    r"\b20\d{2}\b|\b\d+(?:[.,]\d+)?\s*(?:days?|months?|years?)\b)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ChangeImpact:
    category: str
    changed_old_excerpt: str
    changed_new_excerpt: str
    changed_word_count: int
    change_ratio: float
    risk_signals: tuple[str, ...]
    requires_evidence_verification: bool
    requires_hold: bool


def _tokens(text: str) -> list[str]:
    # Ignore layout, punctuation and case so formatting-only changes are routine.
    return re.findall(r"[a-z0-9]+(?:['’][a-z0-9]+)?", text.casefold())


def classify_source_change(previous_text: str | None, current_text: str) -> ChangeImpact:
    """Classify a new fetch against the last accepted immutable version."""
    if previous_text is None or not previous_text.strip():
        return ChangeImpact("initial", "", current_text[:500], len(_tokens(current_text)),
                            1.0, ("no_previous_accepted_version",), False, False)

    old_tokens = _tokens(previous_text)
    new_tokens = _tokens(current_text)
    if old_tokens == new_tokens:
        return ChangeImpact("unchanged", "", "", 0, 0.0, (), False, False)

    matcher = SequenceMatcher(a=old_tokens, b=new_tokens, autojunk=False)
    old_changed: list[str] = []
    new_changed: list[str] = []
    old_context: list[str] = []
    new_context: list[str] = []
    changed_count = 0
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag != "equal":
            old_changed.extend(old_tokens[i1:i2])
            new_changed.extend(new_tokens[j1:j2])
            old_context.extend(old_tokens[max(0, i1 - 8):min(len(old_tokens), i2 + 8)])
            new_context.extend(new_tokens[max(0, j1 - 8):min(len(new_tokens), j2 + 8)])
            changed_count += max(i2 - i1, j2 - j1)

    old_excerpt = " ".join(old_changed)[:500]
    new_excerpt = " ".join(new_changed)[:500]
    changed_text = " ".join(old_context + new_context)
    signals: list[str] = []
    if _HIGH_RISK.search(changed_text):
        signals.append("high_impact_service_or_policy_term_changed")
    old_refs = set(_LEGAL_REFERENCE.findall(previous_text))
    new_refs = set(_LEGAL_REFERENCE.findall(current_text))
    if old_refs != new_refs:
        signals.append("legal_instrument_reference_changed")
    if _NUMBER_OR_DATE.search(changed_text):
        signals.append("numeric_amount_date_or_period_changed")

    total = max(len(old_tokens), len(new_tokens), 1)
    ratio = round(changed_count / total, 4)
    if signals:
        category = "significant"
        requires_evidence = True
        requires_hold = True
    elif changed_count > 40 or ratio > 0.20:
        category = "review"
        signals.append("substantive_change_without_recognised_risk_label")
        requires_evidence = True
        requires_hold = True
    else:
        category = "routine"
        requires_evidence = False
        requires_hold = False

    return ChangeImpact(
        category=category,
        changed_old_excerpt=old_excerpt,
        changed_new_excerpt=new_excerpt,
        changed_word_count=changed_count,
        change_ratio=ratio,
        risk_signals=tuple(signals),
        requires_evidence_verification=requires_evidence,
        requires_hold=requires_hold,
    )
