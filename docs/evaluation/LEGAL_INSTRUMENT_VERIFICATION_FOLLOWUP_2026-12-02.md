# Legal instrument verification follow-up — 2 December 2026

**Related proposal:** PR #100  
**Scope:** Read-only public research. No registry or production changes.

## 1. PNG Civil and Identity Registration Act 2024 — commencement remains unverified

A full text of the Civil and Identity Registration Act 2024 is indexed by vLex. It identifies the instrument as Act No. 21 of 2024, dated 23 December 2024. The Act's own commencement clause says it is to come into operation in accordance with a notice in the National Gazette by the Head of State acting on ministerial advice.

UNICEF reported that Parliament passed the Act in December 2024 and that it was launched on 14 May 2025. The launch is evidence of implementation activity, but it is not a substitute for the statutory Gazette commencement notice.

**Disposition:** The Act text is a useful legal candidate, but the primary Gazette commencement notice has not been located in an official government repository. Do not mark the PNGCIR NID/birth-registration source current on this basis alone. Continue to hold the source until commencement and any relevant regulations/fee schedules are verified.

References:
- Act text (vLex, third-party legal database): https://vlex.com/vid/civil-and-identity-registration-1078660368
- UNICEF launch report (14 May 2025): https://www.unicef.org/png/stories/papua-new-guinea-launches-new-civil-and-identity-registration-act

## 2. Immigration and Citizenship Service Act 2010 — statutory identity confirmed; commencement-date discrepancy

The Act text is indexed by vLex as Immigration and Citizenship Service Act 2010, No. 8 of 2010, consolidated to No. 3 of 2021. It expressly establishes the Papua New Guinea Immigration and Citizenship Services Authority and defines its powers and functions.

There is a commencement-date discrepancy in secondary/public references:
- The PNG Auditor-General report states that the Act came into operation on 9 July 2010.
- The vLex legal record lists 15 July 2010 as the coming-into-force date.

The ICSA website's 30 October 2026 public notice confirms the current official domain and the phasing out of ica.gov.pg. The authority identity and website succession are well supported, but the exact commencement date should not be repeated until the National Gazette notice is checked.

**Disposition:** The successor-host correction merged in PR #101 is supported for domain/authority mapping. This does not verify passport/visa fees or service requirements, and the four legacy source rows remain held until current service pages and high-impact instruments are independently assessed.

References:
- Act text (vLex): https://vlex.com/vid/immigration-and-citizenship-service-923861760
- Auditor-General Part IV report: https://ago.gov.pg/wp-content/uploads/2024/02/Part-IV-Report-2022.pdf
- ICSA domain-transition notice: https://icsa.gov.pg/news/welcome-to-the-new-icsa-website-and-the-new-myicsa

## 3. RTA — the 2018 revised fee schedule clarifies the apparent regulation-reference issue

The RTA driver-licensing page states that driver licensing is governed by the Road Traffic Rules — Licensing of Drivers 2017, and that fees are prescribed by the Road Traffic (Fees and Charges) Regulation 2017. It also states that RTA has overall responsibility and that MVIL and some provincial governments deliver the service.

The separate RTA Regulations page says the regulations came into effect on 1 June 2018 and explicitly notes that the schedule in the Regulation was replaced by the Schedule of Fees from 1 June 2018. The linked revised schedule PDF identifies fees under the Road Traffic Act 2014 and Road Traffic Rules.

This is an important versioning distinction: the 2017 regulation remains the named instrument, but the fee schedule in its original form was replaced from 1 June 2018. The current fee source should therefore be the official revised schedule, not an old unamended schedule.

**Disposition:** The legal-reference ambiguity is substantially clarified by the official RTA Regulations page and revised schedule. However, the production source fetcher previously failed TLS certificate verification on the RTA domain. Do not bypass TLS. Keep the registry source held until the certificate validates in the actual fetch environment and the linked rule/schedule files can be fetched and checked.

References:
- RTA Regulations page: https://www.rta.gov.pg/resources/regulations/
- RTA revised fee schedule PDF: https://rta.gov.pg/pdfs/licences%26approvals/RT%28FeesAndCharges%29Regulation2017.pdf
- RTA driver licensing page: https://www.rta.gov.pg/licences-approvals/driver-licensing/

## 4. Customs — consolidated law is not recent enough to settle current requirements

The Customs Service's own legislation page describes the Customs Act 1951 as current to January 2021 and the Customs Import & Export Tariff Act as revised January 2022. The official importer/exporter service page and 2023 G26 form are current operational evidence, but they do not establish whether later amendments, directions or procedural changes have occurred after those consolidated law dates.

**Disposition:** Keep the Customs source held until current amendments and the operative G26 version are confirmed by Customs. Do not treat the 2023 form alone as proof that the whole procedure is current.

References:
- Customs legislation page: https://www.customs.gov.pg/resources/legislations
- Customs registration page: https://www.customs.gov.pg/trade/tin_reg
- Customs G26 updated 2023: https://www.customs.gov.pg/pdf/form/G26%20FORM%20-%20Updated%202023.pdf

## 5. RPNGC — fee and processing claims still lack a verified controlling instrument

The current RPNGC police-clearance page lists K65 for several character checks, K100 for a police crime report, and one- or two-week processing estimates. A current official controlling fee instrument or gazetted fee schedule was not located in this research pass. The page itself has no clear publication/update date.

**Disposition:** Keep the source held. Treat the fee and processing claims as unverified operational page statements until RPNGC or the relevant government finance authority confirms the controlling fee and current schedule.

Reference:
- RPNGC police clearance: https://rpngc.gov.pg/advice-services/police-clearance/

## 6. Overall evidence decision

No new source is eligible for activation from this research pass. The evidence improves source mapping and identifies specific legal candidates, but:
- the PNGCIR Act commencement notice remains missing;
- the ICSA Act commencement date has a discrepancy across references;
- Customs law consolidation is dated January 2021;
- RPNGC fee authority remains unverified;
- RTA's official fee-schedule history is clearer, but TLS verification in the production fetch environment remains a blocker;
- high-impact IRC and ICSA service fees/forms still require exact instrument and currentness checks.

No Supabase data was modified. No source URLs, classes, statuses, active pointers or assessment gates were changed. No migration, source activation or production deployment was performed.
