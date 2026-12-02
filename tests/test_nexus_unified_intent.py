import unittest

from nexus_cognition import (
    build_unified_intent_prompt,
    normalize_unified_intent_response,
)


def response(*, speech_act, is_action, capability_id, requires_approval,
             arguments=None, confidence=0.95, clarification=""):
    return {
        "intent": {
            "utterance": "طلب اختباري",
            "speech_act": speech_act,
            "is_action_request": is_action,
            "confidence": confidence,
            "uncertainty": [],
        },
        "plan": {
            "steps": [{
                "capability_id": capability_id,
                "arguments": arguments or {},
                "depends_on": [],
            }] if capability_id else [],
            "requires_approval": requires_approval,
            "unresolved": [],
        },
        "clarification": clarification,
    }


class NexusUnifiedIntentContractTests(unittest.TestCase):
    def test_owner_prompt_contains_read_and_admin_registry_entries(self):
        prompt = build_unified_intent_prompt(
            "", "", "يا نيكسوس", include_admin=True
        )
        self.assertIn("group.music.status", prompt)
        self.assertIn("set_chat_permissions", prompt)
        self.assertIn("سجل القدرات المتاحة", prompt)

    def test_non_owner_prompt_never_discloses_admin_capabilities(self):
        prompt = build_unified_intent_prompt(
            "", "", "يا نيكسوس", include_admin=False
        )
        self.assertIn("group.music.status", prompt)
        self.assertNotIn('"capability_id": "ban"', prompt)
        self.assertNotIn('"capability_id": "set_chat_permissions"', prompt)

    def test_owner_prompt_explains_safe_direct_reply_references(self):
        prompt = build_unified_intent_prompt(
            "", "مرجع تيليجرام موثوق: صاحب الرسالة سالم", "كتمه",
            include_admin=True,
        )
        self.assertIn("arguments.target=", prompt)
        self.assertIn("reply_target", prompt)
        self.assertIn("لا تستنتج أي Telegram user_id أو message_id", prompt)
        self.assertIn("تعددت الإحالات المحتملة", prompt)

    def test_question_routes_to_read_only_registry_capability(self):
        result = normalize_unified_intent_response(
            response(
                speech_act="question", is_action=False,
                capability_id="group.music.status", requires_approval=False,
            ),
            include_admin=True,
        )
        self.assertEqual(result["kind"], "read_only")
        self.assertEqual(result["result"]["capability_id"], "group.music.status")

    def test_owner_action_routes_to_admin_approval_payload(self):
        result = normalize_unified_intent_response(
            response(
                speech_act="request", is_action=True,
                capability_id="emergency_on", requires_approval=True,
            ),
            include_admin=True,
        )
        self.assertEqual(result["kind"], "admin")
        self.assertEqual(result["result"]["action"], "emergency_on")

    def test_non_owner_cannot_submit_admin_plan(self):
        with self.assertRaises(ValueError):
            normalize_unified_intent_response(
                response(
                    speech_act="request", is_action=True,
                    capability_id="ban", requires_approval=True,
                    arguments={"target": "عضو"},
                ),
                include_admin=False,
            )

    def test_question_cannot_route_to_admin_capability(self):
        with self.assertRaises(ValueError):
            normalize_unified_intent_response(
                response(
                    speech_act="question", is_action=False,
                    capability_id="ban", requires_approval=True,
                    arguments={"target": "عضو"},
                ),
                include_admin=True,
            )

    def test_low_confidence_question_stays_read_only_and_unresolved(self):
        result = normalize_unified_intent_response(
            response(
                speech_act="question", is_action=False,
                capability_id="group.music.status", requires_approval=False,
                confidence=0.2, clarification="تقصد حالة الأغاني؟",
            ),
            include_admin=True,
        )
        self.assertEqual(result["kind"], "read_only")
        self.assertEqual(result["result"]["capability_id"], "")
        self.assertTrue(result["result"]["clarification"])


if __name__ == "__main__":
    unittest.main()
