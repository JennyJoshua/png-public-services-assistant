# Source Coverage and Registry Baseline — 2 December 2026

**Project:** PNG Public Services Assistant  
**Architecture:** Simplified Hybrid RAG v1.1  
**Assessment type:** read-only source registry and automation inspection  
**Release implication:** source coverage is not yet ready for production

## Executive result

The connected Supabase database contains **18 registered source URLs across nine institutions**. All 18 are `pending_review` and classified `unverified_unsafe`. There are **zero active source records, zero active-version pointers, zero stored source versions, and zero recorded refresh runs**.

The source registry is a candidate inventory, not evidence that these institutions or services are fully covered. A registered URL, successful fetch, official-looking domain, or green GitHub workflow status does not establish source authority or currentness.

## Database snapshot

Read-only SQL against `private.source_registry`, `private.source_versions`, and `private.source_refresh_runs` on 2 December 2026 returned:

| Measure | Result |
|---|---:|
| Registered source records | 18 |
| Pending review | 18 |
| Active | 0 |
| Broken | 0 |
| Superseded | 0 |
| Classified as `unverified_unsafe` | 18 |
| Active-version pointers | 0 |
| Rows in source_versions | 0 |
| Rows in source_refresh_runs | 0 |

### Distribution by institution

| Institution | Registered | Active | Pending review |
|---|---:|---:|---:|
| Customs | 1 | 0 | 1 |
| DICT | 1 | 0 | 1 |
| Education | 2 | 0 | 2 |
| ICA | 4 | 0 | 4 |
| IPA | 2 | 0 | 2 |
| IRC | 3 | 0 | 3 |
| PNGCIR | 2 | 0 | 2 |
| RPNGC | 2 | 0 | 2 |
| RTA | 1 | 0 | 1 |
| **Total** | **18** | **0** | **18** |

## Exact registered inventory

All records below are currently pending review. These are exact configured URLs, not a complete list of every official page or service provided by each institution.

| Institution | Registered topic | Exact registered URL | Current review concern |
|---|---|---|---|
| Customs | Importer/exporter registration | https://customs.gov.pg/ict/tin_reg | Configured path requires validation against the current canonical Customs page |
| DICT | e-Government portal progress | https://www.ict.gov.pg/a-digital-leap-for-png-dict-secretary-explains-progress-in-digital-government-journey/ | Context only; Class C supplementary use, not authority for service requirements |
| Education | 2026 Free Education Policy | https://www.education.gov.pg/admin/images/products/03_02_26%20_N_MPS_on%20GFEP_202695.pdf | Verify controlling policy, effective date and scope |
| Education | Fee policy and limits | https://education.gov.pg/Government-Tuition-Fee-Subsidy-Report/ | Previously reported unavailable; current canonical page and content need checking |
| ICA | Passport application | https://ica.gov.pg/passport/applying-for-a-png-passport | Legacy authority; current successor agency and page validity unresolved |
| ICA | Passport FAQ | https://ica.gov.pg/faq/passport | Legacy authority; current successor agency and page validity unresolved |
| ICA | Passport forms | https://ica.gov.pg/passport/application-forms | Legacy authority; current successor agency and page validity unresolved |
| ICA | Visa and migration fees | https://ica.gov.pg/visa-information/migration-service-fees | Legacy authority; current successor agency and fee schedule unresolved |
| IPA | Forms and searches | https://www.ipa.gov.pg/public/prescribedforms.aspx | Verify current forms, fee table and filing method |
| IPA | New online registry (Dec 2022) | https://www.ipa.gov.pg/Documentation/PG/PublicNotices/TransitionalUpdateOnIPANewOnlineRegistrySystem.pdf | Historical transition notice; current process needs corroboration |
| IRC | Small business TIN form | https://static.irc.gov.pg/2021/December/E6wskE-media-IRC-TIN4I-Registration.pdf | 2021 form; current validity must be established |
| IRC | Tax forms | https://irc.gov.pg/tax-forms/ | Endpoint and current form requirements need validation |
| IRC | TIN registration | https://irc.gov.pg/pages/know-your-taxes/tin-registration | Endpoint and current requirements need validation |
| PNGCIR | Registry overview and contacts | https://www.pngcir.gov.pg | Verify canonical host and exact service remit |
| PNGCIR | Birth/NID registration and witness rules | https://pngcir.gov.pg/nid-registration-information | Verify page currentness and controlling requirements |
| RPNGC | Online police clearance steps | https://rpngc.gov.pg/advice-services/epolice-clearance | Verify current procedure, eligibility and payment requirements |
| RPNGC | Clearance types and requirements | https://www.rpngc.gov.pg/?p=251 | Verify page currency and corroborating official requirements |
| RTA | Driver licensing rules | https://rta.gov.pg/licences-approvals/driver-licensing/ | Verify regulator remit, controlling instruments and conflicting regulation references |

