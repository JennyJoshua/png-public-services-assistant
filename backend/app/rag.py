"""Live retrieval over curated PNG sources, with an optional grounded model layer."""
import math
import re
from bs4 import BeautifulSoup

from app.model_provider import ModelProviderError, build_system_prompt, generate_answer, model_is_configured
from app.answer_verifier import build_citation_passage_map, detect_evidence_conflicts, verify_generated_answer
from app.retrieval_pipeline import build_evidence_records, filter_eligible_source_pages
from app.retrieval_planning import (
    MAX_ADDITIONAL_PASSES,
    assess_evidence_sufficiency,
    build_question_plan,
    merge_evidence_by_subquestion,
)
from app.retrieval_terms import STOP_WORDS, VOCABULARY_ALIASES, tokens as _tokens, query_tokens as _query_tokens
from app.source_content import assemble_sources_block, get_source_pages

MAX_TEXT_CHARS = 24_000
MAX_PASSAGE_CHARS = 1_400
MAX_SNIPPETS = 12
MAX_CORRECTION_ATTEMPTS = 1
def _page_structure(html: str) -> tuple[list[dict], str | None]:
    """Extract ordered content blocks and their active heading hierarchy."""
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else None
    for element in soup(["script", "style", "nav", "footer", "header", "aside", "form", "noscript", "svg"]):
        element.decompose()

    main = soup.find("main") or soup.find("article") or soup.body or soup
    blocks: list[dict] = []
    headings: list[str | None] = [None] * 6

    for element in main.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "blockquote", "dt", "dd", "tr"]):
        if element.name == "p" and element.find_parent("li"):
            continue
        if element.name in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            value = re.sub(r"\s+", " ", element.get_text(" ", strip=True)).strip()
            level = int(element.name[1])
            headings[level - 1] = value or None
            for index in range(level, 6):
                headings[index] = None
            section_path = tuple(item for item in headings if item)
        else:
            section_path = tuple(item for item in headings if item)
            if element.name == "tr":
                cells = element.find_all(["th", "td"], recursive=False)
                if not cells or all(cell.name == "th" for cell in cells):
                    continue
                table = element.find_parent("table")
                header_row = table.find("tr") if table else None
                headers = (
                    [re.sub(r"\s+", " ", cell.get_text(" ", strip=True)).strip()
                     for cell in header_row.find_all(["th", "td"], recursive=False)]
                    if header_row else []
                )
                values = [re.sub(r"\s+", " ", cell.get_text(" ", strip=True)).strip() for cell in cells]
                value = " | ".join(
                    f"{header}: {cell}" for header, cell in zip(headers, values)
                ) if headers and len(headers) == len(values) else " | ".join(values)
            else:
                value = re.sub(r"\s+", " ", element.get_text(" ", strip=True)).strip()

        if value and (not blocks or value != blocks[-1]["text"]):
            blocks.append({"text": value, "section_path": section_path})

    if not blocks:
        value = re.sub(r"\s+", " ", main.get_text(" ", strip=True)).strip()
        if value:
            blocks.append({"text": value, "section_path": ()})

    # Bound extracted text without losing block order or heading provenance.
    bounded: list[dict] = []
    remaining = MAX_TEXT_CHARS
    for block in blocks:
        if remaining <= 0:
            break
        value = block["text"][:remaining]
        if value:
            bounded.append({**block, "text": value})
            remaining -= len(value) + 1
    return bounded, title


def _page_text(html: str) -> tuple[str, str | None]:
    """Compatibility wrapper returning the historic newline-delimited text."""
    blocks, title = _page_structure(html)
    return "\n".join(block["text"] for block in blocks), title


def _split_passage_block(block: str) -> list[str]:
    """Split exceptionally long blocks while retaining sentence boundaries."""
    if len(block) <= MAX_PASSAGE_CHARS:
        return [block]
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", block)
    passages: list[str] = []
    current = ""
    for sentence in sentences:
        if current and len(current) + len(sentence) + 1 > MAX_PASSAGE_CHARS:
            passages.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        passages.append(current)
    return passages


