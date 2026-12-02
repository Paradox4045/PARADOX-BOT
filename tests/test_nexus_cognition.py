import unittest

from nexus_cognition import (
    ActionPlan,
    IntentFrame,
    build_intent_frame_prompt,
    capability_audit_rows,
    capability_specs,
    get_capability,
    planner_capabilities,
    validate_action_plan,
    validate_intent_frame,
)


class NexusCognitionContractTests(unittest.TestCase):
    def test_single_registry_drives_planner_and_audit(self):
        registry = capability_specs()
        admin_ids = {
            spec.capability_id for spec in planner_capabilities(category="admin")
        }
        self.assertEqual(
            admin_ids,
            {
                "mute", "unmute", "ban", "delete_last", "emergency_on",
                "emergency_off", "set_chat_permissions",
            },
        )
        self.assertFalse(get_capability("slow_mode").available_to_planner)
        self.assertEqual(get_capability("group.music.status").category, "read_only")
        audit_ids = {row["id"] for row in capability_audit_rows()}
        self.assertEqual(audit_ids, set(registry))

    def test_intent_frame_accepts_unseen_wording_as_request_data(self):
        frame = validate_intent_frame({
            "utterance": "خلّي المجموعة هادئة وخلي الأعضاء ما يرسلون صور",
            "speech_act": "request",
            "is_action_request": True,
            "goal": "restrict photo sending",
            "entities": {"scope": "current_group"},
            "references": {},
            "constraints": {"can_send_photos": False},
            "requested_outcome": "members cannot send photos",
            "uncertainty": [],
            "confidence": 0.93,
        })
        self.assertIsInstance(frame, IntentFrame)
        self.assertTrue(frame.is_action_request)
        self.assertEqual(frame.constraints["can_send_photos"], False)

    def test_question_cannot_be_marked_as_action_request(self):
        with self.assertRaises(ValueError):
            validate_intent_frame({
                "utterance": "شلون أمنع الصور؟",
                "speech_act": "question",
                "is_action_request": True,
            })

    def test_intent_frame_rejects_invalid_confidence_and_shapes(self):
        with self.assertRaises(ValueError):
            validate_intent_frame({
                "utterance": "نفذ",
                "speech_act": "request",
                "is_action_request": True,
                "confidence": 1.5,
            })
        with self.assertRaises(ValueError):
            validate_intent_frame({
                "utterance": "نفذ",
                "speech_act": "request",
                "is_action_request": True,
                "entities": [],
            })

    def test_plan_accepts_registered_capability_and_prior_dependency(self):
        plan = validate_action_plan({
            "steps": [
                {"capability_id": "emergency_on", "arguments": {}},
                {
                    "capability_id": "set_chat_permissions",
                    "arguments": {"permissions": {"can_send_photos": False}},
                    "depends_on": [0],
                },
            ],
            "summary": "تفعيل الحماية ومنع الصور",
            "requires_approval": True,
        })
        self.assertIsInstance(plan, ActionPlan)
        self.assertEqual(len(plan.steps), 2)
        self.assertEqual(plan.steps[1].depends_on, (0,))
        self.assertTrue(plan.requires_approval)

    def test_plan_rejects_unknown_or_unavailable_capabilities(self):
        for capability_id in ("delete_everything", "slow_mode", "group.music.status"):
            with self.subTest(capability_id=capability_id):
                with self.assertRaises(ValueError):
                    validate_action_plan({
                        "steps": [{"capability_id": capability_id, "arguments": {}}]
                    })

    def test_plan_validates_capability_specific_arguments(self):
        with self.assertRaises(ValueError):
            validate_action_plan({
                "steps": [{"capability_id": "mute", "arguments": {"target": "عضو"}}]
            })
        with self.assertRaises(ValueError):
            validate_action_plan({
                "steps": [{
                    "capability_id": "set_chat_permissions",
                    "arguments": {"permissions": {"can_send_unknown": False}},
                }]
            })
        with self.assertRaises(ValueError):
            validate_action_plan({
                "steps": [{
                    "capability_id": "set_chat_permissions",
                    "arguments": {"permissions": {"can_send_photos": "false"}},
                }]
            })

    def test_plan_rejects_forward_dependencies_and_non_boolean_approval(self):
        with self.assertRaises(ValueError):
            validate_action_plan({
                "steps": [
                    {"capability_id": "emergency_on", "arguments": {}, "depends_on": [1]},
                    {"capability_id": "emergency_off", "arguments": {}},
                ]
            })
        with self.assertRaises(ValueError):
            validate_action_plan({
                "steps": [{"capability_id": "ban", "arguments": {}}],
                "requires_approval": "no",
            })

    def test_general_intent_prompt_is_capability_independent(self):
        prompt = build_intent_frame_prompt(
            "عضو: صار الوضع مزعج",
            "رد على رسالة العضو",
            "خلّي المجموعة أهدأ",
        )
        self.assertIn('"speech_act":"unknown"', prompt)
        self.assertIn("set_chat_permissions", prompt)
        self.assertIn("لا تنفذ", prompt)


if __name__ == "__main__":
    unittest.main()
