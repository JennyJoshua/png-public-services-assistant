-- PREPARATION ONLY. Do not execute without separate owner approval.
-- Changes registered_url for exactly 11 held source rows; no activation or refresh.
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
    conflict_url text;
BEGIN
    IF to_regclass('private.source_registry') IS NULL THEN
        RAISE EXCEPTION 'private.source_registry is missing';
    END IF;
    IF to_regclass('private.source_registry_url_audit') IS NOT NULL THEN
        RAISE EXCEPTION 'Audit table already exists; inspect history before proceeding';
    END IF;

    SELECT count(*) INTO matched_rows
    FROM _source_url_map m
    JOIN private.source_registry r
      ON r.id = m.id AND r.source_key = m.source_key
     AND r.registered_url = m.old_url
     AND r.status = 'pending_review'
     AND r.source_class = 'unverified_unsafe'
     AND r.canonical_url IS NULL
     AND r.active_version_id IS NULL;
    IF matched_rows <> 11 THEN
        RAISE EXCEPTION 'Expected 11 exact pending rows; found %', matched_rows;
    END IF;

    SELECT m.new_url INTO conflict_url
    FROM _source_url_map m
    JOIN private.source_registry other
      ON other.registered_url = m.new_url AND other.id <> m.id
    LIMIT 1;
    IF conflict_url IS NOT NULL THEN
        RAISE EXCEPTION 'Proposed URL already belongs to another registry row: %', conflict_url;
    END IF;
END;
$preflight$;

CREATE TABLE private.source_registry_url_audit (
    audit_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    change_set text NOT NULL,
    action text NOT NULL CHECK (action IN ('forward', 'rollback')),
    source_id uuid NOT NULL REFERENCES private.source_registry(id) ON DELETE RESTRICT,
    source_key text NOT NULL,
    old_registered_url text NOT NULL,
    new_registered_url text NOT NULL,
    changed_at timestamptz NOT NULL DEFAULT now(),
    changed_by text NOT NULL DEFAULT current_user,
    CHECK (old_registered_url <> new_registered_url)
);

ALTER TABLE private.source_registry_url_audit ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE private.source_registry_url_audit FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT ON TABLE private.source_registry_url_audit TO service_role;
CREATE POLICY source_registry_url_audit_service_role_select
    ON private.source_registry_url_audit
    FOR SELECT TO service_role USING (true);

COMMENT ON TABLE private.source_registry_url_audit IS
    'Append-only source URL correction history. No automatic purge; retain until a separately approved retention schedule is adopted.';

INSERT INTO private.source_registry_url_audit
    (change_set, action, source_id, source_key, old_registered_url, new_registered_url)
SELECT
    'source-registry-url-corrections-2026-12-03-v1',
    'forward', r.id, r.source_key, r.registered_url, m.new_url
FROM _source_url_map m
JOIN private.source_registry r
  ON r.id = m.id AND r.source_key = m.source_key AND r.registered_url = m.old_url;

DO $apply$
DECLARE
    changed_rows integer;
BEGIN
    UPDATE private.source_registry r
       SET registered_url = m.new_url
    FROM _source_url_map m
    WHERE r.id = m.id
      AND r.source_key = m.source_key
      AND r.registered_url = m.old_url
      AND r.status = 'pending_review'
      AND r.source_class = 'unverified_unsafe'
      AND r.canonical_url IS NULL
      AND r.active_version_id IS NULL;
    GET DIAGNOSTICS changed_rows = ROW_COUNT;
    IF changed_rows <> 11 THEN
        RAISE EXCEPTION 'Expected 11 URL changes; applied %', changed_rows;
    END IF;
END;
$apply$;

COMMIT;
