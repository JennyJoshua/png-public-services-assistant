# Automated Source Refresh Runner

## Schedule

`.github/workflows/automated-source-registry-refresh.yml` runs daily at 03:00 Papua New Guinea time (17:00 UTC) and can also be started manually from GitHub Actions.

The workflow requires the repository secret `SUPABASE_DATABASE_URL`. If it is absent, the job records a notice and safely skips the database operation.

## What the runner does

1. Reads due source records from the private Supabase registry, limited to the exact URLs in `backend/sources.txt`.
2. Fetches at most three sources concurrently using the existing bounded page fetcher.
3. Computes and checks the SHA-256 hash of extracted text.
4. Runs the deterministic source-assessment engine.
5. Stores new content as a separate immutable version; it never overwrites a previous version.
6. Records the assessment decision, hard-gate results, refresh outcome, and retryable exception.
7. Preserves the active-version pointer when a candidate is held, excluded, or fails to fetch.
8. Retries due sources on the next scheduled run.

The run records a GitHub Actions run ID and URL for traceability. The workflow uses read-only GitHub repository permissions; its only write target is the private Supabase database through the server-side PostgreSQL connection.

## Deliberately conservative activation gates

This first runner does **not** claim that fetching an official-looking page proves it is current or conflict-free.

The verification layer now adds deterministic temporal checks:

- extracts explicit publication/issue and modified dates from page text, HTML metadata, and HTTP Last-Modified headers;
- checks whether the most recent explicit date is within a conservative five-year freshness window;
- flags future-dated content;
- detects explicit supersession, withdrawal, repeal, revocation, draft, and amendment/conflict markers; and
- records the evidence and reasons in the immutable assessment audit input.

A recent date is only a freshness signal. It does not prove that an Act, regulation, fee schedule, or policy remains legally in force.

The cross-document verifier accepts only HTTPS comparator documents on the exact configured authority hosts. It records the exact comparator URLs, detects explicit supersession/conflict markers, compares repeated labelled numeric values (for example, a stated fee or age threshold), and detects different years cited for the same named Act, Regulation, or Rules. An empty comparator set is never reported as a completed conflict check.

An initial exact-URL verification plan is now configured for RTA driver licensing. It fetches the official Road Traffic Rules – Licensing of Drivers 2017 PDF and the RTA fee schedule page. This is intentionally a conservative pilot, not a general instrument map for every agency. The RTA Rules PDF contains references to the Road Traffic (Fees and Charges) Regulation 2015, while the RTA's published fee schedule identifies the 2017 Regulation. The verifier records this legal-reference-year mismatch as an unresolved conflict and holds the source. The RTA source also remains held unless its own currentness gate passes.

The runner does **not yet fetch controlling/corroborating instruments**. Therefore it continues to set `conflict_check_completed = false` and `controlling_instrument_verified = false`. Class A sources remain held even when their page dates pass. Class C material is additionally blocked from activation if it contains high-impact claims; it is intended for context only. No source is promoted merely because a temporal signal passes.

This is deliberate: the next integration stage must add an exact, reviewed instrument map per authority/topic, safely fetch those instruments, and feed their actual content into the cross-document verifier before the runner can set the conflict gate to complete.

No human approval is required for routine refresh runs. The next implementation stage is the automated verification layer that can establish currentness, detect supersession/conflicts, and verify high-impact requirements against controlling official instruments and corroborating competent sources.

## Failure and rollback behaviour

- Fetch failure: keep the previous active version, record an exception, retry later.
- Assessment hold: retain the candidate as held, keep the previous active version, retry later.
- Assessment exclusion: reject the candidate; do not replace an existing active version.
- Successful activation (only when all required gates eventually pass): accept the new immutable version and move the active pointer in the same database transaction.
- Database failure: the run fails; live retrieval independently fails closed and does not fall back to memory.

## Required secret setup

Add a server-side Supabase PostgreSQL **Session pooler** URI as the GitHub Actions repository secret `SUPABASE_DATABASE_URL`. Use the same secret name for the Render backend when database-backed live retrieval is enabled. Never place the URI in source files, workflow YAML, logs, or frontend variables.

See [Supabase Runtime Connection](SUPABASE_RUNTIME_CONNECTION.md) for the connection details and secret-handling rules.

## Current operational boundary