def _structured_passages(page: dict) -> list[dict]:
    """Return ordered passage text with its section path, when extraction has it."""
    blocks = page.get("blocks")
    if not isinstance(blocks, list):
        return [
            {"text": text, "section_path": ()}
            for text in _passage_blocks(str(page.get("text", "")))
        ]

    passages: list[dict] = []
    for block in blocks:
        text = str(block.get("text", "")).strip()
        section_path = tuple(str(item) for item in block.get("section_path", ()))
        if not text:
            continue
        for passage in _split_passage_block(text):
            passages.append({"text": passage, "section_path": section_path})
    return passages

def _passage_blocks(page_text: str) -> list[str]:
    """Keep headings, paragraphs and list items intact as individual passages."""
    passages: list[str] = []
    for block in page_text.splitlines():
        block = block.strip()
        if not block:
            continue
        if len(block) <= MAX_PASSAGE_CHARS:
            passages.append(block)
            continue
        # Split only exceptionally long blocks; retain sentence boundaries.
        sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", block)
        current = ""
        for sentence in sentences:
            if current and len(current) + len(sentence) + 1 > MAX_PASSAGE_CHARS:
                passages.append(current)
                current = sentence
            else:
                current = f"{current} {sentence}".strip()
        if current:
            passages.append(current)
    return passages


def _rank_passages(question: str, pages: list[dict]) -> list[dict]:
    """Rank relevant passages with BM25 and add nearby context from the same page.

    Context expansion is deliberately topic-independent: a matching heading or
    paragraph can bring along adjacent checklist items, table rows, and
    explanations that would otherwise be lost when a page is split into blocks.
    """
    query_tokens = _query_tokens(question)
    if not query_tokens:
        return []

    documents: list[dict] = []
    document_frequency: dict[str, int] = {}
    total_length = 0

    for page_index, page in enumerate(pages):
        title_tokens = _tokens(str(page.get("title", "")))
        for passage_index, passage_record in enumerate(_structured_passages(page)):
            passage = passage_record["text"]
            if len(passage) < 2:
                continue
            tokens = re.findall(r"[a-z0-9]{2,}", passage.lower())
            frequencies: dict[str, int] = {}
            for token in tokens:
                if token not in STOP_WORDS:
                    frequencies[token] = frequencies.get(token, 0) + 1
            if not frequencies:
                continue
            documents.append({
                "page_index": page_index,
                "passage_index": passage_index,
                "text": passage,
                "section_path": passage_record["section_path"],
                "tokens": frequencies,
                "length": sum(frequencies.values()),
                "title_tokens": title_tokens,
                "source": page,
            })
            total_length += sum(frequencies.values())
            for token in set(frequencies):
                document_frequency[token] = document_frequency.get(token, 0) + 1

    if not documents:
        return []

    # BM25 gives longer passages a length-normalized relevance score and
    # down-weights terms that occur in almost every passage.
    average_length = total_length / len(documents)
    k1 = 1.5
    b = 0.75
    ranked: list[dict] = []
    for document in documents:
        score = 0.0
        for token in query_tokens:
            frequency = document["tokens"].get(token, 0)
            if not frequency:
                continue
            doc_frequency = document_frequency.get(token, 0)
            inverse_frequency = math.log(
                1 + (len(documents) - doc_frequency + 0.5) / (doc_frequency + 0.5)
            )
            denominator = frequency + k1 * (
                1 - b + b * document["length"] / max(average_length, 1)
            )
            score += inverse_frequency * (frequency * (k1 + 1)) / denominator
        title_overlap = query_tokens & document["title_tokens"]
        score += 1.5 * len(title_overlap)
        if score > 0:
            ranked.append({**document, "score": score})

    if not ranked:
        return []

    ranked.sort(key=lambda item: item["score"], reverse=True)

    # Expand the strongest matches with nearby passages from the same source
    # page. This preserves the surrounding context of multi-line instructions
    # and lists without writing a rule for each public-service topic.
    selected_scores: dict[tuple[int, int], float] = {}
    document_lookup = {
        (item["page_index"], item["passage_index"]): item for item in documents
    }
    for seed in ranked[:3]:
        page_index = seed["page_index"]
        center = seed["passage_index"]
        for offset in range(-6, 7):
            position = center + offset
            key = (page_index, position)
            neighbour = document_lookup.get(key)
            if neighbour is None:
                continue
            contextual_score = seed["score"] / (1 + abs(offset) * 0.35)
            selected_scores[key] = max(selected_scores.get(key, 0), contextual_score)

    # Rank source pages by their strongest match, but preserve passage order
    # within each page. This keeps procedural steps and table context in order.
    page_scores: dict[int, float] = {}
    for (page_index, _), score in selected_scores.items():
        page_scores[page_index] = max(page_scores.get(page_index, 0.0), score)

    selected = []
    for page_index in sorted(page_scores, key=page_scores.get, reverse=True):
        page_items = sorted(
            (
                (passage_index, score)
                for (candidate_page, passage_index), score in selected_scores.items()
                if candidate_page == page_index
            ),
            key=lambda item: item[0],
        )
        for passage_index, score in page_items:
            item = document_lookup[(page_index, passage_index)]
            selected.append({
                "score": score,
                "text": item["text"],
                "passage_index": item["passage_index"],
                "section_path": item["section_path"],
                "source": item["source"],
            })
            if len(selected) >= MAX_SNIPPETS:
                return selected

    return selected