## Why the registry is still empty

The database schema and seed registry are installed. The five recorded migrations include the source registry storage foundation, service-role policies/indexes, immutable source-version protection, trigger search-path protection and initial pending-source seed.

The scheduled GitHub Action `.github/workflows/automated-source-registry-refresh.yml` is intended to fetch, assess and persist exact allowlisted source pages. The latest inspected scheduled run on 1 December 2026 was reported as successful at workflow level, but its database-dependent steps were skipped. The job log explicitly states:

`SUPABASE_DATABASE_URL is not configured`

The workflow therefore did not execute the source refresh, source-governance analysis or freshness monitor. The database has no refresh-run records or source versions as a result. A skipped refresh currently leaves the workflow green; inspect step outcomes, not only the overall conclusion.

The GitHub repository Actions secret `SUPABASE_DATABASE_URL` must be configured by the repository owner before the scheduled workflow can connect. The Render API service separately needs its own environment variable if it is to use the database-backed source store. These are distinct configuration locations. Never put either secret value in repository files, issues, pull requests or chat.

## Retrieval and safety behaviour

Main-branch retrieval now uses the source eligibility contract:
- A source must be active and have a permitted source class.
- Pending, broken, superseded and unclassified sources are excluded.
- Class A can support primary-authority claims; Class B is supporting evidence; Class C is supplementary context only; Class D is excluded.
- Fetch success and allowlist membership do not activate a source.
- The automated assessment requires evidence of authority, topic remit, usable content, timezone-aware fetch time, currentness, explicit scope, no unresolved conflicts/supersession, and corroboration for high-impact requirements.

The 18 in-memory seed records also default to `pending_review`. Merely fetching or caching those pages does not make them answer-eligible. Do not solve this by bulk-changing statuses or by relaxing the eligibility filter.

A separate issue was found in memory-mode readiness: `/api/v1/ready` counted cached usable text rather than answer-eligible evidence. PR #97 proposes using the same source eligibility filter as retrieval and adds regression tests. Until that correction passes CI and is merged, a memory-mode readiness response should not be treated as proof that active evidence is available.

## Release blockers and next actions

1. Configure the GitHub Actions repository secret `SUPABASE_DATABASE_URL` directly in repository Settings → Secrets and variables → Actions. Do not disclose the value in chat.
2. Confirm the Render API service has its separate database connection variable configured before any approved deployment.
3. Re-run the scheduled source-refresh workflow after the secret is present. Verify that a real refresh run is written to Supabase.
4. Review every source outcome. Resolve legacy successor-agency, canonical URL, date/currentness, controlling-instrument, corroboration and conflict issues.
5. Keep each source pending until the automated assessment and the required governance review pass. Do not use manual SQL to activate records or bypass source-assessment decisions.
6. Merge the memory-readiness correction only after its CI and review gates pass.
7. Update this report from actual refresh results before asking for production release approval.

## Limitations

This report measures the configured registry and database state. It does not claim that all 18 pages were fetched during this assessment, that all registered URLs are accessible, that the nine institutions are fully covered, or that the source set represents all national, provincial or district services in Papua New Guinea. No independent factual answer benchmark or current production source-content test was completed here.

**Current conclusion:** the source registry is provisioned but unpopulated with accepted evidence. Production release is blocked until the refresh workflow is connected, sources are individually assessed, and the deployed runtime is verified.
