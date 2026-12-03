# Source-registry correction proposal

Prepared: 2 December 2026  
Repository: JennyJoshua/png-public-services-assistant  
Status: Evidence-backed proposal for review; not an applied registry change.

## Safety boundary

Documentation only. No backend/sources.txt URL was changed, no Supabase row or identifier was edited, no migration was created or applied, no source class/status or active-version pointer was changed, and no source was activated.

Run #7 showed all 18 registered sources remain pending_review / unverified_unsafe: nine fetched pages were held and nine fetches failed. PR #99 has since merged the passwordless AES PDF extraction fix, but this does not resolve source identity, currentness, scope, or corroboration.

The repository has a static fetch inventory at backend/sources.txt and a separate durable Supabase registry. In database mode the application reads approved active versions from private.source_registry and private.source_versions. Changing the static list alone would not correct the durable registry. Exact database source IDs and migration history must be read from the actual database before any update is prepared.

## Evidence-backed candidate mapping

| Existing source | Existing URL / issue | Official candidate | Proposed disposition and remaining gate |
|---|---|---|---|
| Education — 2026 Free Education Policy | Registered URL returned 404 | https://education.gov.pg/admin/images/products/03_02_26%20_N_MPS_on%20GFEP_202695.pdf | Candidate replacement. The document identifies itself as Ministerial Policy Statement 01/2026, Government Free Education Policy for 2026, signed 27 Jan 2026. Limit claims to 2026 general education. Confirm exact row identity; do not generalise to later years or tertiary education. |
| Education — tuition-fee subsidy report | Old GTFS report returned HTTP 200 but no usable text; 2026 policy says the policy was revised and renamed GFEP | Same 2026 MPS PDF above | Do not present the old GTFS report as current policy. Decide whether to supersede or retitle the legacy row only after matching its database UUID and checking whether a separate current report exists. |
| ICA — passport application | Legacy ICA URL returned 403 | https://icsa.gov.pg/passports/apply-for-or-renew-a-passport | Candidate successor. Includes Form FA 81, application steps, fees, lodgement and checklists. Confirm formal authority succession and row identity; treat fees and processing times as time-sensitive. |
| ICA — passport FAQ | Legacy ICA URL returned 403 | https://icsa.gov.pg/faqs | Candidate successor for passport FAQ content only. Scope extraction to passport questions; do not mix unrelated visa content into passport guidance. |
| ICA — passport forms | Legacy ICA URL returned 403 | https://icsa.gov.pg/passports/apply-for-or-renew-a-passport | Candidate successor for Form FA 81 and passport checklists. Verify linked files and retain document identity/version. |
| ICA — visa/migration fees | Legacy ICA URL returned 403 | https://icsa.gov.pg/visas/visa-fees | Candidate successor for current ICSA visa fee catalogue. The page also links a 2019 fee notice. Establish governing instrument and how the online catalogue relates to the notice before activation. |
| IRC — tax forms | Existing /tax-forms/ endpoint returned 200 but no usable text | https://irc.gov.pg/pages/downloadable-resources/taxpayer-identification-forms and https://irc.gov.pg/pages/downloadable-resources/small-business-tax-forms | Candidate replacements for TIN forms and small-business forms. The latter lists TIN4I in PDF and XLSX. Consider splitting the broad legacy row only after confirming database row identity and file extractability. |
| IRC — TIN4I form | Existing PDF is labelled TIN4I 2021, effective 21 May 2021 | https://irc.gov.pg/pages/downloadable-resources/small-business-tax-forms | Candidate catalogue linking PDF/XLSX. Confirm whether the current downloadable TIN4I is revised or remains the 2021 version; technical extraction success does not prove currentness. |
| Customs — importer/exporter registration | Existing /ict/tin_reg returned homepage content, not instructions | https://www.customs.gov.pg/trade/tin_reg | Strong candidate replacement. Official page describes ASYCUDA World registration, PDF submission, G26, TIN evidence and supporting documents. Verify current Form G26 and preserve applicant-category distinctions before activation. |
| Customs — G26 support | No separate source row confirmed in the visible 18-entry inventory | https://www.customs.gov.pg/resources/forms and https://www.customs.gov.pg/uploads/Form%20G26%20-%20Application%20to%20Register%20as%20an%20Importer%2CExporter%20or%20Agent.pdf | Candidate supporting evidence, not an assumed new registry row. Check whether a dedicated row is needed and verify form version before adding it. |
| DICT — e-government progress | Existing article dated 28 Aug 2025 is contextual news, not current service instructions | https://www.ict.gov.pg/digital-government-plans/ and https://www.ict.gov.pg/Digital%20Govt%20Plan%202023-2027/Digital%20Government%20Plan%202023-2027%20-%20Final%20Version.pdf | Prefer the official Digital Government Plan as dated strategic context. Retain Class C/context-only handling; no eligibility, fees or individual service steps. Decide whether the article is retained as historical news or superseded by the plan. |
| IPA — prescribed forms | Existing endpoint yielded session/login/transition text, not a usable catalogue | https://www.ipa.gov.pg/public/help.aspx?cn=FormsForDownload | Candidate public page. It says most filings are online and identifies limited paper filings. It is not a complete prescribed-forms catalogue; verify current forms and fees separately. |
| IPA — registry transition notice | Existing PDF describes 1 Dec 2022 transition | No replacement needed for historical record | Keep as historical context only. Never use the 2022 transition notice as current filing, fee or registry-status instructions. |
| PNGCIR — NID registration | Existing page fetched but held for currentness/corroboration | https://pngcir.gov.pg/nid-registration-information/ and https://pngcir.gov.pg/downloads/ | Candidate service page plus forms catalogue. Existing page says fingerprint and identity capture must be in person; do not describe full registration as online. Identify current legal instrument and provincial details. |
| PNGCIR — homepage/about | Institutional context only | https://pngcir.gov.pg/ | Contact/institutional context only, not service requirements. Confirm authority/date and keep separate from service-specific evidence. |
| RPNGC — ePolice clearance | Existing page fetched but held; page states online coverage for NCD and Central Province | https://rpngc.gov.pg/advice-services/epolice-clearance/ | Candidate service source. Preserve geographic limitation. Verify coverage, portal, payment, fingerprint process and fee with current official evidence. |
| RPNGC — police clearance | Existing page fetched but held; includes K65 fee and schedules without update date | https://rpngc.gov.pg/advice-services/police-clearance/ | Candidate only. Do not state fee or schedule as current until corroborated. Verify current fee, location, processing time and provincial variations. |
| RTA — driver licensing | Existing page failed TLS certificate verification (expired certificate reported) | https://www.rta.gov.pg/licences-approvals/driver-licensing/ | Keep existing URL pending. Do not disable TLS or use an unverified mirror. Wait for valid certificate and resolve the detected conflict between 2017 driver-licensing rules and fee-regulation reference. Preserve RTA/MVIL/provincial delivery distinction. |
| IRC — TIN registration | Existing official page fetched but held; no explicit publication/modified date | https://irc.gov.pg/pages/know-your-taxes/tin-registration | Retain as candidate guidance. Confirm application channel and requirements against current IRC instruments with effective dates and corroboration. |

