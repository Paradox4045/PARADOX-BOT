import os
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

_IMPORT_DATA = Path(tempfile.gettempdir()) / "paradox-nexus-memory-test-import.json"
os.environ.setdefault("DATA_FILE", str(_IMPORT_DATA))
os.environ.setdefault("BOT_TOKEN", "ci-test-token")
os.environ.setdefault("BOT_OWNER_ID", "123456789")

import bot


class NexusMemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.data_path = Path(self.temp_dir.name) / "paradox_data.json"
        self.original_data = bot.data
        bot.data = {"chats": {}, "bot_groups": {}, "settings": {}}
        self.addCleanup(setattr, bot, "data", self.original_data)

    def user(self, user_id, name="Test Member"):
        return SimpleNamespace(id=user_id, full_name=name)

    def test_private_facts_are_isolated_by_group_and_user(self):
        first_group = bot.chat_data(-1001001)
        second_group = bot.chat_data(-1001002)
        owner = self.user(111, "Member One")

        with patch.object(bot, "DATA_FILE", self.data_path):
            self.assertTrue(
                bot._nexus_store_fact(
                    first_group, "أحب ألعاب كرة القدم", owner, scope="user"
                )
            )

        self.assertEqual(
            bot._nexus_relevant_facts(first_group, 111, "ألعاب كرة القدم"),
            [],
        )
        self.assertEqual(
            bot._nexus_relevant_facts(
                first_group, 111, "ألعاب كرة القدم", include_user=True
            ),
            ["أحب ألعاب كرة القدم"],
        )
        self.assertEqual(
            bot._nexus_relevant_facts(
                first_group, 222, "ألعاب كرة القدم", include_user=True
            ),
            [],
        )
        self.assertEqual(
            bot._nexus_relevant_facts(
                second_group, 111, "ألعاب كرة القدم", include_user=True
            ),
            [],
        )

    def test_group_facts_are_shared_only_inside_their_group(self):
        first_group = bot.chat_data(-1002001)
        second_group = bot.chat_data(-1002002)
        admin = self.user(333, "Group Admin")

        with patch.object(bot, "DATA_FILE", self.data_path):
            bot._nexus_store_fact(
                first_group, "قانون المجموعة يمنع الإعلانات", admin, scope="group"
            )

        self.assertEqual(
            bot._nexus_relevant_facts(first_group, 444, "قانون الإعلانات"),
            ["قانون المجموعة يمنع الإعلانات"],
        )
        self.assertEqual(
            bot._nexus_relevant_facts(second_group, 444, "قانون الإعلانات"),
            [],
        )

    def test_short_conversation_history_isolated_per_member(self):
        history = [
            {"role": "user", "user_id": "111", "text": "Member One: سر خاص"},
            {"role": "model", "user_id": "111", "text": "رد العضو الأول"},
            {"role": "user", "user_id": "222", "text": "Member Two: موضوع ثاني"},
            {"role": "model", "user_id": "222", "text": "رد العضو الثاني"},
            {"role": "user", "text": "legacy untagged conversation"},
        ]

        self.assertEqual(
            bot._nexus_conversation_for_user(history, 111),
            history[:2],
        )
        self.assertEqual(
            bot._nexus_conversation_for_user(history, 222),
            history[2:4],
        )
        self.assertEqual(bot._nexus_conversation_for_user(history, 333), [])

    def test_existing_short_memory_and_song_library_are_preserved(self):
        old_turns = [{"role": "user", "text": "Member: old topic"}]
        old_songs = {"track": {"name": "Track", "file_id": "telegram-file-id"}}
        bot.data["chats"]["-1003001"] = {
            "nexus_memory": old_turns[:],
            "songs": old_songs.copy(),
            "message_history": [{"id": 9, "date": 123.0}],
        }

        info = bot.chat_data(-1003001)

        self.assertEqual(info["nexus_memory"], old_turns)
        self.assertEqual(info["songs"], old_songs)
        self.assertEqual(info["message_history"], [{"id": 9, "date": 123.0}])
        self.assertIn("nexus_facts", info)

    def test_long_term_memory_survives_save_and_reload(self):
        info = bot.chat_data(-1004001)
        member = self.user(555, "Member Five")

        with patch.object(bot, "DATA_FILE", self.data_path):
            bot._nexus_store_fact(
                info, "أفضل القهوة بدون سكر", member, scope="user"
            )
            loaded = bot.load_data()

        stored = loaded["chats"]["-1004001"]["nexus_facts"]
        self.assertEqual(len(stored), 1)
        self.assertEqual(stored[0]["user_id"], "555")
        self.assertEqual(stored[0]["text"], "أفضل القهوة بدون سكر")

    def test_forget_member_data_removes_only_that_members_personal_records(self):
        info = bot.chat_data(-1005001)
        info.update({
            "nexus_facts": [
                {"scope": "user", "user_id": "111", "text": "private one"},
                {"scope": "user", "user_id": "222", "text": "private two"},
                {"scope": "group", "user_id": "111", "text": "shared rule"},
            ],
            "nexus_group_context": [
                {"user_id": "111", "text": "one's message"},
                {"user_id": "222", "text": "other message"},
            ],
            "nexus_member_profiles": {"111": {"messages": 4}, "222": {"messages": 8}},
            "recap_history": [
                {"user_id": 111, "text": "one recap"},
                {"user_id": 222, "text": "other recap"},
            ],
            "activity": {"111": {"count": 10}, "222": {"count": 20}},
            "nexus_reputation": {"111": {"points": 12}, "222": {"points": 30}},
            "nexus_challenges": {
                "daily": {"today": {"participants": {"111": {"score": 3}, "222": {"score": 5}}}},
                "weekly": {"week": {"participants": {"111": {"score": 8}}}},
            },
            "nexus_memory": [
                {"role": "user", "user_id": "111", "text": "one turn"},
                {"role": "model", "user_id": "111", "text": "one reply"},
                {"role": "user", "user_id": "222", "text": "other turn"},
                {"role": "user", "text": "legacy untagged turn"},
            ],
        })

        removed = bot._nexus_forget_member_data(info, 111)

        self.assertEqual(removed, {
            "facts": 1, "group_context": 1, "member_profile": 1,
            "recap_messages": 1, "activity": 1, "conversation_turns": 2, "reputation": 1, "challenge_entries": 2,
        })
        self.assertEqual(info["nexus_facts"], [
            {"scope": "user", "user_id": "222", "text": "private two"},
            {"scope": "group", "user_id": "111", "text": "shared rule"},
        ])
        self.assertEqual(info["nexus_group_context"][0]["user_id"], "222")
        self.assertEqual(set(info["nexus_member_profiles"]), {"222"})
        self.assertEqual(info["recap_history"][0]["user_id"], 222)
        self.assertEqual(set(info["activity"]), {"222"})
        self.assertEqual(set(info["nexus_reputation"]), {"222"})
        self.assertEqual(info["nexus_challenges"]["daily"]["today"]["participants"], {"222": {"score": 5}})
        self.assertEqual(info["nexus_challenges"]["weekly"]["week"]["participants"], {})
        self.assertEqual(info["nexus_memory"], [
            {"role": "user", "user_id": "222", "text": "other turn"},
            {"role": "user", "text": "legacy untagged turn"},
        ])

    def test_forget_command_works_without_ai_provider_keys(self):
        class FakeMessage:
            reply_to_message = None

            def __init__(self):
                self.replies = []

            async def reply_text(self, text):
                self.replies.append(text)

        info = bot.chat_data(-1005002)
        info["nexus_facts"] = [{"scope": "user", "user_id": "111", "text": "secret"}]
        info["nexus_group_context"] = [{"user_id": "111", "text": "private message"}]
        message = FakeMessage()
        member = self.user(111, "Member One")

        with patch.object(bot, "DATA_FILE", self.data_path), patch.dict(
            os.environ, {"GEMINI_API_KEY": "", "GROQ_API_KEY": ""}
        ):
            result = __import__("asyncio").run(
                bot.nexus_ai_reply(message, -1005002, member, "امسح ذاكرتي", SimpleNamespace())
            )

        self.assertTrue(result)
        self.assertEqual(info["nexus_facts"], [])
        self.assertEqual(info["nexus_group_context"], [])
        self.assertTrue(message.replies)
        self.assertIn("مسحت بياناتك الشخصية", message.replies[0])
    def test_forget_member_data_scrubs_local_group_and_preimport_backups(self):
        chat_id = -1005003
        group = {
            "nexus_facts": [
                {"scope": "user", "user_id": "111", "text": "private"},
                {"scope": "user", "user_id": "222", "text": "other"},
            ],
            "nexus_group_context": [{"user_id": "111", "text": "private context"}],
        }
        with patch.object(bot, "DATA_FILE", self.data_path):
            folder = bot.group_backup_dir(chat_id)
            folder.mkdir(parents=True)
            group_path = folder / "1234567890-1234567890123456789.json"
            group_payload = {
                "format": "PARADOX_GROUP_BACKUP_V1",
                "chat_id": str(chat_id),
                "group": json.loads(json.dumps(group)),
            }
            group_path.write_text(json.dumps(group_payload), encoding="utf-8")
            full_path = self.data_path.with_name(self.data_path.name + ".pre-import-123.bak")
            full_path.write_text(json.dumps({"chats": {str(chat_id): json.loads(json.dumps(group))}}), encoding="utf-8")

            result = bot._nexus_forget_member_backups(chat_id, 111)

        self.assertEqual(result, {"group_backups": 1, "pre_import_backups": 1, "unreadable": 0})
        cleaned_group = json.loads(group_path.read_text(encoding="utf-8"))["group"]
        cleaned_full = json.loads(full_path.read_text(encoding="utf-8"))["chats"][str(chat_id)]
        for cleaned in (cleaned_group, cleaned_full):
            self.assertEqual(cleaned["nexus_facts"], [
                {"scope": "user", "user_id": "222", "text": "other"},
            ])
            self.assertEqual(cleaned["nexus_group_context"], [])
    def test_forget_command_works_when_nexus_and_ai_are_disabled(self):
        import asyncio
        from unittest.mock import AsyncMock

        info = {
            "nexus_enabled": False,
            "nexus_ai_enabled": False,
            "nexus_facts": [
                {"scope": "user", "user_id": "111", "text": "private"},
                {"scope": "group", "user_id": "111", "text": "shared group rule"},
                {"scope": "user", "user_id": "222", "text": "other member"},
            ],
        }

        class FakeMessage:
            text = "امسح ذاكرتي"
            caption = None

            def __init__(self):
                self.replies = []

            async def reply_text(self, text):
                self.replies.append(text)

        message = FakeMessage()
        chat = SimpleNamespace(
            id=-1005004, title="Test Group", type=bot.ChatType.SUPERGROUP
        )
        member = self.user(111, "Member One")
        member.is_bot = False
        update = SimpleNamespace(
            effective_message=message, effective_chat=chat, effective_user=member
        )
        context = SimpleNamespace()

        with (
            patch.object(bot, "handle_bot_pause_control", new=AsyncMock(return_value=False)),
            patch.object(bot, "handle_nexus_control", new=AsyncMock(return_value=False)),
            patch.object(bot, "chat_data", return_value=info),
            patch.object(bot, "_nexus_forget_member_backups", return_value={
                "group_backups": 0, "pre_import_backups": 0, "unreadable": 0
            }),
            patch.object(bot, "save_data"),
        ):
            asyncio.run(bot.moderate(update, context))

        self.assertEqual(info["nexus_facts"], [
            {"scope": "group", "user_id": "111", "text": "shared group rule"},
            {"scope": "user", "user_id": "222", "text": "other member"},
        ])
        self.assertTrue(message.replies)
        self.assertIn("مسحت بياناتك الشخصية", message.replies[0])

    def test_jamendo_skips_tracks_without_download_permission(self):
        class FakeResponse:
            status_code = 200
            headers = {}

            def raise_for_status(self):
                return None

            def json(self):
                return {
                    "headers": {"status": "success"},
                    "results": [{
                        "name": "Not downloadable",
                        "audiodownload_allowed": False,
                        "audiodownload": "https://example.invalid/audio.mp3",
                        "license_ccurl": "https://creativecommons.org/licenses/by/4.0/",
                    }],
                }

        with (
            patch.object(bot, "JAMENDO_CLIENT_ID", "test-client-id"),
            patch.object(bot.requests, "get", return_value=FakeResponse()) as get,
        ):
            result = bot._search_jamendo_audio("test track")

        self.assertIsNone(result)
        get.assert_called_once()

    def test_youtube_audio_downloader_is_not_present(self):
        self.assertFalse(hasattr(bot, "youtube_search"))
        self.assertFalse(hasattr(bot, "find_youtube_song"))
        self.assertFalse(hasattr(bot, "download_youtube_cc_mp3"))


if __name__ == "__main__":
    unittest.main()


class NexusMemoryIntentTests(unittest.TestCase):
    def test_capability_questions_do_not_trigger_memory_retrieval(self):
        prompts = [
            "شنو الصلاحيات اللي تحتاجها من تيليجرام حتى تنفذ الإجراء حالياً",
            "شنو صلاحيات المشرف اللي تحتاجها",
            "قبل الموافقة حددلي شنو الإجراءات المتاحة",
        ]
        for prompt in prompts:
            with self.subTest(prompt=prompt):
                self.assertFalse(bot._is_targeted_personal_memory_question(
                    bot.normalize_message(prompt)
                ))

    def test_explicit_personal_memory_questions_still_trigger_retrieval(self):
        prompts = [
            "شنو المفضل عندي",
            "شنو قلتلك عن دراستي",
            "شنو تتذكر عني",
            "اذكرلي شنو حفظت إلي",
        ]
        for prompt in prompts:
            with self.subTest(prompt=prompt):
                self.assertTrue(bot._is_targeted_personal_memory_question(
                    bot.normalize_message(prompt)
                ))
