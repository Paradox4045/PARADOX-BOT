import unittest

from nexus_tools import dispatch_read_only_tool, normalize_tool_text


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


if __name__ == "__main__":
    unittest.main()
