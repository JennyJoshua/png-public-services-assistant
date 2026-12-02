from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_expected_status() -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "png-public-services-assistant-api",
        "version": "0.4.0",
    }


def test_health_does_not_expose_environment_details() -> None:
    response = client.get("/api/v1/health")
    body = response.text.lower()

    assert "secret" not in body
    assert "password" not in body
    assert "environment" not in body


def test_chat_body_size_limit_returns_413_before_parsing(monkeypatch):
    from app import main

    async def forbidden_retrieval(*args, **kwargs):
        raise AssertionError("Oversized requests must be rejected before retrieval.")

    monkeypatch.setattr(main, "retrieve_answer", forbidden_retrieval)
    response = client.post(
        "/api/v1/chat",
        content=b"x" * (main.MAX_CHAT_BODY_BYTES + 1),
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 413


def test_chat_endpoint_bounds_concurrent_retrieval(monkeypatch):
    import asyncio
    from app import main

    monkeypatch.setattr(main, "MAX_CONCURRENT_CHAT_REQUESTS", 2)
    monkeypatch.setattr(main, "CHAT_QUEUE_TIMEOUT_SECONDS", 1.0)
    active = 0
    peak = 0

    async def fake_retrieve(question, history):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.01)
        active -= 1
        return {"answer": "ok"}

    monkeypatch.setattr(main, "retrieve_answer", fake_retrieve)

    async def run():
        requests = [main.ChatRequest(question=f"Question {index}") for index in range(6)]
        return await asyncio.gather(*(main.chat(item) for item in requests))

    results = asyncio.run(run())
    assert len(results) == 6
    assert peak <= 2


def test_chat_endpoint_returns_controlled_busy_response(monkeypatch):
    import asyncio
    import pytest
    from fastapi import HTTPException
    from app import main

    monkeypatch.setattr(main, "MAX_CONCURRENT_CHAT_REQUESTS", 1)
    monkeypatch.setattr(main, "CHAT_QUEUE_TIMEOUT_SECONDS", 0.01)

    async def fake_retrieve(question, history):
        return {"answer": "ok"}

    monkeypatch.setattr(main, "retrieve_answer", fake_retrieve)

    async def run():
        semaphore = main._chat_semaphore()
        await semaphore.acquire()
        try:
            with pytest.raises(HTTPException) as exc:
                await main.chat(main.ChatRequest(question="Question"))
            assert exc.value.status_code == 503
        finally:
            semaphore.release()

    asyncio.run(run())


def test_readiness_is_separate_from_liveness(monkeypatch):
    from app import main

    monkeypatch.setattr(main.app.state, "source_store_ready", False, raising=False)
    assert client.get("/api/v1/health").status_code == 200
    response = client.get("/api/v1/ready")
    assert response.status_code == 503


def test_readiness_reports_active_source_count_when_ready(monkeypatch):
    from app import main

    monkeypatch.setattr(main.app.state, "source_store_ready", True, raising=False)
    monkeypatch.setattr(main.app.state, "active_source_count", 12, raising=False)
    monkeypatch.setattr(main.app.state, "source_store_mode", "database", raising=False)
    response = client.get("/api/v1/ready")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "source_store_mode": "database",
        "active_source_count": 12,
    }


def test_metrics_endpoint_requires_admin_token(monkeypatch):
    from app import main

    monkeypatch.setenv("SOURCES_STATUS_TOKEN", "test-admin-token")
    response = client.get("/api/v1/metrics")
    assert response.status_code == 401


