# Source-row go/no-go review

**Review date:** 3 December 2026  
**Repository:** JennyJoshua/png-public-services-assistant  
**Supabase project:** gccuzypgzpjxsmacuvlp  
**Review basis:** Existing source evidence files, current read-only registry snapshot, and official-source cross-checks listed below.  
**Decision type:** Evidence and readiness review only. This document does not authorize a registry update, migration, source activation, refresh or production deployment.

## Decision standard

- **NO-GO — held:** Evidence is incomplete, stale, technically unusable, legally unresolved, or not sufficiently scoped for operational service guidance.
- **CONDITIONAL — context only:** May be considered for tightly bounded institutional or historical context after the source's class/extraction path is explicitly reviewed. Not a service-instruction source and not an activation instruction.
- **NO-GO — historical only:** Retain only as a dated record; do not use as current process, fee, eligibility or legal guidance.
- **No activation recommendation is made in this review.** A successful fetch or official-domain URL does not satisfy legal currentness, scope, corroboration, parser usability or assessment gates.

## Row-by-row decision matrix

| # | Source key | Live row UUID | Go/no-go decision | Reason and exact remaining gate |
|---:|---|---|---|---|
| 1 | customs-import-export-registration | 7c2040b3-c9dd-48ad-9407-4db171864636 | **NO-GO — held** | The current Customs page is materially better than the stored legacy URL and describes ASYCUDA World, email/PDF submission and applicant-specific requirements. The official G26 is identified as updated 2023, but the current controlling requirements and exact form revision must be verified. Preserve individual/company/other applicant distinctions. Confirm canonical host and direct form extraction. |
| 2 | dict-egovernment-progress | 5970568e-72de-4985-a341-b1e835b67683 | **CONDITIONAL — context only** | The registered 28 Aug 2025 article is dated progress reporting, not service guidance. Prefer the dated Digital Government Plan 2023–2027 for strategic context only, provided the PDF is extractable and the source class remains context-only. Do not derive eligibility, fees, service availability or application steps. Decide whether to retain the article as historical news or map a distinct plan source; do not silently substitute one for the other. |
| 3 | education-2026-free-education-policy | 106be088-dfeb-4d70-bc31-bbdafd3cd647 | **NO-GO — held pending technical identity check** | The official MPS 01/2026 is a strong candidate and is expressly limited to the 2026 general education sector. The live www URL failed during Run #7 while the non-www official asset is indexed. Verify both exact host variants with normal TLS and compare PDF identity/hash before proposing a host-only correction. No 2027 or tertiary-sector claims. |
| 4 | education-tuition-fee-subsidy-report | e0821749-ecb1-47f0-afda-9201d093ff97 | **NO-GO — historical/superseded for current policy** | The old GTFS page returned HTTP 200 but no usable text. The 2026 MPS says the policy was revised and renamed GFEP. Do not use this row as current policy. Decide whether to preserve as historical context or repurpose only through an explicit, UUID-specific reviewed mapping to the 2026 MPS; avoid duplicate overlapping source rows and preserve year scope. |
| 5 | ica-passport-application | 53374041-d961-4c34-8f36-aeeb7d9a3926 | **NO-GO — held** | ICSA is the current successor authority and its passport page is a strong operational candidate. Preserve passport-only scope. Fees, legal requirements and processing times need current controlling/corroborating evidence; the ICSA Act commencement date discrepancy (9 vs 15 July 2010) still lacks the primary Gazette notice. |
| 6 | ica-passport-faq | 66e9f694-5b9c-471b-8f48-818f9f28aaae | **NO-GO — held** | Candidate ICSA FAQ page is broad. Parser/extraction must be scoped to passport FAQs only; exclude unrelated visa and migration answers. Verify that the resulting content is current and attributable to ICSA. |
| 7 | ica-passport-forms | cece6d69-cd6c-424b-be4f-16f424d4929b | **NO-GO — held** | Candidate ICSA passport page links Form FA81 and checklists. Verify the direct downloadable assets, file identity/version, and whether forms remain current. Do not infer currency from the page alone. |
| 8 | ica-visa-migration-fees | de9aa19d-ffb9-44d1-901d-72fb97f1c26f | **NO-GO — held** | Candidate ICSA visa-fee page provides an operational USD catalogue but links a 2019 fee notice and a June 2025 booklet. Establish the controlling legal instrument and how the online catalogue relates to the notice before any fee claim. Preserve visa-only scope and separate portal domains. |
| 9 | ipa-prescribed-forms | 21586ad7-c639-4497-a438-e431325d2545 | **NO-GO — held** | The public forms/help page is not a complete prescribed-forms catalogue and contains transition/session language that may be stale. Verify each form and filing channel with current IPA instructions; do not infer all filings or fees from this page. |
| 10 | ipa-registry-transition-notice | 9c19a1b1-7bb5-4dfd-bb9e-67971bdc1af7 | **NO-GO — historical only** | The PDF describes the 1 Dec 2022 registry transition. It can be retained as dated historical evidence only; must not inform current filing, fee, registry availability or application instructions. |
| 11 | irc-tax-forms | 491c250c-4c67-490c-b028-cd1f9aca22fe | **NO-GO — held** | Official IRC catalogues exist, but their JavaScript shell is not reliably extractable by the current parser. Direct TIN1/TIN2/TIN4I asset links are identified, but their 2016/2021 dates do not establish currentness. Decide whether this broad source should split into narrowly scoped catalogue/form rows only after reliable extraction and duplicate/row design review. |
| 12 | irc-tin-registration | fcb50e68-78da-48e1-a5ae-0666def21c71 | **NO-GO — held** | Official TIN guidance page lacks a clear publication/update date. Verify the current application channel, applicant categories, supporting documents and controlling IRC instruments. A page fetch alone is insufficient. |
| 13 | irc-tin4i-registration-form | ad23b002-5cc0-4008-9de5-6af38b149256 | **NO-GO — held** | Exact official direct asset is identified, but the form is labelled 2021/effective 21 May 2021. Confirm with IRC that this revision remains current and that no replacement exists. PDF decryption support fixed by PR #99 solves extraction, not currentness. |
| 14 | pngcir-nid-registration | 04d283cf-cb5f-4e00-bbb1-2438fb549722 | **NO-GO — held** | Service page says identity/fingerprint capture is in person and lists different categories. The Civil and Identity Registration Act 2024 commencement notice required by the Act has not been located. The page's older statutory description needs reconciliation with the 2024 Act. Verify current provincial lodgement, forms, fees and legal commencement. |
| 15 | pngcir-official-home | ce8b8361-d8ea-43ea-9c57-99d53d0bfef5 | **CONDITIONAL — institutional context only** | The homepage is useful for institutional/contact context, but its description cites the older Civil Registration Act 1963 amended 2014 and must not be used as authoritative current legal mandate after the 2024 Act. If retained, constrain to contact/institutional identity only and corroborate legal status separately. |
| 16 | rpngc-epolice-clearance | 42ea10d6-e1a1-41e1-aa9e-e7e012d19de8 | **NO-GO — held** | Official page describes online processing limited to NCD and Central Province, payment and fingerprint capture at Gordons. Confirm live portal operation, geographic limits, payment steps, fingerprint requirements and current fees. Do not describe as nationwide or fully online. |
| 17 | rpngc-police-clearance | dfd6fe03-029b-461e-94a3-7e664a32b318 | **NO-GO — held** | Dedicated official page lists K65 character checks and K100 crime reports; the 4 June 2020 Gazette is the primary fee instrument located. Later replacement search is non-exhaustive and processing estimates conflict. Obtain RPNGC/Finance confirmation or complete Gazette review; keep time estimates qualified. |
| 18 | rta-driver-licensing | e84a53cf-098d-4ff1-bad1-1e611a80a7cd | **NO-GO — held** | Official RTA pages consistently describe the 1 June 2018 transition, schedule replacement and delivery split (RTA responsibility; MVIL/provincial service delivery). The Gazette notice/replacement instrument trail remains unverified and the production fetcher previously failed TLS validation. Do not disable TLS. Recheck the certificate in the normal production runner and obtain the primary Gazette evidence. |

