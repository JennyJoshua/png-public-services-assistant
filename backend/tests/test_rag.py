from app.rag import _page_text, _rank_passages
from app.source_registry import SOURCES


def test_page_text_removes_navigation_and_scripts() -> None:
    html = """
    <html><head><title>Agency page</title></head><body>
      <nav>Navigation noise</nav>
      <main><p>The agency provides business registration services to applicants.</p></main>
      <script>ignore this script content</script>
    </body></html>
    """
    text, title = _page_text(html)
    assert title == "Agency page"
    assert "business registration" in text
    assert "Navigation noise" not in text
    assert "ignore this script" not in text


def test_page_text_preserves_paragraphs_and_list_items_as_separate_blocks() -> None:
    html = """
    <html><body><main>
      <h2>How to register</h2>
      <p>Download the official registration form and complete the required details.</p>
      <ol>
        <li>Lodge the completed form at the nearest registry office.</li>
        <li>Attend in person for fingerprint and identity capture.</li>
      </ol>
    </main></body></html>
    """
    text, _ = _page_text(html)
    blocks = text.splitlines()
    assert blocks == [
        "How to register",
        "Download the official registration form and complete the required details.",
        "Lodge the completed form at the nearest registry office.",
        "Attend in person for fingerprint and identity capture.",
    ]


def test_rank_passages_returns_relevant_source_excerpt() -> None:
    pages = [{
        "institution": "Example Agency",
        "title": "Business Registration",
        "url": "https://example.gov.pg/business",
        "publication_date": None,
        "last_checked_at": "2026-11-13T00:00:00+00:00",
        "text": (
            "The Companies Office administers business registration and maintains "
            "the national register of companies and business names.\n"
            "The weather is usually warm during the wet season."
        ),
    }]
    results = _rank_passages("How does business registration work?", pages)
    assert results
    assert "business registration" in results[0]["text"].lower()
    assert results[0]["source"]["institution"] == "Example Agency"


def test_rank_passages_returns_empty_when_no_query_overlap() -> None:
    pages = [{
        "institution": "Example Agency",
        "title": "Page",
        "url": "https://example.gov.pg/",
        "publication_date": None,
        "last_checked_at": "2026-11-13T00:00:00+00:00",
        "text": "The department publishes annual statistics about rainfall patterns.",
    }]
    assert _rank_passages("How can I renew a passport?", pages) == []


def test_pngcir_is_an_explicit_curated_source_set() -> None:
    pngcir_urls = {source.url for source in SOURCES if source.institution == "PNGCIR"}
    assert pngcir_urls == {
        "https://pngcir.gov.pg/nid-registration-information/",
        "https://pngcir.gov.pg/",
    }


def test_national_id_question_ranks_official_registration_instructions() -> None:
    pages = [{
        "institution": "Papua New Guinea Civil and Identity Registry",
        "title": "PNGCIR — NID Registration Information",
        "url": "https://pngcir.gov.pg/nid-registration-information//",
        "publication_date": None,
        "last_checked_at": "2026-11-13T00:00:00+00:00",
        "text": (
            "Full online registration is not possible because every citizen must provide "
            "fingerprint and ID capture in person.\n"
            "Normal registration: Download the Registration Form, fill in the details "
            "and lodge it at your nearest Civil and Identity Registry Office.\n"
            "National Identity Card Information is for applicants 18 years and above only."
        ),
    }, {
        "institution": "Example News",
        "title": "National Identity Card holder",
        "url": "https://example.org/news",
        "publication_date": None,
        "last_checked_at": "2026-11-13T00:00:00+00:00",
        "text": "A National Identity Card holder may be asked to provide identification as a witness.",
    }]
    results = _rank_passages("How do I apply for a National ID?", pages)
    assert results
    assert any(
        item["source"]["institution"] == "Papua New Guinea Civil and Identity Registry"
        and "lodge it at your nearest Civil and Identity Registry Office" in item["text"]
        for item in results
    )


