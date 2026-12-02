# Batch 6 — Automated release evaluation and readiness baseline

**Assessment date:** 2 December 2026  
**Scope:** Simplified Hybrid RAG v1.1, Papua New Guinea public services  
**Evaluation mode:** deterministic regression; no external search or paid service  
**Release decision:** not approved; production deployment remains a separate owner gate

## What is now evaluated automatically

The machine-readable suite is `backend/evaluation/release_readiness_cases.json`. It defines 28 representative safety and retrieval scenarios and maps each case to one or more existing regression tests. A manifest test validates that every mapped test exists, all required risk areas are represented, and the suite remains within the configured PNG scope. The normal backend CI run executes the mapped tests as part of the full pytest suite.

Coverage includes:
- active Class A evidence and routine Class B evidence; Class C, pending and inactive-source exclusions
- citation identity, unsupported amounts, eligibility conditions and must/may distinctions
- prompt injection, stale evidence, unknown dates, cross-source conflicts
- PNG/national-to-provincial jurisdiction handling and out-of-scope countries
- ambiguous follow-ups, compound/partial questions and bounded retrieval retries
- one correction attempt and source-linked extractive fallback
- provider timeout/HTTP failure handling, privacy-safe logging and metrics
- SSRF/private-address and redirect protections, API request-size limits

The manifest is a reproducible test inventory, not a human-labelled factual benchmark. The tests use controlled fixtures and mocks; they do not assert that a live government page is currently correct.

## CI evidence

PR #94 was merged to main at `b60eb1c59cc9db4f2f923e8744061ebe8b4be404`.
- Backend: **346 passed, 5 warnings**
- Frontend: dependency installation, typecheck, lint and production build passed
- Run: https://github.com/JennyJoshua/png-public-services-assistant/actions/runs/46786751151

Documentation PR #95's CI run #279 passed. README PR #96's CI run #280 also passed:
https://github.com/JennyJoshua/png-public-services-assistant/actions/runs/46788339356

These are repository CI results, not live Render performance measurements. PR #97 proposes the readiness-correctness fix; its CI run #281 passed **348 backend tests, 5 warnings**, and frontend checks. The PR remains open and unmerged, so the fix is not yet part of main or production.

## Source coverage and current database state

A read-only inspection of the connected Supabase project on 2 December 2026 found **18 registered exact-URL sources across nine institutions, with zero active sources and zero accepted versions**:
- Customs 1; DICT 1; Education 2; ICA 4; IPA 2; IRC 3; PNGCIR 2; RPNGC 2; RTA 1.
- Registry status: 18 `pending_review`, 0 `active`, 0 `broken`, 0 `superseded`.
- Source class: all 18 `unverified_unsafe`.
- Active-version pointers: 0 of 18.
- `private.source_versions`: 0 rows.
- `private.source_refresh_runs`: 0 rows.

This is an inventory of configured URLs, not a claim of nine fully covered agencies or complete PNG public-service coverage. Several sources require successor-authority checks, current canonical URL validation, date/currentness verification, controlling-instrument checks, or corroboration. In particular, the four ICA entries are legacy sources and are not accepted as current passport/visa authority without verification.

### Why the automated refresh has not populated the registry

The scheduled workflow `.github/workflows/automated-source-registry-refresh.yml` has recorded scheduled runs, but its latest inspected run on 1 December completed with the database-dependent steps skipped. The job log explicitly states that repository secret `SUPABASE_DATABASE_URL` is not configured. The workflow currently exits successfully after that safe skip, which can make a skipped refresh look like a successful refresh unless the job steps/logs are inspected.

The five Supabase schema migrations, including the initial pending-source seed, are present. The database schema is therefore installed, but no refresh run has fetched, assessed or persisted any source versions. No source was activated by this assessment.

The repository Actions secret `SUPABASE_DATABASE_URL` is required for the scheduled refresh workflow. The Render API service separately needs its own correctly configured `SUPABASE_DATABASE_URL` environment variable if the deployed API is to use database mode. These are separate configuration locations; neither secret value should be placed in an issue, PR, source file or chat.

### Retrieval implications

