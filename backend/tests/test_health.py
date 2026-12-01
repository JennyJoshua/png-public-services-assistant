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
