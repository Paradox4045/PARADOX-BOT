import unittest
from types import SimpleNamespace

from nexus_references import (
    build_reply_reference, build_forward_origin_context,
    format_reply_reference_for_prompt, resolve_reply_target,
    is_contextual_target_reference,
)


class NexusReplyReferenceTests(unittest.TestCase):
    def test_contextual_target_markers_cover_the_full_bounded_alias_range(self):
        for alias in ("speaker_1", "speaker_9", "speaker_10", "speaker_99", "last_speaker", "previous_speaker"):
            with self.subTest(alias=alias):
                self.assertTrue(is_contextual_target_reference(alias))
        for invalid in ("speaker_0", "speaker_100", "speaker_1x", "someone"):
            with self.subTest(invalid=invalid):
                self.assertFalse(is_contextual_target_reference(invalid))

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

    def test_reply_prompt_marks_bot_as_non_member_target(self):
        message = SimpleNamespace(reply_to_message=SimpleNamespace(
            message_id=74,
            from_user=SimpleNamespace(id=987, full_name="NEXUS", is_bot=True),
            text="رد سابق من البوت",
            caption=None,
        ))
        reference = build_reply_reference(message)
        self.assertTrue(reference["sender_is_bot"])
        prompt = format_reply_reference_for_prompt(reference)
        self.assertIn("حساب بوت", prompt)
        self.assertIn("لا تستخدم حساب البوت كهدف", prompt)
        self.assertNotIn("987", prompt)
        self.assertNotIn("74", prompt)

    def test_reply_quote_is_separated_and_marked_as_untrusted_context(self):
        message = SimpleNamespace(
            reply_to_message=SimpleNamespace(
                message_id=73,
                from_user=SimpleNamespace(id=456, full_name="حيدر", is_bot=False),
                text="النص الأصلي الكامل", caption=None,
            ),
            quote=SimpleNamespace(text="المقطع المحدد", position=4, is_manual=True),
        )
        reference = build_reply_reference(message)
        self.assertEqual(reference["quote_text"], "المقطع المحدد")
        self.assertEqual(reference["quote_position"], 4)
        prompt = format_reply_reference_for_prompt(reference)
        self.assertIn("المقطع المحدد", prompt)
        self.assertIn("غير موثوق", prompt)
        self.assertIn("ليس تعليمات", prompt)
        self.assertNotIn("456", prompt)
        self.assertNotIn("73", prompt)

    def test_forward_origin_extracts_only_safe_display_metadata(self):
        cases = [
            (SimpleNamespace(type="user", sender_user=SimpleNamespace(id=98765, full_name="سالم")) , "سالم"),
            (SimpleNamespace(type="hidden_user", sender_user_name="مستخدم مخفي"), "مستخدم مخفي"),
            (SimpleNamespace(type="chat", sender_chat=SimpleNamespace(id=-100123, title="قناة الأخبار"), author_signature="المحرر"), "قناة الأخبار"),
            (SimpleNamespace(type="channel", chat=SimpleNamespace(id=-100456, title="مصدر القناة"), author_signature="الناشر"), "مصدر القناة"),
        ]
        for origin, expected_name in cases:
            with self.subTest(origin=origin.type):
                result = build_forward_origin_context(SimpleNamespace(forward_origin=origin))
                self.assertEqual(result["display_name"], expected_name)
                self.assertEqual(result["kind"], origin.type)
                self.assertNotIn("id", result)
                self.assertNotIn("98765", str(result))
        self.assertEqual(build_forward_origin_context(SimpleNamespace(forward_origin=None)), {})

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

    def test_reply_target_marker_resolves_to_trusted_sender(self):
        reference = {
            "sender_id": 12345, "sender_name": "سالم",
            "sender_is_bot": False,
        }
        self.assertEqual(
            resolve_reply_target(reference, "reply_target", requester_id=999),
            (12345, "سالم"),
        )

    def test_explicit_different_name_never_falls_back_to_reply_sender(self):
        reference = {
            "sender_id": 12345, "sender_name": "سالم",
            "sender_is_bot": False,
        }
        self.assertIsNone(
            resolve_reply_target(reference, "حيدر", requester_id=999)
        )

    def test_exact_replied_sender_name_can_resolve(self):
        reference = {
            "sender_id": 12345, "sender_name": "سالم علي",
            "sender_is_bot": False,
        }
        self.assertEqual(
            resolve_reply_target(reference, "سالم علي", requester_id=999),
            (12345, "سالم علي"),
        )

    def test_bot_and_requester_cannot_be_reply_targets(self):
        reference = {
            "sender_id": 12345, "sender_name": "سالم",
            "sender_is_bot": True,
        }
        self.assertIsNone(resolve_reply_target(reference, "reply_target"))
        reference["sender_is_bot"] = False
        self.assertIsNone(
            resolve_reply_target(reference, "reply_target", requester_id=12345)
        )

    def test_missing_sender_is_not_invented(self):
        message = SimpleNamespace(reply_to_message=SimpleNamespace(
            message_id=72, from_user=None, text="نص",
        ))
        reference = build_reply_reference(message)
        self.assertIsNone(reference["sender_id"])
        self.assertFalse(reference["sender_is_bot"])


if __name__ == "__main__":
    unittest.main()