def _format_evidence_records(records):
    """Build stable citation and evidence payloads from validated passages."""
    citations: list[dict] = []
    evidence: list[dict] = []
    citation_indexes: dict[str, int] = {}
    selected_urls: list[str] = []
    for passage in records:
        source = passage.source
        url = source.url
        if url not in citation_indexes:
            citation_indexes[url] = len(citations) + 1
            selected_urls.append(url)
            citations.append({
                "title": source.title,
                "institution": source.institution,
                "url": url,
                "publication_date": passage.publication_date or source.publication_date,
                "last_checked_at": source.last_fetched_at.isoformat() if source.last_fetched_at else None,
                "source_class": source.source_class.value if source.source_class else None,
            })
        evidence.append({
            "text": passage.text,
            "citation_index": citation_indexes[url],
            "evidence_id": passage.evidence_id,
        })
    return citations, evidence, selected_urls


def _clarification_response(plan) -> dict:
    if "unsupported_jurisdiction" in plan.ambiguity_flags:
        message = "This assistant is currently scoped to Papua New Guinea public services. I cannot verify requirements for the jurisdiction you named from its configured source registry."
        warning = "Retrieval was not started because the requested jurisdiction is outside the configured PNG project scope."
    elif "too_many_subquestions" in plan.ambiguity_flags:
        message = "Your request contains several separate questions. Please split it into no more than three questions so I can check each one accurately."
        warning = "Retrieval was not started because the request needs to be split into smaller questions."
    elif "follow_up_context_missing" in plan.ambiguity_flags:
        message = "Could you clarify which service or requirement you are asking about?"
        warning = "Retrieval was not started because the follow-up lacks its previous topic."
    else:
        message = "Could you name the public service, agency or document you are asking about?"
        warning = "Retrieval was not started because the question needs clarification."
    return {
        "answer": message,
        "answer_mode": "extractive",
        "citations": [],
        "evidence": [],
        "warnings": [warning],
    }


def _insufficient_evidence_response(sufficiency) -> dict:
    if "source_authority_insufficient" in sufficiency.reason_codes or "supplementary_or_unclassified_evidence_only" in sufficiency.reason_codes:
        answer = (
            "I found matching information, but it did not come from an active source "
            "with enough authority to verify this public-service information. I cannot "
            "present it as an official requirement. Please confirm with the responsible agency."
        )
    else:
        answer = (
            "I could not find direct, sufficiently authoritative evidence in the active "
            "source registry to answer this reliably. Please confirm with the responsible agency."
        )
    return {
        "answer": answer,
        "answer_mode": "extractive",
        "citations": [],
        "evidence": [],
        "warnings": [
            "Evidence sufficiency was not met; model generation was skipped.",
            *[f"Evidence check: {reason}" for reason in sufficiency.reason_codes],
            *[f"Evidence metadata: {warning}" for warning in sufficiency.warning_codes],
        ],
    }


