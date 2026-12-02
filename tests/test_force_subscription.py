import unittest
from types import SimpleNamespace

from force_subscription import is_channel_member


class ForcedSubscriptionMembershipTests(unittest.TestCase):
    def test_active_member_statuses_are_accepted(self):
        for status in ("creator", "administrator", "member"):
            with self.subTest(status=status):
                self.assertTrue(is_channel_member(SimpleNamespace(status=status)))

    def test_restricted_member_is_accepted_only_when_still_a_member(self):
        self.assertTrue(is_channel_member(SimpleNamespace(
            status="restricted", is_member=True
        )))
        self.assertFalse(is_channel_member(SimpleNamespace(
            status="restricted", is_member=False
        )))

    def test_left_and_banned_users_are_rejected(self):
        for status in ("left", "kicked"):
            with self.subTest(status=status):
                self.assertFalse(is_channel_member(SimpleNamespace(status=status)))

    def test_unknown_or_missing_status_is_rejected(self):
        self.assertFalse(is_channel_member(SimpleNamespace(status="unknown")))
        self.assertFalse(is_channel_member(SimpleNamespace()))


if __name__ == "__main__":
    unittest.main()
