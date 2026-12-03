import asyncio
import json
import os
import tempfile
import unittest
from collections import deque
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

# Importing the bot must never start polling; keep its initial data path isolated.
_IMPORT_DATA = Path(tempfile.gettempdir()) / "paradox-ci-import-data.json"
os.environ.setdefault("DATA_FILE", str(_IMPORT_DATA))
os.environ.setdefault("BOT_TOKEN", "ci-test-token")
os.environ.setdefault("BOT_OWNER_ID", "123456789")

import bot


class TemporaryModerationTests(unittest.IsolatedAsyncioTestCase):
    async def test_expired_temporary_mute_restores_saved_permissions(self):
        info = {
            "muted": {"42": {"temporary": True, "until": 99, "name": "Member"}},
            "banned": {},
            "restriction_restore": {"42": {"permissions": {"can_send_messages": False}}},
        }
        fake_bot = SimpleNamespace(
            get_chat_member=AsyncMock(return_value=SimpleNamespace(status="member"))
        )
        context = SimpleNamespace(bot=fake_bot)
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "unmute_member", new=AsyncMock()) as unmute,
            patch.object(bot, "save_data") as save,
            patch.object(bot, "log_action"),
        ):
            changed = await bot.expire_temporary_moderation(-1001, 100, context)
        self.assertTrue(changed)
        unmute.assert_awaited_once_with(-1001, 42, context)
        self.assertNotIn("42", info["muted"])
        save.assert_called_once()


class NexusOwnerActionSafetyTests(unittest.IsolatedAsyncioTestCase):
    async def test_ai_moderation_cannot_target_an_internal_group_owner(self):
        bot_member = SimpleNamespace(status="administrator", can_restrict_members=True)
        target_user = SimpleNamespace(id=42, full_name="Internal Owner")
        target_member = SimpleNamespace(status="member", user=target_user)
        fake_bot = SimpleNamespace(
            id=999,
            get_chat_member=AsyncMock(side_effect=[bot_member, target_member]),
            restrict_chat_member=AsyncMock(),
        )
        context = SimpleNamespace(bot=fake_bot)
        pending = {"action": "mute", "target_id": 42, "target_name": "Internal Owner"}
        with (
            patch.object(bot, "chat_data", return_value={"muted": {}, "warnings": {}}),
            patch.object(bot, "is_group_owner", new=AsyncMock(return_value=True)),
            patch.object(bot, "restrict_member_safely", new=AsyncMock()) as restrict,
        ):
            with self.assertRaises(bot.TelegramError):
                await bot.execute_nexus_owner_action(-1001, pending, context, SimpleNamespace(id=7))
        restrict.assert_not_awaited()
        self.assertEqual(pending["action"], "mute")


class RoleAssignmentSafetyTests(unittest.IsolatedAsyncioTestCase):
    async def test_private_report_recipients_exclude_departed_internal_admins(self):
        active_member = SimpleNamespace(status="member")
        inactive_member = SimpleNamespace(status="left")
        context = SimpleNamespace()
        roles = {
            "10": {"role": "owner"},
            "20": {"role": "deputy"},
            "30": {"role": "admin"},
            "40": {"role": "observer"},
            "invalid": {"role": "admin"},
        }
        with patch.object(
            bot, "get_member",
            new=AsyncMock(side_effect=[active_member, None, inactive_member]),
        ) as get_member:
            recipients = await bot.active_internal_report_recipients(
                -1001, roles, context
            )
        self.assertEqual(recipients, {10})
        self.assertEqual(get_member.await_count, 3)

    async def test_role_assignment_rejects_users_who_are_not_active_members(self):
        message = SimpleNamespace(reply_text=AsyncMock())
        actor = SimpleNamespace(id=10)
        target = SimpleNamespace(id=42, is_bot=False, full_name="Former member")
        context = SimpleNamespace()
        with (
            patch.object(bot, "reply_target", new=AsyncMock(return_value=target)),
            patch.object(bot, "get_member", new=AsyncMock(return_value=None)),
            patch.object(bot, "is_group_owner", new=AsyncMock(return_value=True)),
            patch.object(bot, "chat_data") as group_data,
        ):
            await bot.show_role_assignment(
                message, -1001, actor, target, "supervisor", context
            )
        message.reply_text.assert_awaited_once()
        self.assertIn("موجوداً حالياً", message.reply_text.await_args.args[0])
        group_data.assert_not_called()


class NexusProviderFallbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_gemini_owner_plan_falls_back_to_groq(self):
        invalid_gemini = SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"candidates": [{"content": {"parts": [{"text": "not-json"}]}}]},
        )
        valid_groq = SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {
                "choices": [{
                    "message": {
                        "content": '{"intent":{"utterance":"يا نيكسوس","speech_act":"request","is_action_request":true,"confidence":0.3,"uncertainty":["المقصد غير محدد"]},"plan":{"steps":[]},"clarification":"وضح قصدك"}'
                    }
                }]
            },
        )
        message = SimpleNamespace(reply_to_message=None)
        info = {"nexus_group_context": [], "nexus_ai_enabled": True}
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot.requests, "post", side_effect=[invalid_gemini, valid_groq]) as post,
            patch.dict(os.environ, {"GEMINI_API_KEY": "gemini-test", "GROQ_API_KEY": "groq-test"}),
        ):
            plan = await bot._nexus_owner_ai_plan(message, -1001, "يا نيكسوس")
        self.assertEqual(plan["action"], "none")
        self.assertEqual(post.call_count, 2)

    async def test_owner_intent_uses_groq_when_gemini_key_is_absent(self):
        response = SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {
                "choices": [{
                    "message": {
                        "content": '{"intent":{"utterance":"يا نيكسوس","speech_act":"request","is_action_request":true,"confidence":0.3,"uncertainty":["المقصد غير محدد"]},"plan":{"steps":[]},"clarification":"وضح قصدك"}'
                    }
                }]
            },
        )
        message = SimpleNamespace(reply_to_message=None)
        info = {"nexus_group_context": [], "nexus_ai_enabled": True}
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot.requests, "post", return_value=response) as post,
            patch.dict(os.environ, {"GEMINI_API_KEY": "", "GROQ_API_KEY": "test-key"}),
        ):
            plan = await bot._nexus_owner_ai_plan(message, -1001, "يا نيكسوس")
        self.assertEqual(plan["action"], "none")
        self.assertEqual(plan["clarification"], "وضح قصدك")
        post.assert_called_once()


class PrivateRecapFallbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_recap_uses_groq_and_sends_only_to_requesting_member(self):
        now = 2_000_000
        info = {
            "recap_history": [
                {"date": now - 60, "name": "Member", "text": "اتفقنا على موعد الاجتماع"}
            ]
        }
        response = SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {
                "choices": [{
                    "message": {"content": "اتفقنا على الاجتماع يوم غد."}
                }]
            },
        )
        message = SimpleNamespace(
            chat=SimpleNamespace(id=-1001, title="Test Group"),
            reply_text=AsyncMock(),
        )
        user = SimpleNamespace(id=42)
        fake_bot = SimpleNamespace(send_message=AsyncMock())
        context = SimpleNamespace(bot=fake_bot)
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot.time, "time", return_value=now),
            patch.object(bot.requests, "post", return_value=response),
            patch.dict(os.environ, {"GEMINI_API_KEY": "", "GROQ_API_KEY": "groq-test"}),
        ):
            await bot.handle_recap_request(message, user, context)
        fake_bot.send_message.assert_awaited_once()
        self.assertEqual(fake_bot.send_message.await_args.kwargs["chat_id"], 42)
        self.assertIn("اتفقنا على الاجتماع", fake_bot.send_message.await_args.kwargs["text"])
        message.reply_text.assert_not_awaited()


class NexusOwnerNegationSafetyTests(unittest.TestCase):
    def test_common_iraqi_negative_requests_are_not_actions(self):
        for request in (
            "نيكسوس لا أريدك تحظر فلان",
            "نيكسوس لا أريد منك تحذف الرسالة",
            "نيكسوس لا أريد تكتم العضو",
        ):
            with self.subTest(request=request):
                self.assertTrue(bot._nexus_owner_request_is_negated(request))

    def test_direct_owner_commands_are_not_misclassified_as_negated(self):
        for request in (
            "نيكسوس احظر فلان",
            "نيكسوس احذف الرسالة اللي رديت عليها",
            "نيكسوس كتمه عشر دقايق",
        ):
            with self.subTest(request=request):
                self.assertFalse(bot._nexus_owner_request_is_negated(request))


class NexusOwnerDeleteTargetSafetyTests(unittest.IsolatedAsyncioTestCase):
    async def test_delete_last_requires_reply_or_explicit_member_target(self):
        chat = SimpleNamespace(id=-1001, type=bot.ChatType.SUPERGROUP, title="Test Group")
        user = SimpleNamespace(id=7, is_bot=False)
        message = SimpleNamespace(
            text="يا نيكسوس احذف آخر رسالة",
            message_id=500,
            reply_to_message=None,
            reply_text=AsyncMock(),
        )
        update = SimpleNamespace(
            effective_message=message, effective_chat=chat, effective_user=user
        )
        context = SimpleNamespace()
        history = {
            chat.id: deque([{
                "id": 499, "date": 2_000_000, "user_id": 42, "name": "Member"
            }])
        }

        with (
            patch.object(bot, "nexus_is_enabled", return_value=True),
            patch.object(bot, "is_group_owner", new=AsyncMock(return_value=True)),
            patch.object(bot, "_nexus_owner_ai_plan", new=AsyncMock(return_value={
                "action": "delete_last", "target_name": "", "duration": 3600,
                "clarification": "",
            })),
            patch.object(bot, "group_message_history", history),
            patch.object(bot.time, "time", return_value=2_000_001),
            patch.object(bot, "save_data"),
        ):
            handled = await bot.nexus_owner_command_brain(update, context)

        self.assertTrue(handled)
        message.reply_text.assert_awaited_once()
        self.assertIn("ما راح أخمّن صاحب آخر رسالة", message.reply_text.await_args.args[0])


class OwnerActionExecutionTests(unittest.IsolatedAsyncioTestCase):
    async def test_ai_timed_mute_updates_tracking_and_undo_log(self):
        now = 2_000_000
        target_user = SimpleNamespace(id=42, full_name="Member")
        info = {"muted": {}, "banned": {}, "warnings": {}, "roles": {}}
        fake_bot = SimpleNamespace(
            id=999,
            get_chat_member=AsyncMock(side_effect=[
                SimpleNamespace(status="administrator", can_restrict_members=True),
                SimpleNamespace(status="member", user=target_user),
                SimpleNamespace(status="member", user=target_user),
            ])
        )
        context = SimpleNamespace(bot=fake_bot)
        actor = SimpleNamespace(id=7, full_name="Owner")
        pending = {
            "action": "mute", "target_id": 42, "target_name": "Member",
            "duration": 600,
        }
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "restrict_member_safely", new=AsyncMock()) as restrict,
            patch.object(bot, "log_action") as log,
            patch.object(bot, "save_data"),
            patch.object(bot.time, "time", return_value=now),
        ):
            await bot.execute_nexus_owner_action(-1001, pending, context, actor)
        self.assertEqual(info["muted"]["42"]["until"], now + 600)
        self.assertTrue(info["muted"]["42"]["temporary"])
        restrict.assert_awaited_once()
        log.assert_called_once_with(-1001, actor, "كتم مؤقت", target_user)

    async def test_ai_delete_last_removes_deleted_message_from_history(self):
        info = {"message_history": [{"id": 99, "date": 100, "user_id": 42}]}
        bot.group_message_history[-1001] = deque(info["message_history"])
        fake_bot = SimpleNamespace(
            id=999,
            get_chat_member=AsyncMock(return_value=SimpleNamespace(
                status="administrator", can_delete_messages=True
            )),
            delete_message=AsyncMock(),
        )
        context = SimpleNamespace(bot=fake_bot)
        actor = SimpleNamespace(id=7, full_name="Owner")
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "log_action"),
            patch.object(bot, "save_data"),
        ):
            await bot.execute_nexus_owner_action(
                -1001, {"action": "delete_last", "target_id": 99},
                context, actor
            )
        fake_bot.delete_message.assert_awaited_once_with(-1001, 99)
        self.assertEqual(info["message_history"], [])
        self.assertEqual(list(bot.group_message_history[-1001]), [])


