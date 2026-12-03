-- PREPARATION ONLY. Execute only after a separately approved rollback decision.
-- Restores the original 11 registered_url values and retains all audit history.
BEGIN;

CREATE TEMP TABLE _source_url_map (
    id uuid PRIMARY KEY,
    source_key text NOT NULL UNIQUE,
    old_url text NOT NULL UNIQUE,
    new_url text NOT NULL UNIQUE
) ON COMMIT DROP;

INSERT INTO _source_url_map (id, source_key, old_url, new_url) VALUES
('7c2040b3-c9dd-48ad-9407-4db171864636', 'customs-import-export-registration', 'https://customs.gov.pg/ict/tin_reg', 'https://www.customs.gov.pg/trade/tin_reg'),
('106be088-dfeb-4d70-bc31-bbdafd3cd647', 'education-2026-free-education-policy', 'https://www.education.gov.pg/admin/images/products/03_02_26%20_N_MPS_on%20GFEP_202695.pdf', 'https://education.gov.pg/admin/images/products/03_02_26%20_N_MPS_on%20GFEP_202695.pdf'),
('53374041-d961-4c34-8f36-aeeb7d9a3926', 'ica-passport-application', 'https://ica.gov.pg/passport/applying-for-a-png-passport', 'https://icsa.gov.pg/passports/apply-for-or-renew-a-passport'),
('de9aa19d-ffb9-44d1-901d-72fb97f1c26f', 'ica-visa-migration-fees', 'https://ica.gov.pg/visa-information/migration-service-fees', 'https://icsa.gov.pg/visas/visa-fees'),
('21586ad7-c639-4497-a438-e431325d2545', 'ipa-prescribed-forms', 'https://www.ipa.gov.pg/public/prescribedforms.aspx', 'https://www.ipa.gov.pg/public/help.aspx?cn=FormsForDownload'),
('ad23b002-5cc0-4008-9de5-6af38b149256', 'irc-tin4i-registration-form', 'https://static.irc.gov.pg/2021/December/E6wskE-media-IRC-TIN4I-Registration.pdf', 'https://irc.gov.pg/api/public/documents/form/33/e6wske-media-irc-tin4i-registration.pdf'),
('ce8b8361-d8ea-43ea-9c57-99d53d0bfef5', 'pngcir-official-home', 'https://www.pngcir.gov.pg', 'https://pngcir.gov.pg/'),
('04d283cf-cb5f-4e00-bbb1-2438fb549722', 'pngcir-nid-registration', 'https://pngcir.gov.pg/nid-registration-information', 'https://pngcir.gov.pg/nid-registration-information/'),
('42ea10d6-e1a1-41e1-aa9e-e7e012d19de8', 'rpngc-epolice-clearance', 'https://rpngc.gov.pg/advice-services/epolice-clearance', 'https://rpngc.gov.pg/advice-services/epolice-clearance/'),
('dfd6fe03-029b-461e-94a3-7e664a32b318', 'rpngc-police-clearance', 'https://www.rpngc.gov.pg/?p=251', 'https://rpngc.gov.pg/advice-services/police-clearance/'),
('e84a53cf-098d-4ff1-bad1-1e611a80a7cd', 'rta-driver-licensing', 'https://rta.gov.pg/licences-approvals/driver-licensing/', 'https://www.rta.gov.pg/licences-approvals/driver-licensing/');


DO $preflight$
DECLARE
    matched_rows integer;
    forward_rows integer;
    rollback_rows integer;
    conflict_url text;
BEGIN
    IF to_regclass('private.source_registry_url_audit') IS NULL THEN
        RAISE EXCEPTION 'URL audit table is missing; no valid forward change can be confirmed';
    END IF;

    SELECT count(*) INTO forward_rows
    FROM private.source_registry_url_audit
    WHERE change_set = 'source-registry-url-corrections-2026-12-03-v1' AND action = 'forward';
    SELECT count(*) INTO rollback_rows
    FROM private.source_registry_url_audit
    WHERE change_set = 'source-registry-url-corrections-2026-12-03-v1' AND action = 'rollback';
    IF forward_rows <> 11 OR rollback_rows <> 0 THEN
        RAISE EXCEPTION 'Expected 11 forward audit records and zero rollback records; found %, %',
            forward_rows, rollback_rows;
    END IF;

    IF EXISTS (
        SELECT 1
        FROM _source_url_map m
        WHERE NOT EXISTS (
            SELECT 1
            FROM private.source_registry_url_audit a
            WHERE a.change_set = 'source-registry-url-corrections-2026-12-03-v1'
              AND a.action = 'forward'
              AND a.source_id = m.id
              AND a.source_key = m.source_key
              AND a.old_registered_url = m.old_url
              AND a.new_registered_url = m.new_url
        )
    ) THEN
        RAISE EXCEPTION 'Forward audit history does not match the exact 11-row correction map';
    END IF;

    SELECT count(*) INTO matched_rows
    FROM _source_url_map m
    JOIN private.source_registry r
      ON r.id = m.id AND r.source_key = m.source_key
     AND r.registered_url = m.new_url
     AND r.status = 'pending_review'
     AND r.source_class = 'unverified_unsafe'
     AND r.canonical_url IS NULL
     AND r.active_version_id IS NULL;
    IF matched_rows <> 11 THEN
        RAISE EXCEPTION 'Rollback requires all 11 rows to remain unchanged and held; found %', matched_rows;
    END IF;

    SELECT m.old_url INTO conflict_url
    FROM _source_url_map m
    JOIN private.source_registry other
      ON other.registered_url = m.old_url AND other.id <> m.id
    LIMIT 1;
    IF conflict_url IS NOT NULL THEN
        RAISE EXCEPTION 'Original URL has since been registered elsewhere: %', conflict_url;
    END IF;
END;
$preflight$;

INSERT INTO private.source_registry_url_audit
    (change_set, action, source_id, source_key, old_registered_url, new_registered_url)
SELECT
    'source-registry-url-corrections-2026-12-03-v1',
    'rollback', r.id, r.source_key, r.registered_url, m.old_url
FROM _source_url_map m
JOIN private.source_registry r
  ON r.id = m.id AND r.source_key = m.source_key AND r.registered_url = m.new_url;

DO $restore$
DECLARE
    changed_rows integer;
BEGIN
    UPDATE private.source_registry r
       SET registered_url = m.old_url
    FROM _source_url_map m
    WHERE r.id = m.id
      AND r.source_key = m.source_key
      AND r.registered_url = m.new_url
      AND r.status = 'pending_review'
      AND r.source_class = 'unverified_unsafe'
      AND r.canonical_url IS NULL
      AND r.active_version_id IS NULL;
    GET DIAGNOSTICS changed_rows = ROW_COUNT;
    IF changed_rows <> 11 THEN
        RAISE EXCEPTION 'Expected 11 URL restorations; applied %', changed_rows;
    END IF;
END;
$restore$;

COMMIT;
