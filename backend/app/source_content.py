"""Bounded HTML/PDF fetching with an in-memory cache and per-source status."""
from __future__ import annotations

import asyncio
import io
import hashlib
import logging
import ipaddress
import socket
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urljoin, urlparse, urlsplit

import httpx
from bs4 import BeautifulSoup
from pypdf import PdfReader

from app.source_registry import SOURCES
from app.source_store import (
    SourceStoreError,
    database_source_store_enabled,
    fetch_active_source_pages,
)

logger = logging.getLogger(__name__)

REFRESH_SECONDS = 24 * 60 * 60
MAX_DOWNLOAD_BYTES = 5_000_000
MAX_TEXT_CHARS = 24_000
MAX_PDF_PAGES = 80
MAX_REDIRECTS = 5
MAX_FETCH_CONCURRENCY = 3
REDIRECT_CODES = {301, 302, 303, 307, 308}
MAX_CONTEXT_CHARS = 14_000
MAX_CONTEXT_PAGES = 6
USER_AGENT = "PNGPublicServicesAssistant/1.0 (+https://github.com/JennyJoshua/png-public-services-assistant)"

_CACHE: dict[str, dict] = {}
# Changed source versions are held separately until an explicit review workflow exists.
_PENDING_CHANGES: dict[str, dict] = {}
_STATUS: dict[str, dict] = {
    source.url: {
        "url": source.url,
        "agency": source.institution,
        "topic": source.title,
        "last_attempt_at": None,
        "last_success_at": None,
        "http_status": None,
        "final_url": None,
        "fetch_succeeded": False,
        "usable_text": False,
        "text_chars": 0,
        "cached": False,
        "error": "Not fetched yet",
        "content_hash": None,
        "candidate_content_hash": None,
        "content_changed": False,
        "review_required": False,
        "change_detected_at": None,
    }
    for source in SOURCES
}
_LAST_REFRESH: datetime | None = None
_REFRESH_LOCK = asyncio.Lock()


def _clean_text(value: str) -> str:
    lines = [re.sub(r"\s+", " ", line).strip() for line in value.splitlines()]
    return "\n".join(line for line in lines if line)[:MAX_TEXT_CHARS]


def _extract_html(raw: bytes) -> tuple[str, str]:
    soup = BeautifulSoup(raw, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    for element in soup(["script", "style", "nav", "footer", "header", "aside", "form", "noscript", "svg"]):
        element.decompose()
    main = soup.find("main") or soup.find("article") or soup.body or soup
    blocks: list[str] = []
    for element in main.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "blockquote", "dt", "dd", "tr"]):
        if element.name == "p" and element.find_parent("li"):
            continue
        if element.name == "tr":
            cells = element.find_all(["th", "td"], recursive=False)
            if not cells or all(cell.name == "th" for cell in cells):
                continue
            table = element.find_parent("table")
            header = table.find("tr") if table else None
            headings = [cell.get_text(" ", strip=True) for cell in header.find_all(["th", "td"], recursive=False)] if header else []
            values = [cell.get_text(" ", strip=True) for cell in cells]
            text = " | ".join(f"{heading}: {value}" for heading, value in zip(headings, values)) if headings and len(headings) == len(values) else " | ".join(values)
        else:
            text = element.get_text(" ", strip=True)
        text = re.sub(r"\s+", " ", text).strip()
        if text and (not blocks or text != blocks[-1]):
            blocks.append(text)
        if sum(len(item) + 1 for item in blocks) >= MAX_TEXT_CHARS:
            break
    if not blocks:
        blocks = [main.get_text(" ", strip=True)]
    text = _clean_text("\n".join(blocks))
    normalized = text.lower()
    javascript_shell_markers = (
        "you need to enable javascript to run this app",
        "javascript is required to view this page",
        "please enable javascript to continue",
    )
    if len(text) < 200 and any(marker in normalized for marker in javascript_shell_markers):
        return "", title
    return text, title


def _extract_html_metadata(raw: bytes) -> dict[str, str]:
    """Extract date-related metadata without treating it as legal authority."""
    soup = BeautifulSoup(raw, "html.parser")
    metadata: dict[str, str] = {}
    for element in soup.find_all("meta"):
        key = (
            element.get("property")
            or element.get("name")
            or element.get("http-equiv")
            or ""
        ).strip().lower()
        value = (element.get("content") or "").strip()
        if key and value and any(term in key for term in ("date", "published", "modified", "updated")):
            metadata[key] = value[:200]
    for element in soup.find_all("time"):
        value = (element.get("datetime") or element.get_text(" ", strip=True)).strip()
        if not value:
            continue
        itemprop = (element.get("itemprop") or "").lower()
        if itemprop in {"datepublished", "datecreated"}:
            metadata.setdefault("datepublished", value[:200])
        elif itemprop in {"datemodified", "dateupdated"}:
            metadata.setdefault("datemodified", value[:200])
    return metadata