class OwnerApprovalConcurrencyTests(unittest.IsolatedAsyncioTestCase):
    async def test_callback_cannot_reject_request_while_execution_is_running(self):
        now = 2_000_000
        pending = {
            "created": now, "status": "executing", "action": "mute",
            "chat_id": -1001, "owner_id": 77,
        }
        info = {"nexus_owner_pending": {"123": pending}}
        query = SimpleNamespace(
            data="nxo:no:123",
            from_user=SimpleNamespace(id=77),
            message=SimpleNamespace(chat=SimpleNamespace(id=-1001)),
            answer=AsyncMock(),
            edit_message_text=AsyncMock(),
        )
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "nexus_is_enabled", return_value=True),
            patch.object(bot, "is_group_owner", new=AsyncMock(return_value=True)),
            patch.object(bot.time, "time", return_value=now),
        ):
            await bot.nexus_owner_command_callback(
                SimpleNamespace(callback_query=query), SimpleNamespace()
            )
        self.assertIn("123", info["nexus_owner_pending"])
        query.edit_message_text.assert_not_awaited()
        query.answer.assert_awaited_once()

    async def test_text_approval_rejects_expired_request(self):
        now = 2_000_000
        pending = {
            "created": now - bot.NEXUS_OWNER_PENDING_TTL - 1,
            "status": "pending", "action": "mute",
            "source_message_id": 100, "proposal_message_id": 200,
            "chat_id": -1001, "owner_id": 77,
        }
        info = {"nexus_owner_pending": {"100": pending}, "pending_delete_requests": []}
        message = SimpleNamespace(
            text="موافق", reply_to_message=None, reply_text=AsyncMock()
        )
        chat = SimpleNamespace(id=-1001)
        user = SimpleNamespace(id=77)
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "is_group_owner", new=AsyncMock(return_value=True)),
            patch.object(bot.time, "time", return_value=now),
            patch.object(bot, "save_data"),
        ):
            handled = await bot.handle_nexus_owner_text_approval(
                message, chat, user, SimpleNamespace(), "موافق"
            )
        self.assertFalse(handled)
        self.assertNotIn("100", info["nexus_owner_pending"])
        message.reply_text.assert_not_awaited()

    async def test_text_cannot_reject_request_while_execution_is_running(self):
        now = 2_000_000
        pending = {
            "created": now, "status": "executing", "action": "mute",
            "source_message_id": 100, "proposal_message_id": 200,
        }
        info = {"nexus_owner_pending": {"100": pending}, "pending_delete_requests": []}
        message = SimpleNamespace(
            text="أرفض", reply_to_message=None, reply_text=AsyncMock()
        )
        chat = SimpleNamespace(id=-1001)
        user = SimpleNamespace(id=77)
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "is_group_owner", new=AsyncMock(return_value=True)),
            patch.object(bot.time, "time", return_value=now),
        ):
            handled = await bot.handle_nexus_owner_text_approval(
                message, chat, user, SimpleNamespace(), "أرفض"
            )
        self.assertTrue(handled)
        self.assertIn("100", info["nexus_owner_pending"])
        message.reply_text.assert_awaited_once()


    async def test_text_approval_cannot_be_reused_by_a_different_group_owner(self):
        now = 2_000_000
        pending = {
            "created": now,
            "status": "pending",
            "action": "mute",
            "source_message_id": 100,
            "proposal_message_id": 200,
            "chat_id": -1001,
            "owner_id": 77,
        }
        info = {"nexus_owner_pending": {"100": pending}, "pending_delete_requests": []}
        message = SimpleNamespace(
            text="موافق", reply_to_message=None, reply_text=AsyncMock()
        )
        chat = SimpleNamespace(id=-1001)
        user = SimpleNamespace(id=88)
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "is_group_owner", new=AsyncMock(return_value=True)),
            patch.object(bot.time, "time", return_value=now),
            patch.object(bot, "save_data"),
        ):
            handled = await bot.handle_nexus_owner_text_approval(
                message, chat, user, SimpleNamespace(), "موافق"
            )
        self.assertTrue(handled)
        self.assertIn("100", info["nexus_owner_pending"])
        message.reply_text.assert_awaited_once()
        self.assertIn("المالك", message.reply_text.await_args.args[0])

    async def test_text_approval_rejects_pending_request_from_another_group(self):
        now = 2_000_000
        pending = {
            "created": now,
            "status": "pending",
            "action": "mute",
            "source_message_id": 100,
            "proposal_message_id": 200,
            "chat_id": -2002,
            "owner_id": 77,
        }
        info = {"nexus_owner_pending": {"100": pending}, "pending_delete_requests": []}
        message = SimpleNamespace(
            text="موافق", reply_to_message=None, reply_text=AsyncMock()
        )
        chat = SimpleNamespace(id=-1001)
        user = SimpleNamespace(id=77)
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "is_group_owner", new=AsyncMock(return_value=True)),
            patch.object(bot.time, "time", return_value=now),
            patch.object(bot, "save_data"),
        ):
            handled = await bot.handle_nexus_owner_text_approval(
                message, chat, user, SimpleNamespace(), "موافق"
            )
        self.assertTrue(handled)
        self.assertIn("100", info["nexus_owner_pending"])
        message.reply_text.assert_awaited_once()


    async def test_callback_approval_cannot_be_reused_by_another_owner(self):
        now = 2_000_000
        pending = {
            "created": now,
            "status": "pending",
            "action": "emergency_on",
            "chat_id": -1001,
            "owner_id": 77,
        }
        info = {"nexus_owner_pending": {"123": pending}}
        query = SimpleNamespace(
            data="nxo:yes:123",
            from_user=SimpleNamespace(id=88),
            message=SimpleNamespace(chat=SimpleNamespace(id=-1001)),
            answer=AsyncMock(),
            edit_message_text=AsyncMock(),
        )
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "nexus_is_enabled", return_value=True),
            patch.object(bot, "is_group_owner", new=AsyncMock(return_value=True)),
            patch.object(bot.time, "time", return_value=now),
            patch.object(bot, "execute_nexus_owner_action", new=AsyncMock()) as execute,
        ):
            await bot.nexus_owner_command_callback(
                SimpleNamespace(callback_query=query), SimpleNamespace()
            )
        execute.assert_not_awaited()
        self.assertEqual(pending["status"], "pending")
        query.answer.assert_awaited_once()
        self.assertTrue(query.answer.await_args.kwargs.get("show_alert"))

    async def test_execution_helper_rejects_pending_action_from_another_chat(self):
        pending = {
            "action": "emergency_on",
            "chat_id": -2002,
            "owner_id": 77,
        }
        context = SimpleNamespace()
        with self.assertRaises(bot.TelegramError):
            await bot.execute_nexus_owner_action(
                -1001, pending, context, SimpleNamespace(id=77)
            )

    async def test_execution_helper_rejects_pending_action_from_another_owner(self):
        pending = {
            "action": "emergency_on",
            "chat_id": -1001,
            "owner_id": 77,
        }
        context = SimpleNamespace()
        with self.assertRaises(bot.TelegramError):
            await bot.execute_nexus_owner_action(
                -1001, pending, context, SimpleNamespace(id=88)
            )

    async def test_execution_rechecks_requesting_owner_is_still_group_owner(self):
        pending = {
            "action": "emergency_on",
            "chat_id": -1001,
            "owner_id": 77,
        }
        info = {"nexus_emergency_mode": False}
        context = SimpleNamespace()
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "is_group_owner", new=AsyncMock(return_value=False)),
            patch.object(bot, "save_data") as save,
        ):
            with self.assertRaises(bot.TelegramError):
                await bot.execute_nexus_owner_action(
                    -1001, pending, context, SimpleNamespace(id=77)
                )
        self.assertFalse(info["nexus_emergency_mode"])
        save.assert_not_called()


