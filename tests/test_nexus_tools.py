import unittest

from nexus_tools import (
    dispatch_read_only_tool,
    normalize_tool_text,
    registered_admin_action_tool_specs,
    get_admin_action_tool,
)
from nexus_brain import allowed_admin_actions


class NexusToolEngineTests(unittest.TestCase):
    def test_normalizes_arabic_variants(self):
        self.assertEqual(
            normalize_tool_text("شوف الأغاني شغّالة؟"),
            "شوف الاغاني شغالة؟",
        )

    def test_natural_language_music_status_reads_current_group_setting(self):
        result = dispatch_read_only_tool(
            "شوف الاغاني شغاله؟",
            group_id=-100123,
            group_settings={"youtube_enabled": True},
        )
        self.assertIsNotNone(result)
        self.assertEqual(result.tool, "group.music.status")
        self.assertIn("مفعّل", result.reply)

    def test_music_status_reports_disabled_state(self):
        result = dispatch_read_only_tool(
            "هل الأغاني شغالة؟",
            group_id=-100123,
            group_settings={"youtube_enabled": False},
        )
        self.assertIsNotNone(result)
        self.assertIn("متوقف", result.reply)

    def test_legacy_default_is_enabled(self):
        result = dispatch_read_only_tool(
            "شوف الأغاني شغالة",
            group_id=-100123,
            group_settings={},
        )
        self.assertIsNotNone(result)
        self.assertIn("مفعّل", result.reply)

    def test_protection_status_reads_authoritative_group_flags(self):
        result = dispatch_read_only_tool(
            "الحماية والسبام والروابط شغالة؟",
            group_id=-100123,
            group_settings={
                "protection_enabled": True,
                "bad_words_enabled": False,
                "bot_join_monitor": True,
                "raid_protection_enabled": False,
                "locks": {"spam": True, "links": False},
            },
        )
        self.assertIsNotNone(result)
        self.assertEqual(result.tool, "group.protection.status")
        self.assertIn("حماية الكلمات المسيئة", result.reply)
        self.assertIn("🔴 متوقف", result.reply)
        self.assertIn("منع الإغراق والتكرار", result.reply)

    def test_protection_status_warns_when_master_protection_is_off(self):
        result = dispatch_read_only_tool(
            "الحماية شغالة؟",
            group_id=-100123,
            group_settings={"protection_enabled": False},
        )
        self.assertIsNotNone(result)
        self.assertIn("الحماية العامة", result.reply)
        self.assertIn("الحماية العامة متوقفة", result.reply)

    def test_interaction_status_reads_authoritative_feature_flags(self):
        result = dispatch_read_only_tool(
            "الترحيب وذكاء نيكسوس شغال؟",
            group_id=-100123,
            group_settings={
                "welcome": True,
                "nexus_enabled": False,
                "nexus_ai_enabled": True,
                "nexus_social_enabled": False,
            },
        )
        self.assertIsNotNone(result)
        self.assertEqual(result.tool, "group.interaction.status")
        self.assertIn("الترحيب بالأعضاء", result.reply)
        self.assertIn("نيكسوس متوقف بالكامل", result.reply)
        self.assertIn("التفاعل الاجتماعي لنيكسوس", result.reply)

    def test_group_tool_does_not_run_in_private_chat(self):
        result = dispatch_read_only_tool(
            "شوف الأغاني شغالة",
            group_id=123456,
            group_settings={"youtube_enabled": True},
        )
        self.assertIsNone(result)

    def test_unrelated_music_request_is_not_misclassified(self):
        result = dispatch_read_only_tool(
            "شغل أغنية هادئة",
            group_id=-100123,
            group_settings={"youtube_enabled": True},
        )
        self.assertIsNone(result)

    def test_all_existing_admin_actions_have_registered_tool_adapters(self):
        specs = {item.action: item for item in registered_admin_action_tool_specs()}
        expected = {"mute", "unmute", "ban", "delete_last", "emergency_on", "emergency_off", "set_chat_permissions"}
        self.assertEqual(set(specs), expected)
        self.assertEqual(allowed_admin_actions(), expected)
        self.assertTrue(all(item.approval_required for item in specs.values()))
        self.assertTrue(all(item.name == f"group.admin.{item.action}" for item in specs.values()))

    def test_admin_tool_adapter_is_a_gate_not_an_executor(self):
        tool = get_admin_action_tool("ban")
        self.assertIsNotNone(tool)
        self.assertEqual(tool.risk, "high")
        self.assertTrue(tool.requires_target)
        self.assertTrue(tool.approval_required)
        self.assertFalse(hasattr(tool, "execute"))

    def test_group_permission_tool_is_high_risk_and_requires_approval(self):
        tool = get_admin_action_tool("set_chat_permissions")
        self.assertIsNotNone(tool)
        self.assertEqual(tool.risk, "high")
        self.assertFalse(tool.requires_target)
        self.assertTrue(tool.approval_required)
        self.assertFalse(hasattr(tool, "execute"))

    def test_unimplemented_slow_mode_has_no_tool(self):
        self.assertIsNone(get_admin_action_tool("slow_mode"))


if __name__ == "__main__":
    unittest.main()
