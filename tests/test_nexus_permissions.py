import unittest
from types import SimpleNamespace

from nexus_permissions import (
    CHAT_PERMISSION_FIELDS,
    describe_chat_permission_changes,
    merge_chat_permission_values,
    normalize_chat_permission_changes,
    parse_chat_permission_request,
    is_non_action_permission_utterance,
)


class NexusChatPermissionTests(unittest.TestCase):
    def test_only_explicit_boolean_changes_are_accepted(self):
        self.assertEqual(
            normalize_chat_permission_changes({"can_send_photos": False}),
            {"can_send_photos": False},
        )
        for invalid in (None, {}, [], {"can_send_photos": 0},
                        {"can_send_photos": "false"},
                        {"can_send_fake": False}):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    normalize_chat_permission_changes(invalid)

    def test_merge_preserves_every_unspecified_current_permission(self):
        current = SimpleNamespace(**{
            field: (field != "can_send_photos")
            for field in CHAT_PERMISSION_FIELDS
        })
        merged = merge_chat_permission_values(
            current, {"can_send_photos": True, "can_send_videos": False}
        )
        self.assertTrue(merged["can_send_photos"])
        self.assertFalse(merged["can_send_videos"])
        for field in CHAT_PERMISSION_FIELDS:
            if field not in {"can_send_photos", "can_send_videos"}:
                self.assertEqual(merged[field], getattr(current, field))

    def test_missing_current_permissions_fail_closed(self):
        with self.assertRaises(ValueError):
            merge_chat_permission_values(None, {"can_send_photos": False})

    def test_approval_summary_names_exact_changes(self):
        self.assertEqual(
            describe_chat_permission_changes({
                "can_send_photos": False,
                "can_send_messages": True,
            }),
            "الصور: المنع؛ الرسائل النصية: السماح",
        )


    def test_other_messages_label_discloses_combined_telegram_scope(self):
        summary = describe_chat_permission_changes({"can_send_other_messages": False})
        self.assertEqual(
            summary,
            "الملصقات والصور المتحركة والألعاب واستخدام البوتات المضمنة (صلاحية موحّدة): المنع",
        )


    def test_compound_iraqi_request_parses_only_explicit_changes(self):
        self.assertEqual(
            parse_chat_permission_request(
                "نيكسوس، امنع إرسال الملصقات والفيديو، وخلي الصور والرسائل النصية مسموحة مثل ما هي."
            ),
            {"can_send_other_messages": False, "can_send_videos": False},
        )

    def test_compound_allow_and_deny_clauses(self):
        self.assertEqual(
            parse_chat_permission_request(
                "امنع الصور والفيديو، وخلي الرسائل النصية مسموحة."
            ),
            {
                "can_send_photos": False,
                "can_send_videos": False,
                "can_send_messages": True,
            },
        )

    def test_single_permission_request(self):
        self.assertEqual(
            parse_chat_permission_request("امنع الأعضاء من إرسال الصور"),
            {"can_send_photos": False},
        )

    def test_preservation_phrase_does_not_force_allow_or_deny(self):
        self.assertEqual(
            parse_chat_permission_request(
                "امنع الملصقات وخلي الصور مثل ما هي بدون تغيير"
            ),
            {"can_send_other_messages": False},
        )

    def test_missing_direction_fails_closed(self):
        with self.assertRaises(ValueError):
            parse_chat_permission_request("غيّر صلاحية الصور والفيديو")

    def test_contradictory_duplicate_field_fails_closed(self):
        with self.assertRaises(ValueError):
            parse_chat_permission_request(
                "امنع الصور، واسمح بإرسال الصور"
            )

    def test_questions_and_whole_request_negation_are_not_actions(self):
        self.assertIsNone(parse_chat_permission_request("هل أمنع الصور؟"))
        self.assertIsNone(parse_chat_permission_request("لا تمنع الصور"))
        self.assertIsNone(parse_chat_permission_request('قال: "امنع الصور"'))


    def test_arabic_conjunction_waw_is_recognized_and_questions_are_ignored(self):
        self.assertEqual(
            parse_chat_permission_request("امنع الملصقات والفيديو"),
            {"can_send_other_messages": False, "can_send_videos": False},
        )
        self.assertIsNone(
            parse_chat_permission_request("نيكسوس شلون أمنع إرسال الصور")
        )


    def test_keep_phrase_uses_explicit_permission_adjective(self):
        self.assertEqual(
            parse_chat_permission_request("خلي الصور مسموحة"),
            {"can_send_photos": True},
        )
        self.assertEqual(
            parse_chat_permission_request("خلي الصور ممنوعة"),
            {"can_send_photos": False},
        )

    def test_permission_state_statement_is_not_treated_as_a_command(self):
        with self.assertRaises(ValueError):
            parse_chat_permission_request("الصور ممنوعة")


    def test_non_action_permission_text_never_reaches_admin_planner(self):
        self.assertTrue(is_non_action_permission_utterance("شلون أمنع الصور؟"))
        self.assertTrue(is_non_action_permission_utterance("لا تمنع الصور"))
        self.assertTrue(is_non_action_permission_utterance('قال: "امنع الصور"'))
        self.assertFalse(is_non_action_permission_utterance("امنع الصور"))
        self.assertFalse(is_non_action_permission_utterance("مرحبا نيكسوس"))

    def test_unspecified_fields_are_not_returned(self):
        parsed = parse_chat_permission_request("اسمح بإرسال الفيديو")
        self.assertEqual(parsed, {"can_send_videos": True})


if __name__ == "__main__":
    unittest.main()