def test_metrics_endpoint_returns_aggregate_counts_without_source_details(monkeypatch):
    from app import main

    monkeypatch.setenv("SOURCES_STATUS_TOKEN", "test-admin-token")
    monkeypatch.setattr(main, "get_sources_status", lambda: {
        "sources": [
            {"url": "https://private.example/path", "usable_text": True, "cached": True, "error": None, "status_available": True},
            {"url": "https://other.example/path", "usable_text": False, "cached": False, "error": "private provider response body", "status_available": True},
        ]
    })
    monkeypatch.setattr(main, "get_model_metrics", lambda: {"calls": 3, "successes": 2})
    response = client.get(
        "/api/v1/metrics",
        headers={"Authorization": "Bearer test-admin-token"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["sources"]["configured_count"] == 2
    assert body["sources"]["usable_count"] == 1
    assert body["sources"]["failed_count"] == 1
    assert "private.example" not in response.text
    assert "private provider response body" not in response.text
    assert "test-admin-token" not in response.text


def test_request_middleware_adds_request_id_and_records_aggregate_metrics():
    from app.runtime_observability import runtime_metrics

    runtime_metrics.reset()
    response = client.get("/api/v1/health")
    snapshot = runtime_metrics.snapshot()
    assert response.status_code == 200
    assert response.headers.get("X-Request-ID")
    assert snapshot["request_count"] >= 1
    assert snapshot["path_counts"]["/api/v1/health"] >= 1
    assert snapshot["content_logged"] is False
    assert snapshot["client_ips_logged"] is False


def test_metrics_endpoint_is_disabled_without_admin_token(monkeypatch):
    from app import main

    monkeypatch.delenv("SOURCES_STATUS_TOKEN", raising=False)
    response = client.get("/api/v1/metrics")
    assert response.status_code == 503


def test_source_status_is_safe_when_database_mode_has_no_legacy_cache_rows(monkeypatch):
    from app import source_content

    monkeypatch.setattr(source_content, "_STATUS", {})
    result = source_content.get_sources_status()
    assert result["status_scope"] == "legacy_in_memory_fetch_status"
    assert result["sources"]
    assert all(item["status_available"] is False for item in result["sources"])


def test_runtime_metrics_normalises_unrecognised_paths():
    from app.runtime_observability import RuntimeMetrics

    metrics = RuntimeMetrics()
    metrics.record("/private/user@example.com/resource", 404, 1.0)
    assert metrics.snapshot()["path_counts"] == {"/other": 1}


def _memory_source_page(source, *, status: str, source_class: str) -> dict:
    return {
        "institution": source.institution,
        "topic": source.title,
        "title": source.title,
        "url": source.url,
        "final_url": source.url,
        "content_type": "text/html",
        "last_checked_at": "2026-12-02T00:00:00+00:00",
        "text": (
            "This registered public-service page contains sufficient extracted "
            "text for a controlled readiness fixture. It is not a live source."
        ),
        "_registry_source_class": source_class,
        "_registry_status": status,
    }


def test_memory_readiness_rejects_cached_but_pending_sources(monkeypatch):
    from app import main
    from app.source_registry import SOURCES

    source = SOURCES[0]
    page = _memory_source_page(
        source, status="pending_review", source_class="unverified_unsafe"
    )

    async def fake_source_pages():
        return [page]

    monkeypatch.setattr(main, "get_source_pages", fake_source_pages)
    monkeypatch.setattr(main.app.state, "source_store_mode", "memory", raising=False)
    monkeypatch.setattr(main.app.state, "source_store_ready", True, raising=False)
    monkeypatch.setattr(main.app.state, "active_source_count", 1, raising=False)

    response = client.get("/api/v1/ready")

    assert response.status_code == 503
    assert response.json()["detail"] == "No active, classified source evidence is ready."
    assert main.app.state.active_source_count == 0


def test_memory_readiness_counts_only_active_classified_sources(monkeypatch):
    from app import main
    from app.source_registry import SOURCES

    source = SOURCES[0]
    page = _memory_source_page(
        source, status="active", source_class="approved_authoritative"
    )

    async def fake_source_pages():
        return [page]

    monkeypatch.setattr(main, "get_source_pages", fake_source_pages)
    monkeypatch.setattr(main.app.state, "source_store_mode", "memory", raising=False)
    monkeypatch.setattr(main.app.state, "source_store_ready", True, raising=False)
    monkeypatch.setattr(main.app.state, "active_source_count", 1, raising=False)

    response = client.get("/api/v1/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "source_store_mode": "memory",
        "active_source_count": 1,
    }
