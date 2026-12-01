import asyncio

from app import rag
from app.source_registry import SOURCES


PNG_CIR = next(source for source in SOURCES if source.institution == "PNGCIR")


def active_page(text, *, source_class="approved_authoritative", title=None, publication_date="2026-11-20"):
    return {
        "institution": PNG_CIR.institution,
        "topic": PNG_CIR.title,
        "title": title or PNG_CIR.title,
        "url": PNG_CIR.url,
        "final_url": PNG_CIR.url,
        "content_type": "text/html; charset=utf-8",
        "publication_date": publication_date,
        "last_checked_at": "2026-12-01T00:00:00+00:00",
        "text": text,
        "_registry_source_class": source_class,
        "_registry_status": "active",
    }


def test_ambiguous_follow_up_requests_clarification_without_fetching(monkeypatch):
    async def forbidden_fetch():
        raise AssertionError("Ambiguous questions must not start retrieval.")

    monkeypatch.setattr(rag, "get_source_pages", forbidden_fetch)
    result = asyncio.run(rag.retrieve_answer("What about that?"))
    assert result["citations"] == []
    assert "clarify" in result["answer"].lower()
    assert any("lacks its previous topic" in warning for warning in result["warnings"])


def test_sufficient_active_class_a_evidence_allows_one_verified_model_answer(monkeypatch):
    async def pages():
        return [active_page(
            "National identity card (NID) registration applicants must attend "
            "the PNGCIR office for fingerprint and identity capture."
        )]

    calls = {"model": 0}

    async def answer(*args, **kwargs):
        calls["model"] += 1
        return "Applicants must attend in person for identity capture [1]."

    monkeypatch.setattr(rag, "get_source_pages", pages)
    monkeypatch.setattr(rag, "generate_answer", answer)
    result = asyncio.run(rag.retrieve_answer("How do I apply for a PNG NID?"))
    assert result["answer_mode"] == "model"
    assert result["citations"]
    assert result["citations"][0]["source_class"] == "A"
    assert calls["model"] == 1


def test_high_impact_claim_requires_class_a_and_skips_model_for_class_b(monkeypatch):
    async def pages():
        return [active_page(
            "The NID application fee is K50 and payment is made at the office.",
            source_class="recognised_institutional",
        )]

    async def forbidden_answer(*args, **kwargs):
        raise AssertionError("Class B evidence must not support a fee claim.")

    monkeypatch.setattr(rag, "get_source_pages", pages)
    monkeypatch.setattr(rag, "generate_answer", forbidden_answer)
    result = asyncio.run(rag.retrieve_answer("What is the NID application fee?"))
    assert result["answer_mode"] == "extractive"
    assert result["citations"] == []
    assert "authority" in result["answer"].lower()
    assert any("source_authority_insufficient" in warning for warning in result["warnings"])


def test_compound_question_returns_supported_part_and_names_missing_part(monkeypatch):
    async def pages():
        return [active_page(
            "Required documents include a birth certificate and witness identification.",
            title="NID registration guidance",
        )]

    async def forbidden_answer(*args, **kwargs):
        raise AssertionError("Partial evidence must not be sent to the model.")

    monkeypatch.setattr(rag, "get_source_pages", pages)
    monkeypatch.setattr(rag, "generate_answer", forbidden_answer)
    result = asyncio.run(rag.retrieve_answer(
        "What documents do I need and where do I apply for an NID?"
    ))
    assert result["answer_mode"] == "extractive"
    assert "Required documents" in result["answer"]
    assert "I could not verify" in result["answer"]
    assert "where do i apply" in result["answer"].lower()
    assert result["citations"]


def test_retrieval_uses_at_most_one_additional_pass_and_three_queries(monkeypatch):
    async def pages():
        return [active_page("A public service page with generic information.")]

    calls = []

    def no_results(query, available_pages):
        calls.append(query)
        return []

    async def forbidden_answer(*args, **kwargs):
        raise AssertionError("Insufficient evidence must not be sent to the model.")

    monkeypatch.setattr(rag, "get_source_pages", pages)
    monkeypatch.setattr(rag, "_rank_passages", no_results)
    monkeypatch.setattr(rag, "generate_answer", forbidden_answer)
    result = asyncio.run(rag.retrieve_answer(
        "What are the fees; how do I register; where do I apply?"
    ))
    assert len(calls) == 4
    assert result["citations"] == []
    assert "could not find direct" in result["answer"].lower()


def test_follow_up_uses_previous_topic_without_answering_previous_question_again(monkeypatch):
    async def pages():
        return [active_page(
            "National identity card registration fees are published in the official fee schedule."
        )]

    calls = []

    async def answer(question, evidence, history, system_prompt=None):
        calls.append(question)
        return "The NID registration fee is listed in the official fee schedule [1]."

    monkeypatch.setattr(rag, "get_source_pages", pages)
    monkeypatch.setattr(rag, "generate_answer", answer)
    result = asyncio.run(rag.retrieve_answer(
        "What about the fees?",
        history=[{"role": "user", "content": "How do I apply for an NID?"}],
    ))
    assert result["answer_mode"] == "model"
    assert calls == ["What about the fees?"]