class NexusUndoSafetyTests(unittest.IsolatedAsyncioTestCase):
    async def test_undo_uses_latest_unreversed_sanction_once(self):
        info = {
            "logs": [
                {
                    "log_id": "sanction-1",
                    "action": "كتم مؤقت",
                    "target_id": 42,
                },
                {
                    "log_id": "undo-legacy",
                    "action": "تراجع عن إجراء: فك كتم",
                    "target_id": 42,
                },
            ],
            "nexus_undo_stack": [],
            "muted": {"42": {"temporary": True}},
            "banned": {},
            "warnings": {},
        }
        message = SimpleNamespace(reply_text=AsyncMock())
        actor = SimpleNamespace(id=7, full_name="Moderator")
        context = SimpleNamespace()
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "has_permission", new=AsyncMock(return_value=True)) as permission,
            patch.object(bot, "unmute_member", new=AsyncMock()) as unmute,
            patch.object(bot, "log_action"),
            patch.object(bot, "save_data"),
        ):
            await bot.nexus_undo_last_action(message, -1001, actor, context)
            await bot.nexus_undo_last_action(message, -1001, actor, context)

        permission.assert_awaited_once_with(-1001, 7, "unmute", context)
        unmute.assert_awaited_once_with(-1001, 42, context)
        self.assertEqual(info["nexus_undo_stack"][0]["source_log_id"], "sanction-1")

    async def test_undo_refuses_when_actor_lacks_matching_permission(self):
        info = {
            "logs": [{"log_id": "ban-1", "action": "حظر", "target_id": 42}],
            "nexus_undo_stack": [],
            "muted": {},
            "banned": {"42": {"name": "Member"}},
            "warnings": {},
        }
        message = SimpleNamespace(reply_text=AsyncMock())
        actor = SimpleNamespace(id=8)
        context = SimpleNamespace(bot=SimpleNamespace(unban_chat_member=AsyncMock()))
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "has_permission", new=AsyncMock(return_value=False)) as permission,
            patch.object(bot, "save_data"),
        ):
            await bot.nexus_undo_last_action(message, -1001, actor, context)

        permission.assert_awaited_once_with(-1001, 8, "ban", context)
        context.bot.unban_chat_member.assert_not_awaited()
        self.assertEqual(info["nexus_undo_stack"], [])
        message.reply_text.assert_awaited_once()


class DataSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)
        self.original_data = bot.data
        self.addCleanup(setattr, bot, "data", self.original_data)

    def test_nexus_enabled_check_tolerates_malformed_group_records(self):
        bot.data = {
            "chats": {
                "-1001": None,
                "-1002": ["invalid"],
            },
            "bot_groups": {},
            "settings": {},
        }
        self.assertTrue(bot.nexus_is_enabled(-1001))
        self.assertTrue(bot.nexus_is_enabled(-1002))

    def test_malformed_group_sections_are_repaired_without_cross_group_sharing(self):
        bot.data = {
            "chats": {
                "-1001": {
                    "locks": [],
                    "logs": {},
                    "roles": {"42": {"role": "admin"}},
                    "nexus_challenges": [],
                },
                "-1002": {"nexus_challenges": None},
            },
            "bot_groups": {},
            "settings": {},
        }
        with patch.object(bot, "save_data"):
            first = bot.chat_data(-1001)
            second = bot.chat_data(-1002)
        self.assertIsInstance(first["locks"], dict)
        self.assertIsInstance(first["logs"], list)
        self.assertEqual(first["roles"]["42"]["role"], "admin")
        self.assertIsInstance(first["nexus_challenges"]["daily"], dict)
        self.assertIsNot(
            first["nexus_challenges"]["daily"],
            second["nexus_challenges"]["daily"],
        )

    def test_restored_message_history_discards_malformed_records(self):
        bot.data = {
            "chats": {
                "-1001": {
                    "message_history": [
                        {"id": "12", "date": "10.5", "user_id": "42"},
                        {"id": "bad", "date": "11"},
                        {"id": 13, "date": "invalid"},
                        None,
                    ]
                }
            },
            "bot_groups": {},
            "settings": {},
        }
        bot.rebuild_message_history(-1001)
        history = list(bot.group_message_history[-1001])
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["id"], 12)
        self.assertEqual(history[0]["date"], 10.5)

    def test_group_restore_rebuilds_only_target_history_and_clears_its_trackers(self):
        target = "-1001"
        other = "-1002"
        bot.data = {
            "chats": {
                target: {"message_history": [{"id": 11, "date": 3}], "role_permissions_version": 2},
                other: {"message_history": [{"id": 22, "date": 4}], "role_permissions_version": 2},
            },
            "bot_groups": {},
            "settings": {},
        }
        bot.group_message_history.clear()
        bot.group_message_history[-1001] = deque([{"id": 1, "date": 1}])
        bot.group_message_history[-1002] = deque([{"id": 2, "date": 2}])
        bot.spam_tracker.clear()
        bot.duplicate_tracker.clear()
        bot.raid_join_tracker.clear()
        bot.spam_tracker[(-1001, 7)].append(1)
        bot.spam_tracker[(-1002, 8)].append(2)
        bot.duplicate_tracker[(-1001, 7)].append(1)
        bot.duplicate_tracker[(-1002, 8)].append(2)
        bot.raid_join_tracker[-1001].append(1)
        bot.raid_join_tracker[-1002].append(2)

        backup = self.root / "group-backup.json"
        backup.write_text(json.dumps({
            "format": "PARADOX_GROUP_BACKUP_V1",
            "chat_id": target,
            "group": {
                "message_history": [{"id": 33, "date": 5}],
                "role_permissions_version": 2,
            },
        }), encoding="utf-8")
        with patch.object(bot, "save_data"):
            bot.restore_group_backup(-1001, backup)

        self.assertEqual(list(bot.group_message_history[-1001])[0]["id"], 33)
        self.assertEqual(list(bot.group_message_history[-1002])[0]["id"], 2)
        self.assertNotIn((-1001, 7), bot.spam_tracker)
        self.assertIn((-1002, 8), bot.spam_tracker)
        self.assertNotIn((-1001, 7), bot.duplicate_tracker)
        self.assertIn((-1002, 8), bot.duplicate_tracker)
        self.assertNotIn(-1001, bot.raid_join_tracker)
        self.assertIn(-1002, bot.raid_join_tracker)

    def test_legacy_data_is_migrated_only_when_persistent_file_is_missing(self):
        legacy = self.root / "paradox_data.json"
        destination = self.root / "volume" / "paradox_data.json"
        payload = {"chats": {"-1001": {}}, "bot_groups": {}, "settings": {}}
        legacy.write_text(json.dumps(payload), encoding="utf-8")
        with (
            patch.object(bot, "DATA_FILE", destination),
            patch.object(bot, "LEGACY_DATA_FILE", legacy),
        ):
            loaded = bot.load_data()
        self.assertEqual(loaded["chats"], payload["chats"])
        self.assertTrue(destination.exists())

    def test_application_builder_registers_group_and_callback_handlers(self):
        app = bot.build_application("123456:" + ("A" * 35))
        handlers = [
            handler
            for group_handlers in app.handlers.values()
            for handler in group_handlers
        ]
        callbacks = {handler.callback for handler in handlers}
        self.assertIn(bot.start, callbacks)
        self.assertIn(bot.moderate, callbacks)
        self.assertIn(bot.game_callback, callbacks)
        self.assertIn(bot.menu_callback, callbacks)
        self.assertIn(bot.nexus_owner_command_callback, callbacks)
        self.assertIn(bot.error_handler, app.error_handlers)

    def test_corrupt_json_is_preserved_before_defaults_are_returned(self):
        data_file = self.root / "paradox_data.json"
        damaged = "{ this is not valid JSON"
        data_file.write_text(damaged, encoding="utf-8")

        with patch.object(bot, "DATA_FILE", data_file):
            loaded = bot.load_data()

        self.assertEqual(loaded["chats"], {})
        self.assertEqual(loaded["bot_groups"], {})
        self.assertEqual(loaded["settings"]["force_channel"], None)
        backups = list(self.root.glob("paradox_data.json.corrupt-*.bak"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_text(encoding="utf-8"), damaged)

    def test_invalid_top_level_section_is_preserved(self):
        data_file = self.root / "paradox_data.json"
        original = json.dumps({"chats": [], "settings": {}, "bot_groups": {}})
        data_file.write_text(original, encoding="utf-8")

        with patch.object(bot, "DATA_FILE", data_file):
            loaded = bot.load_data()

        self.assertEqual(loaded["chats"], {})
        backups = list(self.root.glob("paradox_data.json.corrupt-*.bak"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(json.loads(backups[0].read_text(encoding="utf-8"))["chats"], [])

    def test_group_restore_does_not_change_another_group(self):
        data_file = self.root / "paradox_data.json"
        bot.data = {
            "chats": {
                "-1001": {"warnings": {"10": 2}, "message_history": []},
                "-1002": {"warnings": {"20": 3}, "message_history": []},
            },
            "bot_groups": {},
            "settings": {},
        }

        with patch.object(bot, "DATA_FILE", data_file):
            backup_path = bot.create_group_backup(-1001)
            bot.data["chats"]["-1001"]["warnings"]["10"] = 99
            bot.data["chats"]["-1002"]["warnings"]["20"] = 88
            bot.restore_group_backup(-1001, backup_path)

        self.assertEqual(bot.data["chats"]["-1001"]["warnings"]["10"], 2)
        self.assertEqual(bot.data["chats"]["-1002"]["warnings"]["20"], 88)

    def test_two_backups_created_in_same_second_do_not_overwrite(self):
        data_file = self.root / "paradox_data.json"
        bot.data = {
            "chats": {"-1004": {"warnings": {}, "message_history": []}},
            "bot_groups": {},
            "settings": {},
        }
        with (
            patch.object(bot, "DATA_FILE", data_file),
            patch.object(bot.time, "time", return_value=1_800_000_000),
        ):
            first = bot.create_group_backup(-1004)
            second = bot.create_group_backup(-1004)
            backups = bot.list_group_backups(-1004)

        self.assertNotEqual(first, second)
        self.assertEqual(len(backups), 2)

    def test_message_history_rebuild_skips_invalid_chat_ids(self):
        bot.data = {
            "chats": {
                "not-a-chat-id": {"message_history": [{"id": 1, "date": 1}]},
                "-1003": {"message_history": [{"id": 7, "date": 123}]},
            },
            "bot_groups": {},
            "settings": {},
        }

        bot.rebuild_message_history()

        self.assertNotIn("not-a-chat-id", bot.group_message_history)
        self.assertEqual(list(bot.group_message_history[-1003]), [{"id": 7, "date": 123}])

    def test_full_backup_rejects_malformed_group_sections(self):
        with self.assertRaises(ValueError):
            bot.validate_full_backup({
                "chats": {"-1001": []},
                "settings": {},
                "bot_groups": {},
            })
        with self.assertRaises(ValueError):
            bot.validate_full_backup({
                "chats": {},
                "settings": {},
                "bot_groups": [],
            })

    def test_full_backup_accepts_legacy_backup_without_bot_groups(self):
        backup = {"chats": {"-1001": {}}, "settings": {}}
        validated = bot.validate_full_backup(backup)
        self.assertEqual(validated["bot_groups"], {})
        self.assertIsInstance(validated["settings"]["nexus_silenced_users"], dict)



    def test_temporary_moderation_expiry_helper_is_available(self):
        self.assertTrue(callable(bot.expire_temporary_moderation))

    def test_abandoned_game_rounds_expire_and_legacy_rounds_get_timestamps(self):
        now = 2_000_000
        info = {
            "game_states": {
                "old": {"type": "number", "created_at": now - bot.GAME_STATE_TTL_SECONDS - 1},
                "fresh": {"type": "quiz", "created_at": now - 60},
                "legacy": {"type": "word"},
            }
        }
        expired = bot.cleanup_expired_game_states(info, now)
        self.assertEqual(expired, 1)
        self.assertNotIn("old", info["game_states"])
        self.assertIn("fresh", info["game_states"])
        self.assertEqual(info["game_states"]["legacy"]["created_at"], now)

    def test_game_states_have_no_fixed_count_limit(self):
        self.assertFalse(hasattr(bot, "MAX_ACTIVE_GAME_STATES"))

    def test_pending_delete_queue_expires_old_items_and_recovers_stuck_items(self):
        now = 2_000_000
        info = {
            "pending_delete_requests": [
                {"created_at": now - 25 * 3600, "status": "pending"},
                {
                    "created_at": now - 60,
                    "processing_started_at": now - 31 * 60,
                    "status": "processing",
                },
                {"created_at": now - 120, "status": "pending"},
            ]
        }
        self.assertTrue(bot.cleanup_pending_delete_requests(info, now))
        self.assertEqual(len(info["pending_delete_requests"]), 2)
        self.assertEqual(info["pending_delete_requests"][0]["status"], "pending")
        self.assertNotIn("processing_started_at", info["pending_delete_requests"][0])

    def test_undo_ignores_actions_that_are_already_reversals(self):
        self.assertTrue(bot.is_reversible_sanction_action("كتم تلقائي بعد الإنذارات"))
        self.assertTrue(bot.is_reversible_sanction_action("حظر"))
        self.assertTrue(bot.is_reversible_sanction_action("إنذار: رابط"))
        self.assertFalse(bot.is_reversible_sanction_action("فك الكتم"))
        self.assertFalse(bot.is_reversible_sanction_action("فك الحظر"))
        self.assertFalse(bot.is_reversible_sanction_action("إزالة إنذار"))
        self.assertFalse(bot.is_reversible_sanction_action("تراجع عن إجراء: فك كتم"))

    def test_role_hierarchy_rejects_equal_or_higher_assignments(self):
        self.assertFalse(bot.role_assignment_allowed("supervisor", None, "supervisor"))
        self.assertFalse(bot.role_assignment_allowed("supervisor", None, "admin"))
        self.assertFalse(bot.role_assignment_allowed("supervisor", "supervisor", "assistant"))
        self.assertTrue(bot.role_assignment_allowed("supervisor", None, "assistant"))
        self.assertTrue(bot.role_assignment_allowed("owner", None, "observer"))

    def test_bot_pause_command_accepts_only_stop_and_start(self):
        self.assertEqual(bot.bot_pause_command("إيقاف البوت"), "إيقاف البوت")
        self.assertEqual(bot.bot_pause_command("/تشغيل البوت"), "تشغيل البوت")
        self.assertIsNone(bot.bot_pause_command("تفعيل نيكسوس"))
        self.assertIsNone(bot.bot_pause_command("تشغيل الذكاء"))

    def test_paused_group_blocks_regular_messages(self):
        info = {"bot_paused": True}
        message = SimpleNamespace(text="مرحبا", reply_text=AsyncMock())
        chat = SimpleNamespace(id=-1001)
        user = SimpleNamespace(id=42)
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "has_permission", new=AsyncMock(return_value=True)),
        ):
            blocked = asyncio.run(bot.handle_bot_pause_control(
                message, chat, user, SimpleNamespace()
            ))
        self.assertTrue(blocked)
        message.reply_text.assert_not_awaited()
        self.assertTrue(info["bot_paused"])

    def test_only_authorized_start_resumes_paused_group(self):
        info = {"bot_paused": True}
        message = SimpleNamespace(text="تشغيل البوت", reply_text=AsyncMock())
        chat = SimpleNamespace(id=-1001)
        user = SimpleNamespace(id=42)
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "has_permission", new=AsyncMock(return_value=True)),
            patch.object(bot, "save_data"),
            patch.object(bot, "log_action"),
        ):
            blocked = asyncio.run(bot.handle_bot_pause_control(
                message, chat, user, SimpleNamespace()
            ))
        self.assertTrue(blocked)
        self.assertFalse(info["bot_paused"])
        message.reply_text.assert_awaited_once()

    def test_paused_group_ignores_stop_command_and_only_allows_resume(self):
        info = {"bot_paused": True}
        message = SimpleNamespace(text="إيقاف البوت", reply_text=AsyncMock())
        chat = SimpleNamespace(id=-1001)
        user = SimpleNamespace(id=42)
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "has_permission", new=AsyncMock()) as permission,
            patch.object(bot, "is_bot_owner", return_value=False),
        ):
            blocked = asyncio.run(bot.handle_bot_pause_control(
                message, chat, user, SimpleNamespace()
            ))
        self.assertTrue(blocked)
        self.assertTrue(info["bot_paused"])
        permission.assert_not_awaited()
        message.reply_text.assert_not_awaited()

    def test_global_bot_owner_can_resume_paused_group(self):
        info = {"bot_paused": True}
        message = SimpleNamespace(text="تشغيل البوت", reply_text=AsyncMock())
        chat = SimpleNamespace(id=-1001)
        user = SimpleNamespace(id=123456789)
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "is_bot_owner", return_value=True),
            patch.object(bot, "has_permission", new=AsyncMock()) as permission,
            patch.object(bot, "save_data"),
            patch.object(bot, "log_action"),
        ):
            blocked = asyncio.run(bot.handle_bot_pause_control(
                message, chat, user, SimpleNamespace()
            ))
        self.assertTrue(blocked)
        self.assertFalse(info["bot_paused"])
        permission.assert_not_awaited()

    def test_unauthorized_user_cannot_resume_paused_group(self):
        info = {"bot_paused": True}
        message = SimpleNamespace(text="تشغيل البوت", reply_text=AsyncMock())
        chat = SimpleNamespace(id=-1001)
        user = SimpleNamespace(id=42)
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "has_permission", new=AsyncMock(return_value=False)),
        ):
            blocked = asyncio.run(bot.handle_bot_pause_control(
                message, chat, user, SimpleNamespace()
            ))
        self.assertTrue(blocked)
        self.assertTrue(info["bot_paused"])
        message.reply_text.assert_awaited_once()

    def test_recap_history_cleanup_enforces_seven_day_retention(self):
        now = 2_000_000
        bot.data = {
            "chats": {
                "-1001": {
                    "recap_history": [
                        {"date": now - 8 * 86400, "text": "expired"},
                        {"date": now - 6 * 86400, "text": "retained"},
                        {"date": "invalid", "text": "invalid"},
                    ]
                }
            },
            "bot_groups": {},
            "settings": {},
        }
        with patch.object(bot, "save_data") as save:
            changed = bot.cleanup_expired_recap_history(now)
        self.assertTrue(changed)
        self.assertEqual(
            bot.data["chats"]["-1001"]["recap_history"],
            [{"date": now - 6 * 86400, "text": "retained"}],
        )
        save.assert_called_once()

    def test_daily_report_counts_only_messages_from_last_24_hours(self):
        now = 2_000_000
        info = {
            "message_history": [
                {"date": now - 3600, "user_id": 11},
                {"date": now - 90000, "user_id": 22},
                {"date": "invalid", "user_id": 33},
                {"date": now - 7200, "user_id": 11},
            ],
            "activity": {"11": {"count": 999}},
            "logs": [],
            "warnings": {},
            "nexus_feature_events": [],
        }
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot.time, "time", return_value=now),
        ):
            report = bot.nexus_daily_report(-1001)
        self.assertIn("الرسائل المحفوظة آخر 24 ساعة: 2", report)
        self.assertIn("أعضاء نشطون في السجل: 1", report)
        self.assertNotIn("إجمالي الرسائل المعروفة: 999", report)

    def test_profile_command_accepts_only_exact_approved_forms(self):
        self.assertEqual(bot.exact_profile_command("ا"), "ا")
        self.assertEqual(bot.exact_profile_command("ايدي"), "ايدي")
        self.assertIsNone(bot.exact_profile_command("أ"))
        self.assertIsNone(bot.exact_profile_command("ا!"))
        self.assertIsNone(bot.exact_profile_command("A"))
        self.assertIsNone(bot.exact_profile_command("ايدي؟"))

    def test_mention_count_includes_hidden_text_mentions(self):
        message = SimpleNamespace(
            entities=[SimpleNamespace(type="text_mention")],
            caption_entities=[],
        )
        self.assertEqual(bot.count_message_mentions(message, "@one @two"), 3)

