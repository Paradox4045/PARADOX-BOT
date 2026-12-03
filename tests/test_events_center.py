import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from telegram.constants import ChatType

import bot


class FakeMessage:
    def __init__(self):
        self.chat = SimpleNamespace(type=ChatType.SUPERGROUP, id=-100123)
        self.replies = []

    async def reply_text(self, text, reply_markup=None, **kwargs):
        self.replies.append((text, reply_markup, kwargs))
        return SimpleNamespace(message_id=len(self.replies))


class FakeQuery:
    def __init__(self, action, user_id=123):
        self.data = action
        self.from_user = SimpleNamespace(id=user_id)
        self.message = FakeMessage()
        self.answers = []

    async def answer(self, *args, **kwargs):
        self.answers.append((args, kwargs))


class EventsCenterTests(unittest.IsolatedAsyncioTestCase):
    def test_events_menu_contains_only_existing_working_activities(self):
        callbacks = [
            button.callback_data
            for row in bot.events_keyboard().inline_keyboard
            for button in row
        ]
        self.assertEqual(callbacks, ["event:daily", "event:games", "event:truth"])

    async def test_events_menu_requires_group_admin(self):
        message = FakeMessage()
        with patch.object(bot, "is_admin", new=AsyncMock(return_value=False)):
            handled = await bot.handle_game_text(
                message, -100123, SimpleNamespace(id=44), "فعالية", SimpleNamespace()
            )
        self.assertTrue(handled)
        self.assertIn("المشرفين", message.replies[0][0])
        self.assertIsNone(message.replies[0][1])

    async def test_daily_event_callback_requires_group_admin(self):
        query = FakeQuery("event:daily", user_id=44)
        with patch.object(bot, "nexus_is_enabled", return_value=True), patch.object(
            bot, "is_admin", new=AsyncMock(return_value=False)
        ):
            await bot.event_callback(SimpleNamespace(callback_query=query), SimpleNamespace())
        self.assertFalse(query.message.replies)
        self.assertTrue(query.answers[0][1].get("show_alert"))

    async def test_daily_event_uses_existing_group_challenge(self):
        query = FakeQuery("event:daily")
        with patch.object(bot, "nexus_is_enabled", return_value=True), patch.object(
            bot, "is_admin", new=AsyncMock(return_value=True)
        ), patch.object(bot, "daily_challenge_text", return_value="🏁 تحدي اليوم"):
            await bot.event_callback(SimpleNamespace(callback_query=query), SimpleNamespace())
        self.assertEqual(query.message.replies[0][0], "🏁 تحدي اليوم")


if __name__ == "__main__":
    unittest.main()
