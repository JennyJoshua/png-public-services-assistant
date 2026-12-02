import asyncio
import hmac
import logging
import os
import time
import uuid
from threading import Lock
from weakref import WeakKeyDictionary
from collections import defaultdict, deque
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.rag import retrieve_answer
from app.retrieval_pipeline import filter_eligible_source_pages
from app.runtime_observability import runtime_metrics, safe_route_label
from app.model_provider import get_model_metrics
from app.source_content import get_source_pages, get_sources_status, refresh_loop, refresh_sources
from app.source_store import (
    SourceStoreError,
    close_source_store,
    database_source_store_enabled,
    fetch_active_source_pages,
)

logger = logging.getLogger(__name__)

app = FastAPI(
    title="PNG Public Services Assistant API",
    version="0.4.0",
    description="PNG public-service answers grounded in configured official sources.",
    docs_url="/api/docs",
    redoc_url=None,
)
app.state.source_store_ready = False
app.state.active_source_count = 0
app.state.source_store_mode = "uninitialised"
app.state.started_at = None

cors_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)

RATE_LIMIT_REQUESTS = 30
RATE_LIMIT_WINDOW_SECONDS = 60
RATE_LIMIT_BUCKET_LIMIT = 5000
MAX_CHAT_BODY_BYTES = 40_000
MAX_CONCURRENT_CHAT_REQUESTS = 8
CHAT_QUEUE_TIMEOUT_SECONDS = 2.0
_rate_buckets: dict[str, deque[float]] = defaultdict(deque)
_CHAT_SEMAPHORES: WeakKeyDictionary = WeakKeyDictionary()
_CHAT_SEMAPHORE_LOCK = Lock()


def _chat_semaphore() -> asyncio.Semaphore:
    loop = asyncio.get_running_loop()
    with _CHAT_SEMAPHORE_LOCK:
        semaphore = _CHAT_SEMAPHORES.get(loop)
        if semaphore is None:
            semaphore = asyncio.Semaphore(MAX_CONCURRENT_CHAT_REQUESTS)
            _CHAT_SEMAPHORES[loop] = semaphore
        return semaphore


@app.middleware("http")
async def chat_rate_limit(request: Request, call_next):
    started = time.monotonic()
    request_id = uuid.uuid4().hex
    request.state.request_id = request_id
    status_code = 500
    response = None
    try:
        if request.url.path == "/api/v1/chat":
            content_length = request.headers.get("content-length")
            if content_length:
                try:
                    body_size = int(content_length)
                except ValueError:
                    response = JSONResponse(
                        status_code=400,
                        content={"detail": "Invalid Content-Length header."},
                    )
                else:
                    if body_size > MAX_CHAT_BODY_BYTES:
                        response = JSONResponse(
                            status_code=413,
                            content={"detail": "Chat request body exceeds the allowed size."},
                        )
            if response is None:
                client_ip = request.client.host if request.client else "unknown"
                now = time.monotonic()
                bucket = _rate_buckets[client_ip]
                while bucket and now - bucket[0] >= RATE_LIMIT_WINDOW_SECONDS:
                    bucket.popleft()
                if len(bucket) >= RATE_LIMIT_REQUESTS:
                    response = JSONResponse(
                        status_code=429,
                        content={"detail": "Too many requests. Please wait a minute and try again."},
                        headers={"Retry-After": str(RATE_LIMIT_WINDOW_SECONDS)},
                    )
                else:
                    bucket.append(now)
                    # Bound memory if many different client IPs visit the service.
                    if len(_rate_buckets) > RATE_LIMIT_BUCKET_LIMIT:
                        stale = [
                            key for key, values in _rate_buckets.items()
                            if not values or now - values[-1] >= RATE_LIMIT_WINDOW_SECONDS
                        ]
                        for key in stale:
                            _rate_buckets.pop(key, None)
                        while len(_rate_buckets) > RATE_LIMIT_BUCKET_LIMIT:
                            _rate_buckets.pop(next(iter(_rate_buckets)), None)
        if response is None:
            response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    except Exception as exc:
        status_code = 500
        logger.error(
            "Request failed; request_id=%s path=%s error_type=%s",
            request_id,
            safe_route_label(request.url.path),
            type(exc).__name__,
        )
        raise
    finally:
        duration_ms = (time.monotonic() - started) * 1000
        route_label = safe_route_label(request.url.path)
        runtime_metrics.record(route_label, status_code, duration_ms)
        logger.info(
            "Request completed; request_id=%s path=%s status=%s duration_ms=%.2f",
            request_id,
            route_label,
            status_code,
            duration_ms,
        )

class ConversationMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=3000)


class ChatRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    history: list[ConversationMessage] = Field(default_factory=list, max_length=8)


