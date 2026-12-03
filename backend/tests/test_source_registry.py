from dataclasses import FrozenInstanceError
from pathlib import Path
import re
from urllib.parse import urlparse

import pytest

from app.source_registry import (
    ALLOWED_STATUS_TRANSITIONS,
    SOURCES,
    Source,
    transition_source_status,
)


EXPECTED_SOURCE_URLS = {
    ("ICA", "How to apply for a PNG passport"): "https://icsa.gov.pg/passports/apply-for-or-renew-a-passport",
    ("ICA", "Passport FAQ"): "https://ica.gov.pg/faq/passport",
    ("ICA", "Passport forms"): "https://ica.gov.pg/passport/application-forms",
    ("ICA", "Visa and migration fees"): "https://icsa.gov.pg/visas/visa-fees",
    ("PNGCIR", "Online birth and NID registration, witness rules"): "https://pngcir.gov.pg/nid-registration-information/",
    ("PNGCIR", "About the registry, contacts"): "https://pngcir.gov.pg/",
    ("RPNGC", "Online police clearance steps"): "https://rpngc.gov.pg/advice-services/epolice-clearance/",
    ("RPNGC", "Types of clearance and requirements"): "https://rpngc.gov.pg/advice-services/police-clearance/",
    ("RTA", "Driver licensing rules"): "https://www.rta.gov.pg/licences-approvals/driver-licensing/",
    ("IPA", "Forms and searches"): "https://www.ipa.gov.pg/public/help.aspx?cn=FormsForDownload",
    ("IPA", "New online registry (Dec 2022)"): "https://www.ipa.gov.pg/Documentation/PG/PublicNotices/TransitionalUpdateOnIPANewOnlineRegistrySystem.pdf",
    ("IRC", "TIN registration (VERIFY it loads)"): "https://irc.gov.pg/pages/know-your-taxes/tin-registration",
    ("IRC", "Tax forms (VERIFY it loads)"): "https://irc.gov.pg/tax-forms/",
    ("IRC", "Small business TIN form"): "https://irc.gov.pg/api/public/documents/form/33/e6wske-media-irc-tin4i-registration.pdf",
    ("Education", "2026 Free Education Policy"): "https://education.gov.pg/admin/images/products/03_02_26%20_N_MPS_on%20GFEP_202695.pdf",
    ("Education", "Fee policy and limits"): "https://education.gov.pg/Government-Tuition-Fee-Subsidy-Report/",
    ("Customs", "Importer/exporter registration"): "https://www.customs.gov.pg/trade/tin_reg",
    ("DICT", "e-Government portal progress"): "https://www.ict.gov.pg/a-digital-leap-for-png-dict-secretary-explains-progress-in-digital-government-journey/",
}


def test_registry_has_unique_exact_https_seed_urls():
    urls = [source.url for source in SOURCES]
    assert len(urls) == 18
    assert len(urls) == len(set(urls))
    assert all(urlparse(url).scheme == "https" for url in urls)


def test_sources_match_the_reviewed_row_mapping_manifest():
    actual = {(source.institution, source.title): source.url for source in SOURCES}
    assert actual == EXPECTED_SOURCE_URLS


def test_new_sources_default_to_pending_review_and_unknown_metadata():
    source = Source("Example PNG agency", "Example page", "https://example.gov.pg/page")
    assert source.status == "pending_review"
    for field in (
        "authority_tier", "document_type", "jurisdiction", "language",
        "publication_date", "effective_date", "last_fetched_at",
        "last_reviewed_at", "content_hash",
    ):
        assert getattr(source, field) is None


def test_existing_registry_does_not_invent_governance_metadata():
    for source in SOURCES:
        assert source.status == "pending_review"
        assert source.authority_tier is None
        assert source.document_type is None
        assert source.jurisdiction is None
        assert source.language is None
        assert source.publication_date is None
        assert source.effective_date is None
        assert source.last_fetched_at is None
        assert source.last_reviewed_at is None
        assert source.content_hash is None


def test_source_records_are_immutable():
    with pytest.raises(FrozenInstanceError):
        SOURCES[0].status = "active"


@pytest.mark.parametrize("status", ["active", "superseded", "broken", "pending_review"])
def test_source_status_values_are_supported(status):
    source = Source("Example PNG agency", "Example page", "https://example.gov.pg/page", status=status)
    assert source.status == status


def test_invalid_status_is_rejected_at_runtime():
    with pytest.raises(ValueError, match="unsupported source status"):
        Source("Example", "Page", "https://example.gov.pg/page", status="trusted")


