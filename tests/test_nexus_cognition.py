import unittest

from nexus_cognition import (
    ActionPlan,
    IntentFrame,
    build_intent_frame_prompt,
    build_unified_intent_prompt,
    capability_audit_rows,
    capability_specs,
    get_capability,
    planner_capabilities,
    validate_action_plan,
    validate_intent_frame,
    normalize_owner_plan_response,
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
        for capability_id in ("delete_everything", "slow_mode"):
            with self.subTest(capability_id=capability_id):
                with self.assertRaises(ValueError):
                    validate_action_plan({
                        "steps": [{"capability_id": capability_id, "arguments": {}}]
                    })

    def test_plan_validates_capability_specific_arguments(self):
        with self.assertRaises(ValueError):
            validate_action_plan({
                "steps": [{"capability_id": "mute", "arguments": {"duration_seconds": 3600}}]
            })
        with self.assertRaises(ValueError):
            validate_action_plan({
                "steps": [{
                    "capability_id": "mute",
                    "arguments": {"target": "عضو", "duration_seconds": 0},
                }]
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

    def test_general_owner_response_maps_registered_plan_to_approval_payload(self):
        result = normalize_owner_plan_response({
            "intent": {
                "utterance": "خلّي الصور ما تنرسل بالمجموعة",
                "speech_act": "request",
                "is_action_request": True,
                "confidence": 0.96,
            },
            "plan": {
                "steps": [{
                    "capability_id": "set_chat_permissions",
                    "arguments": {"permissions": {"can_send_photos": False}},
                }],
                "summary": "منع إرسال الصور",
                "requires_approval": True,
                "unresolved": [],
            },
        })
        self.assertEqual(result["action"], "set_chat_permissions")
        self.assertEqual(result["permission_changes"], {"can_send_photos": False})

    def test_owner_plan_preserves_direct_reply_reference_marker(self):
        result = normalize_owner_plan_response({
            "intent": {
                "utterance": "كتمه عشر دقايق",
                "speech_act": "request",
                "is_action_request": True,
                "confidence": 0.95,
                "references": {"target": "reply_target"},
            },
            "plan": {
                "steps": [{
                    "capability_id": "mute",
                    "arguments": {"target": "reply_target", "duration_seconds": 600},
                }],
                "requires_approval": True,
                "unresolved": [],
            },
        })
        self.assertEqual(result["action"], "mute")
        self.assertEqual(result["target_name"], "reply_target")


    def test_owner_plan_preserves_person_vs_message_reference_kind(self):
        for target_kind, target in (
            ("message", "reply_message"),
            ("message", "previous_message"),
            ("person_last_message", "reply_target"),
            ("person", "speaker_2"),
        ):
            with self.subTest(target_kind=target_kind, target=target):
                result = normalize_owner_plan_response({
                    "intent": {
                        "utterance": "نفذ طلب الحذف",
                        "speech_act": "request",
                        "is_action_request": True,
                        "confidence": 0.95,
                        "references": {"target_kind": target_kind, "target": target},
                    },
                    "plan": {
                        "steps": [{
                            "capability_id": "delete_last",
                            "arguments": {"target": target},
                        }],
                        "requires_approval": True,
                        "unresolved": [],
                    },
                })
                self.assertEqual(result["target_kind"], target_kind)
                self.assertEqual(result["target_name"], target)

    def test_explicit_target_name_is_not_replaced_by_reply_reference(self):
        result = normalize_owner_plan_response({
            "intent": {
                "utterance": "كتم حيدر",
                "speech_act": "request",
                "is_action_request": True,
                "confidence": 0.95,
                "references": {"target": "reply_target"},
            },
            "plan": {
                "steps": [{
                    "capability_id": "mute",
                    "arguments": {"target": "حيدر", "duration_seconds": 600},
                }],
                "requires_approval": True,
                "unresolved": [],
            },
        })
        self.assertEqual(result["target_name"], "حيدر")

    def test_general_owner_questions_and_ambiguous_intents_never_propose_actions(self):
        question = normalize_owner_plan_response({
            "intent": {
                "utterance": "شلون أمنع الصور؟",
                "speech_act": "question",
                "is_action_request": False,
                "confidence": 0.99,
            },
            "plan": {"steps": []},
        })
        self.assertEqual(question["action"], "none")
        self.assertEqual(question["clarification"], "")

        uncertain = normalize_owner_plan_response({
            "intent": {
                "utterance": "سوّيها",
                "speech_act": "request",
                "is_action_request": True,
                "confidence": 0.3,
                "uncertainty": ["مرجع الضمير غير واضح"],
            },
            "plan": {"steps": []},
            "clarification": "تقصد أي إعداد؟",
        })
        self.assertEqual(uncertain["action"], "none")
        self.assertEqual(uncertain["clarification"], "تقصد أي إعداد؟")

    def test_general_owner_multi_action_plan_is_not_partially_executed(self):
        result = normalize_owner_plan_response({
            "intent": {
                "utterance": "فعّل الطوارئ واحظر العضو",
                "speech_act": "request",
                "is_action_request": True,
                "confidence": 0.95,
            },
            "plan": {
                "steps": [
                    {"capability_id": "emergency_on", "arguments": {}},
                    {"capability_id": "ban", "arguments": {"target": "عضو"}},
                ],
                "requires_approval": True,
            },
        })
        self.assertEqual(result["action"], "none")
        self.assertIn("أكثر من إجراء", result["clarification"])

    def test_model_cannot_remove_required_approval(self):
        with self.assertRaises(ValueError):
            normalize_owner_plan_response({
                "intent": {
                    "utterance": "احظر العضو",
                    "speech_act": "request",
                    "is_action_request": True,
                    "confidence": 0.99,
                },
                "plan": {
                    "steps": [{"capability_id": "ban", "arguments": {"target": "عضو"}}],
                    "requires_approval": False,
                },
            })

    def test_unified_prompt_explains_speaker_aliases_for_contextual_references(self):
        prompt = build_unified_intent_prompt(
            "[speaker_1] سالم: مرحبا\\n[speaker_2] حيدر: شنو الأخبار",
            "", "كتم الشخص الثاني", include_admin=True,
        )
        self.assertIn("speaker_n", prompt)
        self.assertIn("ترتيب أول ظهور", prompt)
        self.assertIn("اطلب توضيحاً", prompt)
        self.assertIn("رد على speaker_n", prompt)
        self.assertIn("تعدد أصحاب الردود", prompt)

    def test_unified_prompt_resolves_a_unique_reply_author_from_context(self):
        prompt = build_unified_intent_prompt(
            "[speaker_1] سالم: شنو رأيكم؟\\n[speaker_2][رد على speaker_1] حيدر: أتفق",
            "", "كتم هذا اللي رد على سالم", include_admin=True,
        )
        self.assertIn("[رد على speaker_n]", prompt)
        self.assertIn("صاحب الرسالة التي ردت عليه", prompt)
        self.assertIn("إذا تعدد أصحاب الردود فاطلب توضيحاً", prompt)

    def test_unified_prompt_excludes_bot_accounts_from_recency_targets(self):
        prompt = build_unified_intent_prompt(
            "[speaker_1] سالم: رسالة\n[رسالة من حساب بوت] NEXUS: رد",
            "", "كتم آخر واحد حچى", include_admin=True,
        )
        self.assertIn("[رسالة من حساب بوت]", prompt)
        self.assertIn("ليست مشاركين بشريين", prompt)
        self.assertIn("لا تستخدم last_speaker أو previous_speaker", prompt)
        self.assertIn("اطلب توضيحاً", prompt)

    def test_unified_prompt_explains_recency_speaker_references(self):
        prompt = build_unified_intent_prompt(
            "[speaker_1] سالم: مرحبا\\n[speaker_2] حيدر: بعدني هنا",
            "", "كتم آخر واحد حچى", include_admin=True,
        )
        self.assertIn("last_speaker", prompt)
        self.assertIn("previous_speaker", prompt)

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