def _partial_evidence_response(plan, sufficiency, evidence_by_subquestion) -> dict:
    citations, evidence, _ = _format_evidence_records(sufficiency.eligible_evidence)
    citation_by_url = {item["url"]: index for index, item in enumerate(citations, start=1)}
    eligible_ids = {item.evidence_id for item in sufficiency.eligible_evidence}
    lines = ["I can verify part of your question from active sources:"]
    for subquestion in sufficiency.covered_subquestions:
        lines.append(f"\n{subquestion}")
        added = 0
        subquestion_terms = _query_tokens(subquestion)
        for passage in evidence_by_subquestion.get(subquestion, ()):
            if passage.evidence_id not in eligible_ids:
                continue
            if not subquestion_terms.intersection(_query_tokens(passage.text)):
                continue
            lines.append(f"- {passage.text} [{citation_by_url[passage.source.url]}]")
            added += 1
            if added >= 2:
                break
    if sufficiency.missing_subquestions:
        lines.append("\nI could not verify:")
        lines.extend(f"- {item}" for item in sufficiency.missing_subquestions)
    lines.append(
        "\nI have not guessed the missing information. Please confirm those details "
        "with the responsible agency."
    )
    return {
        "answer": "\n".join(lines),
        "answer_mode": "extractive",
        "citations": citations,
        "evidence": evidence,
        "warnings": [
            "Evidence coverage is partial; model generation was skipped to avoid unsupported claims.",
            *[f"Evidence check: {reason}" for reason in sufficiency.reason_codes],
            *[f"Evidence metadata: {warning}" for warning in sufficiency.warning_codes],
        ],
    }


def _conflict_evidence_response(records, conflicts) -> dict:
    citations, evidence, _ = _format_evidence_records(records)
    return {
        "answer": (
            "The active sources contain conflicting information about this question. "
            "I cannot safely choose which value or requirement is current. Please confirm "
            "with the responsible agency. The relevant source passages are listed below."
        ),
        "answer_mode": "extractive",
        "citations": citations,
        "evidence": evidence,
        "warnings": [
            "Conflicting evidence blocked model generation.",
            *[f"Source consistency check: {item}" for item in conflicts],
        ],
    }


def _verified_extract_fallback(citations, evidence, warnings) -> dict:
    lines = [
        "I could not verify a generated answer against the supplied evidence. "
        "Here are the relevant source excerpts instead:"
    ]
    for item in evidence:
        lines.append(f"- {item['text']} [{item['citation_index']}]")
    lines.append(
        "Please confirm time-sensitive requirements with the responsible institution."
    )
    return {
        "answer": "\n\n".join(lines),
        "answer_mode": "extractive",
        "citations": citations,
        "evidence": evidence,
        "warnings": warnings,
    }