def test_lifecycle_transition_policy_is_explicit():
    assert ALLOWED_STATUS_TRANSITIONS == {
        "pending_review": frozenset({"active", "broken"}),
        "active": frozenset({"pending_review", "broken", "superseded"}),
        "broken": frozenset({"pending_review"}),
        "superseded": frozenset({"pending_review"}),
    }


def test_pending_source_requires_review_timestamp_before_activation():
    source = SOURCES[0]
    with pytest.raises(ValueError, match="reviewed_at is required"):
        transition_source_status(source, "active")


def test_source_can_be_activated_after_explicit_review():
    source = SOURCES[0]
    reviewed = transition_source_status(
        source, "active", reviewed_at="2026-11-17T10:00:00+10:00"
    )
    assert reviewed.status == "active"
    assert reviewed.last_reviewed_at == "2026-11-17T10:00:00+10:00"
    assert source.status == "pending_review"


@pytest.mark.parametrize(
    ("initial", "target"),
    [
        ("pending_review", "superseded"),
        ("broken", "active"),
        ("superseded", "active"),
        ("broken", "superseded"),
    ],
)
def test_disallowed_lifecycle_transitions_are_rejected(initial, target):
    source = Source(
        "Example", "Page", "https://example.gov.pg/page", status=initial
    )
    with pytest.raises(ValueError, match="transition not allowed"):
        transition_source_status(source, target, reviewed_at="2026-11-17T10:00:00+10:00")


def test_broken_source_must_return_to_review_before_activation():
    source = Source("Example", "Page", "https://example.gov.pg/page", status="broken")
    reviewed = transition_source_status(source, "pending_review")
    active = transition_source_status(
        reviewed, "active", reviewed_at="2026-11-17T10:00:00+10:00"
    )
    assert active.status == "active"


def test_same_status_transition_is_idempotent():
    source = SOURCES[0]
    assert transition_source_status(source, "pending_review") is source



def _read_sql_source_map(path: Path):
    pattern = re.compile(
        r"^\\('([0-9a-f-]{36})', '([^']+)', '([^']+)', '([^']+)'\\)(?:,|;)$",
        re.MULTILINE,
    )
    return pattern.findall(path.read_text(encoding="utf-8"))


def test_forward_and_rollback_sql_share_the_same_exact_11_row_mapping():
    repo_root = Path(__file__).resolve().parents[2]
    sql_dir = repo_root / "docs" / "evaluation" / "sql"
    forward_rows = _read_sql_source_map(
        sql_dir / "source_registry_url_corrections_forward_2026-12-03.sql"
    )
    rollback_rows = _read_sql_source_map(
        sql_dir / "source_registry_url_corrections_rollback_2026-12-03.sql"
    )

    assert len(forward_rows) == 11
    assert forward_rows == rollback_rows
    assert len({row[0] for row in forward_rows}) == 11
    assert len({row[1] for row in forward_rows}) == 11
    assert len({row[3] for row in forward_rows}) == 11

    source_key_to_inventory_key = {
        "customs-import-export-registration": ("Customs", "Importer/exporter registration"),
        "education-2026-free-education-policy": ("Education", "2026 Free Education Policy"),
        "ica-passport-application": ("ICA", "How to apply for a PNG passport"),
        "ica-visa-migration-fees": ("ICA", "Visa and migration fees"),
        "ipa-prescribed-forms": ("IPA", "Forms and searches"),
        "irc-tin4i-registration-form": ("IRC", "Small business TIN form"),
        "pngcir-official-home": ("PNGCIR", "About the registry, contacts"),
        "pngcir-nid-registration": ("PNGCIR", "Online birth and NID registration, witness rules"),
        "rpngc-epolice-clearance": ("RPNGC", "Online police clearance steps"),
        "rpngc-police-clearance": ("RPNGC", "Types of clearance and requirements"),
        "rta-driver-licensing": ("RTA", "Driver licensing rules"),
    }
    for _, source_key, _, new_url in forward_rows:
        assert EXPECTED_SOURCE_URLS[source_key_to_inventory_key[source_key]] == new_url


def test_source_url_sql_keeps_every_target_in_the_held_state():
    repo_root = Path(__file__).resolve().parents[2]
    sql_dir = repo_root / "docs" / "evaluation" / "sql"
    for filename in (
        "source_registry_url_corrections_forward_2026-12-03.sql",
        "source_registry_url_corrections_rollback_2026-12-03.sql",
    ):
        sql = (sql_dir / filename).read_text(encoding="utf-8")
        assert "status = 'pending_review'" in sql
        assert "source_class = 'unverified_unsafe'" in sql
        assert "canonical_url IS NULL" in sql
        assert "active_version_id IS NULL" in sql
