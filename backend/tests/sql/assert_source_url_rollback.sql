DO $assert$
DECLARE
    restored_rows integer;
    forward_rows integer;
    rollback_rows integer;
BEGIN
    SELECT count(*) INTO restored_rows
    FROM private.source_registry
    WHERE registered_url IN (
        'https://customs.gov.pg/ict/tin_reg',
        'https://www.education.gov.pg/admin/images/products/03_02_26%20_N_MPS_on%20GFEP_202695.pdf',
        'https://ica.gov.pg/passport/applying-for-a-png-passport',
        'https://ica.gov.pg/visa-information/migration-service-fees',
        'https://www.ipa.gov.pg/public/prescribedforms.aspx',
        'https://static.irc.gov.pg/2021/December/E6wskE-media-IRC-TIN4I-Registration.pdf',
        'https://www.pngcir.gov.pg',
        'https://pngcir.gov.pg/nid-registration-information',
        'https://rpngc.gov.pg/advice-services/epolice-clearance',
        'https://www.rpngc.gov.pg/?p=251',
        'https://rta.gov.pg/licences-approvals/driver-licensing/'
    );
    IF restored_rows <> 11 THEN
        RAISE EXCEPTION 'Rollback rehearsal expected 11 original URLs, found %', restored_rows;
    END IF;

    SELECT count(*) INTO forward_rows
    FROM private.source_registry_url_audit
    WHERE change_set = 'source-registry-url-corrections-2026-12-03-v1'
      AND action = 'forward';
    SELECT count(*) INTO rollback_rows
    FROM private.source_registry_url_audit
    WHERE change_set = 'source-registry-url-corrections-2026-12-03-v1'
      AND action = 'rollback';
    IF forward_rows <> 11 OR rollback_rows <> 11 THEN
        RAISE EXCEPTION 'Rollback audit history mismatch: forward %, rollback %',
            forward_rows, rollback_rows;
    END IF;

    IF to_regclass('private.source_registry_url_audit') IS NULL THEN
        RAISE EXCEPTION 'Rollback deleted the audit table';
    END IF;
END;
$assert$;
