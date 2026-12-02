# Source verification follow-up — 2 December 2026

**Related proposal:** PR #100  
**Related assessor fix:** PR #101  
**Inspection type:** Official public-web evidence plus read-only Supabase evidence.  
**Safety:** No live registry writes, migrations, source activations or deployments.

## 1. Important new finding: ICSA is the current authority and the old domain is being phased out

The ICSA public notice published 30 October 2026 states that:
- the official ICSA website moved to `https://icsa.gov.pg`;
- the old `ica.gov.pg` address is being phased out;
- myICSA moved to `icsa.gov.pg/myicsa`;
- eVisa, Sponsor Portal and Digital Arrival Card remain on their existing separate domains until ICSA announces their moves.

The official ICSA homepage identifies the website as operated by the Papua New Guinea Immigration and Citizenship Services Authority. The PNG Auditor-General's public-authorities report states that the Authority was established under the Immigration and Citizenship Service Act 2010, which came into operation on 9 July 2010.

This explains the four legacy ICA records' fetch behaviour: all four returned HTTP 403 and ended at the ICSA homepage rather than their requested service paths. The successor site has distinct current pages for passport applications, FAQs and visa fees. Do not map every old ICA path to the ICSA homepage.

**Assessment-rule gap:** `backend/app/source_assessment.py` still marks ICA as a non-current authority and recognises only the old ICA hosts. Yet the fetch layer's redirect policy already permits official government-domain redirects. Therefore, a valid ICA-to-ICSA redirect can pass fetch-layer host policy but fail the source-assessment authority/final-host gate.

A narrow code correction is proposed separately in PR #101. It adds ICSA's official host to the explicit ICA successor profile while preserving the existing database label for compatibility. Its regression test deliberately keeps the source on HOLD when currentness is unverified. This is not activation approval and does not change any database row or URL.

Official evidence:
- ICSA new-address notice (30 Oct 2026): https://icsa.gov.pg/news/welcome-to-the-new-icsa-website-and-the-new-myicsa
- ICSA homepage: https://icsa.gov.pg/
- PNG Auditor-General report, Part IV (Authority established under the 2010 Act): https://ago.gov.pg/wp-content/uploads/2024/02/Part-IV-Report-2022.pdf
- Passport application page: https://icsa.gov.pg/passports/apply-for-or-renew-a-passport
- Passport FAQs: https://icsa.gov.pg/faqs
- Visa fees: https://icsa.gov.pg/visas/visa-fees

## 2. Source-by-source evidence status

### Customs importer/exporter registration

The current Customs registration page is accessible and clearly describes ASYCUDA World registration, PDF submission, email lodgement, G26 and applicant-category-specific supporting documents. It explicitly warns applicants not to use outdated G26 forms.

The official Customs forms catalogue lists Form G26. The currently indexed G26 PDF identifies itself as an updated 2023 form. This is strong official operational evidence for the source topic.

However, the official legislation listing identifies the Customs Act as current to January 2021 and the Import & Export Tariff Act as revised January 2022. The current process page does not itself provide a publication/effective date. Keep the source held until the competent authority's current controlling requirements and the correct G26 file/version are verified. Do not treat the 2023 form date as proof that every process requirement is unchanged.

- Registration: https://www.customs.gov.pg/trade/tin_reg
- Forms catalogue: https://www.customs.gov.pg/resources/forms
- G26 PDF: https://www.customs.gov.pg/pdf/form/G26%20FORM%20-%20Updated%202023.pdf
- Legislation/forms index: https://customs.gov.pg/legislations/forms

### IRC TIN and small-business forms

The official IRC site exposes separate catalogues for individual/non-individual TIN forms and small-business tax forms. The catalogues list TIN1, TIN2 and TIN4I in PDF/XLSX formats.

Important limitation: these catalogue pages render a JavaScript application shell to the current source-fetching/parser path. A successful HTTP response does not guarantee usable extracted content. The search index also identifies the existing TIN4I PDF as IRC TIN4I 2021, effective 21 May 2021, and the indexed TIN1 non-individual form as effective 17 March 2016. The existence of a current catalogue does not establish that these underlying forms have been revised or remain legally current.

Do not replace the source with a JavaScript-only catalogue until the fetcher can reliably extract it or the exact direct-download links are verified. Do not mark TIN4I current without IRC confirmation.

- TIN forms catalogue: https://irc.gov.pg/pages/downloadable-resources/taxpayer-identification-forms
- Small-business forms catalogue: https://irc.gov.pg/pages/downloadable-resources/small-business-tax-forms
- Existing TIN4I 2021 PDF: https://static.irc.gov.pg/2021/December/E6wskE-media-IRC-TIN4I-Registration.pdf

### ICSA passport and visa pages

The passport application page is currently indexed with Form FA 81, a list of checklists, application steps and a fee table. It identifies normal processing as 7 working days and fast track as 2 working days. The ICSA FAQ page has a dedicated passport FAQ section. The visa-fee page presents a detailed USD fee catalogue and also links a Visa Information Booklet (June 2025) and a public notice dated 23 October 2019.

These are useful, current official service pages, but fees, processing times and legal requirements are high-impact. The 2019 notice and 2025 booklet are not interchangeable with a verified current fee instrument. Keep all four ICA rows held pending a formal authority mapping, row-specific scope, and controlling/corroborating fee and passport requirements. The ICSA page is the best current service source candidate, not by itself proof of every legal requirement.

