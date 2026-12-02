import unittest
from types import SimpleNamespace

from nexus_references import (
    build_group_context_window, format_group_context_window, resolve_contextual_target,
    resolve_contextual_message,
)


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
        self.assertIn("رد على الأصل", texts)
        direct = next(item for item in window if item.get("relation") == "direct_reply")
        self.assertEqual(direct["text"], "رد على الأصل")
        self.assertIn("رسالة أحدث", texts)

    def test_missing_direct_reply_is_included_without_inventing_ancestry(self):
        current = SimpleNamespace(reply_to_message=SimpleNamespace(
            message_id=999,
            from_user=SimpleNamespace(full_name="سالم"),
            text="النص المشار إليه",
            caption=None,
        ))
        window = build_group_context_window([], current)
        self.assertEqual(window, [{"name": "سالم", "text": "النص المشار إليه", "relation": "direct_reply"}])

    def test_direct_reply_outside_recent_window_is_kept_and_gets_speaker_alias(self):
        history = [
            {"message_id": i, "user_id": str(100 + i), "name": f"عضو{i}", "text": f"رسالة{i}"}
            for i in range(1, 11)
        ]
        history[1]["reply_to_message_id"] = 1
        current = SimpleNamespace(reply_to_message=SimpleNamespace(
            message_id=2, from_user=SimpleNamespace(id=102, full_name="عضو2"),
            text="رسالة2", caption=None,
        ))
        window = build_group_context_window(
            history, current, max_items=1, max_reply_depth=3, include_identity=True,
        )
        direct = next(item for item in window if item.get("relation") == "direct_reply")
        self.assertEqual(direct["message_id"], 2)
        self.assertEqual(direct["speaker_ref"], "speaker_2")
        self.assertEqual(resolve_contextual_target(window, "speaker_2"), (102, "عضو2"))
        rendered = format_group_context_window(window)
        self.assertIn("[الرسالة المشار إليها مباشرة]", rendered)
        self.assertNotIn("102", rendered)


    def test_message_reference_resolves_exact_reply_and_previous_message_separately(self):
        history = [
            {"message_id": 10, "user_id": "100", "name": "سالم", "text": "الرسالة السابقة"},
            {"message_id": 11, "reply_to_message_id": 10, "user_id": "200", "name": "حيدر", "text": "الرسالة المشار إليها"},
            {"message_id": 12, "user_id": "300", "name": "علي", "text": "رسالة أحدث"},
        ]
        current = SimpleNamespace(reply_to_message=SimpleNamespace(
            message_id=11, from_user=SimpleNamespace(id=200, full_name="حيدر"),
            text="الرسالة المشار إليها", caption=None,
        ))
        window = build_group_context_window(
            history, current, max_items=1, include_identity=True,
        )
        reply_message = resolve_contextual_message(window, "reply_message")
        previous_message = resolve_contextual_message(window, "previous_message")
        self.assertEqual(reply_message["message_id"], 11)
        self.assertEqual(reply_message["user_id"], 200)
        self.assertEqual(previous_message["message_id"], 10)
        self.assertEqual(previous_message["user_id"], 100)
        self.assertIsNone(resolve_contextual_message(window, "speaker_1"))

    def test_previous_message_reference_fails_closed_without_direct_reply(self):
        window = build_group_context_window(
            [{"message_id": 1, "user_id": "100", "name": "سالم", "text": "مرحبا"}],
            SimpleNamespace(reply_to_message=None), include_identity=True,
        )
        self.assertIsNone(resolve_contextual_message(window, "previous_message"))

    def test_previous_message_reference_rejects_self_referential_reply_data(self):
        window = [{
            "message_id": 5,
            "reply_to_message_id": 5,
            "user_id": "100",
            "name": "سالم",
            "text": "رسالة ذاتية المرجع",
            "relation": "direct_reply",
        }]
        self.assertIsNone(resolve_contextual_message(window, "previous_message"))

    def test_message_reference_rejects_multiple_direct_reply_records(self):
        window = [
            {"message_id": 5, "user_id": "100", "name": "سالم",
             "text": "الأولى", "relation": "direct_reply"},
            {"message_id": 6, "user_id": "200", "name": "حيدر",
             "text": "الثانية", "relation": "direct_reply"},
        ]
        self.assertIsNone(resolve_contextual_message(window, "reply_message"))
        self.assertIsNone(resolve_contextual_message(window, "previous_message"))

    def test_replied_bot_is_context_only_and_never_gets_member_alias(self):
        current = SimpleNamespace(reply_to_message=SimpleNamespace(
            message_id=999,
            from_user=SimpleNamespace(id=777, full_name="NEXUS", is_bot=True),
            text="هذا رد سابق من نيكسوس",
            caption=None,
        ))
        window = build_group_context_window(
            [], current, include_identity=True,
        )
        self.assertTrue(window[0]["is_bot"])
        self.assertIsNone(window[0]["user_id"])
        self.assertEqual(window[0]["speaker_ref"], "")
        self.assertIsNone(resolve_contextual_target(window, "speaker_1"))
        self.assertIsNone(resolve_contextual_target(window, "last_speaker"))
        rendered = format_group_context_window(window)
        self.assertIn("[رسالة من حساب بوت]", rendered)
        self.assertNotIn("777", rendered)

    def test_bot_history_does_not_shift_human_speaker_aliases(self):
        history = [
            {"message_id": 1, "user_id": "777", "is_bot": True,
             "name": "NEXUS", "text": "رد البوت"},
            {"message_id": 2, "user_id": "100", "name": "سالم",
             "text": "رسالة العضو"},
        ]
        window = build_group_context_window(
            history, SimpleNamespace(reply_to_message=None),
            include_identity=True,
        )
        self.assertEqual(window[0]["speaker_ref"], "")
        self.assertIsNone(window[0]["user_id"])
        self.assertEqual(window[1]["speaker_ref"], "speaker_1")
        self.assertEqual(resolve_contextual_target(window, "speaker_1"), (100, "سالم"))
        self.assertNotIn("speaker_2", format_group_context_window(window))

    def test_recency_references_fail_closed_when_latest_context_message_is_a_bot(self):
        history = [
            {"message_id": 1, "user_id": "100", "name": "سالم",
             "text": "رسالة سالم"},
            {"message_id": 2, "user_id": "200", "name": "حيدر",
             "text": "رسالة حيدر"},
            {"message_id": 3, "user_id": "777", "is_bot": True,
             "name": "NEXUS", "text": "رد البوت"},
        ]
        window = build_group_context_window(
            history, SimpleNamespace(reply_to_message=None),
            include_identity=True,
        )
        self.assertIsNone(resolve_contextual_target(window, "last_speaker"))
        self.assertIsNone(resolve_contextual_target(window, "previous_speaker"))
        self.assertEqual(resolve_contextual_target(window, "speaker_1"), (100, "سالم"))
        self.assertEqual(resolve_contextual_target(window, "speaker_2"), (200, "حيدر"))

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

    def test_reply_chain_provenance_is_rendered_with_local_aliases_only(self):
        history = [
            {"message_id": 10, "user_id": "100", "name": "سالم", "text": "الأصل"},
            {"message_id": 11, "reply_to_message_id": 10, "user_id": "200", "name": "حيدر", "text": "هذا ردي"},
        ]
        current = SimpleNamespace(reply_to_message=SimpleNamespace(
            message_id=11, from_user=SimpleNamespace(id=200, full_name="حيدر"),
            text="هذا ردي", caption=None,
        ))
        window = build_group_context_window(history, current, max_items=1, include_identity=True)
        rendered = format_group_context_window(window)
        self.assertIn("[speaker_1]", rendered)
        self.assertIn("[speaker_2]", rendered)
        self.assertIn("[رد على speaker_1]", rendered)
        self.assertIn("[سياق أقدم مرتبط بسلسلة رد]", rendered)
        self.assertNotIn("100", rendered)
        self.assertNotIn("200", rendered)
        self.assertNotIn("message_id", rendered)

    def test_forwarded_source_is_not_confused_with_group_sender_identity(self):
        history = [{
            "message_id": 20, "user_id": "300", "name": "الناقل",
            "text": "نص مُعاد توجيهه",
            "forward_origin": {"kind": "user", "display_name": "المؤلف الأصلي", "author_signature": ""},
        }]
        window = build_group_context_window(
            history, SimpleNamespace(reply_to_message=None), include_identity=True,
        )
        rendered = format_group_context_window(window)
        self.assertIn("[speaker_1]", rendered)
        self.assertIn("المؤلف الأصلي", rendered)
        self.assertIn("المصدر ليس عضواً موثوقاً في المجموعة", rendered)
        self.assertEqual(resolve_contextual_target(window, "speaker_1"), (300, "الناقل"))
        self.assertNotIn("300", rendered)

    def test_speaker_aliases_follow_first_distinct_appearance_and_resolve_repeated_speaker(self):
        history = [
            {"message_id": 1, "user_id": "100", "name": "سالم", "text": "الأول"},
            {"message_id": 2, "user_id": "200", "name": "حيدر", "text": "الثاني"},
            {"message_id": 3, "user_id": "100", "name": "سالم", "text": "رجع الأول"},
        ]
        window = build_group_context_window(
            history, SimpleNamespace(reply_to_message=None),
            max_items=8, include_identity=True,
        )
        self.assertEqual([item["speaker_ref"] for item in window],
                         ["speaker_1", "speaker_2", "speaker_1"])
        self.assertEqual(resolve_contextual_target(window, "speaker_1"), (100, "سالم"))
        self.assertEqual(resolve_contextual_target(window, "speaker_2"), (200, "حيدر"))

    def test_speaker_aliases_support_all_participants_in_extended_reply_window(self):
        history = [
            {"message_id": i, "user_id": str(1000 + i), "name": f"عضو{i}", "text": f"رسالة{i}"}
            for i in range(1, 10)
        ]
        window = build_group_context_window(
            history, SimpleNamespace(reply_to_message=None),
            max_items=12, include_identity=True,
        )
        self.assertEqual(window[-1]["speaker_ref"], "speaker_9")
        self.assertEqual(resolve_contextual_target(window, "speaker_9"), (1009, "عضو9"))
        self.assertIn("[speaker_9]", format_group_context_window(window))

    def test_unknown_and_self_speakers_cannot_be_resolved(self):
        window = build_group_context_window(
            [{"message_id": 1, "name": "مجهول", "text": "بدون هوية"}],
            SimpleNamespace(reply_to_message=None), include_identity=True,
        )
        self.assertIsNone(resolve_contextual_target(window, "speaker_1"))
        history = [{"message_id": 1, "user_id": "100", "name": "أنا", "text": "كلام"}]
        window = build_group_context_window(
            history, SimpleNamespace(reply_to_message=None), include_identity=True,
        )
        self.assertIsNone(resolve_contextual_target(window, "speaker_1", requester_id=100))

    def test_aliases_are_rendered_without_telegram_ids(self):
        window = build_group_context_window(
            [{"message_id": 1, "user_id": "987654", "name": "سالم", "text": "مرحبا"}],
            SimpleNamespace(reply_to_message=None), include_identity=True,
        )
        rendered = format_group_context_window(window)
        self.assertIn("[speaker_1]", rendered)
        self.assertNotIn("987654", rendered)
        self.assertNotIn("message_id", rendered)

    def test_last_and_previous_distinct_speakers_resolve_by_recency(self):
        history = [
            {"message_id": 1, "user_id": "100", "name": "سالم", "text": "مرحبا"},
            {"message_id": 2, "user_id": "200", "name": "حيدر", "text": "أهلا"},
            {"message_id": 3, "user_id": "200", "name": "حيدر", "text": "بعدني هنا"},
        ]
        window = build_group_context_window(
            history, SimpleNamespace(reply_to_message=None),
            include_identity=True,
        )
        self.assertEqual(resolve_contextual_target(window, "last_speaker"), (200, "حيدر"))
        self.assertEqual(resolve_contextual_target(window, "previous_speaker"), (100, "سالم"))

    def test_previous_speaker_is_unresolved_without_two_distinct_people(self):
        history = [{"message_id": 1, "user_id": "100", "name": "سالم", "text": "مرحبا"}]
        window = build_group_context_window(
            history, SimpleNamespace(reply_to_message=None), include_identity=True,
        )
        self.assertIsNone(resolve_contextual_target(window, "previous_speaker"))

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