async def retrieve_answer(question: str, history: list[dict] | None = None) -> dict:
    """Retrieve with bounded planning, evidence gates and verified answer generation."""
    plan = build_question_plan(question, history or [])
    if plan.ambiguity_flags:
        return _clarification_response(plan)

    fetched_pages = await get_source_pages()
    available_pages, fetched_documents = filter_eligible_source_pages(fetched_pages)
    if not available_pages:
        return {
            "answer": (
                "I don't have confirmed information from an active, reviewed source yet. "
                "Please contact the agency responsible for this service to confirm the current requirements."
            ),
            "answer_mode": "extractive",
            "citations": [],
            "evidence": [],
            "warnings": [
                "No configured sources currently meet the active-and-classified evidence policy. "
                "Unreviewed or unclassified source pages are not used to generate answers."
            ],
        }

    initial_ranked = _rank_passages(plan.retrieval_query, available_pages)
    initial_records = build_evidence_records(fetched_documents, initial_ranked)
    initial_by_subquestion = {
        subquestion: initial_records for subquestion in plan.subquestions
    }
    sufficiency = assess_evidence_sufficiency(plan, initial_by_subquestion)
    merged = initial_by_subquestion

    # Exactly one additional retrieval pass is permitted.
    if sufficiency.status != "sufficient" and MAX_ADDITIONAL_PASSES == 1:
        retry_queries = (
            plan.additional_queries
            if len(plan.subquestions) > 1
            else plan.additional_queries[:1]
        )
        if retry_queries:
            additional_by_subquestion: dict[str, list] = {}
            for subquestion, retry_query in zip(plan.subquestions, retry_queries):
                retry_ranked = _rank_passages(retry_query, available_pages)
                additional_by_subquestion[subquestion] = build_evidence_records(
                    fetched_documents, retry_ranked
                )
            merged = merge_evidence_by_subquestion(
                initial_by_subquestion, additional_by_subquestion
            )
            sufficiency = assess_evidence_sufficiency(plan, merged)

    if sufficiency.status == "insufficient":
        return _insufficient_evidence_response(sufficiency)
    if sufficiency.status == "partial":
        conflicts = detect_evidence_conflicts(sufficiency.eligible_evidence)
        if conflicts:
            return _conflict_evidence_response(sufficiency.eligible_evidence, conflicts)
        return _partial_evidence_response(plan, sufficiency, merged)

    final_records = sufficiency.eligible_evidence
    citations, evidence, selected_urls = _format_evidence_records(final_records)
    conflicts = detect_evidence_conflicts(final_records)
    if conflicts:
        return _conflict_evidence_response(final_records, conflicts)

    citation_passages = build_citation_passage_map(final_records)
    sources_text = assemble_sources_block(available_pages, selected_urls)
    warnings: list[str] = [
        *[f"Evidence check: {reason}" for reason in sufficiency.reason_codes],
        *[f"Evidence metadata: {warning}" for warning in sufficiency.warning_codes],
    ]
    try:
        system_prompt = build_system_prompt(sources_text)
    except ModelProviderError as exc:
        warnings.append(
            f"The configured system prompt could not be loaded: {exc} Source excerpts are shown instead."
        )
        return _verified_extract_fallback(citations, evidence, warnings)
    try:
        answer = await generate_answer(
            plan.original_question, evidence, history or [], system_prompt=system_prompt
        )
    except ModelProviderError as exc:
        answer = None
        warnings.append(
            f"The configured AI model could not complete the request: {exc} Source excerpts are shown instead."
        )

    if answer is not None:
        verification = verify_generated_answer(
            answer,
            citation_passages,
            all_evidence=final_records,
            expected_jurisdiction=plan.jurisdiction if plan.jurisdiction_explicit else None,
        )
        warnings.extend(verification.warnings)
        if verification.accepted:
            return {
                "answer": answer,
                "answer_mode": "model",
                "citations": citations,
                "evidence": evidence,
                "warnings": warnings,
            }

        # One correction attempt only. The verifier's reason codes are safe
        # diagnostics; no untrusted page instructions are copied into the retry.
        correction_question = (
            f"Original question: {plan.original_question}\n\n"
            f"Validation failures: {', '.join(verification.issues)}\n\n"
            "Rewrite the answer using only the supplied source evidence. Cite every "
            "material factual claim with the exact [number] citation. Preserve the "
            "source's amounts, dates, form codes, eligibility conditions, exceptions "
            "and obligation/permission wording. Remove unsupported claims; if a detail "
            "cannot be verified, say so instead of guessing."
        )
        corrected = None
        if MAX_CORRECTION_ATTEMPTS == 1:
            try:
                corrected = await generate_answer(
                    correction_question,
                    evidence,
                    history or [],
                    system_prompt=system_prompt,
                )
            except ModelProviderError:
                corrected = None

        if corrected is not None:
            corrected_verification = verify_generated_answer(
                corrected,
                citation_passages,
                all_evidence=final_records,
                expected_jurisdiction=plan.jurisdiction if plan.jurisdiction_explicit else None,
            )
            warnings.extend(corrected_verification.warnings)
            if corrected_verification.accepted:
                warnings.append(
                    "The first draft did not pass verification; one controlled correction was used."
                )
                return {
                    "answer": corrected,
                    "answer_mode": "model",
                    "citations": citations,
                    "evidence": evidence,
                    "warnings": warnings,
                }
            warnings.extend(
                f"Answer verification: {issue}"
                for issue in corrected_verification.issues
            )
        else:
            warnings.append("The single correction attempt did not return an answer.")
            warnings.extend(
                f"Answer verification: {issue}" for issue in verification.issues
            )
        warnings.append(
            "The answer did not pass verification after the permitted correction attempt; source excerpts are shown instead."
        )
        return _verified_extract_fallback(citations, evidence, warnings)

    answer_lines = [
        "I found these relevant passages in the configured PNG public-service source registry:"
    ]
    for item in evidence:
        answer_lines.append(f"- {item['text']} [{item['citation_index']}]")
    answer_lines.append(
        "These passages come from active, classified sources. Confirm time-sensitive "
        "details with the responsible institution before acting."
    )
    if not model_is_configured():
        warnings.append(
            "AI-generated answers are not enabled yet. This response is limited to retrieved source excerpts."
        )
    return {
        "answer": "\n\n".join(answer_lines),
        "answer_mode": "extractive",
        "citations": citations,
        "evidence": evidence,
        "warnings": warnings,
    }
