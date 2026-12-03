# Source-fetch remediation findings — 3 December 2026

## Scope and safety

This batch investigates the source-fetch failures identified by the 2 December 2026 refresh records. It makes no source-registry, database, migration, deployment, activation, or secret changes. The 18 source rows remain pending review and no source is approved for retrieval.

## Findings

### RTA driver-licensing source

The last recorded database refresh returned:

- Registered URL: `https://rta.gov.pg/licences-approvals/driver-licensing/`
- Failure: `[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: certificate has expired`
- HTTP status: none; the TLS handshake failed before an HTTP response.

The corresponding `www` host currently exposes the official driver-licensing page and identifies the Road Traffic Rules — Licensing of Drivers 2017 as the applicable rule. The official schedule page on `www.rta.gov.pg` identifies the Road Traffic (Fees and Charges) Regulation 2017 and lists the learner/provisional fee at K70 and full-licence fees from K70 to K280.

The technical conclusion is narrow: the registered non-`www` page's TLS failure must not be bypassed. The `www` host is a plausible official canonical-host correction, but changing the registered URL and verification-plan mapping must be handled as a separately reviewed registry update. The current legal-evidence discrepancy between the 2017 fee schedule and the 2015 references inside the rules PDF remains an independent hold.

### Education 2026 policy

The stored `www.education.gov.pg` PDF URL returned HTTP 404 in the last refresh. The current official PDF is indexed at the non-`www` `education.gov.pg` host. It identifies itself as Ministerial Policy Statement 01/2026, Government Free Education Policy for 2026, and is signed 27 January 2026.

This confirms a canonical-host/path correction candidate, not permission to update the hosted registry. The row remains pending review until its registered URL is updated through the approved database change process and its exact document identity is rechecked by the production fetcher.

### IRC forms

The last refresh showed HTTP 200 but no usable text for the generic IRC tax-forms page. The current IRC taxpayer-identification forms catalogue is a JavaScript-rendered page; a non-JavaScript fetch receives an application-shell message rather than the catalogue contents. The catalogue currently lists TIN1 and TIN2 PDFs and electronic XLSX forms, plus a TIN1 taxpayer guide.

The safer remediation is to register narrowly scoped direct official document URLs as separate source records after verifying their exact asset URLs and revision metadata. Do not treat a JavaScript shell as successful evidence and do not activate the generic catalogue row.

The earlier TIN4I AES extraction error was recorded before the later PDF decryption dependency fix was verified in the codebase. It must be rechecked on a future scheduled refresh; no manual refresh was triggered in this batch.

## Code change in this branch

The source-fetch exception policy now identifies certificate-validation failures as:

- reason code: `tls_certificate_validation_failed`
- severity: `critical`
- retryable: `true`

This keeps the issue visible as a security-critical blocker while allowing the scheduled retry/backoff policy to detect recovery after the website owner renews or repairs the certificate chain. It does not disable TLS verification, change fetch destinations, or permit source activation.

A regression test covers the exact expired-certificate error recorded for RTA.

## Remaining gates

1. Wait for the RTA certificate chain or approved canonical host to be corrected; preserve TLS verification.
2. Apply the education non-`www` URL correction only through an approved hosted source-registry update.
3. Replace the generic IRC forms source with verified, narrowly scoped direct-document records through the approved registry process.
4. Recheck the TIN4I PDF extraction on the next scheduled refresh after the dependency fix.
5. Keep all affected rows pending review until authority, currentness, scope, and cross-document conflict gates pass.

## Explicit non-actions

- No Supabase writes or migrations.
- No manual source refresh or refresh-triggering workflow dispatch.
- No source activation, deactivation, or canonical URL update.
- No Render deployment.
- No TLS verification bypass or insecure HTTP fallback.