def _extract_pdf(raw: bytes) -> tuple[str, str]:
    reader = PdfReader(io.BytesIO(raw), strict=False)
    if reader.is_encrypted and not reader.decrypt(""):
        raise ValueError("PDF is encrypted and requires a password.")
    pages: list[str] = []
    for page in reader.pages[:MAX_PDF_PAGES]:
        text = page.extract_text() or ""
        if text.strip():
            pages.append(text)
        if sum(len(item) for item in pages) >= MAX_TEXT_CHARS:
            break
    return _clean_text("\n".join(pages)), "PDF document"




def _normalise_source_url(url: str) -> str:
    parsed = urlsplit(url.strip())
    if (
        parsed.scheme.lower() != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.port not in (None, 443)
        or parsed.fragment
    ):
        raise ValueError("Source URL must be a clean HTTPS URL on the standard port.")
    host = parsed.hostname.rstrip(".").lower()
    if host in {"localhost", "localhost.localdomain"} or host.endswith((".localhost", ".local", ".internal")):
        raise ValueError("Source hostname is not publicly routable.")
    try:
        literal_ip = ipaddress.ip_address(host)
    except ValueError:
        literal_ip = None
    if literal_ip is not None and not literal_ip.is_global:
        raise ValueError("Source URL IP address is not globally routable.")
    return parsed._replace(fragment="").geturl()


async def _resolve_public_host(host: str, port: int = 443) -> None:
    """Reject private, local, reserved and non-global DNS answers before each request."""
    try:
        records = await asyncio.to_thread(
            socket.getaddrinfo, host, port, type=socket.SOCK_STREAM
        )
    except OSError as exc:
        raise ValueError("Source hostname could not be resolved.") from exc
    addresses = {record[4][0].split("%", 1)[0] for record in records}
    if not addresses:
        raise ValueError("Source hostname has no address records.")
    for address in addresses:
        try:
            parsed = ipaddress.ip_address(address)
        except ValueError as exc:
            raise ValueError("Source DNS returned an invalid address.") from exc
        if not parsed.is_global:
            raise ValueError("Source DNS resolved to a non-public IP address.")


def _redirect_is_allowed(original_url: str, final_url: str) -> bool:
    original = urlparse(original_url)
    final = urlparse(final_url)
    original_host = (original.hostname or "").lower()
    final_host = (final.hostname or "").lower()
    return (
        final.scheme == "https"
        and bool(final_host)
        and (final_host == original_host or final_host.endswith(".gov.pg"))
        and (original_host.endswith(".gov.pg") or final_host == original_host)
    )


