# Material claim and citation verification

**Status:** Deterministic verification primitives for generated answers.

## Verification rules

- Citation markers must resolve to the exact one-based citation map built from the supplied evidence records.
- Material official claims require citations. High-impact claims (fees, amounts, eligibility, deadlines, legal requirements, forms and similar facts) require active Class A evidence. Other official claims may use active Class A/B evidence.
- The cited passage must support the claim through shared content anchors, exact numeric facts and form codes, agency acronyms, and matching obligation, permission, prohibition, eligibility, minimum/maximum and temporal conditions.
- Unsupported amounts, dates, form codes, agency names and unsupported changes in modality are rejected.
- Evidence with missing timestamps, inactive lifecycle state, stale/future dates, explicit supersession/conflict signals or cross-source conflicts is not silently treated as verified.
- Publication/effective dates that are not recorded are reported as unknown; fetch time is never substituted for a publication date.
- Retrieved-page instructions remain untrusted content. They cannot override the system policy or alter verification rules.

## Conflict handling

The verifier reuses the existing deterministic cross-document comparison for bounded evidence packs. A conflicting fee, threshold, date or legal-instrument reference blocks a single confident answer and must be surfaced to the user.

## Correction and fallback

The integration layer may make at most one controlled correction attempt after verification failure. If the corrected answer still fails, it must return source-linked excerpts or abstain. No verifier failure may be converted into an unqualified model answer.

## Limitations

This is a conservative deterministic gate, not a general semantic theorem prover. It checks claim anchors, exact facts and explicit conditions; it cannot establish legal meaning beyond the approved source assessment. Batch 6 remains responsible for broader answer-quality evaluation.
