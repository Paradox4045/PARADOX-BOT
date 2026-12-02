import unittest
from types import SimpleNamespace

from nexus_capability_audit import (
    build_static_capability_registry,
    evaluate_capability_status,
)


class CapabilityAuditTests(unittest.TestCase):
    def test_registry_distinguishes_api_from_implementation(self):
        rows = {row["id"]: row for row in build_static_capability_registry()}
        self.assertTrue(rows["set_chat_permissions"]["api_supported"])
        self.assertFalse(rows["set_chat_permissions"]["executor_present"])
        self.assertFalse(rows["set_chat_permissions"]["planner_wired"])
        self.assertFalse(rows["slow_mode"]["api_supported"])
        self.assertFalse(rows["slow_mode"]["executor_present"])

    def test_planner_actions_are_not_assumed_to_be_general_tools(self):
        rows = {row["id"]: row for row in build_static_capability_registry()}
        self.assertTrue(rows["mute"]["executor_present"])
        self.assertTrue(rows["mute"]["planner_wired"])
        self.assertFalse(rows["mute"]["tool_wired"])

    def test_internal_emergency_actions_do_not_claim_telegram_api_support(self):
        rows = {row["id"]: row for row in build_static_capability_registry()}
        self.assertFalse(rows["emergency_on"]["api_supported"])
        self.assertFalse(rows["emergency_on"]["api_required"])

    def test_live_rights_required_for_executable_now(self):
        admin = SimpleNamespace(
            status="administrator",
            can_restrict_members=True,
            can_delete_messages=False,
        )
        status = evaluate_capability_status(
            {}, api_supported=True, executor_present=True, planner_wired=True,
            bot_member=admin, required_rights=("can_restrict_members",),
        )
        self.assertTrue(status["executable_now"])
        denied = evaluate_capability_status(
            {}, api_supported=True, executor_present=True, planner_wired=True,
            bot_member=admin, required_rights=("can_delete_messages",),
        )
        self.assertFalse(denied["executable_now"])

    def test_unknown_membership_never_grants_execution(self):
        status = evaluate_capability_status(
            {}, api_supported=True, executor_present=True, planner_wired=True,
            bot_member=None, required_rights=("can_restrict_members",),
        )
        self.assertIsNone(status["live_rights_ok"])
        self.assertFalse(status["executable_now"])

    def test_creator_has_administrator_rights(self):
        creator = SimpleNamespace(status="creator")
        status = evaluate_capability_status(
            {}, api_supported=True, executor_present=True, planner_wired=True,
            bot_member=creator, required_rights=("can_restrict_members", "can_delete_messages"),
        )
        self.assertTrue(status["executable_now"])


if __name__ == "__main__":
    unittest.main()