async def _fetch_one(client: httpx.AsyncClient, source) -> tuple[dict | None, dict]:
    attempted_at = datetime.now(timezone.utc).isoformat()
    status = dict(_STATUS.get(source.url, {
        "url": source.url,
        "agency": source.institution,
        "topic": source.title,
        "last_attempt_at": None,
        "last_success_at": None,
        "http_status": None,
        "final_url": None,
        "fetch_succeeded": False,
        "usable_text": False,
        "text_chars": 0,
        "cached": False,
        "error": "Not fetched yet",
        "content_hash": None,
    }))
    status.update({
        "last_attempt_at": attempted_at,
        "fetch_succeeded": False,
        "usable_text": False,
        "text_chars": 0,
        "error": None,
    })
    try:
        original_url = _normalise_source_url(source.url)
        current_url = original_url
        raw = b""
        content_type = ""
        last_modified = None
        for redirect_count in range(MAX_REDIRECTS + 1):
            current_url = _normalise_source_url(current_url)
            if not _redirect_is_allowed(original_url, current_url):
                raise ValueError("Redirect destination is outside the approved HTTPS government domain.")
            parsed = urlsplit(current_url)
            await _resolve_public_host(parsed.hostname or "", parsed.port or 443)
            async with client.stream(
                "GET", current_url, follow_redirects=False
            ) as response:
                status["http_status"] = response.status_code
                status["final_url"] = str(response.url)
                if response.status_code in REDIRECT_CODES:
                    if redirect_count >= MAX_REDIRECTS:
                        raise ValueError("Source exceeded the redirect limit.")
                    location = response.headers.get("location")
                    if not location:
                        raise ValueError("Source redirect has no location.")
                    next_url = _normalise_source_url(urljoin(current_url, location))
                    if not _redirect_is_allowed(original_url, next_url):
                        raise ValueError("Redirect destination is outside the approved HTTPS government domain.")
                    current_url = next_url
                    continue
                if response.status_code != 200:
                    raise ValueError(f"HTTP {response.status_code}")
                status["fetch_succeeded"] = True
                content_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                is_pdf = content_type == "application/pdf" or urlsplit(current_url).path.lower().endswith(".pdf")
                if content_type not in {"text/html", "application/xhtml+xml", "application/pdf"} and not is_pdf:
                    raise ValueError(f"Unsupported content type: {content_type or 'missing'}")
                content_length = response.headers.get("content-length")
                if content_length:
                    try:
                        if int(content_length) > MAX_DOWNLOAD_BYTES:
                            raise ValueError(f"Download exceeded the {MAX_DOWNLOAD_BYTES} byte source limit")
                    except ValueError as exc:
                        if "Download exceeded" in str(exc):
                            raise
                        raise ValueError("Source has an invalid content-length header.") from exc
                chunks: list[bytes] = []
                downloaded = 0
                async for chunk in response.aiter_bytes():
                    downloaded += len(chunk)
                    if downloaded > MAX_DOWNLOAD_BYTES:
                        raise ValueError(f"Download exceeded the {MAX_DOWNLOAD_BYTES} byte source limit")
                    chunks.append(chunk)
                raw = b"".join(chunks)
                last_modified = response.headers.get("last-modified")
                status["final_url"] = current_url
                break
        else:
            raise ValueError("Source redirect limit reached.")

        metadata: dict[str, str] = {"last-modified": last_modified} if last_modified else {}
        is_pdf = content_type == "application/pdf" or urlsplit(current_url).path.lower().endswith(".pdf")
        if is_pdf:
            text, title = _extract_pdf(raw)
        else:
            text, title = _extract_html(raw)
            metadata.update(_extract_html_metadata(raw))
        if len(text) < 40:
            raise ValueError("Page fetched but no usable text could be extracted")
        fetched_at = datetime.now(timezone.utc).isoformat()
        page = {
            "institution": source.institution,
            "agency": source.institution,
            "title": title or source.title,
            "topic": source.title,
            "url": source.url,
            "final_url": current_url,
            "content_type": content_type,
            "publication_date": None,
            "metadata": metadata,
            "last_checked_at": fetched_at,
            "text": text,
            "content_hash": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        }
        status.update({
            "last_success_at": fetched_at,
            "fetch_succeeded": True,
            "usable_text": True,
            "text_chars": len(text),
            "cached": True,
            "error": None,
        })
        return page, status
    except Exception as exc:
        status.update({
            "usable_text": False,
            "text_chars": 0,
            "cached": source.url in _CACHE,
            "error": str(exc)[:240],
        })
        logger.warning("Source fetch failed for %s: %s", source.url, exc)
        return None, status


