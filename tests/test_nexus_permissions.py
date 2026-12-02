import unittest
from types import SimpleNamespace

from nexus_permissions import (
    CHAT_PERMISSION_FIELDS,
    describe_chat_permission_changes,
    merge_chat_permission_values,
    normalize_chat_permission_changes,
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


if __name__ == "__main__":
    unittest.main()