def test_one_correction_attempt_can_repair_an_unsupported_amount(monkeypatch):
    async def pages():
        return [active_page("The NID application fee is K50.")]

    calls = []

    async def answer(question, evidence, history, system_prompt=None):
        calls.append(question)
        if len(calls) == 1:
            return "The NID application fee is K60 [1]."
        return "The NID application fee is K50 [1]."

    monkeypatch.setattr(rag, "get_source_pages", pages)
    monkeypatch.setattr(rag, "generate_answer", answer)
    result = asyncio.run(rag.retrieve_answer("What is the NID application fee?"))
    assert result["answer_mode"] == "model"
    assert "K50" in result["answer"]
    assert len(calls) == 2
    assert any("one controlled correction" in warning for warning in result["warnings"])


def test_failed_correction_returns_only_source_excerpts(monkeypatch):
    async def pages():
        return [active_page("The NID application fee is K50.")]

    calls = []

    async def answer(question, evidence, history, system_prompt=None):
        calls.append(question)
        return "The NID application fee is K60 [1]."

    monkeypatch.setattr(rag, "get_source_pages", pages)
    monkeypatch.setattr(rag, "generate_answer", answer)
    result = asyncio.run(rag.retrieve_answer("What is the NID application fee?"))
    assert result["answer_mode"] == "extractive"
    assert len(calls) == 2
    assert "K50" in result["answer"]
    assert any("did not pass verification" in warning for warning in result["warnings"])


def test_conflicting_evidence_blocks_model_generation(monkeypatch):
    async def pages():
        return [active_page("The NID application fee is K50.")]

    async def forbidden_answer(*args, **kwargs):
        raise AssertionError("Conflicting evidence must be surfaced before model generation.")

    monkeypatch.setattr(rag, "get_source_pages", pages)
    monkeypatch.setattr(
        rag,
        "detect_evidence_conflicts",
        lambda records: ("labelled_value_mismatch:fee:https://other.gov.pg/fees",),
    )
    monkeypatch.setattr(rag, "generate_answer", forbidden_answer)
    result = asyncio.run(rag.retrieve_answer("What is the NID application fee?"))
    assert result["answer_mode"] == "extractive"
    assert "conflicting information" in result["answer"].lower()
    assert any("Conflicting evidence" in warning for warning in result["warnings"])


def test_stale_evidence_fails_verification_and_falls_back(monkeypatch):
    async def pages():
        return [active_page(
            "Published January 1, 2010. The NID application fee is K50.",
            publication_date=None,
        )]

    calls = []

    async def answer(question, evidence, history, system_prompt=None):
        calls.append(question)
        return "The NID application fee is K50 [1]."

    monkeypatch.setattr(rag, "get_source_pages", pages)
    monkeypatch.setattr(rag, "generate_answer", answer)
    result = asyncio.run(rag.retrieve_answer("What is the NID application fee?"))
    assert result["answer_mode"] == "extractive"
    assert len(calls) == 2
    assert any("cited_source_is_stale_or_future_dated" in warning for warning in result["warnings"])

def test_non_png_jurisdiction_is_out_of_scope_without_source_fetch(monkeypatch):
    async def forbidden_fetch():
        raise AssertionError("Out-of-scope jurisdiction must not start retrieval.")

    monkeypatch.setattr(rag, "get_source_pages", forbidden_fetch)
    result = asyncio.run(rag.retrieve_answer("What are the passport fees in Fiji?"))
    assert result["citations"] == []
    assert "scoped to papua new guinea" in result["answer"].lower()
    assert any("outside the configured png project scope" in warning.lower() for warning in result["warnings"])


def test_missing_owner_prompt_uses_source_extract_fallback(monkeypatch):
    async def pages():
        return [active_page("National identity card registration applicants must attend the PNGCIR office.")]

    def broken_prompt(sources_text):
        raise rag.ModelProviderError("system prompt unavailable")

    async def forbidden_answer(*args, **kwargs):
        raise AssertionError("Model generation must not run without the owner prompt.")

    monkeypatch.setattr(rag, "get_source_pages", pages)
    monkeypatch.setattr(rag, "build_system_prompt", broken_prompt)
    monkeypatch.setattr(rag, "generate_answer", forbidden_answer)
    result = asyncio.run(rag.retrieve_answer("How do I apply for an NID?"))
    assert result["answer_mode"] == "extractive"
    assert result["citations"]
    assert any("system prompt could not be loaded" in warning for warning in result["warnings"])