The workflow and runner are code-only until the repository secret is configured. The runner has not been executed against production data, no source has been activated by this batch, and no Render deployment has been performed.


## Automated source-change impact classification

Every fetched candidate is compared with the extracted text of its last accepted
immutable version. The comparison is deterministic and recorded in the immutable
assessment input, including bounded old/new changed excerpts, changed-word count,
change ratio, category, and risk signals.

- **Unchanged:** normalized text is identical.
- **Routine:** only a small, low-risk wording or presentation change is detected;
  the normal source-assessment gates still apply.
- **Significant:** changed text includes service/policy risk terms, numeric
  amounts, policy-linked dates/periods, or changed legal-instrument references. It is held
  unless the exact mapped controlling-document and conflict checks pass.
- **Review:** a broad substantive change without a recognised risk label is
  held conservatively rather than assumed harmless.
- **Initial:** no prior accepted version exists; ordinary initial assessment
  gates apply.

Risk terms are checked in a small context window around changed words. A generic page-maintenance timestamp by itself is not treated as a policy change, while dates near deadlines/effective-date language remain high risk. This ensures a
changed value or required-document name is detected even when its surrounding
label remains unchanged. The classifier is a risk signal, not a semantic or
legal judgement. It does not approve sources, assign evidence classes, alter
live RAG retrieval, or replace controlling-instrument verification. Routine
changes still need to pass every existing source-assessment hard gate.

The comparison uses only the prior accepted version, not a held/rejected
candidate, so repeated refreshes cannot silently redefine the baseline.


## Automated exception reporting

Each scheduled or manually dispatched run writes a concise GitHub Actions job summary with totals for due, fetched, activated, unchanged, held, excluded, and failed sources. Exceptions are listed by configured source key, outcome, change-impact category, and bounded reason codes. HTTP status is included when available. The report excludes fetched page text, excerpts, raw URLs, and raw fetch error messages; detailed evidence remains in private audit records. Routine outcomes are counted but do not create a human-review task. Exceptions remain retryable under the existing refresh policy. Reporting does not approve or activate sources.


## Automated exception recovery

Fetch failures are classified deterministically. Temporary network errors and
HTTP 408/425/429/5xx responses receive exponential retry delays of 1, 2, 4,
then 7 days (capped). Repeated failures escalate to critical severity after
five attempts but remain automatically retryable.

Persistent HTTP 4xx responses (except 408/425/429), unsupported content, and
unusable extracted content are not retried daily. They remain visible as open
critical exceptions and receive a low-frequency automatic recheck after 30 days.
This is periodic revalidation, not permanent suppression.

When a later fetch succeeds, its fetch-failure exception is resolved immediately,
even if the new content is still held by source assessment. Assessment exceptions
remain independent and are only resolved by the existing successful activation
or unchanged-accepted-version path. Existing activation hard gates are unchanged.
This batch requires no schema migration and does not change live RAG retrieval.


## Automated source freshness and expiry monitoring

The daily source-registry workflow now runs a separate read-only freshness monitor
after the refresh step. It reports:

- refresh schedules that are overdue or due within six hours;
- explicit publication/effective/modified dates approaching the existing
  five-year temporal-verification window (within 90 days);
- explicit evidence dates beyond that five-year window;
- active versions with missing or future fetch timestamps;
- active sources with missing explicit document dates that need revalidation;
  and
- registered sources that are not currently active.

The monitor reads the registry and immutable active-version metadata only. It
does not write to Supabase, change source status, create approval decisions,
move active-version pointers, or change live evidence retrieval. The five-year
window is reused from `verify_temporal_signals`; it is a conservative freshness
signal, not proof of legal validity. A missing date is reported as unknown,
not silently treated as current or expired.

The GitHub Actions summary contains source keys, status codes, counts, and
explicit evidence dates only. It does not publish page text, raw URLs, or
database diagnostics. No schema migration or new secret is required.


## Automated governance exception recovery

Sources with held or excluded assessment outcomes remain eligible for the normal
scheduled re-fetch/reassessment cycle. Every retry runs the same deterministic
authority, exact-host, scope, temporal, controlling-instrument, corroboration,
conflict, supersession, and content-change gates; retries do not relax any gate.
When a later assessment passes, the accepted version is activated (or the
unchanged active version is recorded as revalidated) and the source's open
assessment/fetch exceptions are resolved. The refresh report counts how many
previously open/retrying exceptions were resolved in that run.

