"""OpenAI-compatible chat-model adapter; Groq is the initial provider."""
import logging
import asyncio
from threading import Lock
from weakref import WeakKeyDictionary
import os
from pathlib import Path

import httpx

from app.system_prompt import SYSTEM_PROMPT

logger = logging.getLogger(__name__)

MAX_HISTORY_MESSAGES = 8
MAX_EVIDENCE_CHARS = 7000
MAX_ANSWER_CHARS = 12000
MAX_CONCURRENT_MODEL_CALLS = 2
_MODEL_METRICS_LOCK = Lock()
_MODEL_METRICS = {
    "calls": 0, "successes": 0, "rate_limited": 0,
    "credential_errors": 0, "provider_errors": 0,
    "timeouts": 0, "transport_errors": 0,
    "invalid_json": 0, "invalid_responses": 0,
    "busy_rejections": 0,
}


def _record_model_metric(name: str) -> None:
    with _MODEL_METRICS_LOCK:
        _MODEL_METRICS[name] = _MODEL_METRICS.get(name, 0) + 1


def get_model_metrics() -> dict[str, int]:
    with _MODEL_METRICS_LOCK:
        return dict(_MODEL_METRICS)
MODEL_SEMAPHORE_WAIT_SECONDS = 2.0
_MODEL_SEMAPHORES: WeakKeyDictionary = WeakKeyDictionary()
_MODEL_SEMAPHORE_LOCK = Lock()


def _model_semaphore() -> asyncio.Semaphore:
    loop = asyncio.get_running_loop()
    with _MODEL_SEMAPHORE_LOCK:
        semaphore = _MODEL_SEMAPHORES.get(loop)
        if semaphore is None:
            semaphore = asyncio.Semaphore(MAX_CONCURRENT_MODEL_CALLS)
            _MODEL_SEMAPHORES[loop] = semaphore
        return semaphore
DEFAULT_MODEL_API_BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_MODEL_NAME = "openai/gpt-oss-20b"
PROMPT_PATH = Path(__file__).resolve().parents[1] / "system-prompt.md"


class ModelProviderError(RuntimeError):
    """Raised when a configured model provider cannot return a usable answer."""


def _provider_settings() -> tuple[str, str, str]:
    return (
        os.getenv("MODEL_API_BASE_URL", DEFAULT_MODEL_API_BASE_URL).strip().rstrip("/"),
        os.getenv("MODEL_API_KEY", "").strip(),
        os.getenv("MODEL_NAME", DEFAULT_MODEL_NAME).strip(),
    )


def model_is_configured() -> bool:
    base_url, api_key, model = _provider_settings()
    return bool(base_url and api_key and model)


def build_system_prompt(sources_text: str) -> str:
    """Load the owner's exact prompt and replace its single source placeholder."""
    try:
        template = PROMPT_PATH.read_text(encoding="utf-8")
    except OSError as exc:
        raise ModelProviderError("The configured system-prompt.md file could not be read.") from exc
    if template.count("{{SOURCES}}") != 1:
        raise ModelProviderError("system-prompt.md must contain exactly one {{SOURCES}} placeholder.")
    return template.replace("{{SOURCES}}", sources_text)


def _build_messages(
    question: str,
    evidence: list[dict],
    history: list[dict] | None = None,
    system_prompt: str | None = None,
) -> list[dict[str, str]]:
    evidence_parts: list[str] = []
    remaining = MAX_EVIDENCE_CHARS
    for index, item in enumerate(evidence, start=1):
        text = str(item.get("text", ""))[:1800]
        citation_number = item.get("citation_index", index)
        block = f"[{citation_number}] {text}"
        if len(block) > remaining:
            break
        evidence_parts.append(block)
        remaining -= len(block)

    evidence_text = "\n\n".join(evidence_parts) or "No relevant approved-source passages were found."
    messages = [{"role": "system", "content": system_prompt or SYSTEM_PROMPT}]
    for item in (history or [])[-MAX_HISTORY_MESSAGES:]:
        role = item.get("role")
        content = str(item.get("content", "")).strip()
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content[:3000]})
    user_content = f"Question: {question.strip()}"
    if system_prompt is None:
        user_content += f"\n\nApproved-source excerpts (use only if relevant):\n{evidence_text}"
    messages.append({"role": "user", "content": user_content})
    return messages


async def generate_answer(
    question: str,
    evidence: list[dict],
    history: list[dict] | None = None,
    system_prompt: str | None = None,
) -> str | None:
    """Generate an answer when a compatible provider has been configured."""
    base_url, api_key, model = _provider_settings()
    if not api_key:
        return None
    if not base_url.startswith("https://"):
        raise ModelProviderError("The model provider URL must use HTTPS.")

    payload = {
        "model": model,
        "messages": _build_messages(question, evidence, history, system_prompt),
        "temperature": 0.1,
        "max_tokens": 900,
    }
    semaphore = _model_semaphore()
    try:
        await asyncio.wait_for(
            semaphore.acquire(), timeout=MODEL_SEMAPHORE_WAIT_SECONDS
        )
    except TimeoutError as exc:
        _record_model_metric("busy_rejections")
        raise ModelProviderError("The configured model provider is busy; please try again shortly.") from exc
    _record_model_metric("calls")
    try:
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=8.0)) as client:
                response = await client.post(
                    f"{base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                        "Accept": "application/json",
                    },
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status == 429:
                _record_model_metric("rate_limited")
                logger.warning("Model provider rate-limited the request (HTTP 429).")
                reason = "rate-limited or free quota exhausted"
            elif status in {401, 403}:
                _record_model_metric("credential_errors")
                logger.error("Model provider rejected configured credentials (HTTP %s).", status)
                reason = "configured credentials were rejected"
            elif status >= 500:
                _record_model_metric("provider_errors")
                logger.error("Model provider is unavailable (HTTP %s).", status)
                reason = "temporarily unavailable"
            else:
                _record_model_metric("provider_errors")
                logger.error("Model provider rejected the request (HTTP %s).", status)
                reason = "request rejected"
            raise ModelProviderError(f"The model provider returned HTTP {status} ({reason}).") from exc
        except httpx.TimeoutException as exc:
            _record_model_metric("timeouts")
            logger.error("Model provider request timed out (%s).", type(exc).__name__)
            raise ModelProviderError("The model provider request timed out.") from exc
        except httpx.HTTPError as exc:
            _record_model_metric("transport_errors")
            logger.error("Model provider transport failed (%s).", type(exc).__name__)
            raise ModelProviderError("The model provider network request failed.") from exc
        except ValueError as exc:
            _record_model_metric("invalid_json")
            logger.error("Model provider returned invalid JSON.")
            raise ModelProviderError("The model provider returned invalid JSON.") from exc
    finally:
        semaphore.release()

    try:
        answer = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        _record_model_metric("invalid_responses")
        logger.error("Model provider response had an unexpected structure.")
        raise ModelProviderError("The model provider response had an unexpected format.") from exc
    if not isinstance(answer, str) or not answer.strip():
        _record_model_metric("invalid_responses")
        logger.warning("Model provider returned empty answer content.")
        raise ModelProviderError("The model provider returned an empty answer.")
    _record_model_metric("successes")
    return answer.strip()[:MAX_ANSWER_CHARS]