class RestrictionRestoreTests(unittest.IsolatedAsyncioTestCase):
    async def test_unmute_restores_preexisting_individual_restrictions(self):
        original_permissions = {
            "can_send_messages": True,
            "can_send_audios": True,
            "can_send_documents": True,
            "can_send_photos": False,
            "can_send_videos": True,
            "can_send_video_notes": True,
            "can_send_voice_notes": True,
            "can_send_polls": True,
            "can_send_other_messages": True,
            "can_add_web_page_previews": True,
        }
        member = SimpleNamespace(status="restricted", **original_permissions, until_date=None)
        fake_bot = SimpleNamespace(
            get_chat_member=AsyncMock(return_value=member),
            get_chat=AsyncMock(return_value=SimpleNamespace(permissions=None)),
            restrict_chat_member=AsyncMock(),
        )
        context = SimpleNamespace(bot=fake_bot)
        info = {"restriction_restore": {}}

        with patch.object(bot, "chat_data", return_value=info), patch.object(bot, "save_data"):
            await bot.restrict_member_safely(
                -100123, 42, bot.ChatPermissions(can_send_messages=False), context
            )
            await bot.unmute_member(-100123, 42, context)

        restored = fake_bot.restrict_chat_member.await_args.kwargs["permissions"]
        self.assertFalse(restored.can_send_photos)
        self.assertTrue(restored.can_send_messages)
        self.assertNotIn("42", info["restriction_restore"])


class BackgroundTaskLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_scheduled_worker_is_cancelled_during_post_stop(self):
        application = type("FakeApplication", (), {"bot_data": {}})()
        started = asyncio.Event()

        async def waiting_worker(_application):
            started.set()
            await asyncio.Event().wait()

        with patch.object(bot, "scheduled_group_worker", waiting_worker):
            await bot.start_background_tasks(application)
            task = application.bot_data["paradox_scheduled_worker_task"]
            await started.wait()
            await bot.stop_background_tasks(application)

        self.assertTrue(task.cancelled())
        self.assertNotIn("paradox_scheduled_worker_task", application.bot_data)


if __name__ == "__main__":
    unittest.main()


class ScheduledWorkerFeatureIsolationTests(unittest.IsolatedAsyncioTestCase):
    async def test_disabling_nexus_does_not_pause_general_group_jobs(self):
        now = 2_000_000
        info = {
            "bot_paused": False,
            "scheduled_messages": [{"id": 1, "due": now - 1, "text": "scheduled"}],
            "protection_report_enabled": False,
            "nexus_daily_report_enabled": False,
            "auto_backup_enabled": True,
            "next_auto_backup_at": now - 1,
        }
        fake_bot = SimpleNamespace(send_message=AsyncMock())
        application = SimpleNamespace(bot=fake_bot)

        with (
            patch.object(bot, "data", {"chats": {"-1001": info}}),
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot.time, "time", return_value=now),
            patch.object(bot, "cleanup_expired_recap_history"),
            patch.object(bot, "nexus_is_enabled", return_value=False),
            patch.object(bot, "expire_temporary_moderation", new=AsyncMock()) as expire,
            patch.object(bot, "cleanup_expired_game_states") as cleanup_games,
            patch.object(bot, "create_group_backup") as backup,
            patch.object(bot, "log_action"),
            patch.object(bot, "save_data"),
            patch.object(bot.asyncio, "sleep", side_effect=asyncio.CancelledError),
        ):
            with self.assertRaises(asyncio.CancelledError):
                await bot.scheduled_group_worker(application)

        expire.assert_awaited_once_with(-1001, now, application)
        cleanup_games.assert_called_once_with(info, now)
        fake_bot.send_message.assert_awaited_once_with(chat_id=-1001, text="scheduled")
        backup.assert_called_once_with(-1001, automatic=True)


class NexusDisableIsolationTests(unittest.IsolatedAsyncioTestCase):
    def make_update(self, text):
        message = SimpleNamespace(
            text=text, caption=None, photo=None, video=None, animation=None,
            video_note=None, document=None, sticker=None, voice=None,
            audio=None, poll=None, forward_origin=None, entities=[],
            caption_entities=[], delete=AsyncMock(), reply_text=AsyncMock(),
        )
        chat = SimpleNamespace(
            id=-1001, title="Test Group", type=bot.ChatType.SUPERGROUP,
        )
        user = SimpleNamespace(id=42, is_bot=False, full_name="Member")
        return SimpleNamespace(
            effective_message=message, effective_chat=chat, effective_user=user,
        ), message, chat, user

    async def test_general_group_commands_still_run_when_nexus_is_disabled(self):
        update, message, chat, user = self.make_update("الصلاحيات")
        info = {
            "locks": {}, "protection_exemptions": [],
            "protection_enabled": True, "bad_words_enabled": True,
        }
        with (
            patch.object(bot, "handle_bot_pause_control", new=AsyncMock(return_value=False)),
            patch.object(bot, "handle_nexus_control", new=AsyncMock(return_value=False)),
            patch.object(bot, "nexus_is_enabled", return_value=False),
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "count_activity", new=AsyncMock()),
            patch.object(bot, "handle_group_text_commands", new=AsyncMock(return_value=True)) as general_commands,
            patch.object(bot, "handle_nexus_owner_text_approval", new=AsyncMock()) as owner_approval,
            patch.object(bot, "nexus_owner_command_brain", new=AsyncMock()) as owner_brain,
            patch.object(bot, "handle_nexus_feature_commands", new=AsyncMock()) as nexus_features,
            patch.object(bot, "track_group_message") as recap_tracking,
            patch.object(bot, "nexus_award_reputation") as reputation,
        ):
            await bot.moderate(update, SimpleNamespace())
        general_commands.assert_awaited_once()
        owner_approval.assert_not_awaited()
        owner_brain.assert_not_awaited()
        nexus_features.assert_not_awaited()
        recap_tracking.assert_not_called()
        reputation.assert_not_called()

    async def test_group_link_protection_still_runs_when_nexus_is_disabled(self):
        update, message, chat, user = self.make_update("https://example.com")
        info = {
            "locks": {}, "protection_exemptions": [],
            "protection_enabled": True, "bad_words_enabled": True,
        }
        with (
            patch.object(bot, "handle_bot_pause_control", new=AsyncMock(return_value=False)),
            patch.object(bot, "handle_nexus_control", new=AsyncMock(return_value=False)),
            patch.object(bot, "nexus_is_enabled", return_value=False),
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "count_activity", new=AsyncMock()),
            patch.object(bot, "handle_group_text_commands", new=AsyncMock(return_value=False)),
            patch.object(bot, "handle_game_text", new=AsyncMock(return_value=False)),
            patch.object(bot, "is_admin", new=AsyncMock(return_value=False)),
            patch.object(bot, "assigned_role", return_value=None),
            patch.object(bot, "contains_message_link", return_value=True),
            patch.object(bot, "issue_warning", new=AsyncMock()) as warning,
        ):
            await bot.moderate(update, SimpleNamespace())
        message.delete.assert_awaited_once()
        warning.assert_awaited_once()


class GeneralBotFeaturesWhenNexusDisabledTests(unittest.IsolatedAsyncioTestCase):
    async def test_member_welcome_still_runs_when_nexus_is_disabled(self):
        member = SimpleNamespace(
            id=42, is_bot=False, full_name="New Member", username="newmember",
        )
        message = SimpleNamespace(
            new_chat_members=[member], reply_text=AsyncMock(),
        )
        chat = SimpleNamespace(id=-1001, type=bot.ChatType.SUPERGROUP, title="Test Group")
        info = {"bot_paused": False, "welcome": True}
        get_member_count = AsyncMock(return_value=5)
        context = SimpleNamespace(
            bot=SimpleNamespace(id=999, get_chat_member_count=get_member_count)
        )
        update = SimpleNamespace(effective_message=message, effective_chat=chat)
        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "nexus_is_enabled", return_value=False),
        ):
            await bot.welcome_new_members(update, context)
        get_member_count.assert_awaited_once_with(chat.id)
        message.reply_text.assert_awaited_once()
        self.assertIn("New Member", message.reply_text.await_args.args[0])