async def refresh_sources(*, force: bool = True) -> dict:
    """Fetch all configured URLs; retain the previous good copy when refresh fails."""
    global _LAST_REFRESH
    async with _REFRESH_LOCK:
        now = datetime.now(timezone.utc)
        if not force and _LAST_REFRESH and now - _LAST_REFRESH < timedelta(seconds=REFRESH_SECONDS):
            return {"refreshed": False, "reason": "cache is still fresh"}
        timeout = httpx.Timeout(12.0, connect=5.0)
        headers = {"User-Agent": USER_AGENT, "Accept": "text/html,application/pdf;q=0.9,*/*;q=0.5"}
        async with httpx.AsyncClient(
            timeout=timeout,
            headers=headers,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            semaphore = asyncio.Semaphore(MAX_FETCH_CONCURRENCY)

            async def limited_fetch(source):
                async with semaphore:
                    return await _fetch_one(client, source)

            results = await asyncio.gather(*(limited_fetch(source) for source in SOURCES))
        successes = 0
        for source, (page, status) in zip(SOURCES, results):
            if page is not None:
                existing = _CACHE.get(source.url)
                existing_hash = (
                    existing.get("content_hash")
                    or hashlib.sha256(str(existing.get("text", "")).encode("utf-8")).hexdigest()
                ) if existing else None
                new_hash = page["content_hash"]
                prior_status = _STATUS.get(source.url, {})
                review_pending = bool(prior_status.get("review_required"))
                if existing and existing_hash != new_hash:
                    # Keep the last known-good copy in runtime context. A changed
                    # version is recorded as a candidate and cannot silently replace it.
                    status.update({
                        "content_hash": existing_hash,
                        "candidate_content_hash": new_hash,
                        "content_changed": True,
                        "review_required": True,
                        "change_detected_at": prior_status.get("change_detected_at") or now.isoformat(),
                    })
                    _PENDING_CHANGES[source.url] = page
                elif existing and review_pending:
                    # A later fetch must not clear a human-review gate automatically.
                    status.update({
                        "content_hash": existing_hash,
                        "candidate_content_hash": prior_status.get("candidate_content_hash"),
                        "content_changed": True,
                        "review_required": True,
                        "change_detected_at": prior_status.get("change_detected_at"),
                    })
                else:
                    _CACHE[source.url] = page
                    _PENDING_CHANGES.pop(source.url, None)
                    status.update({
                        "content_hash": new_hash,
                        "candidate_content_hash": None,
                        "content_changed": False,
                        "review_required": False,
                        "change_detected_at": None,
                    })
                successes += 1
            status["cached"] = source.url in _CACHE
            _STATUS[source.url] = status
        _LAST_REFRESH = now
        return {"refreshed": True, "sources": len(SOURCES), "successful": successes, "cached": len(_CACHE)}


async def get_source_pages() -> list[dict]:
    try:
        use_database = database_source_store_enabled()
    except SourceStoreError:
        logger.exception("Invalid durable source-store configuration; returning no evidence.")
        return []
    if use_database:
        try:
            # No in-memory fallback in database mode: a DB outage must not expose
            # stale or unreviewed content from the old process-local cache.
            return await fetch_active_source_pages()
        except SourceStoreError:
            logger.exception("Durable source store unavailable; returning no evidence.")
            return []
    try:
        if _LAST_REFRESH is None:
            await refresh_sources()
        elif datetime.now(timezone.utc) - _LAST_REFRESH >= timedelta(seconds=REFRESH_SECONDS):
            await refresh_sources(force=False)
    except Exception:
        logger.exception("Source refresh failed; continuing with the last good in-memory cache.")
    return list(_CACHE.values())


async def refresh_loop() -> None:
    """Best-effort periodic refresh; startup refresh also runs after Render wake-up."""
    while True:
        await asyncio.sleep(REFRESH_SECONDS)
        try:
            await refresh_sources(force=True)
        except Exception:
            logger.exception("Scheduled source refresh failed; service remains available.")


def get_sources_status() -> dict:
    """Return legacy fetch status without failing when the database store is active."""
    sources = []
    for source in SOURCES:
        item = _STATUS.get(source.url)
        if item is None:
            item = {
                "url": source.url,
                "agency": source.institution,
                "topic": source.title,
                "last_attempt_at": None,
                "last_success_at": None,
                "http_status": None,
                "final_url": None,
                "fetch_succeeded": False,
                "usable_text": False,
                "text_chars": 0,
                "cached": False,
                "error": None,
                "content_hash": None,
                "status_available": False,
            }
        else:
            item = {**item, "status_available": True}
        sources.append(dict(item))
    return {
        "last_refresh_at": _LAST_REFRESH.isoformat() if _LAST_REFRESH else None,
        "refresh_interval_hours": 24,
        "cache_storage": "memory_only",
        "status_scope": "legacy_in_memory_fetch_status",
        "sources": sources,
    }


def assemble_sources_block(pages: list[dict], selected_urls: list[str]) -> str:
    """Build the prompt's labelled SOURCES block, bounded to relevant cached pages."""
    by_url = {page["url"]: page for page in pages}
    chunks: list[str] = []
    remaining = MAX_CONTEXT_CHARS
    for url in selected_urls:
        page = by_url.get(url)
        if not page or remaining <= 0 or len(chunks) >= MAX_CONTEXT_PAGES:
            continue
        fetched = str(page.get("last_checked_at", ""))[:10] or "unknown"
        header = f"PAGE: {url} | AGENCY: {page.get('agency', page.get('institution', 'Unknown'))} | FETCHED: {fetched}"
        block = f"{header}\n{page.get('text', '')}"
        if len(block) > remaining:
            if remaining <= len(header) + 80:
                break
            block = f"{header}\n{page.get('text', '')[:remaining - len(header) - 1]}"
        chunks.append(block)
        remaining -= len(block) + 2
    return "\n\n".join(chunks) or "No relevant source text was successfully fetched for this question."