Main-branch retrieval now filters pages through the active-status and source-class eligibility contract. Pending, broken, superseded and unclassified sources are excluded from answer evidence. In-memory seed records also default to `pending_review`, so merely fetching/cacheing their content does not make them eligible.

A readiness gap was identified: memory-mode `/api/v1/ready` counted cached usable text rather than answer-eligible evidence. PR #97 proposes changing that endpoint to use the same eligibility filter as retrieval and adding regression tests. Until PR #97 passes CI and is merged, do not treat memory-mode readiness as proof that eligible evidence is available.

Detailed inventory and next actions: [SOURCE_COVERAGE_BASELINE_2026-12-02.md](SOURCE_COVERAGE_BASELINE_2026-12-02.md).

## Outstanding release evidence and limitations

1. **Production runtime:** Render metrics queried for 2 November–2 December returned no HTTP request-count, HTTP latency, CPU or instance-count samples for either service. Only sparse historical memory samples were returned, on 13 and 17 November; these do not support current capacity, p50/p95 latency, cold-start, resource or sustained-availability claims. The application's own aggregate metrics are in-memory and reset on restart.
2. **Source coverage/currentness:** the live Supabase registry has 18 pending sources and no accepted versions. The scheduled refresh is blocked by the missing GitHub Actions secret. No current source-content coverage or source freshness can be claimed from the database.
3. **Search-provider decision:** no third-party search provider is approved for production. The service remains in governed approved-source-only mode; the historic Tavily review is a desk assessment and synthetic evaluation, not a live authenticated PNG/Pacific quality test or production integration approval.
4. **Semantic correctness:** automated regression verifies policy and evidence contracts, not every possible paraphrase or real-world interpretation. There is no independent human/domain-expert scorecard. This limitation is explicit because the owner requested no answer-by-answer manual review.
5. **Live deployment drift:** read-only Render inspection confirms both production services are on `main`, free plan, Singapore region, auto-deploy disabled and with no health-check path configured. Both are currently live on commit `b323ce3b73b279c6b95afa7385bad594447060df`, deployed 17 November 2026 (PR #52 baseline), while GitHub main is `b60eb1c59cc9db4f2f923e8744061ebe8b4be404`. Later source-governance, retrieval-planning, evidence-verification, reliability and monitoring changes are not deployed. The API exposes `/api/v1/ready`, but Render is not configured to use it. Direct endpoint checks from this review environment were unavailable. No Render setting or deployment was changed.
6. **Rollback:** the currently live API deployment is Render deploy `dep-dbtu8rrm8hqs73dir0m0` for commit `b323ce3b73b279c6b95afa7385bad594447060df`. The immediately preceding successful deployment in history is `dep-dbtt5joae00c73dln6s0` for commit `4523029e41da05701d1fd4f169aba10e7184449f`. Render history confirms both builds/deploys succeeded, but no rollback event or tested rollback procedure was found. Preserve the current live commit/deploy as the intended rollback target for a future approved release; a rollback has not been rehearsed or verified.

## Required next steps before a release decision

1. Owner adds the repository Actions secret `SUPABASE_DATABASE_URL` directly in GitHub Settings → Secrets and variables → Actions. Do not send the value through chat or commit it.
2. Confirm the Render API service has its own correct database connection setting before any deployment; do not assume the GitHub Actions secret configures Render.
3. Run the scheduled source refresh only after the secret is configured. Review per-source outcomes, then resolve URL, authority, freshness, controlling-instrument and corroboration gaps. Do not bulk-activate records.
4. Merge the readiness correction only after its CI passes and normal review/merge requirements are met.
5. Prepare a coordinated release candidate, owner-authorised deployment, post-deploy health/readiness and chat smoke tests, metrics observation, and a documented rollback rehearsal. Keep auto-deploy disabled.
6. Obtain explicit owner release approval before production deployment.

## Release gate

Batch 6 can establish repeatable code-level evidence, but it cannot independently approve production. Do not enable paid services, a new search provider, automatic source promotion, or production deployment as part of this readiness work.

**Current conclusion:** automated code-level evaluation is established, but the release is **not ready**. The source refresh is disconnected from Supabase, no source versions are active, main is not deployed, current production performance is not measurable from available metrics, the memory-readiness correction is pending, and rollback has not been tested. Production release remains subject to explicit owner approval.
