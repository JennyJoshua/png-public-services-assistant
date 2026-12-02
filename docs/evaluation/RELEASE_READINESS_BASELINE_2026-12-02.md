# Batch 6 — Automated release evaluation and readiness baseline

**Assessment date:** 2 December 2026  
**Scope:** Simplified Hybrid RAG v1.1, Papua New Guinea public services  
**Evaluation mode:** deterministic regression; no external search or paid service  
**Release decision:** not yet approved; production deployment remains a separate owner gate

## What is now evaluated automatically

The machine-readable suite is \`backend/evaluation/release_readiness_cases.json\`. It defines 28 representative safety and retrieval scenarios and maps each case to one or more existing regression tests. A manifest test validates that every mapped test exists, all required risk areas are represented, and the suite remains within the configured PNG scope. The normal backend CI run executes the mapped tests as part of the full pytest suite.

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

## Existing CI baseline before this batch

Latest successful main-branch CI observed before this batch:
- Commit: \`b785bd2b59736db3df20377b3b5c5300c3e30246\`
- Backend: **344 passed, 5 warnings**
- Frontend: typecheck, lint and production build passed
- Run: https://github.com/JennyJoshua/png-public-services-assistant/actions/runs/46611338871

This is repository CI evidence, not a live Render performance measurement.

## Outstanding release evidence and limitations

1. **Production runtime:** no current measurements of Render cold-start, p50/p95 latency, CPU, memory, request concurrency or sustained availability are available in this assessment. The app's aggregate in-memory metrics do not measure CPU/memory and reset on restart.
2. **Source coverage/currentness:** source registry gaps, unavailable pages, successor-agency questions and incomplete source metadata remain visible in the existing source-review and governance reports. A configured URL is not proof of complete agency coverage or current law.
3. **Search-provider decision:** no third-party search provider is approved for production. The service remains in its governed approved-source retrieval mode; the historic Tavily evaluation is synthetic and does not justify live integration.
4. **Semantic correctness:** automated regression verifies policy and evidence contracts, not every possible paraphrase or real-world interpretation. There is no independent human/domain-expert scorecard. This limitation is explicit because the owner requested no answer-by-answer manual review.
5. **Live deployment drift:** read-only Render workspace inspection confirms both production services are on `main` but have auto-deploy disabled. Their latest deployment marked live is commit `b323ce3b73b279c6b95afa7385bad594447060df` from 17 November 2026 (the PR #52 v1.1 baseline), while current GitHub `main` is `b60eb1c59cc9db4f2f923e8744061ebe8b4be404`. Therefore the later source-governance, retrieval-planning, evidence-verification, reliability and monitoring changes are not yet deployed. Both services have no Render health-check path configured. A read-only Render log query for 17 November–2 December returned no records, so no production latency, traffic, cold-start or resource measurement can be claimed. The API exposes `/api/v1/ready`, but Render is not configured to use it. Coordinated manual deployment and smoke testing require explicit owner approval; no Render setting or deployment was changed during this assessment.
6. **Rollback:** release notes must identify the exact prior Render deployment/commit and confirm a tested rollback path before public launch.

## Release gate

Batch 6 can establish repeatable code-level evidence, but it cannot independently approve production. Before a public release, the owner must authorise the Render operational check and production deployment. Do not enable paid services, a new search provider, or automatic source promotion as part of this readiness work.

**Current conclusion:** implementation and automated regression are substantially complete; public release readiness remains conditional on the live operational check, source-coverage disclosure and owner release approval.
