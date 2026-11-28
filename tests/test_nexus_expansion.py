import os
import tempfile
import unittest
from pathlib import Path

_IMPORT_DATA = Path(tempfile.gettempdir()) / "nexus-expansion-test-import.json"
os.environ.setdefault("DATA_FILE", str(_IMPORT_DATA))
os.environ.setdefault("BOT_TOKEN", "ci-test-token")
os.environ.setdefault("BOT_OWNER_ID", "123456789")

import bot


class NexusExpansionTests(unittest.TestCase):
    def setUp(self):
        self.original_data = bot.data
        bot.data = {"chats": {}, "bot_groups": {}, "settings": {}}
        self.addCleanup(setattr, bot, "data", self.original_data)

    def test_achievements_are_derived_and_isolated_per_group(self):
        first = bot.chat_data(-1007101)
        first["nexus_member_profiles"]["77"] = {"message_count": 500}
        first["nexus_reputation"]["77"] = {
            "name": "Member", "messages": 500, "points": 100,
        }
        first["nexus_challenges"]["daily"] = {
            f"2026-11-{day:02d}": {
                "participants": {"77": {"name": "Member"}},
            }
            for day in range(1, 6)
        }
        second = bot.chat_data(-1007102)
        second["nexus_member_profiles"]["77"] = {"message_count": 3}

        badges = bot.nexus_achievement_badges(-1007101, 77)
        self.assertIn("💎 عضو مميز", badges)
        self.assertIn("👑 أسطورة السمعة", badges)
        self.assertIn("🏆 بطل التحديات المتكرر", badges)
        self.assertEqual(bot.nexus_achievement_badges(-1007102, 77), [])

    def test_achievement_summary_uses_only_the_current_group(self):
        first = bot.chat_data(-1007201)
        first["nexus_reputation"]["88"] = {
            "name": "Member", "messages": 20, "points": 10,
        }
        first["nexus_member_profiles"]["88"] = {"message_count": 20}
        second = bot.chat_data(-1007202)
        second["nexus_reputation"]["88"] = {
            "name": "Member", "messages": 0, "points": 0,
        }
        second["nexus_member_profiles"]["88"] = {"message_count": 0}

        self.assertIn("صاحب سمعة", bot.nexus_achievement_summary(-1007201, 88))
        self.assertNotIn("صاحب سمعة", bot.nexus_achievement_summary(-1007202, 88))

    def test_new_feature_defaults_do_not_overwrite_existing_data(self):
        info = bot.chat_data(-1007301)
        info["nexus_appeals"] = [{"id": 4, "status": "pending"}]
        info["nexus_emergency_mode"] = True

        bot.nexus_feature_defaults(info)

        self.assertEqual(info["nexus_appeals"], [{"id": 4, "status": "pending"}])
        self.assertTrue(info["nexus_emergency_mode"])


if __name__ == "__main__":
    unittest.main()
