import unittest
from types import SimpleNamespace

from nexus_capability_audit import (
    build_static_capability_registry,
    evaluate_capability_status,
    build_live_capability_report,
)


class CapabilityAuditTests(unittest.TestCase):
    def test_registry_metadata_is_canonical_and_tool_wiring_is_distinct(self):
        rows = {row["id"]: row for row in build_static_capability_registry()}
        self.assertEqual(rows["mute"]["api_method"], "restrictChatMember")
        self.assertEqual(rows["mute"]["required_rights"], ["can_restrict_members"])
        self.assertTrue(rows["group.music.status"]["tool_wired"])
        self.assertTrue(rows["group.music.status"]["planner_wired"])
        self.assertTrue(rows["group.protection.status"]["tool_wired"])
        self.assertTrue(rows["group.protection.status"]["planner_wired"])
        self.assertTrue(rows["group.interaction.status"]["tool_wired"])
        self.assertTrue(rows["group.interaction.status"]["planner_wired"])

    def test_registry_distinguishes_api_from_implementation(self):
        rows = {row["id"]: row for row in build_static_capability_registry()}
        self.assertTrue(rows["set_chat_permissions"]["api_supported"])
        self.assertTrue(rows["set_chat_permissions"]["executor_present"])
        self.assertTrue(rows["set_chat_permissions"]["planner_wired"])
        self.assertTrue(rows["set_chat_permissions"]["tool_wired"])
        self.assertEqual(
            rows["set_chat_permissions"]["required_rights"],
            ["can_restrict_members"],
        )
        self.assertFalse(rows["slow_mode"]["api_supported"])
        self.assertFalse(rows["slow_mode"]["executor_present"])

    def test_existing_admin_actions_are_registered_as_approval_gated_tools(self):
        rows = {row["id"]: row for row in build_static_capability_registry()}
        expected = {"mute", "unmute", "ban", "delete_last", "emergency_on", "emergency_off", "set_chat_permissions"}
        for action in expected:
            self.assertTrue(rows[action]["executor_present"])
            self.assertTrue(rows[action]["planner_wired"])
            self.assertTrue(rows[action]["tool_wired"])
            self.assertTrue(rows[action]["approval_required"])
            self.assertEqual(rows[action]["tool_name"], f"group.admin.{action}")
        self.assertFalse(rows["slow_mode"]["tool_wired"])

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


class LiveCapabilityAuditTests(unittest.IsolatedAsyncioTestCase):
    async def test_live_report_only_reads_membership(self):
        class FakeBot:
            def __init__(self):
                self.calls = []

            async def get_me(self):
                self.calls.append("get_me")
                return SimpleNamespace(id=123)

            async def get_chat_member(self, *, chat_id, user_id):
                self.calls.append(("get_chat_member", chat_id, user_id))
                return SimpleNamespace(
                    status="administrator",
                    can_restrict_members=True,
                    can_delete_messages=False,
                    can_pin_messages=True,
                    can_change_info=False,
                    can_invite_users=True,
                    can_promote_members=False,
                )

        bot = FakeBot()
        report = await build_live_capability_report(bot, -100123)
        self.assertTrue(report["read_only"])
        self.assertEqual(bot.calls, ["get_me", ("get_chat_member", -100123, 123)])
        self.assertTrue(report["rights"]["can_restrict_members"]["enabled"])
        self.assertFalse(report["rights"]["can_delete_messages"]["enabled"])
        live_rows = {row["id"]: row for row in report["capabilities"]}
        tool_status = live_rows["group.music.status"]["status"]
        self.assertTrue(tool_status["tool_wired"])
        self.assertTrue(tool_status["planner_wired"])
        self.assertTrue(tool_status["executable_now"])


if __name__ == "__main__":
    unittest.main()