An unchanged content hash is not itself evidence that reassessment passed.
If a fresh assessment returns HOLD or EXCLUDE for content that is already the
active version, the runner now records the failed governance outcome and keeps
the exception open rather than labelling the result unchanged or clearing it.
The existing accepted version pointer and retrieval behaviour are preserved in
this batch; changing live retrieval eligibility is a separate, explicitly
controlled change. No approval gate is bypassed and no schema migration is
required.


## Automated source-governance intelligence

The daily workflow runs a separate read-only trend monitor across refresh runs, per-source outcomes, exceptions, and assessment decisions. It reports recurring failures, repeated holds/exclusions, repeated conflict decisions, recovered exceptions, sources with multiple open exceptions, and exceptions unresolved for at least seven days. It analyses the most recent 90 days, with bounded samples of up to 5,000 records per stream. The report contains source keys, controlled categories, counts, and ages only; it excludes page text, raw URLs, raw exception details, and database diagnostics. Recurrence and ageing thresholds are diagnostic signals only. The monitor does not alter approvals, source status, retry schedules, exception state, active-version pointers, or live retrieval. No schema migration or new secret is required.


## Automated source-governance risk prioritisation

The existing daily read-only governance monitor now ranks sources for
investigation using a transparent deterministic score. Signals include open
exception count and maximum severity, age of the oldest open exception,
maximum retry attempts, recurring fetch/processing failures, repeated holds or
exclusions, repeated conflict-related decisions, registry source class, and
whether the registry source is active.

The score bands are: high (70+), elevated (40–69), watch (15–39), and low
(0–14). Weights are explicit in `prioritise_source_risks` and covered by
threshold and ordering tests. Source class and active status are exposure
proxies only; they do not establish public-service criticality, legal validity,
or factual correctness. A high score is a diagnostic investigation priority,
not an approval or deactivation instruction.

The monitor reads existing private tables and emits at most 25 ranked sources
in the Actions summary. It creates no new records, schema, secrets, approval
tasks, or state changes. Existing source gates, retry behaviour, active-version
pointers, and live retrieval are unchanged.


## Automated source-risk remediation guidance

The daily read-only governance report now translates open exception categories and
controlled failure reason codes into deterministic next-step recommendations.
Transient fetch failures are directed to the existing scheduled retry; persistent
HTTP/content failures remain open for the existing monthly recheck. Assessment
holds and exclusions remain blocked and are reassessed only through the existing
source-assessment gates. Conflict-related holds explicitly remain blocked until
official-document evidence resolves the conflict.

These are recommendations, not new remediation jobs. The monitor does not execute
retries, change retry dates, resolve exceptions, approve sources, change source
status, alter active-version pointers, or change live retrieval. Risk scores only
order diagnostic attention. No schema migration, new secret, or Render deployment
is required.


## Governance monitoring reliability and data-integrity checks

The daily governance intelligence query now returns a matching-row count alongside each bounded 5,000-row sample. Its report compares sampled and matching counts, flags truncated streams, missing required metadata, invalid timestamps, and inconsistent exception lifecycle fields or attempt counts. The report marks integrity as degraded when any such condition is found, so an incomplete sample cannot be mistaken for a complete governance picture.

The monitor remains read-only. It does not repair records, change source status, resolve exceptions, approve sources, alter retry schedules, or change retrieval. A database/query failure still fails the monitoring job rather than publishing a false healthy report. The checks are deterministic and covered by unit tests.


## Consolidated monitoring alerts and failure visibility

The daily workflow publishes one consolidated health section after the refresh,
freshness and governance monitors. It distinguishes healthy, warning, failed
and incomplete outcomes. Warnings are raised for partial source refreshes,
freshness flags, degraded governance-data integrity, and high/elevated risk
priorities. Failed or skipped required monitors, missing required outputs, or
an unconfigured database secret produce failed/incomplete outcomes rather than
a false healthy report.

Source holds, exclusions, fetch failures, freshness flags and risk priorities
are operational warnings; they do not by themselves fail the workflow or
change source approval. An execution failure or incomplete monitoring result
does fail the workflow. Each monitor exports only scalar status/count outputs.
The consolidated report contains no raw URLs, page content, credentials, or
database diagnostics. The final summary step runs even when an earlier monitor
fails. No external notification service, new secret, database migration,
source-state mutation, or live retrieval change is introduced.
