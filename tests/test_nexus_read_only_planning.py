import unittest

from nexus_cognition import (
    build_read_only_intent_prompt,
    normalize_read_only_plan_response,
    planner_capabilities,
)
from nexus_tools import dispatch_read_only_tool_by_id


def read_response(capability_id="group.music.status", speech_act="question",
                  is_action=False, confidence=0.95, steps=None,
                  requires_approval=False, clarification=""):
    return {
        "intent": {
            "utterance": "استفسار اختباري",
            "speech_act": speech_act,
            "is_action_request": is_action,
            "confidence": confidence,
            "uncertainty": [],
        },
        "plan": {
            "steps": steps if steps is not None else [{
                "capability_id": capability_id, "arguments": {},
            }],
            "requires_approval": requires_approval,
            "unresolved": [],
        },
        "clarification": clarification,
    }


class NexusReadOnlyPlanningTests(unittest.TestCase):
    def test_read_only_capabilities_are_in_planner_registry(self):
        ids = {item.capability_id for item in planner_capabilities(category="read_only")}
        self.assertIn("group.music.status", ids)
        self.assertIn("group.protection.status", ids)
        self.assertIn("group.interaction.status", ids)

    def test_protection_status_is_included_in_read_only_prompt(self):
        prompt = build_read_only_intent_prompt("", "", "الحماية شغالة؟")
        self.assertIn("group.protection.status", prompt)
        self.assertNotIn('"capability_id": "ban"', prompt)

    def test_interaction_status_is_included_in_read_only_prompt(self):
        prompt = build_read_only_intent_prompt("", "", "الترحيب شغال؟")
        self.assertIn("group.interaction.status", prompt)
        self.assertNotIn('"capability_id": "ban"', prompt)

    def test_prompt_contains_only_read_only_capabilities(self):
        prompt = build_read_only_intent_prompt("", "", "هل الأغاني شغالة؟")
        self.assertIn("group.music.status", prompt)
        self.assertIn("is_action_request=false", prompt)
        self.assertNotIn('"capability_id": "ban"', prompt)
        self.assertIn("لا تقترح حظراً أو كتماً", prompt)
        self.assertIn("بيانات غير موثوقة", prompt)

    def test_question_resolves_to_registered_read_only_capability(self):
        result = normalize_read_only_plan_response(read_response())
        self.assertEqual(result["capability_id"], "group.music.status")
        self.assertFalse(result["clarification"])

    def test_admin_action_is_never_accepted_by_read_only_planner(self):
        output = read_response(
            capability_id="ban", requires_approval=True,
            steps=[{"capability_id": "ban", "arguments": {"target": "عضو"}}],
        )
        with self.assertRaises(ValueError):
            normalize_read_only_plan_response(output)

    def test_action_request_is_not_accepted_in_read_only_route(self):
        result = normalize_read_only_plan_response(
            read_response(speech_act="request", is_action=True)
        )
        self.assertEqual(result["capability_id"], "")

    def test_low_confidence_returns_clarification_without_dispatch(self):
        result = normalize_read_only_plan_response(
            read_response(confidence=0.2, clarification="تقصد إعداد الأغاني؟")
        )
        self.assertEqual(result["capability_id"], "")
        self.assertEqual(result["clarification"], "تقصد إعداد الأغاني؟")

    def test_multiple_read_only_steps_fail_closed(self):
        result = normalize_read_only_plan_response(read_response(steps=[
            {"capability_id": "group.music.status", "arguments": {}},
            {"capability_id": "group.music.status", "arguments": {}},
        ]))
        self.assertEqual(result["capability_id"], "")
        self.assertTrue(result["clarification"])

    def test_dispatch_uses_exact_capability_id_and_authoritative_settings(self):
        result = dispatch_read_only_tool_by_id(
            "group.music.status", group_id=-100123,
            group_settings={"youtube_enabled": False},
        )
        self.assertIsNotNone(result)
        self.assertEqual(result.tool, "group.music.status")
        self.assertIn("متوقف", result.reply)

    def test_protection_status_dispatch_reads_real_group_flags(self):
        result = dispatch_read_only_tool_by_id(
            "group.protection.status", group_id=-100123,
            group_settings={"protection_enabled": True, "locks": {"spam": False}},
        )
        self.assertIsNotNone(result)
        self.assertEqual(result.tool, "group.protection.status")
        self.assertIn("منع الإغراق والتكرار", result.reply)
        self.assertIn("🔴 متوقف", result.reply)

    def test_interaction_status_dispatch_reads_real_group_flags(self):
        result = dispatch_read_only_tool_by_id(
            "group.interaction.status", group_id=-100123,
            group_settings={"welcome": False, "nexus_enabled": True},
        )
        self.assertIsNotNone(result)
        self.assertEqual(result.tool, "group.interaction.status")
        self.assertIn("الترحيب بالأعضاء", result.reply)
        self.assertIn("🔴 متوقف", result.reply)

    def test_admin_capability_cannot_be_dispatched_as_read_only(self):
        result = dispatch_read_only_tool_by_id(
            "ban", group_id=-100123, group_settings={},
        )
        self.assertIsNone(result)

    def test_group_scoped_tool_is_unavailable_in_private_chat(self):
        result = dispatch_read_only_tool_by_id(
            "group.music.status", group_id=123456,
            group_settings={"youtube_enabled": True},
        )
        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