def test_national_id_query_keeps_registration_form_and_in_person_capture_passages() -> None:
    page = {
        "institution": "Papua New Guinea Civil and Identity Registry",
        "title": "PNGCIR — NID Registration Information",
        "url": "https://pngcir.gov.pg/nid-registration-information//",
        "publication_date": None,
        "last_checked_at": "2026-11-13T00:00:00+00:00",
        "text": (
            "Normal registration: Download the Registration Form, fill in the details "
            "and lodge it at your nearest Civil and Identity Registry Office.\n"
            "Full online registration is not possible because fingerprint and ID capture "
            "must be completed in person."
        ),
    }
    results = _rank_passages("How do I apply for a National ID?", [page])
    assert len(results) == 2
    assert "Registration Form" in results[0]["text"]
    assert "fingerprint and ID capture" in results[1]["text"]



def test_nid_abbreviation_ranks_official_registration_instructions() -> None:
    page = {
        "institution": "Papua New Guinea Civil and Identity Registry",
        "title": "PNGCIR — NID Registration Information",
        "url": "https://pngcir.gov.pg/nid-registration-information//",
        "publication_date": None,
        "last_checked_at": "2026-11-13T00:00:00+00:00",
        "text": (
            "Normal registration: Download the Registration Form, fill in the details "
            "and lodge it at your nearest Civil and Identity Registry Office.\n"
            "Full online registration is not possible because fingerprint and ID capture "
            "must be completed in person."
        ),
    }
    results = _rank_passages("How do I apply for an NID?", [page])
    assert len(results) == 2
    assert "Registration Form" in results[0]["text"]
    assert "fingerprint and ID capture" in results[1]["text"]


def test_identity_card_wording_matches_registered_vocabulary_aliases() -> None:
    page = {
        "institution": "Papua New Guinea Civil and Identity Registry",
        "title": "PNGCIR — NID Registration Information",
        "url": "https://pngcir.gov.pg/nid-registration-information//",
        "publication_date": None,
        "last_checked_at": "2026-11-13T00:00:00+00:00",
        "text": (
            "Normal registration: Download the Registration Form, fill in the details "
            "and lodge it at your nearest Civil and Identity Registry Office."
        ),
    }
    results = _rank_passages("How do I get an identity card?", [page])
    assert results
    assert results[0]["source"]["institution"] == "Papua New Guinea Civil and Identity Registry"
    assert "Registration Form" in results[0]["text"]


def test_ipa_business_registration_sources_are_curated() -> None:
    ipa_urls = {source.url for source in SOURCES if source.institution == "IPA"}
    assert ipa_urls == {
        "https://www.ipa.gov.pg/public/help.aspx?cn=FormsForDownload",
        "https://www.ipa.gov.pg/Documentation/PG/PublicNotices/TransitionalUpdateOnIPANewOnlineRegistrySystem.pdf",
    }


def test_business_registration_question_ranks_ipa_prerequisites() -> None:
    pages = [{
        "institution": "Investment Promotion Authority",
        "title": "IPA — Business Name Registration and Company Incorporation Guide",
        "url": "https://www.ipa.gov.pg/public/howto.aspx?cn=RegisterBusinessName&ctk=CompanyHowTo",
        "publication_date": None,
        "last_checked_at": "2026-11-14T00:00:00+00:00",
        "text": (
            "Registering a business name requires up to three proposed names, "
            "the applicant name and address, and the name and address of each owner.\n"
            "Provide the principal place of business, additional business addresses, "
            "a postal address and the primary business activity.\n"
            "To incorporate a company, reserve the company name first and provide "
            "directors, shareholders, company addresses and a company constitution."
        ),
    }, {
        "institution": "PNG National Information Centre",
        "title": "National Information Centre",
        "url": "https://info.gov.pg/home/",
        "publication_date": None,
        "last_checked_at": "2026-11-14T00:00:00+00:00",
        "text": "The government provides many public services and information to citizens.",
    }]
    results = _rank_passages("What are the prerequisites of registering a business?", pages)
    assert results
    assert results[0]["source"]["institution"] == "Investment Promotion Authority"
    assert any("proposed names" in item["text"] for item in results)
    assert all(item["source"]["institution"] == "Investment Promotion Authority" for item in results)