## Findings from follow-up research

### Customs
The current Customs registration page says importer/exporter registration is through ASYCUDA World, directs applicants to submit PDFs by email, and distinguishes individual, company/business and other applicants. It warns against outdated G26 forms. The official forms catalogue lists Form G26 and the downloadable form. This is materially better than the old homepage response, but keep the source held until the form version and controlling requirements are verified.

### IRC
The current myIRC website exposes separate Taxpayer Identification Forms and Small Business Tax Forms catalogues. The first lists TIN1/TIN2; the second lists TIN4I PDF and XLSX downloads. This resolves the earlier failure to locate an official forms catalogue. It does not prove every listed document is current. Assess the TIN guidance, catalogue, form and applicable IRC instruments as distinct evidence objects.

### ICSA
The current ICSA website has dedicated passport application, FAQ, visa-fee and visa-form pages and identifies the authority as the Immigration and Citizenship Services Authority. This supports candidate successor mappings for the four ICA records. Preserve each record's topic; do not merge passport and visa scope. Fees and processing times remain high-impact.

### Education
The candidate 2026 MPS is explicitly for 2026 general education sector schools and is dated 27 January 2026. It says the former GTFS policy was revised/renamed. It is not evidence for later years or tertiary education.

## Required steps before a database migration

1. Read the complete Supabase migration history and current private.source_registry rows using read-only access.
2. Match each existing row by stable UUID and exact registered URL/topic. Do not infer IDs from row order or static-list order.
3. Confirm the nine failed and nine held rows, and check whether additional rows exist outside the visible static inventory.
4. For each proposed URL, record old URL, new URL, source UUID, competent authority, document type, scope, publication/effective date, fetch result, content hash and mapping rationale.
5. Identify controlling instruments and corroborating official evidence for high-impact claims. If none exists, keep the source held; do not invent a verification plan.
6. Check that the final URL remains on the competent authority host, or document formal authority succession.
7. Prepare a separate reversible, row-specific migration proposal with audit metadata. Review before application.
8. After an owner-approved migration, run refresh and inspect each assessment and exception. Successful fetch is not activation approval.

