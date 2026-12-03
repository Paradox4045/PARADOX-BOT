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
        self.assertEqual(callbacks, ["event:daily", "event:games"])

    async def test_events_menu_requires_group_admin(self):
        message = FakeMessage()
        with patch.object(bot, "is_admin", new=AsyncMock(return_value=False)):
            handled = await bot.handle_game_text(
                message, -100123, SimpleNamespace(id=44), "فعالية", SimpleNamespace()
            )
        self.assertTrue(handled)
        self.assertIn("المشرفين", message.replies[0][0])
        self.assertIsNone(message.replies[0][1])

    async def test_truth_game_starts_with_text_instructions_and_no_keyboard(self):
        info = {"game_state": {}, "game_scores": {}, "nexus_challenges": {}}
        message = FakeMessage()
        user = SimpleNamespace(id=77, full_name="Tester")
        states = {}
        with patch.object(bot, "chat_data", return_value=info), patch.object(
            bot, "active_game_states", return_value=states
        ), patch.object(bot, "cleanup_expired_game_states"), patch.object(
            bot, "save_data"
        ):
            await bot.start_game(-100123, message, "truth", user)
        self.assertIn("صراحة أو تحدي", message.replies[0][0])
        self.assertIsNone(message.replies[0][1])
        self.assertEqual(len(states), 1)

    async def test_truth_choice_is_text_and_creates_text_prompt(self):
        info = {"game_state": {}, "game_scores": {}, "nexus_challenges": {}}
        states = {"truth:1": {"type": "truth_choice_text", "message_id": 1}}
        message = FakeMessage()
        message.reply_to_message = SimpleNamespace(message_id=1)
        user = SimpleNamespace(id=77, first_name="Tester")
        with patch.object(bot, "chat_data", return_value=info), patch.object(
            bot, "active_game_states", return_value=states
        ), patch.object(bot, "cleanup_expired_game_states"), patch.object(
            bot, "random"
        ) as random_mock, patch.object(bot, "save_data"):
            random_mock.choice.return_value = "سؤال صراحة تجريبي"
            handled = await bot.handle_game_text(
                message, -100123, user, "صراحة", SimpleNamespace()
            )
        self.assertTrue(handled)
        self.assertIn("💬 صراحة:", message.replies[0][0])
        self.assertEqual(states["truth:1"]["type"], "truth_prompt")
        self.assertEqual(states["truth:1"]["player"], 77)


    def test_games_menu_exposes_truth_dare_once(self):
        callbacks = [
            button.callback_data
            for row in bot.games_keyboard().inline_keyboard
            for button in row
        ]
        self.assertEqual(callbacks.count("game:truth"), 1)

    async def test_truth_dare_command_starts_text_game(self):
        info = {"game_state": {}, "game_scores": {}, "nexus_challenges": {}}
        message = FakeMessage()
        user = SimpleNamespace(id=77, full_name="Tester")
        states = {}
        with patch.object(bot, "chat_data", return_value=info), patch.object(
            bot, "active_game_states", return_value=states
        ), patch.object(bot, "cleanup_expired_game_states"), patch.object(
            bot, "save_data"
        ):
            handled = await bot.handle_game_text(
                message, -100123, user, "صراحة وتحدي", SimpleNamespace()
            )
        self.assertTrue(handled)
        self.assertIn("صراحة أو تحدي", message.replies[0][0])
        self.assertIsNone(message.replies[0][1])
        self.assertEqual(len(states), 1)

    async def test_moderate_routes_games_when_nexus_is_disabled(self):
        message = FakeMessage()
        message.text = "صراحة وتحدي"
        message.caption = None
        user = SimpleNamespace(id=77, is_bot=False, full_name="Tester", username="tester")
        message.chat.title = "Test group"
        update = SimpleNamespace(
            effective_message=message,
            effective_chat=message.chat,
            effective_user=user,
        )
        context = SimpleNamespace()
        info = {"title": "", "activity": {}}
        active_states = {}
        with (
            patch.object(bot, "handle_nexus_forget_command", new=AsyncMock(return_value=False)),
            patch.object(bot, "handle_bot_pause_control", new=AsyncMock(return_value=False)),
            patch.object(bot, "handle_nexus_control", new=AsyncMock(return_value=False)),
            patch.object(bot, "handle_bulk_open_restrictions", new=AsyncMock(return_value=False)),
            patch.object(bot, "handle_lift_restrictions", new=AsyncMock(return_value=False)),
            patch.object(bot, "nexus_is_enabled", return_value=False),
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "active_game_states", return_value=active_states),
            patch.object(bot, "handle_game_text", new=AsyncMock(return_value=True)) as game_handler,
            patch.object(bot, "handle_nexus_owner_text_approval", new=AsyncMock(return_value=False)) as approval,
            patch.object(bot, "nexus_read_only_command_brain", new=AsyncMock(return_value=False)) as read_brain,
            patch.object(bot, "nexus_owner_command_brain", new=AsyncMock(return_value=False)) as owner_brain,
        ):
            await bot.moderate(update, context)

        game_handler.assert_awaited_once_with(
            message, message.chat.id, user, "صراحة وتحدي", context,
            allow_events=False,
        )

    async def test_moderate_routes_truth_choice_before_nexus_and_group_commands(self):
        message = FakeMessage()
        message.text = "صراحة"
        message.caption = None
        user = SimpleNamespace(id=77, is_bot=False)
        message.chat.title = "Test group"
        update = SimpleNamespace(
            effective_message=message,
            effective_chat=message.chat,
            effective_user=user,
        )
        context = SimpleNamespace()
        info = {"title": ""}
        active_states = {"truth:1": {"type": "truth_choice_text"}}
        with (
            patch.object(bot, "handle_nexus_forget_command", new=AsyncMock(return_value=False)),
            patch.object(bot, "handle_bot_pause_control", new=AsyncMock(return_value=False)),
            patch.object(bot, "handle_nexus_control", new=AsyncMock(return_value=False)),
            patch.object(bot, "handle_bulk_open_restrictions", new=AsyncMock(return_value=False)),
            patch.object(bot, "handle_lift_restrictions", new=AsyncMock(return_value=False)),
            patch.object(bot, "nexus_is_enabled", return_value=True),
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "active_game_states", return_value=active_states),
            patch.object(bot, "handle_game_text", new=AsyncMock(return_value=True)) as game_handler,
            patch.object(bot, "handle_nexus_owner_text_approval", new=AsyncMock(return_value=False)) as approval,
            patch.object(bot, "nexus_read_only_command_brain", new=AsyncMock(return_value=False)) as read_brain,
            patch.object(bot, "nexus_owner_command_brain", new=AsyncMock(return_value=False)) as owner_brain,
        ):
            await bot.moderate(update, context)

        game_handler.assert_awaited_once_with(
            message, message.chat.id, user, "صراحة", context, allow_events=True
        )
        approval.assert_not_awaited()
        read_brain.assert_not_awaited()
        owner_brain.assert_not_awaited()

    async def test_truth_button_starts_when_nexus_is_disabled(self):
        query = FakeQuery("game:truth", user_id=77)
        info = {"game_state": {}, "game_scores": {}, "nexus_challenges": {}}
        with patch.object(bot, "nexus_is_enabled", return_value=False), \
             patch.object(bot, "chat_data", return_value=info), \
             patch.object(bot, "start_game", new=AsyncMock()) as starter:
            await bot.game_callback(
                SimpleNamespace(callback_query=query), SimpleNamespace()
            )

        starter.assert_awaited_once_with(
            query.message.chat.id, query.message, "truth", query.from_user
        )

    async def test_events_center_stays_disabled_with_nexus(self):
        info = {"game_state": {}, "game_scores": {}, "nexus_challenges": {}}
        message = FakeMessage()
        handled = await bot.handle_game_text(
            message, -100123, SimpleNamespace(id=77), "فعالية",
            SimpleNamespace(), allow_events=False,
        )
        self.assertFalse(handled)
        self.assertFalse(message.replies)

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
