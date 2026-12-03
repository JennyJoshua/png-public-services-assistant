# Source URL correction package — implementation review

Prepared: 3 December 2026  
Status: Preparation only. No production database writes, source refreshes, activations, merges or deployments are authorised by this package.

## Scope

This package prepares a synchronized backend/sources.txt update and paired SQL scripts for 11 of the 18 registry rows. The live Supabase re-check confirmed all 18 UUIDs and current URLs in the reviewed manifest. The SQL targets only the 11 rows listed in the scripts, and only changes registered_url.

The source loader parses each inventory row as URL | agency | topic. The refresh runner matches exact registered URLs and then requires the agency and topic to match the registry row. Therefore the inventory update deliberately preserves the current agency/topic labels, including the legacy ICA label for rows whose URLs move to ICSA. Changing those labels would require a separate explicit registry metadata change.

## Prepared URL corrections

| Source key | Proposed new URL |
|---|---|
| customs-import-export-registration | https://www.customs.gov.pg/trade/tin_reg |
| education-2026-free-education-policy | https://education.gov.pg/admin/images/products/03_02_26%20_N_MPS_on%20GFEP_202695.pdf |
| ica-passport-application | https://icsa.gov.pg/passports/apply-for-or-renew-a-passport |
| ica-visa-migration-fees | https://icsa.gov.pg/visas/visa-fees |
| ipa-prescribed-forms | https://www.ipa.gov.pg/public/help.aspx?cn=FormsForDownload |
| irc-tin4i-registration-form | https://irc.gov.pg/api/public/documents/form/33/e6wske-media-irc-tin4i-registration.pdf |
| pngcir-official-home | https://pngcir.gov.pg/ |
| pngcir-nid-registration | https://pngcir.gov.pg/nid-registration-information/ |
| rpngc-epolice-clearance | https://rpngc.gov.pg/advice-services/epolice-clearance/ |
| rpngc-police-clearance | https://rpngc.gov.pg/advice-services/police-clearance/ |
| rta-driver-licensing | https://www.rta.gov.pg/licences-approvals/driver-licensing/ |

## Seven rows intentionally left unchanged

1. dict-egovernment-progress: the proposed Digital Government Plan is a different document from the currently registered progress article. It should be a separately reviewed source, not a silent substitution.
2. education-tuition-fee-subsidy-report: the old GTFS page is historical/superseded; no automatic replacement is made.
3. ica-passport-faq: ICSA's candidate FAQ page is broad. The current fetcher does not implement a verified passport-only extraction boundary, so do not point the row at the whole FAQ catalogue yet.
4. ica-passport-forms: the proposed ICSA passport page is the same URL as the passport-application candidate, which conflicts with the registry's unique registered_url constraint. Keep this row unchanged until exact downloadable form assets are verified.
5. ipa-registry-transition-notice: historical-only; no replacement.
6. irc-tax-forms: the broad catalogue is JavaScript-rendered and has no single approved replacement URL.
7. irc-tin-registration: retained pending parser usability and currentness review.

## Database script design

- Forward SQL preflights all 11 exact UUID + source-key + old-URL tuples and requires every row to remain pending_review, unverified_unsafe, with canonical_url NULL and active_version_id NULL.
- It checks duplicate proposed URLs and collisions with any other registry row.
- It creates a private audit table with RLS enabled, no public/anon/authenticated access, and service-role read-only access. The owner-executed script writes audit entries; service role receives no UPDATE or DELETE privilege.
- Rollback SQL requires the exact forward audit set, refuses to run after any source has left the held state, checks restored URL collisions, records rollback events, and restores the original URLs. It does not delete the audit table or history.
- CI now includes a disposable PostgreSQL 17 rehearsal: it applies the forward script, checks the 11 URLs and audit permissions/RLS, confirms rollback refuses a row that leaves pending_review, then restores the row and verifies rollback plus retained audit history. This test database is isolated from Supabase.
- Neither script changes source class, status, status reason, canonical URL, active version, institution, topic, refresh timestamps, source versions, assessment decisions or exceptions.
- Audit retention: no automatic purge is configured. Records remain until a separate owner-approved retention schedule is adopted; do not add automatic deletion without that policy.

## Outstanding evidence

- Education PDF host correction remains conditional on exact PDF identity/hash verification by the production fetcher.
- IRC TIN4I direct API asset remains conditional on verifying exact bytes, revision/effective date and whether a newer form exists.
- ICSA passport/visa rows remain pending legal/currentness evidence; FAQ and forms rows remain unchanged for the reasons above.
- RTA www URL is a candidate correction only. TLS verification must remain enabled.
- URL correction is not source approval. All rows remain held; a successful fetch cannot activate a source without the independent evidence and assessment gates.

## Execution boundary

These SQL files are review artifacts under docs/evaluation/sql/, not files under supabase/migrations/. They are not wired to deployment or automatic migration execution. Do not run either script, manually dispatch a refresh, or merge this branch without a separate explicit owner decision.
