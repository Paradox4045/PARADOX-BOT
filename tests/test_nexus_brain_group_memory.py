import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import bot


class LegacyGroupMemoryMigrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_migrates_only_facts_whose_authors_are_current_admins(self):
        info = {
            "nexus_facts": [
                {
                    "scope": "group",
                    "user_id": "101",
                    "text": "Rule from current admin",
                },
                {
                    "scope": "group",
                    "user_id": "202",
                    "text": "Old rule from former admin",
                },
                {
                    "scope": "user",
                    "user_id": "101",
                    "text": "Personal fact",
                },
            ]
        }
        context = SimpleNamespace(
            bot=SimpleNamespace(
                get_chat_administrators=AsyncMock(return_value=[
                    SimpleNamespace(user=SimpleNamespace(id=101, is_bot=False))
                ])
            )
        )
        client = SimpleNamespace(write_shared_group_memory=AsyncMock(return_value={"id": "1"}))
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "assigned_role", return_value=None),
            patch.object(bot, "save_data") as save,
        ):
            await bot._sync_legacy_group_memories(client, -1001, context)

        client.write_shared_group_memory.assert_awaited_once_with(
            chat_id=-1001,
            requester_user_id="101",
            category="legacy_import",
            content="Rule from current admin",
        )
        self.assertEqual(len(info["nexus_brain_synced_group_facts"]), 1)
        save.assert_called_once()

    async def test_migration_batch_is_bounded_to_ten_facts(self):
        info = {
            "nexus_facts": [
                {"scope": "group", "user_id": "101", "text": f"Rule {i}"}
                for i in range(15)
            ]
        }
        context = SimpleNamespace(
            bot=SimpleNamespace(
                get_chat_administrators=AsyncMock(return_value=[
                    SimpleNamespace(user=SimpleNamespace(id=101, is_bot=False))
                ])
            )
        )
        client = SimpleNamespace(write_shared_group_memory=AsyncMock(return_value={"id": "1"}))
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "save_data"),
        ):
            await bot._sync_legacy_group_memories(client, -1001, context)

        self.assertEqual(client.write_shared_group_memory.await_count, 10)
        self.assertEqual(len(info["nexus_brain_synced_group_facts"]), 10)

    async def test_migration_fails_closed_when_admin_list_cannot_be_verified(self):
        info = {
            "nexus_facts": [
                {"scope": "group", "user_id": "101", "text": "Rule"}
            ]
        }
        context = SimpleNamespace(
            bot=SimpleNamespace(
                get_chat_administrators=AsyncMock(side_effect=RuntimeError("Telegram unavailable"))
            )
        )
        client = SimpleNamespace(write_shared_group_memory=AsyncMock())
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "save_data") as save,
        ):
            await bot._sync_legacy_group_memories(client, -1001, context)

        client.write_shared_group_memory.assert_not_awaited()
        self.assertNotIn("nexus_brain_synced_group_facts", info)
        save.assert_not_called()
