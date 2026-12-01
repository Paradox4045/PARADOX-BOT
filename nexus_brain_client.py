"""Small asynchronous adapter for the independent NEXUS-BRAIN inbox API."""

import asyncio
import json
import os
import time

import requests


class NexusBrainSubmissionUncertain(RuntimeError):
    """POST may have reached the brain, but its acknowledgement was lost."""


class NexusBrainClient:
    def __init__(self, base_url: str, api_token: str, request_timeout: tuple[int, int] = (5, 10)):
        self.base_url = base_url.rstrip("/")
        self.api_token = api_token
        self.request_timeout = request_timeout

    @classmethod
    def from_env(cls):
        base_url = os.getenv("NEXUS_BRAIN_URL", "").strip()
        api_token = os.getenv("NEXUS_BRAIN_API_TOKEN", "").strip()
        if not base_url or not api_token:
            return None
        return cls(base_url, api_token)

    @property
    def headers(self):
        return {"Authorization": f"Bearer {self.api_token}"}

    def _submit_sync(self, *, update_id, user_id, chat_id, message):
        payload = {
            "update_id": str(update_id),
            "user_id": str(user_id),
            "chat_id": str(chat_id),
            "message": str(message)[:8000],
        }
        try:
            response = requests.post(
                f"{self.base_url}/v1/inbox",
                headers=self.headers,
                json=payload,
                timeout=self.request_timeout,
            )
        except (requests.Timeout, requests.ConnectionError) as submit_error:
            # The server may have committed the update before the response was lost.
            # Resolve by update ID before the bot decides to use its local fallback.
            try:
                status_response = requests.get(
                    f"{self.base_url}/v1/inbox/{update_id}",
                    headers=self.headers,
                    timeout=self.request_timeout,
                )
            except requests.RequestException as status_error:
                raise NexusBrainSubmissionUncertain(
                    "Inbox submission may have succeeded; status lookup failed"
                ) from status_error

            if status_response.status_code == 404:
                raise submit_error
            try:
                status_response.raise_for_status()
            except requests.HTTPError as status_error:
                status_code = getattr(status_error.response, "status_code", None)
                if status_code and 400 <= status_code < 500 and status_code != 429:
                    raise status_error
                raise NexusBrainSubmissionUncertain(
                    "Inbox submission may have succeeded; status lookup failed"
                ) from submit_error
            return {"accepted": True, "created": False, **status_response.json()}

        response.raise_for_status()
        return response.json()

    async def submit_update(self, *, update_id, user_id, chat_id, message):
        """Persist a normalized Telegram update before returning control to the bot."""
        return await asyncio.to_thread(
            self._submit_sync,
            update_id=update_id,
            user_id=user_id,
            chat_id=chat_id,
            message=message,
        )

    def _status_sync(self, update_id):
        response = requests.get(
            f"{self.base_url}/v1/inbox/{update_id}",
            headers=self.headers,
            timeout=self.request_timeout,
        )
        response.raise_for_status()
        return response.json()

    def _search_memory_sync(self, *, user_id, chat_id, limit=12):
        response = requests.post(
            f"{self.base_url}/v1/memory/search",
            headers=self.headers,
            json={
                "user_id": str(user_id),
                "chat_id": str(chat_id),
                "limit": int(limit),
            },
            timeout=self.request_timeout,
        )
        response.raise_for_status()
        return response.json()

    async def search_memory(self, *, user_id, chat_id, limit=12):
        return await asyncio.to_thread(
            self._search_memory_sync,
            user_id=user_id,
            chat_id=chat_id,
            limit=limit,
        )

    def _write_memory_sync(self, *, scope, user_id, chat_id, content):
        payload = {
            "scope": scope,
            "user_id": str(user_id),
            "category": "general",
            "content": str(content)[:4000],
        }
        if scope == "group":
            payload["chat_id"] = str(chat_id)
        response = requests.post(
            f"{self.base_url}/v1/memory",
            headers=self.headers,
            json=payload,
            timeout=self.request_timeout,
        )
        response.raise_for_status()
        return response.json()

    async def write_memory(self, *, scope, user_id, chat_id, content):
        return await asyncio.to_thread(
            self._write_memory_sync,
            scope=scope,
            user_id=user_id,
            chat_id=chat_id,
            content=content,
        )


    def _search_shared_group_memory_sync(self, *, chat_id, limit=30):
        response = requests.post(
            f"{self.base_url}/v1/group-memory/search",
            headers=self.headers,
            json={"chat_id": str(chat_id), "limit": int(limit)},
            timeout=self.request_timeout,
        )
        response.raise_for_status()
        return response.json()

    async def search_shared_group_memory(self, *, chat_id, limit=30):
        return await asyncio.to_thread(
            self._search_shared_group_memory_sync,
            chat_id=chat_id,
            limit=limit,
        )

    def _write_shared_group_memory_sync(
        self, *, chat_id, requester_user_id, category, content
    ):
        response = requests.post(
            f"{self.base_url}/v1/group-memory",
            headers=self.headers,
            json={
                "chat_id": str(chat_id),
                "requester_user_id": str(requester_user_id),
                "category": str(category)[:64],
                "content": str(content)[:4000],
            },
            timeout=self.request_timeout,
        )
        response.raise_for_status()
        return response.json()

    async def write_shared_group_memory(
        self, *, chat_id, requester_user_id, category="group_rule", content
    ):
        return await asyncio.to_thread(
            self._write_shared_group_memory_sync,
            chat_id=chat_id,
            requester_user_id=requester_user_id,
            category=category,
            content=content,
        )

    def _delete_shared_group_memory_sync(
        self, *, chat_id, requester_user_id, category=None
    ):
        response = requests.post(
            f"{self.base_url}/v1/group-memory/delete",
            headers=self.headers,
            json={
                "chat_id": str(chat_id),
                "requester_user_id": str(requester_user_id),
                "category": category,
            },
            timeout=self.request_timeout,
        )
        response.raise_for_status()
        return response.json()

    async def delete_shared_group_memory(
        self, *, chat_id, requester_user_id, category=None
    ):
        return await asyncio.to_thread(
            self._delete_shared_group_memory_sync,
            chat_id=chat_id,
            requester_user_id=requester_user_id,
            category=category,
        )

    def _forget_memory_sync(self, *, user_id):
        user_id = str(user_id)
        response = requests.post(
            f"{self.base_url}/v1/memory/forget",
            headers=self.headers,
            json={"user_id": user_id, "requester_user_id": user_id},
            timeout=self.request_timeout,
        )
        response.raise_for_status()
        return response.json()

    async def forget_memory(self, *, user_id):
        """Delete this Telegram user's persistent memories and conversation turns."""
        return await asyncio.to_thread(
            self._forget_memory_sync,
            user_id=user_id,
        )


    def _correct_memory_sync(self, *, user_id, chat_id, old_value, new_value):
        response = requests.post(
            f"{self.base_url}/v1/memory/correct",
            headers=self.headers,
            json={
                "user_id": str(user_id),
                "chat_id": str(chat_id),
                "old_value": str(old_value)[:300],
                "new_value": str(new_value)[:300],
            },
            timeout=self.request_timeout,
        )
        response.raise_for_status()
        return response.json()

    async def correct_memory(self, *, user_id, chat_id, old_value, new_value):
        """Replace one explicitly named value in this member's durable memory."""
        return await asyncio.to_thread(
            self._correct_memory_sync,
            user_id=user_id,
            chat_id=chat_id,
            old_value=old_value,
            new_value=new_value,
        )

    def _learn_memory_sync(self, *, user_id, chat_id, message):
        response = requests.post(
            f"{self.base_url}/v1/memory/learn",
            headers=self.headers,
            json={
                "user_id": str(user_id),
                "chat_id": str(chat_id),
                "message": str(message)[:8000],
            },
            timeout=self.request_timeout,
        )
        response.raise_for_status()
        return response.json()

    async def learn_memory(self, *, user_id, chat_id, message):
        """Ask the brain's conservative memory gate to consider a durable fact."""
        return await asyncio.to_thread(
            self._learn_memory_sync,
            user_id=user_id,
            chat_id=chat_id,
            message=message,
        )

    async def wait_for_result(
        self,
        update_id,
        *,
        poll_interval: float = 1.5,
        max_wait_seconds: float = 240,
    ):
        """Poll status until completed/failed; tolerate transient network errors."""
        deadline = time.monotonic() + max_wait_seconds
        last_error = None
        while time.monotonic() < deadline:
            try:
                status = await asyncio.to_thread(self._status_sync, update_id)
                last_error = None
                if status.get("status") == "completed":
                    try:
                        result = json.loads(status.get("result_body") or "{}")
                    except (TypeError, ValueError):
                        result = {}
                    reply = result.get("reply")
                    if not isinstance(reply, str) or not reply.strip():
                        raise ValueError("NEXUS-BRAIN returned an empty completed result")
                    return {"status": "completed", "reply": reply.strip()}
                if status.get("status") == "failed":
                    return {
                        "status": "failed",
                        "error": str(status.get("last_error") or "processing_failed")[:200],
                    }
            except requests.HTTPError as exc:
                status_code = getattr(exc.response, "status_code", None)
                if status_code and 400 <= status_code < 500 and status_code != 429:
                    raise
                last_error = exc
            except requests.RequestException as exc:
                last_error = exc
            await asyncio.sleep(poll_interval)
        raise TimeoutError("NEXUS-BRAIN result polling timed out") from last_error
