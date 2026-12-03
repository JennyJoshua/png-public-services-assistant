DO $assert$
DECLARE
    changed_rows integer;
    audit_rows integer;
    pending_rows integer;
    rls_enabled boolean;
BEGIN
    SELECT count(*) INTO changed_rows
    FROM private.source_registry
    WHERE registered_url IN (
        'https://www.customs.gov.pg/trade/tin_reg',
        'https://education.gov.pg/admin/images/products/03_02_26%20_N_MPS_on%20GFEP_202695.pdf',
        'https://icsa.gov.pg/passports/apply-for-or-renew-a-passport',
        'https://icsa.gov.pg/visas/visa-fees',
        'https://www.ipa.gov.pg/public/help.aspx?cn=FormsForDownload',
        'https://irc.gov.pg/api/public/documents/form/33/e6wske-media-irc-tin4i-registration.pdf',
        'https://pngcir.gov.pg/',
        'https://pngcir.gov.pg/nid-registration-information/',
        'https://rpngc.gov.pg/advice-services/epolice-clearance/',
        'https://rpngc.gov.pg/advice-services/police-clearance/',
        'https://www.rta.gov.pg/licences-approvals/driver-licensing/'
    );
    IF changed_rows <> 11 THEN
        RAISE EXCEPTION 'Forward rehearsal expected 11 new URLs, found %', changed_rows;
    END IF;

    SELECT count(*) INTO audit_rows
    FROM private.source_registry_url_audit
    WHERE change_set = 'source-registry-url-corrections-2026-12-03-v1'
      AND action = 'forward';
    IF audit_rows <> 11 THEN
        RAISE EXCEPTION 'Forward rehearsal expected 11 audit rows, found %', audit_rows;
    END IF;

    SELECT count(*) INTO pending_rows
    FROM private.source_registry
    WHERE status = 'pending_review'
      AND source_class = 'unverified_unsafe'
      AND canonical_url IS NULL
      AND active_version_id IS NULL;
    IF pending_rows <> 11 THEN
        RAISE EXCEPTION 'Forward rehearsal changed held-state fields; pending held rows: %', pending_rows;
    END IF;

    SELECT c.relrowsecurity INTO rls_enabled
    FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'private' AND c.relname = 'source_registry_url_audit';
    IF rls_enabled IS DISTINCT FROM true THEN
        RAISE EXCEPTION 'Audit table RLS is not enabled';
    END IF;

    IF NOT has_table_privilege('service_role', 'private.source_registry_url_audit', 'SELECT')
       OR has_table_privilege('service_role', 'private.source_registry_url_audit', 'INSERT')
       OR has_table_privilege('service_role', 'private.source_registry_url_audit', 'UPDATE')
       OR has_table_privilege('service_role', 'private.source_registry_url_audit', 'DELETE')
       OR has_table_privilege('anon', 'private.source_registry_url_audit', 'SELECT')
       OR has_table_privilege('authenticated', 'private.source_registry_url_audit', 'SELECT') THEN
        RAISE EXCEPTION 'Audit table access grants do not match the private read-only design';
    END IF;
END;
$assert$;