### Education 2026 Government Free Education Policy

The official MPS is titled Ministerial Policy Statement 01/2026, Government Free Education Policy for 2026 for General Education Sector Schools. It is signed 27 January 2026. It explicitly says GTFS was revised and renamed GFEP. It applies to registered schools in the National Education System and is limited to the 2026 policy year.

The registered URL on the database row uses the www host and returned HTTP 404 during Run #7. The non-www official URL is indexed and returns the policy document. Before proposing a URL update, confirm whether the difference is solely the www host and preserve the exact PDF document identity/hash. The source must not be used for 2027 policy claims.

- 2026 MPS: https://education.gov.pg/admin/images/products/03_02_26%20_N_MPS_on%20GFEP_202695.pdf

### PNGCIR NID / civil registration

The PNGCIR service page states that fingerprint and identity capture must be done in person, so full online registration is not possible. It also lists differing requirements for rural births, urban births, expatriate births, and other registration events. It links forms and a fee schedule.

A 2025 UNICEF report says the Civil and Identity Registration Act 2024 was launched on 14 May 2025 and had been passed in December 2024. This is useful corroboration but is not the primary Act. The primary legislation and current fee schedule still need to be retrieved from an official legal source. The source topic currently combines birth registration and NID, so the service scope needs careful separation; do not flatten all birth/NID categories into one universal checklist.

- PNGCIR registration information: https://pngcir.gov.pg/nid-registration-information/
- PNGCIR downloads: https://pngcir.gov.pg/downloads/
- UNICEF report on the 2024 Act: https://www.unicef.org/png/stories/papua-new-guinea-launches-new-civil-and-identity-registration-act

### RPNGC ePolice and police clearance

The ePolice page explicitly limits current online clearance availability to NCD and Central Province. It describes government-portal registration, BSP Go Pay payment, payment verification and ten-fingerprint capture at Gordons Police Station. Do not describe this as nationwide online service.

The general police-clearance page currently lists K65 for several character checks and K100 for a police crime report, with service schedules and processing estimates. The page has no explicit publication/update date. Fees and processing times require a current RPNGC/official finance instrument before being treated as authoritative.

- ePolice: https://rpngc.gov.pg/advice-services/epolice-clearance/
- Police clearance: https://rpngc.gov.pg/advice-services/police-clearance/

### RTA driver licensing

The official page is indexed and states that RTA has overall regulatory responsibility and fee ownership, while actual service delivery is performed by MVIL and some provincial governments. It refers to the Road Traffic Rules — Licensing of Drivers 2017 and Road Traffic (Fees and Charges) Regulation 2017. This distinction must be preserved in answers.

The source refresher's direct TLS validation previously failed because the certificate was expired. Do not disable certificate verification. Keep the source held until the certificate chain validates in the production fetch environment and the applicable current instrument/fee schedule is reconciled.

- RTA driver licensing: https://www.rta.gov.pg/licences-approvals/driver-licensing/

### IPA forms and DICT context

The IPA public Forms for Download page says nearly all filings are online and only limited initial paper filings are accepted. It also includes a stale/ongoing transition notice in the page text asking users not to undertake filings until data is fully migrated. This is not a complete forms catalogue and must not be treated as proof of all current filing requirements. Keep held.

The DICT article is dated 28 August 2025 and is contextual progress reporting. Its content trips the current Class C high-impact-content gate, so it remains held. Do not use the article for eligibility, fees, availability or service steps. Prefer the dated Digital Government Plan for strategic context only, if its own content can be extracted and scoped.

- IPA forms: https://www.ipa.gov.pg/public/help.aspx?cn=FormsForDownload
- DICT plans: https://www.ict.gov.pg/digital-government-plans/

## 3. Run #7 failure/hold breakdown reconfirmed from Supabase

The durable registry still has 18 rows, all pending_review / unverified_unsafe, with NULL active_version_id.

- 9 sources fetched and assessed, all held.
- 9 fetch failures: Education 2026 policy (404); old GTFS page (200 but no usable text); four ICA paths (403 ending at ICSA homepage); IRC tax-forms page (200 but no usable text); IRC TIN4I encrypted PDF (missing AES dependency at the time of Run #7, fixed in PR #99); RTA (TLS certificate verification failure).
- 8 exception rows are open and 10 are retrying.
- No active sources or active-version pointers exist.

## 4. Decisions and next safe sequence

1. Review PR #101's narrow ICSA successor-host recognition change and its HOLD-preserving regression test.
2. Keep PR #100 as the evidence/mapping record. No URL changes should be made solely from search indexing.
3. Identify and verify exact direct IRC download URLs and their current revisions; consider a controlled extraction path for the JavaScript catalogues.
4. Retrieve primary current legislation/fee instruments for PNGCIR, Customs, RPNGC, ICSA and RTA. Where no current controlling instrument is available, keep the source held.
5. Only after the source evidence is complete, prepare a separate row-by-row migration plan using the verified UUIDs.
6. Obtain explicit owner approval before any hosted DB migration or source activation.

No production source has been activated. No Supabase data was changed during this follow-up.