def test_company_incorporation_question_ranks_company_requirements() -> None:
    page = {
        "institution": "Investment Promotion Authority",
        "title": "IPA — Business Name Registration and Company Incorporation Guide",
        "url": "https://www.ipa.gov.pg/public/howto.aspx?cn=RegisterBusinessName&ctk=CompanyHowTo",
        "publication_date": None,
        "last_checked_at": "2026-11-14T00:00:00+00:00",
        "text": (
            "To incorporate a company, reserve the proposed company name and wait for approval.\n"
            "Provide company contact details and addresses, directors, shareholders, "
            "and upload the company constitution."
        ),
    }
    results = _rank_passages("What do I need to incorporate a company?", [page])
    assert results
    assert any("directors, shareholders" in item["text"] for item in results)


def test_page_text_extracts_fee_table_rows() -> None:
    html = """
    <html><body><main>
      <table>
        <tr><th>Form</th><th>Online Fee</th><th>Paper Fee</th></tr>
        <tr><td>A-17</td><td>K150</td><td>K200</td></tr>
      </table>
    </main></body></html>
    """
    text, _ = _page_text(html)
    assert "Form: A-17" in text
    assert "Online Fee: K150" in text
    assert "Paper Fee: K200" in text


def test_nid_registration_does_not_trigger_ipa_business_boost() -> None:
    pages = [{
        "institution": "Papua New Guinea Civil and Identity Registry",
        "title": "PNGCIR — NID Registration Information",
        "url": "https://pngcir.gov.pg/nid-registration-information//",
        "publication_date": None,
        "last_checked_at": "2026-11-14T00:00:00+00:00",
        "text": "Download the National Identity registration form and lodge it at the registry office for fingerprint capture.",
    }, {
        "institution": "Investment Promotion Authority",
        "title": "IPA — Business Name Registration and Company Incorporation Guide",
        "url": "https://www.ipa.gov.pg/public/howto.aspx?cn=RegisterBusinessName&ctk=CompanyHowTo",
        "publication_date": None,
        "last_checked_at": "2026-11-14T00:00:00+00:00",
        "text": "Registering a business name requires proposed names, owner details and business addresses.",
    }]
    results = _rank_passages("How do I apply for a National ID?", pages)
    assert results
    assert results[0]["source"]["institution"] == "Papua New Guinea Civil and Identity Registry"



def test_generic_context_expansion_keeps_adjacent_application_checklist_items() -> None:
    page = {
        "institution": "Example Agency",
        "title": "Application requirements",
        "url": "https://example.gov.pg/apply",
        "publication_date": None,
        "last_checked_at": "2026-11-14T00:00:00+00:00",
        "text": (
            "Application requirements\n"
            "Applicant name and residential address.\n"
            "Names and addresses of all owners.\n"
            "Principal place of business and postal address.\n"
            "Description of the proposed activity.\n"
            "Declaration that the information is correct."
        ),
    }
    results = _rank_passages("What are the application requirements?", [page])
    retrieved = " ".join(item["text"] for item in results).lower()
    assert "applicant name and residential address" in retrieved
    assert "names and addresses of all owners" in retrieved
    assert "principal place of business" in retrieved
    assert "proposed activity" in retrieved
    assert "declaration" in retrieved



def test_short_meaningful_checklist_labels_are_not_discarded() -> None:
    page = {
        "institution": "Example Agency",
        "title": "Identification",
        "url": "https://example.org/identification",
        "publication_date": None,
        "last_checked_at": "2026-11-15T00:00:00+00:00",
        "text": "ID\nBring the original document to the counter.",
    }
    results = _rank_passages("What ID identification is required?", [page])
    assert any(item["text"] == "ID" for item in results)


def test_gov_hostname_does_not_create_an_authority_ranking_bonus() -> None:
    pages = [
        {
            "institution": "Example source A",
            "title": "Registration requirements",
            "url": "https://example.com/requirements",
            "publication_date": None,
            "last_checked_at": "2026-11-15T00:00:00+00:00",
            "text": "Applicants must submit the completed registration form.",
        },
        {
            "institution": "Example source B",
            "title": "Registration requirements",
            "url": "https://unreviewed.gov.pg/requirements",
            "publication_date": None,
            "last_checked_at": "2026-11-15T00:00:00+00:00",
            "text": "Applicants must submit the completed registration form.",
        },
    ]
    results = _rank_passages("What registration form must applicants submit?", pages)
    assert results[0]["source"]["institution"] == "Example source A"



