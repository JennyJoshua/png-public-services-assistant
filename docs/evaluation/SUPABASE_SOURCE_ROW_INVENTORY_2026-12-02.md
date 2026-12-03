# Read-only Supabase source-row inventory

**Inspected:** 2 December 2026  
**Project:** gccuzypgzpjxsmacuvlp  
**Access:** Read-only SELECT and schema/migration metadata only.  
**Purpose:** Establish stable row identifiers for the separate source-correction proposal.

## Verified schema and state

The private schema contains 18 rows in private.source_registry. The table has a UUID primary key, unique source_key and registered_url, nullable canonical_url, authority_profile, source_class, status, status_reason and active_version_id. It references source_versions, source_assessment_decisions, source_refresh_results and source_exceptions.

The registry contains 18 source rows; source_versions contains 9 rows; source_assessment_decisions contains 9 rows; source_refresh_results contains 18 rows; source_exceptions contains 18 rows. All 18 registry rows returned status pending_review, source_class unverified_unsafe and active_version_id NULL in the read-only query.

The database migration history returned these five entries:

- 20261127082321 — source_registry_storage_foundation
- 20261127082338 — source_registry_service_role_policies_and_indexes
- 20261127082346 — protect_immutable_source_versions
- 20261127082415 — lock_source_version_trigger_search_path
- 20261127085717 — seed_initial_pending_source_registry

## Exact source-row mapping

The UUIDs below were read directly from private.source_registry. They are stable identifiers for planning only; no row was updated.

| Source key | Source UUID | Existing registered URL | Candidate mapping / action |
|---|---|---|---|
| customs-import-export-registration | 7c2040b3-c9dd-48ad-9407-4db171864636 | https://customs.gov.pg/ict/tin_reg | Candidate: https://www.customs.gov.pg/trade/tin_reg |
| dict-egovernment-progress | 5970568e-72de-4985-a341-b1e835b67683 | https://www.ict.gov.pg/a-digital-leap-for-png-dict-secretary-explains-progress-in-digital-government-journey/ | Candidate dated strategic context: https://www.ict.gov.pg/digital-government-plans/ and plan PDF. Consider retaining original article as historical news rather than silently replacing it. |
| education-2026-free-education-policy | 106be088-dfeb-4d70-bc31-bbdafd3cd647 | https://www.education.gov.pg/admin/images/products/03_02_26%20_N_MPS_on%20GFEP_202695.pdf | URL is already the candidate 2026 MPS; www/non-www host variation only. Keep held pending verification of exact instrument, date and scope. |
| education-tuition-fee-subsidy-report | e0821749-ecb1-47f0-afda-9201d093ff97 | https://education.gov.pg/Government-Tuition-Fee-Subsidy-Report/ | Candidate successor evidence is the 2026 GFEP MPS PDF; decide whether to supersede the legacy GTFS report or retain it as historical. |
| ica-passport-application | 53374041-d961-4c34-8f36-aeeb7d9a3926 | https://ica.gov.pg/passport/applying-for-a-png-passport | Candidate: https://icsa.gov.pg/passports/apply-for-or-renew-a-passport |
| ica-passport-faq | 66e9f694-5b9c-471b-8f48-818f9f28aaae | https://ica.gov.pg/faq/passport | Candidate: https://icsa.gov.pg/faqs; scope to passport FAQs |
| ica-passport-forms | cece6d69-cd6c-424b-be4f-16f424d4929b | https://ica.gov.pg/passport/application-forms | Candidate: https://icsa.gov.pg/passports/apply-for-or-renew-a-passport; scope to Form FA 81 and passport checklists |
| ica-visa-migration-fees | de9aa19d-ffb9-44d1-901d-72fb97f1c26f | https://ica.gov.pg/visa-information/migration-service-fees | Candidate: https://icsa.gov.pg/visas/visa-fees; keep held pending legal/current fee corroboration |
| ipa-prescribed-forms | 21586ad7-c639-4497-a438-e431325d2545 | https://www.ipa.gov.pg/public/prescribedforms.aspx | Candidate: https://www.ipa.gov.pg/public/help.aspx?cn=FormsForDownload; not a complete prescribed-forms catalogue |
| ipa-registry-transition-notice | 9c19a1b1-7bb5-4dfd-bb9e-67971bdc1af7 | https://www.ipa.gov.pg/Documentation/PG/PublicNotices/TransitionalUpdateOnIPANewOnlineRegistrySystem.pdf | Retain as dated 2022 historical context only; do not use as current process guidance |
| irc-tin4i-registration-form | ad23b002-5cc0-4008-9de5-6af38b149256 | https://static.irc.gov.pg/2021/December/E6wskE-media-IRC-TIN4I-Registration.pdf | Candidate catalogue: https://irc.gov.pg/pages/downloadable-resources/small-business-tax-forms; verify form revision/effective date |
| irc-tax-forms | 491c250c-4c67-490c-b028-cd1f9aca22fe | https://irc.gov.pg/tax-forms/ | Candidate catalogues: https://irc.gov.pg/pages/downloadable-resources/taxpayer-identification-forms and https://irc.gov.pg/pages/downloadable-resources/small-business-tax-forms |
| irc-tin-registration | fcb50e68-78da-48e1-a5ae-0666def21c71 | https://irc.gov.pg/pages/know-your-taxes/tin-registration | Candidate existing page; verify current application channel and controlling instruments |
| pngcir-official-home | ce8b8361-d8ea-43ea-9c57-99d53d0bfef5 | https://www.pngcir.gov.pg | Institutional/contact context only |
| pngcir-nid-registration | 04d283cf-cb5f-4e00-bbb1-2438fb549722 | https://pngcir.gov.pg/nid-registration-information | Candidate existing page; verify current legal mandate and provincial lodgement details |
| rpngc-epolice-clearance | 42ea10d6-e1a1-41e1-aa9e-e7e012d19de8 | https://rpngc.gov.pg/advice-services/epolice-clearance | Candidate existing page; verify current NCD/Central coverage, payment and fingerprint process |
| rpngc-police-clearance | dfd6fe03-029b-461e-94a3-7e664a32b318 | https://www.rpngc.gov.pg/?p=251 | Candidate: https://rpngc.gov.pg/advice-services/police-clearance/; verify current fee and schedule |
| rta-driver-licensing | e84a53cf-098d-4ff1-bad1-1e611a80a7cd | https://rta.gov.pg/licences-approvals/driver-licensing/ | Keep existing official URL pending valid TLS and resolution of the licensing/fee instrument conflict |