## Explicit non-actions and blockers

- No change to backend/sources.txt.
- No guessed source UUIDs or database row ordering.
- No Supabase SQL, row update, migration or source activation.
- No change to authority profiles, hard gates, source classes or assessment policy.
- No Render setting or deployment.
- No bypass of RTA TLS verification.
- No use of historical IPA transition instructions as current guidance.
- No claim that the 2021 TIN4I PDF is current without confirmation.
- No claim that the ICSA 2019 fee notice has been superseded without legal confirmation.

## Official references reviewed

- Education MPS: https://education.gov.pg/admin/images/products/03_02_26%20_N_MPS_on%20GFEP_202695.pdf
- Customs registration: https://www.customs.gov.pg/trade/tin_reg
- Customs forms: https://www.customs.gov.pg/resources/forms
- Customs G26 PDF: https://www.customs.gov.pg/uploads/Form%20G26%20-%20Application%20to%20Register%20as%20an%20Importer%2CExporter%20or%20Agent.pdf
- IPA forms: https://www.ipa.gov.pg/public/help.aspx?cn=FormsForDownload
- IRC TIN forms: https://irc.gov.pg/pages/downloadable-resources/taxpayer-identification-forms
- IRC small-business forms: https://irc.gov.pg/pages/downloadable-resources/small-business-tax-forms
- ICSA passport application: https://icsa.gov.pg/passports/apply-for-or-renew-a-passport
- ICSA FAQs: https://icsa.gov.pg/faqs
- ICSA visa fees: https://icsa.gov.pg/visas/visa-fees
- ICSA visa forms: https://icsa.gov.pg/visas/visa-forms
- DICT Digital Government Plans: https://www.ict.gov.pg/digital-government-plans/
- DICT Digital Government Plan 2023–2027: https://www.ict.gov.pg/Digital%20Govt%20Plan%202023-2027/Digital%20Government%20Plan%202023-2027%20-%20Final%20Version.pdf
- PNGCIR NID: https://pngcir.gov.pg/nid-registration-information/
- RPNGC ePolice: https://rpngc.gov.pg/advice-services/epolice-clearance/
- RPNGC clearance: https://rpngc.gov.pg/advice-services/police-clearance/
- RTA licensing: https://www.rta.gov.pg/licences-approvals/driver-licensing/

Decision requested: review this evidence-backed mapping proposal. It is not approval to change live Supabase records, apply a migration, activate sources or deploy production.
