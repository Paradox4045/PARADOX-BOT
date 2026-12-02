import unittest
from types import SimpleNamespace

from nexus_references import build_group_context_window, format_group_context_window


class NexusThreadedContextWindowTests(unittest.TestCase):
    def test_follows_reply_chain_beyond_recent_window(self):
        history = [
            {"message_id": 10, "name": "سالم", "text": "الرسالة الأصلية"},
            {"message_id": 11, "reply_to_message_id": 10, "name": "حيدر", "text": "رد على الأصل"},
            {"message_id": 12, "name": "علي", "text": "رسالة حديثة"},
            {"message_id": 13, "name": "نور", "text": "رسالة أحدث"},
        ]
        current = SimpleNamespace(reply_to_message=SimpleNamespace(
            message_id=11,
            from_user=SimpleNamespace(full_name="حيدر"),
            text="رد على الأصل",
            caption=None,
        ))
        window = build_group_context_window(history, current, max_items=1, max_reply_depth=4)
        texts = [item["text"] for item in window]
        self.assertIn("الرسالة الأصلية", texts)
        self.assertNotIn("رد على الأصل", texts)
        self.assertIn("رسالة أحدث", texts)

    def test_missing_direct_reply_is_included_without_inventing_ancestry(self):
        current = SimpleNamespace(reply_to_message=SimpleNamespace(
            message_id=999,
            from_user=SimpleNamespace(full_name="سالم"),
            text="النص المشار إليه",
            caption=None,
        ))
        window = build_group_context_window([], current)
        self.assertEqual(window, [{"name": "سالم", "text": "النص المشار إليه"}])

    def test_context_window_uses_recent_messages_when_no_reply(self):
        history = [
            {"message_id": i, "name": f"عضو{i}", "text": f"رسالة{i}"}
            for i in range(10)
        ]
        window = build_group_context_window(history, SimpleNamespace(reply_to_message=None), max_items=3)
        self.assertEqual([item["text"] for item in window], ["رسالة7", "رسالة8", "رسالة9"])

    def test_provider_format_omits_telegram_identifiers(self):
        history = [{
            "message_id": 77, "reply_to_message_id": 55,
            "name": "سالم", "text": "هذا الكلام",
        }]
        window = build_group_context_window(history, SimpleNamespace(reply_to_message=None))
        rendered = format_group_context_window(window)
        self.assertIn("سالم: هذا الكلام", rendered)
        self.assertNotIn("77", rendered)
        self.assertNotIn("55", rendered)

    def test_reply_cycles_terminate_safely(self):
        history = [
            {"message_id": 1, "reply_to_message_id": 2, "name": "A", "text": "one"},
            {"message_id": 2, "reply_to_message_id": 1, "name": "B", "text": "two"},
        ]
        current = SimpleNamespace(reply_to_message=SimpleNamespace(
            message_id=1, from_user=None, text="one",
        ))
        window = build_group_context_window(history, current, max_items=1, max_reply_depth=10)
        self.assertLessEqual(len(window), 2)


if __name__ == "__main__":
    unittest.main()