@app.on_event("startup")
async def start_source_refresh() -> None:
    """Warm the selected source store and expose readiness separately from liveness."""
    app.state.started_at = time.monotonic()
    try:
        use_database = database_source_store_enabled()
    except SourceStoreError as exc:
        app.state.source_store_mode = "database"
        logger.error(
            "Invalid source-store configuration; retrieval will fail closed. error_type=%s",
            type(exc).__name__,
        )
        return

    if use_database:
        app.state.source_store_mode = "database"
        try:
            pages = await fetch_active_source_pages()
            app.state.active_source_count = len(pages)
            app.state.source_store_ready = bool(pages)
            logger.info("Durable source store startup completed; active evidence pages=%s.", len(pages))
        except Exception as exc:
            app.state.source_store_ready = False
            app.state.active_source_count = 0
            logger.error(
                "Durable source store unavailable at startup; retrieval will fail closed. error_type=%s",
                type(exc).__name__,
            )
        return

    app.state.source_store_mode = "memory"
    try:
        result = await refresh_sources()
        app.state.active_source_count = int(result.get("cached", 0))
        app.state.source_store_ready = app.state.active_source_count > 0
    except Exception as exc:
        app.state.source_store_ready = False
        app.state.active_source_count = 0
        logger.error(
            "Initial source refresh failed; starting API with the available cache. error_type=%s",
            type(exc).__name__,
        )
    app.state.source_refresh_task = asyncio.create_task(refresh_loop())

@app.on_event("shutdown")
async def stop_source_refresh() -> None:
    task = getattr(app.state, "source_refresh_task", None)
    if task:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
    await close_source_store()


@app.get("/api/v1/health", tags=["system"])
async def health() -> dict[str, str]:
    """Liveness only; readiness is reported by /api/v1/ready."""
    return {
        "status": "ok",
        "service": "png-public-services-assistant-api",
        "version": "0.4.0",
    }


@app.get("/api/v1/ready", tags=["system"])
async def readiness() -> dict:
    source_mode = getattr(app.state, "source_store_mode", "unknown")
    active_count = getattr(app.state, "active_source_count", 0)
    if source_mode == "memory":
        try:
            pages = await get_source_pages()
            eligible_pages, _ = filter_eligible_source_pages(pages)
            active_count = len(eligible_pages)
        except Exception as exc:
            logger.error(
                "In-memory source readiness check failed; error_type=%s",
                type(exc).__name__,
            )
            active_count = 0
        app.state.active_source_count = active_count
        app.state.source_store_ready = active_count > 0
        if not app.state.source_store_ready:
            raise HTTPException(
                status_code=503,
                detail="No active, classified source evidence is ready.",
            )
    elif not getattr(app.state, "source_store_ready", False):
        raise HTTPException(status_code=503, detail="The approved source store is not ready.")
    return {
        "status": "ready",
        "source_store_mode": source_mode,
        "active_source_count": active_count,
    }


def _require_admin_token(request: Request) -> None:
    configured_token = os.getenv("SOURCES_STATUS_TOKEN", "").strip()
    if not configured_token:
        raise HTTPException(status_code=503, detail="Admin diagnostics are disabled until SOURCES_STATUS_TOKEN is configured.")
    supplied = request.headers.get("authorization", "")
    expected = f"Bearer {configured_token}"
    if not hmac.compare_digest(supplied, expected):
        raise HTTPException(status_code=401, detail="A valid bearer token is required.")


@app.get("/sources-status", tags=["admin"])
async def sources_status(request: Request) -> dict:
    _require_admin_token(request)
    return get_sources_status()


@app.get("/api/v1/metrics", tags=["admin"])
async def metrics(request: Request) -> dict:
    _require_admin_token(request)
    source_status = get_sources_status()
    source_rows = source_status.get("sources", [])
    return {
        "runtime": runtime_metrics.snapshot(),
        "model": get_model_metrics(),
        "sources": {
            "configured_count": len(source_rows),
            "status_available_count": sum(bool(item.get("status_available")) for item in source_rows),
            "usable_count": sum(bool(item.get("usable_text")) for item in source_rows),
            "cached_count": sum(bool(item.get("cached")) for item in source_rows),
            "failed_count": sum(bool(item.get("error")) for item in source_rows if item.get("status_available")),
            "review_required_count": sum(bool(item.get("review_required")) for item in source_rows),
            "status_scope": source_status.get("status_scope", "unknown"),
            "active_source_count_at_startup": getattr(app.state, "active_source_count", 0),
        },
        "service": {
            "source_store_ready": getattr(app.state, "source_store_ready", False),
            "source_store_mode": getattr(app.state, "source_store_mode", "unknown"),
            "uptime_seconds": round(time.monotonic() - app.state.started_at, 2)
            if getattr(app.state, "started_at", None) is not None else None,
            "metrics_storage": "in_memory_only",
        },
    }


@app.post("/api/v1/chat", tags=["chat"])
async def chat(request: ChatRequest) -> dict:
    semaphore = _chat_semaphore()
    try:
        await asyncio.wait_for(semaphore.acquire(), timeout=CHAT_QUEUE_TIMEOUT_SECONDS)
    except TimeoutError as exc:
        raise HTTPException(
            status_code=503,
            detail="The assistant is busy. Please try again shortly.",
            headers={"Retry-After": "2"},
        ) from exc
    try:
        result = await retrieve_answer(
            request.question.strip(),
            [message.model_dump() for message in request.history],
        )
        return {"request_id": str(uuid.uuid4()), **result}
    finally:
        semaphore.release()
