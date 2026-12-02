# Source review findings and recovery plan

**Review date:** 2 December 2026  
**Evidence basis:** GitHub Actions source-registry refresh Run #7, direct read-only Supabase inspection, and official PNG agency pages discovered during this review.  
**Safety state:** No source registry status, source class, active-version pointer, URL, or database record was changed. No source was activated.

## 1. Current verified database state

Run #7 connected to Supabase successfully and completed with a partial refresh:

- 18 registered sources were due.
- 9 pages were fetched and assessed; all 9 were held.
- 9 fetches failed.
- 9 immutable candidate versions were persisted with `version_state=held`.
- 9 assessment decisions were persisted.
- 18 refresh-result rows and 18 open/retrying source exceptions were recorded (8 open, 10 retrying).
- 0 sources were activated; 0 active-version pointers were created.
- All 18 registry rows remain `pending_review` and `unverified_unsafe`.

The workflow's consolidated monitoring health was reported healthy. This does not mean the sources passed governance: the refresh job itself was partial.

## 2. Nine fetched sources held for verification

| Source | What was fetched | Why it remains held | Next evidence/action |
|---|---|---|---|
| Customs importer/exporter registration | The configured `/ict/tin_reg` path returned Customs homepage content rather than the expected registration instructions. | No source-specific controlling/corroborating plan; no explicit date; expected page content not demonstrated. | Replace only after a reviewed database migration with the current official [Customs importer/exporter registration page](https://customs.gov.pg/trade/tin_reg). Verify current Form G26 and TIN prerequisites against current Customs/IRC evidence. |
| DICT e-government progress | An agency article dated 28 August 2025. | This is contextual news, not service requirements; no configured corroboration plan. Its claims must not be presented as current operational status. | Use the official [Digital Government Plans page](https://www.ict.gov.pg/digital-government-plans/) and the [Digital Government Plan 2023–2027 PDF](https://www.ict.gov.pg/Digital%20Govt%20Plan%202023-2027/Digital%20Government%20Plan%202023-2027%20-%20Final%20Version.pdf) for background only. Keep this source at Class C/context scope; do not use it for individual service eligibility, fees or procedures. |
| IPA prescribed forms | The fetcher extracted a session-expiry/login warning and a notice advising users not to file until data migration was complete. | Extracted text is not the form catalogue; the page's session message is not usable evidence. | Candidate public page: [IPA Forms for Download](https://ipa.gov.pg/public/help.aspx?cn=FormsForDownload). It says only limited paper forms are available and most filings are online; it is not a complete replacement for the prescribed-form catalogue. Revalidate the public registry catalogue before using form names or fees. |
| IPA registry transition notice | PDF describing the new registry going live on 1 December 2022 and migration arrangements. | Historical notice; it contains transitional instructions that may no longer apply. | Retain only as dated historical context. Do not use it for current filing instructions, fees, or current registry status. Corroborate current processes with current IPA registry pages. |
| IRC TIN registration | Current-looking myIRC TIN information page; no publication/modified date extracted. | No date/currentness signal and no controlling/corroborating verification plan. Consequential tax requirements and penalties need current confirmation. | Keep the [IRC TIN registration page](https://irc.gov.pg/pages/know-your-taxes/tin-registration) as a candidate. Verify application channel, deadlines and penalties against current IRC-issued instruments before activation. |
| PNGCIR NID registration | Official registration page; says fingerprints and ID capture must be completed in person and full online registration is not possible. | No explicit date/currentness signal or configured corroborating instrument. | Candidate [PNGCIR registration information](https://pngcir.gov.pg/nid-registration-information/) and [official downloads](https://pngcir.gov.pg/downloads/). The downloads page provides registration forms. Verify the current legal mandate and provincial lodgement details before activation. |
| PNGCIR home/about | Official registry homepage describing the Civil & Identity Registry mandate and functions. | Homepage is useful for identity/contact context but does not establish current service requirements; date and corroboration gates remain open. | Use only as a potential institutional/contact source after authority and currentness checks. The homepage is not a substitute for service-specific pages. |
| RPNGC ePolice clearance | Official page describing online police clearance, portal registration, payment, fingerprint capture and vetting. It states availability is currently for NCD and Central Province and fingerprint verification is at Gordons. | No explicit publication/update date or configured corroborating plan. Availability and payment instructions are high-impact and geographically limited. | Candidate [RPNGC Online Police Clearance](https://rpngc.gov.pg/advice-services/epolice-clearance/). Verify current coverage, portal links, fees and payment process with current RPNGC/Finance evidence. Do not generalise the stated NCD/Central availability to all PNG. |
| RPNGC police clearance | Official police-clearance page with lodgement schedules and K65 fee statements. | No explicit publication/update date or corroborating evidence for current fees, schedules and processing times. | Candidate [RPNGC Police Clearance](https://rpngc.gov.pg/advice-services/police-clearance/). Reconfirm fee and service schedule before use; do not publish as current until corroborated. |

## 3. Nine fetch failures and recovery decisions

| Source | Run #7 failure | Evidence-led action |
|---|---|---|
| Education 2026 Free Education Policy | HTTP 404 at the registered `www.education.gov.pg` URL. | A replacement official PDF was found at [education.gov.pg](https://education.gov.pg/admin/images/products/03_02_26%20_N_MPS_on%20GFEP_202695.pdf). It is Ministerial Policy Statement 01/2026, signed 27 January 2026. It expressly applies to the 2026 general education sector. Candidate replacement only; a database URL change requires a reviewed migration. Scope must be limited to 2026. |
| Education tuition-fee subsidy report | HTTP 200 but no usable text extracted. | The 2026 policy states the former Government Tuition Fee Subsidy (GTFS) policy has been revised and renamed Government Free Education Policy (GFEP). Prefer the 2026 policy as the current candidate; do not keep treating an older GTFS report as current without a successor/currentness check. |
| ICA passport application | HTTP 403; legacy ICA URL redirected toward the ICSA site. | Current successor candidate: [ICSA passport application and renewal](https://icsa.gov.pg/passports/apply-for-or-renew-a-passport). Verify the legal/agency successor mapping before changing the registry. |
| ICA passport FAQ | HTTP 403; legacy authority. | Current successor candidate: [ICSA FAQs](https://icsa.gov.pg/faqs), which includes passport questions. Map the precise passport FAQ scope before replacement. |
| ICA passport forms | HTTP 403; legacy authority. | The ICSA passport application page publishes Form FA 81 and related checklists. Candidate: [ICSA passport application and renewal](https://icsa.gov.pg/passports/apply-for-or-renew-a-passport). Confirm whether a separate forms page is preferable before mapping the legacy forms record. |
| ICA visa/migration fees | HTTP 403; legacy authority. | Current successor candidate: [ICSA visa fees](https://icsa.gov.pg/visas/visa-fees). Fees are consequential and must be checked against the current ICSA catalogue at each refresh. |
| IRC TIN4I registration form | HTTP 200, but PDF extraction failed because the installed PDF stack lacked the `cryptography` dependency needed for AES encryption. | Add a pinned `cryptography` dependency and explicitly handle passwordless encrypted PDFs. The official PDF identifies itself as IRC TIN4I 2021, effective 21 May 2021; technical extraction success will not prove that the form is still current. Confirm current validity with IRC. |
| IRC tax forms | HTTP 200 but no usable text extracted. | No replacement tax-forms endpoint was verified in this review. Keep pending and investigate the IRC public downloads/forms navigation; do not guess a replacement URL. |
| RTA driver licensing | TLS certificate verification failed because the certificate was reported expired. | Do not disable TLS verification or bypass the certificate error. Keep the official [RTA Driver Licensing page](https://www.rta.gov.pg/licences-approvals/driver-licensing/) pending until its certificate chain is valid and the fetcher can verify it. The page distinguishes RTA's regulatory responsibility from delivery by MVIL and some provincial governments. The existing verification plan also detects a discrepancy between the 2017 driver licensing rules and a fee-regulation reference; that conflict must remain unresolved until official instruments settle it. |

## 4. Confirmed governance gaps behind the holds

The stored assessment evidence shows that the held records generally have no exact verification plan configured. The runner explicitly reports: `No exact controlling/corroborating document plan is configured.` This means a successful fetch alone cannot satisfy the cross-document gate.

The stored temporal evidence also reports `no_explicit_publication_or_modified_date` for most fetched pages. A fetch timestamp is not a publication or effective date and must not be used as a substitute.

The current policy is therefore behaving conservatively, but the verification-plan inventory is incomplete. The next implementation batch should add exact, reviewed official document mappings only where a controlling instrument and competent corroborating source can actually be identified. It must not manufacture a corroborator merely to make a gate pass.

## 5. Technical correction staged for review

This batch also stages a narrow PDF extraction correction:

- Pin `cryptography==50.0.2` in backend requirements.
- Explicitly attempt an empty-password decrypt for encrypted PDFs.
- Fail closed with a clear error when a PDF requires a non-empty password.
- Add regression tests for passwordless AES-encrypted PDFs and password-protected PDFs.

The correction does not bypass TLS, remove PDF size/page limits, expose passwords, or activate any source.

## 6. Changes deliberately not made

- No live Supabase rows or URLs were updated.
- No source class/status or active-version pointer was changed.
- No source was activated.
- No migration was applied.
- No Render setting or production deployment was changed.
- No third-party search provider or paid service was enabled.

## 7. Next safe sequence

1. Review and merge the PDF extraction correction only after CI passes.
2. Prepare a separate reviewed migration/configuration change for verified successor URLs (Customs, Education, and ICSA) and confirm the agency identity mapping.
3. Add source-specific verification plans for PNGCIR, RPNGC, IPA, IRC and Customs only when exact official instruments and corroborators are found.
4. Re-run refresh after approved URL/configuration changes; keep all candidates held until their actual hard gates pass.
5. Treat RTA certificate repair and IRC forms discovery as external-source blockers.
6. Re-check all 18 records and report any source activated only when the database and decision audit confirm it.

**Conclusion:** the first nine source versions are now durably captured, but none is approved for live retrieval. The highest-value next work is correcting the PDF parser, mapping verified successor URLs through a controlled migration, and completing exact verification plans—not lowering the governance thresholds.