## Important observations

1. The 2026 Education MPS URL in the database is already the candidate document URL, differing from the static list only by www host. The previous 404 may therefore have been transient or host-specific; test both exact host variants under normal TLS before deciding on any URL correction.
2. The Customs candidate uses www.customs.gov.pg while the stored URL is customs.gov.pg. Verify redirect/final-host behavior and use one canonical official host consistently.
3. The RPNGC police-clearance record uses the legacy www root query URL, while the candidate is a dedicated service path. This is a meaningful scope correction, not merely host normalization.
4. The ICA records require formal authority succession mapping to ICSA. Do not change the authority profile or source institution label in this documentation-only step.
5. The IRC tax-forms record may need to be split into separate TIN and small-business catalogues. Do not create a new source row until the need and refresh behaviour are reviewed.
6. The DICT article and IPA 2022 transition notice may be better retained as dated context than replaced with a document that answers a different question.

## Required next action

Use these exact UUIDs to build a reviewed row-by-row migration proposal only after the official candidate pages, source scope and verification evidence are confirmed. The migration must update rows by UUID, not row order. Preserve auditability and immutable historical versions. No source should become active solely because its URL is corrected or a fetch succeeds.

**No data was modified by this inspection.**

## Fresh read-only revalidation — 3 December 2026

The registry was queried again directly in Supabase using SELECT statements only. All 18 source keys and UUIDs in the mapping above still match the live `private.source_registry` rows one-for-one. No missing, duplicate or additional registry key was returned.

The current snapshot remains:
- `private.source_registry`: 18 rows; every row is `pending_review`, `unverified_unsafe`, with `active_version_id IS NULL`.
- `private.source_versions`: 9 rows.
- `private.source_assessment_decisions`: 9 rows.
- `private.source_refresh_results`: 18 rows.
- `private.source_exceptions`: 18 rows.

The fresh SELECT also reconfirmed that every `canonical_url` is NULL. No registry row, URL, class, status, active pointer, version, assessment, refresh result or exception was changed by this revalidation. This is a point-in-time read-only confirmation, not approval for a migration or activation.

**Row-mapping result:** 18/18 source keys and UUIDs match the existing inventory. The next correction step, if approved separately, must continue to use these UUIDs and explicit row-specific review decisions; do not infer row identity from ordering.
