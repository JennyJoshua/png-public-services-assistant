-- Disposable PostgreSQL fixture for the source URL correction SQL rehearsal.
CREATE ROLE anon NOLOGIN;
CREATE ROLE authenticated NOLOGIN;
CREATE ROLE service_role NOLOGIN;

CREATE SCHEMA private;
GRANT USAGE ON SCHEMA private TO service_role;

CREATE TABLE private.source_registry (
    id uuid PRIMARY KEY,
    source_key text NOT NULL UNIQUE,
    registered_url text NOT NULL UNIQUE,
    canonical_url text,
    source_class text NOT NULL,
    status text NOT NULL,
    active_version_id uuid
);

INSERT INTO private.source_registry
    (id, source_key, registered_url, canonical_url, source_class, status, active_version_id)
VALUES
('7c2040b3-c9dd-48ad-9407-4db171864636', 'customs-import-export-registration', 'https://customs.gov.pg/ict/tin_reg', NULL, 'unverified_unsafe', 'pending_review', NULL),
('106be088-dfeb-4d70-bc31-bbdafd3cd647', 'education-2026-free-education-policy', 'https://www.education.gov.pg/admin/images/products/03_02_26%20_N_MPS_on%20GFEP_202695.pdf', NULL, 'unverified_unsafe', 'pending_review', NULL),
('53374041-d961-4c34-8f36-aeeb7d9a3926', 'ica-passport-application', 'https://ica.gov.pg/passport/applying-for-a-png-passport', NULL, 'unverified_unsafe', 'pending_review', NULL),
('de9aa19d-ffb9-44d1-901d-72fb97f1c26f', 'ica-visa-migration-fees', 'https://ica.gov.pg/visa-information/migration-service-fees', NULL, 'unverified_unsafe', 'pending_review', NULL),
('21586ad7-c639-4497-a438-e431325d2545', 'ipa-prescribed-forms', 'https://www.ipa.gov.pg/public/prescribedforms.aspx', NULL, 'unverified_unsafe', 'pending_review', NULL),
('ad23b002-5cc0-4008-9de5-6af38b149256', 'irc-tin4i-registration-form', 'https://static.irc.gov.pg/2021/December/E6wskE-media-IRC-TIN4I-Registration.pdf', NULL, 'unverified_unsafe', 'pending_review', NULL),
('ce8b8361-d8ea-43ea-9c57-99d53d0bfef5', 'pngcir-official-home', 'https://www.pngcir.gov.pg', NULL, 'unverified_unsafe', 'pending_review', NULL),
('04d283cf-cb5f-4e00-bbb1-2438fb549722', 'pngcir-nid-registration', 'https://pngcir.gov.pg/nid-registration-information', NULL, 'unverified_unsafe', 'pending_review', NULL),
('42ea10d6-e1a1-41e1-aa9e-e7e012d19de8', 'rpngc-epolice-clearance', 'https://rpngc.gov.pg/advice-services/epolice-clearance', NULL, 'unverified_unsafe', 'pending_review', NULL),
('dfd6fe03-029b-461e-94a3-7e664a32b318', 'rpngc-police-clearance', 'https://www.rpngc.gov.pg/?p=251', NULL, 'unverified_unsafe', 'pending_review', NULL),
('e84a53cf-098d-4ff1-bad1-1e611a80a7cd', 'rta-driver-licensing', 'https://rta.gov.pg/licences-approvals/driver-licensing/', NULL, 'unverified_unsafe', 'pending_review', NULL);
