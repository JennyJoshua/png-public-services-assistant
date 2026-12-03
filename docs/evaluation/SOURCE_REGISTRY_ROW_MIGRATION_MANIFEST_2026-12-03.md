# Row-specific source registry correction manifest

Prepared: 3 December 2026  
Repository: JennyJoshua/png-public-services-assistant  
Status: Review artifact only — no live registry changes authorised or performed.

## Decision boundary

This manifest maps the exact 18 rows returned by a read-only query of `private.source_registry` to their proposed disposition. UUIDs are taken directly from the database, not inferred from row order or the static source list.

Every row currently remains `pending_review`, `unverified_unsafe`, with `canonical_url = NULL` and `active_version_id = NULL`. This manifest does not approve any row for activation. No Supabase write, migration, manual refresh, Render deployment, or TLS-verification change is part of this work.

## Row-level manifest

| Source key | Stable UUID | Current registered URL | Candidate URL / disposition | Decision |
|---|---|---|---|---|
| customs-import-export-registration | `7c2040b3-c9dd-48ad-9407-4db171864636` | `https://customs.gov.pg/ict/tin_reg` | `https://www.customs.gov.pg/trade/tin_reg` | Candidate replacement. Recheck current G26 identity/version and applicant-category requirements before any row update. |
| dict-egovernment-progress | `5970568e-72de-4985-a341-b1e835b67683` | `https://www.ict.gov.pg/a-digital-leap-for-png-dict-secretary-explains-progress-in-digital-government-journey/` | `https://www.ict.gov.pg/digital-government-plans/` and the dated 2023–2027 plan | Context-only candidate. The 2025 article is historical progress reporting, not individual service guidance. Keep Class C/context constraints; do not infer service availability or eligibility. |
| education-2026-free-education-policy | `106be088-dfeb-4d70-bc31-bbdafd3cd647` | `https://www.education.gov.pg/admin/images/products/03_02_26%20_N_MPS_on%20GFEP_202695.pdf` | `https://education.gov.pg/admin/images/products/03_02_26%20_N_MPS_on%20GFEP_202695.pdf` | Candidate host correction only. Confirm exact PDF bytes/hash and official host identity in the production fetcher; scope is MPS 01/2026 for 2026 general education. |
| education-tuition-fee-subsidy-report | `e0821749-ecb1-47f0-afda-9201d093ff97` | `https://education.gov.pg/Government-Tuition-Fee-Subsidy-Report/` | No automatic replacement. The 2026 MPS says GTFS was revised/renamed GFEP. | Historical/supersession review. Do not use as current fee policy; decide whether to retain as historical or explicitly map to the 2026 policy after design review. |
| ica-passport-application | `53374041-d961-4c34-8f36-aeeb7d9a3926` | `https://ica.gov.pg/passport/applying-for-a-png-passport` | `https://icsa.gov.pg/passports/apply-for-or-renew-a-passport` | Candidate successor. Keep held pending authority-succession/legal verification and exact passport-only scope. Fees and processing times need current controlling evidence. |
| ica-passport-faq | `66e9f694-5b9c-471b-8f48-818f9f28aaae` | `https://ica.gov.pg/faq/passport` | `https://icsa.gov.pg/faqs` | Candidate successor. Scope extraction to passport FAQs; exclude unrelated visas and migration material. |
| ica-passport-forms | `cece6d69-cd6c-424b-be4f-16f424d4929b` | `https://ica.gov.pg/passport/application-forms` | `https://icsa.gov.pg/passports/apply-for-or-renew-a-passport` | Candidate successor. Verify linked Form FA81/checklists as exact downloadable assets and record versions. |
| ica-visa-migration-fees | `de9aa19d-ffb9-44d1-901d-72fb97f1c26f` | `https://ica.gov.pg/visa-information/migration-service-fees` | `https://icsa.gov.pg/visas/visa-fees` | Candidate successor. Keep held until the governing fee instrument and relationship to the 2019 notice / June 2025 booklet are reconciled. |
| ipa-prescribed-forms | `21586ad7-c639-4497-a438-e431325d2545` | `https://www.ipa.gov.pg/public/prescribedforms.aspx` | `https://www.ipa.gov.pg/public/help.aspx?cn=FormsForDownload` | Candidate page only. Not a complete catalogue; verify current forms, filing channels and fees separately. |
| ipa-registry-transition-notice | `9c19a1b1-7bb5-4dfd-bb9e-67971bdc1af7` | `https://www.ipa.gov.pg/Documentation/PG/PublicNotices/TransitionalUpdateOnIPANewOnlineRegistrySystem.pdf` | No replacement | Historical-only. Retain only as a dated 1 December 2022 transition record; never use for current filing or fee instructions. |
| irc-tin4i-registration-form | `ad23b002-5cc0-4008-9de5-6af38b149256` | `https://static.irc.gov.pg/2021/December/E6wskE-media-IRC-TIN4I-Registration.pdf` | Candidate current catalogue: `https://irc.gov.pg/pages/downloadable-resources/small-business-tax-forms`; direct API asset previously identified: `https://irc.gov.pg/api/public/documents/form/33/e6wske-media-irc-tin4i-registration.pdf` | Keep held. Confirm PDF identity, exact bytes, revision/effective date and whether a newer form exists. Extraction success alone is not currentness evidence. |
| irc-tax-forms | `491c250c-4c67-490c-b028-cd1f9aca22fe` | `https://irc.gov.pg/tax-forms/` | `https://irc.gov.pg/pages/downloadable-resources/taxpayer-identification-forms` and `https://irc.gov.pg/pages/downloadable-resources/small-business-tax-forms` | Do not replace with a single broad page. The catalogues are JavaScript-rendered; consider narrow direct-document records only after verifying assets and revision metadata. |
| irc-tin-registration | `fcb50e68-78da-48e1-a5ae-0666def21c71` | `https://irc.gov.pg/pages/know-your-taxes/tin-registration` | Same registered URL remains a candidate | Keep held. Verify current application channels, categories, documents and governing instruments. |
| pngcir-official-home | `ce8b8361-d8ea-43ea-9c57-99d53d0bfef5` | `https://www.pngcir.gov.pg` | `https://pngcir.gov.pg/` | Conditional institutional/contact context only. Do not use for current legal mandate until the 2024 Act commencement notice is verified. |
| pngcir-nid-registration | `04d283cf-cb5f-4e00-bbb1-2438fb549722` | `https://pngcir.gov.pg/nid-registration-information` | `https://pngcir.gov.pg/nid-registration-information/` and `https://pngcir.gov.pg/downloads/` | Keep held. Verify commencement of the 2024 Act, current lodgement/forms/fees and provincial process. Preserve the in-person identity/fingerprint requirement. |
| rpngc-epolice-clearance | `42ea10d6-e1a1-41e1-aa9e-e7e012d19de8` | `https://rpngc.gov.pg/advice-services/epolice-clearance` | `https://rpngc.gov.pg/advice-services/epolice-clearance/` | Keep held. Verify live portal, payment/fingerprint steps, fees and NCD/Central-only geographic limitation. |
| rpngc-police-clearance | `dfd6fe03-029b-461e-94a3-7e664a32b318` | `https://www.rpngc.gov.pg/?p=251` | `https://rpngc.gov.pg/advice-services/police-clearance/` | Keep held. K65 character-check / K100 crime-report amounts are supported by the 2020 Gazette determination, but later instruments and current processing estimates need confirmation. |
| rta-driver-licensing | `e84a53cf-098d-4ff1-bad1-1e611a80a7cd` | `https://rta.gov.pg/licences-approvals/driver-licensing/` | `https://www.rta.gov.pg/licences-approvals/driver-licensing/` | Candidate official-host correction. The www page is reachable and identifies the 2017 driver-licensing rules plus MVIL/provincial service delivery. The non-www certificate failure must not be bypassed. Legal fee/rule conflict remains a separate hold. |