## Summary of dispositions

| Disposition | Count |
|---|---:|
| NO-GO — held | 15 |
| CONDITIONAL — context only | 2 |
| NO-GO — historical only | 1 |
| Approved for activation | 0 |

The two conditional rows are DICT strategic context and PNGCIR institutional/contact context. Neither is approved for service guidance or activation by this review. The IPA transition notice is historical-only. The other 15 rows remain held pending the specific evidence/technical gates above.

## Live database snapshot rechecked 3 December 2026

Read-only SELECT checks confirm:
- `private.source_registry`: 18 rows; all `pending_review` / `unverified_unsafe`.
- All 18 `active_version_id` values are NULL.
- All 18 `canonical_url` values are NULL.
- `private.source_versions`: 9 rows.
- `private.source_assessment_decisions`: 9 rows.
- `private.source_refresh_results`: 18 rows.
- `private.source_exceptions`: 18 rows.
- All 18 live source keys and UUIDs match the inventory document one-for-one.

This is a point-in-time read-only result. No row or related table was modified.

## Next safe sequence

1. Resolve the technical source-fetch blockers (education host identity, IRC direct assets/catalogue extraction, RTA TLS) without weakening TLS or bypassing parser safeguards.
2. Obtain primary legal/currentness evidence for PNGCIR, ICSA fees/commencement, RTA and later RPNGC fee changes; obtain current Customs/IRC form confirmation.
3. Decide source architecture for historical and context rows, and whether IRC forms need split rows.
4. Prepare a separate UUID-specific migration proposal with old/new URL, scope, authority, evidence date, content hash, reason and rollback plan.
5. Independently review the migration proposal. Obtain explicit owner approval before any hosted DB write or migration.
6. After any separately approved migration, refresh and inspect each assessment/exception. A fetch success must never activate a source automatically.

## Official sources cross-checked in this review

- PNGCIR homepage: https://pngcir.gov.pg/
- PNGCIR downloads: https://pngcir.gov.pg/downloads/
- RTA driver licensing: https://www.rta.gov.pg/licences-approvals/driver-licensing/
- RTA regulations: https://www.rta.gov.pg/resources/regulations/
- RTA fee schedule from 1 June 2018: https://www.rta.gov.pg/licences-approvals/schedule-of-fees-from-1-june-2018/
- ICSA newsroom / 30 October 2026 site notice: https://icsa.gov.pg/news
- RPNGC fee determination, National Gazette No. G331 (4 June 2020): https://pngiportal.org/directory/national-gazette-g266-338-2020
- IRC Gazette notices index: https://irc.gov.pg/pages/about-irc/list-of-gazette-notices

**Final review conclusion:** No production source is ready for activation. Continue evidence and technical remediation only. This review does not change live configuration or authorize the proposed migration.
