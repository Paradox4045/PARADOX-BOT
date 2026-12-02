import unittest
from types import SimpleNamespace

from nexus_references import build_reply_reference, format_reply_reference_for_prompt


class NexusReplyReferenceTests(unittest.TestCase):
    def test_extracts_trusted_reply_metadata(self):
        message = SimpleNamespace(reply_to_message=SimpleNamespace(
            message_id=71,
            from_user=SimpleNamespace(id=12345, full_name="سالم", is_bot=False),
            text="رسالة العضو",
            caption=None,
        ))
        reference = build_reply_reference(message)
        self.assertEqual(reference["message_id"], 71)
        self.assertEqual(reference["sender_id"], 12345)
        self.assertEqual(reference["sender_name"], "سالم")
        self.assertEqual(reference["text"], "رسالة العضو")

    def test_no_reply_returns_empty_reference(self):
        self.assertEqual(build_reply_reference(SimpleNamespace(reply_to_message=None)), {})

    def test_prompt_context_does_not_disclose_numeric_ids(self):
        reference = {
            "message_id": 71, "sender_id": 12345,
            "sender_name": "سالم", "text": "مرحبا",
        }
        prompt = format_reply_reference_for_prompt(reference)
        self.assertIn("سالم", prompt)
        self.assertIn("مرحبا", prompt)
        self.assertNotIn("12345", prompt)
        self.assertNotIn("71", prompt)

    def test_missing_sender_is_not_invented(self):
        message = SimpleNamespace(reply_to_message=SimpleNamespace(
            message_id=72, from_user=None, text="نص",
        ))
        reference = build_reply_reference(message)
        self.assertIsNone(reference["sender_id"])
        self.assertFalse(reference["sender_is_bot"])


if __name__ == "__main__":
    unittest.main()
