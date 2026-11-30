import asyncio

import pytest
import requests

from nexus_brain_client import NexusBrainClient


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


@pytest.mark.asyncio
async def test_submit_update_sends_minimal_telegram_identity(monkeypatch):
    captured = {}

    def fake_post(url, headers, json, timeout):
        captured.update(url=url, headers=headers, payload=json, timeout=timeout)
        return FakeResponse({"accepted": True, "created": True, "status": "pending"})

    monkeypatch.setattr(requests, "post", fake_post)
    client = NexusBrainClient("https://brain.example/", "secret-service-token")
    result = await client.submit_update(
        update_id=12345,
        user_id=678,
        chat_id=-10099,
        message="هلا نيكسوس",
    )

    assert result["accepted"] is True
    assert captured["url"] == "https://brain.example/v1/inbox"
    assert captured["headers"]["Authorization"] == "Bearer secret-service-token"
    assert captured["payload"] == {
        "update_id": "12345",
        "user_id": "678",
        "chat_id": "-10099",
        "message": "هلا نيكسوس",
    }


@pytest.mark.asyncio
async def test_wait_for_result_returns_completed_reply():
    client = NexusBrainClient("https://brain.example", "token")
    statuses = iter([
        {"status": "processing"},
        {
            "status": "completed",
            "result_body": '{"reply":"هلا بيك","provider":"google-gemini"}',
        },
    ])
    client._status_sync = lambda update_id: next(statuses)

    result = await client.wait_for_result(
        "123", poll_interval=0.01, max_wait_seconds=1
    )
    assert result == {"status": "completed", "reply": "هلا بيك"}


@pytest.mark.asyncio
async def test_wait_for_result_reports_terminal_failure():
    client = NexusBrainClient("https://brain.example", "token")
    client._status_sync = lambda update_id: {
        "status": "failed",
        "last_error": "budget exhausted",
    }
    result = await client.wait_for_result("124", poll_interval=0.01, max_wait_seconds=1)
    assert result["status"] == "failed"
    assert result["error"] == "budget exhausted"


def test_client_requires_both_environment_values(monkeypatch):
    monkeypatch.setenv("NEXUS_BRAIN_URL", "https://brain.example")
    monkeypatch.delenv("NEXUS_BRAIN_API_TOKEN", raising=False)
    assert NexusBrainClient.from_env() is None

    monkeypatch.setenv("NEXUS_BRAIN_API_TOKEN", "token")
    client = NexusBrainClient.from_env()
    assert client.base_url == "https://brain.example"