class StableGroupBackupCallbackTests(unittest.TestCase):
    def test_backup_buttons_use_stable_file_identifiers(self):
        with tempfile.TemporaryDirectory() as directory:
            data_file = Path(directory) / "paradox_data.json"
            bot.data = {
                "chats": {"-100123": {"warnings": {}, "message_history": []}},
                "bot_groups": {},
                "settings": {},
            }
            with patch.object(bot, "DATA_FILE", data_file):
                created = bot.create_group_backup(-100123)
                listing = bot.backup_list_keyboard(
                    -100123, bot.list_group_backups(-100123)
                )
                callback = listing.inline_keyboard[0][0].callback_data
                self.assertEqual(
                    callback, f"bk:restore:-100123:{created.stem}"
                )
                self.assertEqual(
                    bot.resolve_group_backup_id(-100123, created.stem), created
                )

    def test_backup_identifier_rejects_path_traversal_and_unknown_files(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(bot, "DATA_FILE", Path(directory) / "data.json"):
                with self.assertRaises(ValueError):
                    bot.resolve_group_backup_id(-100123, "../-100124/backup")
                with self.assertRaises(FileNotFoundError):
                    bot.resolve_group_backup_id(-100123, "1800000000-1234567890123456789")

    def test_backup_identifier_is_scoped_to_the_requested_group(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(bot, "DATA_FILE", Path(directory) / "data.json"):
                other_group = bot.group_backup_dir(-100124)
                other_group.mkdir(parents=True)
                backup = other_group / "1800000000-1234567890123456789.json"
                backup.write_text("{}", encoding="utf-8")
                with self.assertRaises(FileNotFoundError):
                    bot.resolve_group_backup_id(-100123, backup.stem)



class FullBackupValidationHardeningTests(unittest.TestCase):
    def test_full_backup_rejects_non_numeric_group_identifiers(self):
        with self.assertRaises(ValueError):
            bot.validate_full_backup({
                "chats": {"not-a-chat": {}},
                "settings": {},
            })

    def test_full_backup_rejects_malformed_known_group_sections(self):
        with self.assertRaises(ValueError):
            bot.validate_full_backup({
                "chats": {"-1001": {"roles": []}},
                "settings": {},
            })
        with self.assertRaises(ValueError):
            bot.validate_full_backup({
                "chats": {"-1001": {"message_history": {}}},
                "settings": {},
            })

    def test_full_backup_rejects_non_numeric_bot_group_identifiers(self):
        with self.assertRaises(ValueError):
            bot.validate_full_backup({
                "chats": {},
                "bot_groups": {"not-a-chat": {}},
                "settings": {},
            })

    def test_full_backup_preserves_valid_legacy_group_data(self):
        candidate = {
            "chats": {"-1001": {"roles": {}, "message_history": []}},
            "settings": {},
        }
        self.assertIs(bot.validate_full_backup(candidate), candidate)



class GroupBackupRestoreValidationTests(unittest.TestCase):
    def test_group_restore_rejects_malformed_sections_without_mutating_live_data(self):
        with tempfile.TemporaryDirectory() as directory:
            backup = Path(directory) / "backup.json"
            backup.write_text(json.dumps({
                "format": "PARADOX_GROUP_BACKUP_V1",
                "chat_id": "-1001",
                "group": {"roles": []},
            }), encoding="utf-8")
            original = {"chats": {"-1001": {"roles": {"5": "admin"}}}}
            bot.data = original
            with self.assertRaises(ValueError):
                bot.restore_group_backup(-1001, backup)
            self.assertIs(bot.data, original)
            self.assertEqual(bot.data["chats"]["-1001"]["roles"], {"5": "admin"})

    def test_group_restore_rejects_oversized_backup_before_reading(self):
        with tempfile.TemporaryDirectory() as directory:
            backup = Path(directory) / "backup.json"
            backup.write_bytes(b" " * (bot.MAX_FULL_BACKUP_BYTES + 1))
            with self.assertRaises(ValueError):
                bot.restore_group_backup(-1001, backup)



class FullBackupImportGuardTests(unittest.IsolatedAsyncioTestCase):
    async def test_non_owner_cannot_import_a_full_backup(self):
        message = SimpleNamespace(
            document=SimpleNamespace(file_name="backup.json", file_size=100),
            reply_text=AsyncMock(),
        )
        update = SimpleNamespace(
            effective_message=message,
            effective_user=SimpleNamespace(id=555),
        )
        context = SimpleNamespace(bot=SimpleNamespace(get_file=AsyncMock()))
        with patch.object(bot, "is_bot_owner", return_value=False):
            await bot.import_data_backup(update, context)
        context.bot.get_file.assert_not_awaited()
        message.reply_text.assert_not_awaited()

    async def test_oversized_full_backup_is_rejected_before_download(self):
        message = SimpleNamespace(
            document=SimpleNamespace(
                file_name="backup.json",
                file_size=bot.MAX_FULL_BACKUP_BYTES + 1,
                file_id="file-id",
            ),
            reply_text=AsyncMock(),
        )
        update = SimpleNamespace(
            effective_message=message,
            effective_user=SimpleNamespace(id=123456789),
        )
        context = SimpleNamespace(bot=SimpleNamespace(get_file=AsyncMock()))
        with patch.object(bot, "is_bot_owner", return_value=True):
            await bot.import_data_backup(update, context)
        context.bot.get_file.assert_not_awaited()
        message.reply_text.assert_awaited_once()


class GameConcurrencyTests(unittest.IsolatedAsyncioTestCase):
    async def test_start_game_allows_more_than_twenty_open_rounds(self):
        now = 2_000_000
        info = {
            "game_states": {
                f"existing-{index}": {"type": "text_answer", "created_at": now}
                for index in range(20)
            }
        }
        message = SimpleNamespace(
            reply_text=AsyncMock(return_value=SimpleNamespace(message_id=999))
        )
        question = {"a": ["الجواب"], "correct": 0, "q": "سؤال تجريبي"}

        with (
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "save_data"),
            patch.object(bot.time, "time", return_value=now),
            patch.object(bot.time, "time_ns", return_value=123456),
            patch.object(bot.random, "choice", return_value=question),
        ):
            await bot.start_game(-1001, message, "kit")

        self.assertEqual(len(info["game_states"]), 21)
        message.reply_text.assert_awaited_once()

    def test_natural_answer_matches_one_of_multiple_open_games_without_reply(self):
        states = {
            "kit-1": {"type": "text_answer", "answer": "قمر"},
            "riddle-1": {"type": "text_answer", "answer": "شمس"},
        }
        matches = [
            key for key, state in states.items()
            if bot.game_state_matches_natural_answer(state, "شمس", 42)
        ]
        self.assertEqual(matches, ["riddle-1"])

    def test_natural_answer_does_not_guess_when_multiple_games_accept_same_answer(self):
        states = {
            "kit-1": {"type": "text_answer", "answer": "قمر"},
            "riddle-1": {"type": "text_answer", "answer": "قمر"},
        }
        matches = [
            key for key, state in states.items()
            if bot.game_state_matches_natural_answer(state, "قمر", 42)
        ]
        self.assertEqual(len(matches), 2)

    def test_fakkik_natural_answer_ignores_spaces(self):
        state = {"type": "fakkik", "answer": "بيت"}
        self.assertTrue(bot.game_state_matches_natural_answer(state, "ب ي ت", 42))
