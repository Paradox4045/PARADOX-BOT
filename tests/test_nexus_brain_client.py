import os
import unittest
from unittest.mock import patch

from nexus_brain_client import NexusBrainClient


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self.payload = payload
        self.status_code = status_code

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class TestNexusBrainClient(unittest.IsolatedAsyncioTestCase):
    async def test_submit_update_sends_minimal_telegram_identity(self):
        captured = {}

        def fake_post(url, headers, json, timeout):
            captured.update(url=url, headers=headers, payload=json, timeout=timeout)
            return FakeResponse({"accepted": True, "created": True, "status": "pending"})

        with patch("nexus_brain_client.requests.post", fake_post):
            client = NexusBrainClient("https://brain.example/", "secret-service-token")
            result = await client.submit_update(
                update_id=12345,
                user_id=678,
                chat_id=-10099,
                message="هلا نيكسوس",
            )

        self.assertTrue(result["accepted"])
        self.assertEqual(captured["url"], "https://brain.example/v1/inbox")
        self.assertEqual(
            captured["headers"]["Authorization"], "Bearer secret-service-token"
        )
        self.assertEqual(
            captured["payload"],
            {
                "update_id": "12345",
                "user_id": "678",
                "chat_id": "-10099",
                "message": "هلا نيكسوس",
            },
        )

    async def test_wait_for_result_returns_completed_reply(self):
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
        self.assertEqual(result, {"status": "completed", "reply": "هلا بيك"})

    async def test_wait_for_result_reports_terminal_failure(self):
        client = NexusBrainClient("https://brain.example", "token")
        client._status_sync = lambda update_id: {
            "status": "failed",
            "last_error": "budget exhausted",
        }
        result = await client.wait_for_result(
            "124", poll_interval=0.01, max_wait_seconds=1
        )
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["error"], "budget exhausted")

    async def test_search_memory_is_scoped_to_current_user_and_group(self):
        captured = {}

        def fake_post(url, headers, json, timeout):
            captured.update(url=url, payload=json)
            return FakeResponse([{"scope": "global", "content": "likes concise replies"}])

        with patch("nexus_brain_client.requests.post", fake_post):
            client = NexusBrainClient("https://brain.example", "token")
            result = await client.search_memory(
                user_id=111, chat_id=-100111, limit=8
            )

        self.assertEqual(len(result), 1)
        self.assertEqual(captured["url"], "https://brain.example/v1/memory/search")
        self.assertEqual(
            captured["payload"],
            {"user_id": "111", "chat_id": "-100111", "limit": 8},
        )

    async def test_write_memory_uses_correct_scope_and_identity(self):
        captured = {}

        def fake_post(url, headers, json, timeout):
            captured.update(url=url, payload=json)
            return FakeResponse({"id": "memory-1", "scope": "global"})

        with patch("nexus_brain_client.requests.post", fake_post):
            client = NexusBrainClient("https://brain.example", "token")
            await client.write_memory(
                scope="global",
                user_id=987,
                chat_id=-100,
                content="يفضل الرد المختصر",
            )

        self.assertEqual(captured["url"], "https://brain.example/v1/memory")
        self.assertEqual(
            captured["payload"],
            {
                "scope": "global",
                "user_id": "987",
                "category": "general",
                "content": "يفضل الرد المختصر",
            },
        )


    async def test_correct_memory_uses_explicit_replacement_endpoint(self):
        captured = {}

        def fake_post(url, headers, json, timeout):
            captured.update(url=url, payload=json)
            return FakeResponse({"updated": True, "reason": "memory_corrected"})

        with patch("nexus_brain_client.requests.post", fake_post):
            client = NexusBrainClient("https://brain.example", "token")
            result = await client.correct_memory(
                user_id=321,
                chat_id=-200,
                old_value="البنفسجي",
                new_value="الأزرق",
            )

        self.assertTrue(result["updated"])
        self.assertEqual(captured["url"], "https://brain.example/v1/memory/correct")
        self.assertEqual(
            captured["payload"],
            {
                "user_id": "321",
                "chat_id": "-200",
                "old_value": "البنفسجي",
                "new_value": "الأزرق",
            },
        )

    async def test_learn_memory_uses_selective_memory_endpoint(self):
        captured = {}

        def fake_post(url, headers, json, timeout):
            captured.update(url=url, payload=json)
            return FakeResponse({"saved": False, "reason": "not_a_candidate"})

        with patch("nexus_brain_client.requests.post", fake_post):
            client = NexusBrainClient("https://brain.example", "token")
            result = await client.learn_memory(
                user_id=321, chat_id=-200, message="هلا شلونكم"
            )

        self.assertFalse(result["saved"])
        self.assertEqual(captured["url"], "https://brain.example/v1/memory/learn")
        self.assertEqual(
            captured["payload"],
            {"user_id": "321", "chat_id": "-200", "message": "هلا شلونكم"},
        )

    async def test_submit_timeout_resolves_existing_update_by_id(self):
        def fake_post(*args, **kwargs):
            raise __import__("requests").Timeout("acknowledgement lost")

        def fake_get(url, headers, timeout):
            return FakeResponse({"update_id": "125", "status": "pending"})

        with patch("nexus_brain_client.requests.post", fake_post), patch(
            "nexus_brain_client.requests.get", fake_get
        ):
            client = NexusBrainClient("https://brain.example", "token")
            result = await client.submit_update(
                update_id=125, user_id=7, chat_id=-7, message="hello"
            )

        self.assertTrue(result["accepted"])
        self.assertEqual(result["status"], "pending")
        self.assertFalse(result["created"])

    async def test_submit_timeout_with_missing_update_is_safe_to_fallback(self):
        import requests

        class MissingResponse:
            status_code = 404

        def fake_post(*args, **kwargs):
            raise requests.Timeout("acknowledgement lost")

        def fake_get(*args, **kwargs):
            return MissingResponse()

        with patch("nexus_brain_client.requests.post", fake_post), patch(
            "nexus_brain_client.requests.get", fake_get
        ):
            client = NexusBrainClient("https://brain.example", "token")
            with self.assertRaises(requests.Timeout):
                await client.submit_update(
                    update_id=127, user_id=7, chat_id=-7, message="hello"
                )

    async def test_submit_timeout_with_unavailable_status_is_marked_uncertain(self):
        from nexus_brain_client import NexusBrainSubmissionUncertain

        def fake_post(*args, **kwargs):
            raise __import__("requests").Timeout("acknowledgement lost")

        def fake_get(*args, **kwargs):
            raise __import__("requests").ConnectionError("brain unavailable")

        with patch("nexus_brain_client.requests.post", fake_post), patch(
            "nexus_brain_client.requests.get", fake_get
        ):
            client = NexusBrainClient("https://brain.example", "token")
            with self.assertRaises(NexusBrainSubmissionUncertain):
                await client.submit_update(
                    update_id=126, user_id=7, chat_id=-7, message="hello"
                )

    async def test_forget_memory_requests_deletion_for_authenticated_user_only(self):
        captured = {}

        def fake_post(url, headers, json, timeout):
            captured.update(url=url, payload=json)
            return FakeResponse({"memories_deleted": 2, "conversation_turns_deleted": 4})

        with patch("nexus_brain_client.requests.post", fake_post):
            client = NexusBrainClient("https://brain.example", "token")
            result = await client.forget_memory(user_id=777)

        self.assertEqual(result["memories_deleted"], 2)
        self.assertEqual(captured["url"], "https://brain.example/v1/memory/forget")
        self.assertEqual(
            captured["payload"],
            {"user_id": "777", "requester_user_id": "777"},
        )

    async def test_shared_group_memory_search_uses_only_chat_id(self):
        captured = {}

        def fake_post(url, headers, json, timeout):
            captured.update(url=url, payload=json)
            return FakeResponse([{"content": "group policy"}])

        with patch("nexus_brain_client.requests.post", fake_post):
            client = NexusBrainClient("https://brain.example", "token")
            result = await client.search_shared_group_memory(chat_id=-10055, limit=15)

        self.assertEqual(result[0]["content"], "group policy")
        self.assertEqual(captured["url"], "https://brain.example/v1/group-memory/search")
        self.assertEqual(captured["payload"], {"chat_id": "-10055", "limit": 15})

    async def test_shared_group_memory_write_carries_admin_actor_and_group(self):
        captured = {}

        def fake_post(url, headers, json, timeout):
            captured.update(url=url, payload=json)
            return FakeResponse({"chat_id": "-10055", "content": "No spam"})

        with patch("nexus_brain_client.requests.post", fake_post):
            client = NexusBrainClient("https://brain.example", "token")
            result = await client.write_shared_group_memory(
                chat_id=-10055,
                requester_user_id=900,
                category="group_rule",
                content="No spam",
            )

        self.assertEqual(result["content"], "No spam")
        self.assertEqual(captured["url"], "https://brain.example/v1/group-memory")
        self.assertEqual(
            captured["payload"],
            {
                "chat_id": "-10055",
                "requester_user_id": "900",
                "category": "group_rule",
                "content": "No spam",
            },
        )

    async def test_shared_group_memory_delete_is_chat_scoped(self):
        captured = {}

        def fake_post(url, headers, json, timeout):
            captured.update(url=url, payload=json)
            return FakeResponse({"deleted": 3})

        with patch("nexus_brain_client.requests.post", fake_post):
            client = NexusBrainClient("https://brain.example", "token")
            result = await client.delete_shared_group_memory(
                chat_id=-10055, requester_user_id=900
            )

        self.assertEqual(result["deleted"], 3)
        self.assertEqual(captured["url"], "https://brain.example/v1/group-memory/delete")
        self.assertEqual(
            captured["payload"],
            {"chat_id": "-10055", "requester_user_id": "900", "category": None},
        )

    def test_client_requires_both_environment_values(self):
        with patch.dict(os.environ, {"NEXUS_BRAIN_URL": "https://brain.example"}, clear=False):
            os.environ.pop("NEXUS_BRAIN_API_TOKEN", None)
            self.assertIsNone(NexusBrainClient.from_env())
            os.environ["NEXUS_BRAIN_API_TOKEN"] = "token"
            client = NexusBrainClient.from_env()
            self.assertEqual(client.base_url, "https://brain.example")