## Controlled change sequence

1. Owner reviews and explicitly approves each proposed live row mapping.
2. Prepare a matching code change to `backend/sources.txt` on a separate branch so its exact URL, institution and topic entries match the approved database mappings. Add tests that assert each approved URL appears exactly once. Do not merge this code change yet.
3. Before writing, re-read the target UUIDs and assert each current URL still matches this manifest. Abort if any row changed.
4. Prepare a reversible, row-specific SQL migration that updates only approved `registered_url` values and records before/after values in audit metadata. Do not modify source class, status, canonical URL, active version, or activation decisions as part of a URL correction.
5. Apply the migration only after explicit owner approval. Then merge the matching source-inventory code change after confirming both sides use identical URLs. If the scheduled refresh runs between these two steps, the exact-URL filter will skip the temporarily unmatched rows; do not manually dispatch refresh until both sides are verified.
6. Use a separately approved refresh operation, then review each fetch result and assessment. A successful fetch is not activation approval.
7. Keep every row held until currentness, legal authority, topic scope, controlling-instrument and corroboration gates pass.

## Important implementation notes

- `backend/sources.txt` is a static fetch inventory; the durable source registry is in Supabase. Updating only one will not safely reconcile the two.
- The RTA `www` host is a candidate based on the current official page being reachable. Do not weaken TLS validation or silently fall back to HTTP.
- The Education PDF URL is a candidate only; the exact bytes/hash still need verification in the production fetcher.
- The IRC catalogue's HTTP 200 response is not proof that content was extracted. The JavaScript shell must remain a failed/held evidence result.
- PR #102's TLS exception-classification fix is merged, but it does not correct RTA's certificate or make the source eligible for activation.


## Migration-history and auditability check

A read-only inspection of `supabase_migrations.schema_migrations` found five applied migrations:

- `20261127082321` — `source_registry_storage_foundation`
- `20261127082338` — `source_registry_service_role_policies_and_indexes`
- `20261127082346` — `protect_immutable_source_versions`
- `20261127082415` — `lock_source_version_trigger_search_path`
- `20261127085717` — `seed_initial_pending_source_registry`

All five rows have `rollback = NULL`. The registry schema also has a unique constraint on `registered_url`; no dedicated source-registry URL audit table was found in the inspected schema.

**Consequence:** do not describe a future URL correction as automatically reversible. Before any owner-approved write, prepare and independently review both a forward SQL script and an explicit rollback SQL script, with preflight duplicate-URL checks and exact UUID/current-URL assertions. Preserve before/after values in a durable audit record; if a dedicated audit table is proposed, design its access controls and retention in the same review. Test the forward and rollback statements against a disposable schema or isolated test database before applying them to the live project. No such scripts have been applied or tested against production.

## Current database safety snapshot

Read-only query on 3 December 2026:

- Total source rows: 18
- Pending review: 18
- Active: 0
- No active version: 18
- No canonical URL: 18

No live changes were made to produce this manifest.
