import asyncio

from app import rag
from app.source_registry import SOURCES


PNG_CIR = next(source for source in SOURCES if source.institution == "PNGCIR")


def active_page(text, *, source_class="approved_authoritative", title=None):
    return {
        "institution": PNG_CIR.institution,
        "topic": PNG_CIR.title,
        "title": title or PNG_CIR.title,
        "url": PNG_CIR.url,
        "final_url": PNG_CIR.url,
        "content_type": "text/html; charset=utf-8",
        "publication_date": "2026-11-20",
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
    assert any("needs clarification" in warning for warning in result["warnings"])


def test_sufficient_active_class_a_evidence_allows_one_model_answer(monkeypatch):
    async def pages():
        return [active_page(
            "National identity card (NID) registration applicants must attend "
            "the PNGCIR office for fingerprint and identity capture."
        )]

    calls = {"model": 0}

    async def answer(*args, **kwargs):
        calls["model"] += 1
        return "Applicants must attend in person for identity capture."

    monkeypatch.setattr(rag, "get_source_pages", pages)
    monkeypatch.setattr(rag, "generate_answer", answer)
    result = asyncio.run(rag.retrieve_answer("How do I apply for a PNG NID?"))
    assert result["answer_mode"] == "model"
    assert result["citations"]
    assert result["citations"][0]["source_class"] == "approved_authoritative"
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
    assert "where do I apply" in result["answer"].lower()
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
    assert len(calls) == 4  # one initial pass plus at most three queries in one retry pass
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
        return "Please check the current official fee schedule."

    monkeypatch.setattr(rag, "get_source_pages", pages)
    monkeypatch.setattr(rag, "generate_answer", answer)
    result = asyncio.run(rag.retrieve_answer(
        "What about the fees?",
        history=[{"role": "user", "content": "How do I apply for an NID?"}],
    ))
    assert result["answer_mode"] == "model"
    assert calls == ["What about the fees?"]
