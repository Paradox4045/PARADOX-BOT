import unittest

from nexus_owner_approval import decision_for_text, select_pending


class DecisionParsingTests(unittest.TestCase):
    def test_accepts_explicit_approval(self):
        self.assertEqual(decision_for_text("موافق"), "approve")
        self.assertEqual(decision_for_text("موافق."), "approve")

    def test_accepts_explicit_rejection(self):
        self.assertEqual(decision_for_text("أرفض"), "reject")
        self.assertEqual(decision_for_text("ارفض"), "reject")
        self.assertEqual(decision_for_text("رفض"), "reject")

    def test_ignores_unrelated_or_ambiguous_text(self):
        for value in ("نعم", "تمام", "موافق نفّذ", "لا"):
            self.assertIsNone(decision_for_text(value))


class PendingSelectionTests(unittest.TestCase):
    def setUp(self):
        self.pending = {
            "101": {"source_message_id": 101, "proposal_message_id": 201},
            "102": {"source_message_id": 102, "proposal_message_id": 202},
        }

    def test_single_pending_can_be_decided_without_reply(self):
        selected = select_pending({"101": self.pending["101"]})
        self.assertEqual(selected[0], "101")

    def test_multiple_pending_require_reply_to_matching_request(self):
        self.assertIsNone(select_pending(self.pending))
        selected = select_pending(self.pending, 202)
        self.assertEqual(selected[0], "102")

    def test_unknown_reply_does_not_select_any_request(self):
        self.assertIsNone(select_pending(self.pending, 999))


if __name__ == "__main__":
    unittest.main()