def test_page_structure_retains_heading_hierarchy_and_table_context():
    from app.rag import _page_structure

    html = """
    <html><head><title>Licensing</title></head><body><main>
      <h1>Licensing</h1>
      <p>General licence information for applicants.</p>
      <h2>Eligibility</h2>
      <ul><li>Applicants must be registered in Papua New Guinea.</li></ul>
      <h2>Fees</h2>
      <table>
        <tr><th>Form</th><th>Fee</th></tr>
        <tr><td>F-10</td><td>K50</td></tr>
      </table>
    </main></body></html>
    """
    blocks, title = _page_structure(html)
    assert title == "Licensing"
    assert blocks[0] == {"text": "Licensing", "section_path": ("Licensing",)}
    assert blocks[1]["section_path"] == ("Licensing",)
    assert blocks[2]["section_path"] == ("Licensing", "Eligibility")
    assert blocks[3]["section_path"] == ("Licensing", "Eligibility")
    assert blocks[4]["section_path"] == ("Licensing", "Fees")
    assert blocks[5]["section_path"] == ("Licensing", "Fees")
    assert "Form: F-10" in blocks[5]["text"]
    assert "Fee: K50" in blocks[5]["text"]


def test_ranked_structured_passages_keep_section_path():
    from app.rag import _rank_passages

    page = {
        "institution": "Example Agency",
        "title": "Licensing",
        "url": "https://example.gov.pg/licensing",
        "publication_date": None,
        "last_checked_at": "2026-11-16T07:00:00+00:00",
        "text": "Licensing\nEligibility\nApplicants must be registered.",
        "blocks": [
            {"text": "Licensing", "section_path": ("Licensing",)},
            {"text": "Eligibility", "section_path": ("Licensing", "Eligibility")},
            {"text": "Applicants must be registered.", "section_path": ("Licensing", "Eligibility")},
        ],
    }
    results = _rank_passages("What are licensing eligibility requirements?", [page])
    assert results
    assert any(
        item["section_path"] == ("Licensing", "Eligibility")
        and "Applicants must be registered" in item["text"]
        for item in results
    )



def test_live_retrieval_excludes_pending_sources_before_model_generation(monkeypatch):
    import asyncio
    from app import rag

    page = {
        "institution": "PNGCIR",
        "title": "NID registration information",
        "url": "https://pngcir.gov.pg/nid-registration-information/",
        "final_url": "https://pngcir.gov.pg/nid-registration-information/",
        "content_type": "text/html; charset=utf-8",
        "publication_date": None,
        "last_checked_at": "2026-11-16T07:00:00+00:00",
        "text": "Applicants must lodge the completed form at the registry office.",
    }
    async def pages():
        return [page]

    async def forbidden_generation(*args, **kwargs):
        raise AssertionError("The model must not receive unreviewed source evidence")

    monkeypatch.setattr(rag, "get_source_pages", pages)
    monkeypatch.setattr(rag, "generate_answer", forbidden_generation)

    result = asyncio.run(rag.retrieve_answer("How do I apply for an NID?"))

    assert result["citations"] == []
    assert result["evidence"] == []
    assert "active, reviewed source" in result["answer"]
    assert any("Unreviewed or unclassified" in warning for warning in result["warnings"])


def test_eligibility_filter_excludes_pending_and_unclassified_registry_sources():
    from app.retrieval_pipeline import filter_eligible_source_pages

    page = {
        "url": "https://pngcir.gov.pg/nid-registration-information/",
        "final_url": "https://pngcir.gov.pg/nid-registration-information/",
        "last_checked_at": "2026-11-16T07:00:00+00:00",
        "text": "Applicants must lodge the completed form at the registry office.",
    }
    eligible_pages, eligible_documents = filter_eligible_source_pages([page])
    assert eligible_pages == []
    assert eligible_documents == []
