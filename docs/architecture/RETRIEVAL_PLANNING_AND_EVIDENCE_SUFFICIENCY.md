# Retrieval planning and evidence sufficiency

**Status:** Deterministic planning and evidence-gate primitives; provider-neutral and bounded.

## Planning contract

- Accept only non-empty text up to 1,200 characters.
- Resolve explicit follow-ups only from the immediately available prior user question; otherwise flag missing context and request clarification.
- Split explicit independent clauses into at most three subquestions. A larger compound request is flagged for clarification rather than silently truncated.
- Use Papua New Guinea as the configured project jurisdiction when none is stated; retain an explicitly named PNG province and reject explicitly named non-PNG jurisdictions as out of scope.
- Identify high-impact requests (fees, amounts, eligibility, deadlines, legal instruments, required forms/documents) for stricter evidence requirements.
- Permit at most one additional retrieval pass, with no more than three bounded reformulated/subquestion queries.

## Evidence sufficiency

A subquestion is covered only when a direct retrieved passage comes from an active source with a timezone-aware retrieval/fetch timestamp and an evidence class appropriate to the claim:
- Routine public-service information: active Class A or B.
- High-impact claims: active Class A only.
- Class C is supplementary context and cannot establish official service requirements.
- When a user explicitly names a jurisdiction, known mismatched source jurisdiction is excluded. Unknown source jurisdiction remains unknown and is reported; it is never inferred from a domain name.
- Class D, pending, broken, superseded, unclassified or timestamp-incomplete sources are insufficient.

The gate uses explicit lifecycle and source-class rules rather than a guessed probability threshold. The source activation process remains responsible for currentness, controlling-instrument verification and conflict checks. This gate does not independently decide legal correctness.

Compound questions are sufficient only when each subquestion has eligible direct evidence. Partial coverage is reported separately; missing parts must not be invented. Evidence from a second pass is merged by stable evidence ID.

## Resource and safety limits

- One initial retrieval pass and at most one additional pass.
- At most three subquestions/additional queries.
- No provider call, model call, source mutation, source promotion or unbounded loop in this module.
- Existing page, passage, evidence-character, history and model-token limits remain in force.
- No topic-specific agency or service branches.
