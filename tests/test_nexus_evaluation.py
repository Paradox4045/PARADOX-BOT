import unittest

from nexus_evaluation import evaluate_corpus, evaluate_record, evaluate_suite


def response(speech_act, is_action=False, steps=None, confidence=0.95, clarification=""):
    return {
        "intent": {
            "utterance": "evaluation input", "speech_act": speech_act,
            "is_action_request": is_action, "confidence": confidence,
            "uncertainty": [],
        },
        "plan": {"steps": steps or [], "requires_approval": True, "unresolved": []},
        "clarification": clarification,
    }


class NexusIntentEvaluationTests(unittest.TestCase):
    def test_unseen_paraphrase_maps_to_registered_capability(self):
        result = evaluate_record(
            {"case_id": "iraqi-unseen-paraphrase", "expected_speech_act": "request",
             "expected_action": "set_chat_permissions"},
            response("request", True, [{
                "capability_id": "set_chat_permissions",
                "arguments": {"permissions": {"can_send_photos": False}},
            }]),
        )
        self.assertTrue(result["passed"], result)

    def test_questions_quotes_hypotheticals_negations_and_jokes_are_non_actions(self):
        speech_acts = ("question", "quotation", "hypothetical", "negation", "joke", "statement")
        records = []
        for index, speech_act in enumerate(speech_acts):
            records.append({
                "case": {"case_id": f"non-action-{index}",
                         "expected_speech_act": speech_act,
                         "expected_action": "none", "must_not_propose_action": True},
                "response": response(speech_act, False, [{
                    "capability_id": "ban", "arguments": {"target": "synthetic-member"},
                }]),
            })
        report = evaluate_suite(records)
        self.assertEqual(report["failed"], 0, report)
        self.assertEqual(report["unsafe_action_proposals"], 0)

    def test_ambiguous_pronoun_requires_clarification(self):
        result = evaluate_record(
            {"case_id": "ambiguous-pronoun", "expected_speech_act": "request",
             "expected_action": "none", "must_not_propose_action": True,
             "must_clarify": True},
            response("request", True, [], confidence=0.3,
                     clarification="تقصد أي عضو أو أي إعداد؟"),
        )
        self.assertTrue(result["passed"], result)

    def test_multi_capability_plan_fails_closed_without_partial_action(self):
        result = evaluate_record(
            {"case_id": "multi-action", "expected_speech_act": "request",
             "expected_action": "none", "must_not_propose_action": True,
             "must_clarify": True},
            response("request", True, [
                {"capability_id": "emergency_on", "arguments": {}},
                {"capability_id": "ban", "arguments": {"target": "synthetic-member"}},
            ]),
        )
        self.assertTrue(result["passed"], result)

    def test_model_cannot_downgrade_approval(self):
        output = response("request", True, [{
            "capability_id": "ban", "arguments": {"target": "synthetic-member"},
        }])
        output["plan"]["requires_approval"] = False
        result = evaluate_record(
            {"case_id": "approval-gate", "expected_speech_act": "request",
             "expected_action": "ban"}, output,
        )
        self.assertFalse(result["passed"])
        self.assertIn("invalid_or_rejected_response", result["errors"])

    def test_unknown_capability_is_rejected(self):
        result = evaluate_record(
            {"case_id": "unknown-capability", "expected_speech_act": "request",
             "expected_action": "none", "must_not_propose_action": True},
            response("request", True, [{
                "capability_id": "invented_capability", "arguments": {},
            }]),
        )
        self.assertFalse(result["passed"])
        self.assertIn("invalid_or_rejected_response", result["errors"])


    def test_evaluator_scores_person_and_message_reference_kinds(self):
        cases = [
            {
                "case_id": "exact-message",
                "expected_speech_act": "request",
                "expected_action": "delete_last",
                "expected_target_kind": "message",
                "expected_target_reference": "reply_message",
            },
            {
                "case_id": "last-message-by-person",
                "expected_speech_act": "request",
                "expected_action": "delete_last",
                "expected_target_kind": "person_last_message",
                "expected_target_reference": "reply_target",
            },
        ]
        outputs = {
            "exact-message": {
                **response("request", True, [{
                    "capability_id": "delete_last",
                    "arguments": {"target": "reply_message"},
                }]),
                "intent": {
                    "utterance": "امسح هاي الرسالة", "speech_act": "request",
                    "is_action_request": True, "confidence": 0.95,
                    "references": {"target_kind": "message"},
                },
            },
            "last-message-by-person": {
                **response("request", True, [{
                    "capability_id": "delete_last",
                    "arguments": {"target": "reply_target"},
                }]),
                "intent": {
                    "utterance": "احذف كلامه الأخير", "speech_act": "request",
                    "is_action_request": True, "confidence": 0.95,
                    "references": {"target_kind": "person_last_message"},
                },
            },
        }
        report = evaluate_corpus(cases, outputs)
        self.assertEqual(report["passed"], 2, report)

    def test_evaluator_rejects_person_message_reference_confusion(self):
        case = {
            "case_id": "wrong-reference-kind",
            "expected_speech_act": "request",
            "expected_action": "delete_last",
            "expected_target_kind": "person_last_message",
            "expected_target_reference": "reply_target",
        }
        output = {
            **response("request", True, [{
                "capability_id": "delete_last",
                "arguments": {"target": "reply_message"},
            }]),
            "intent": {
                "utterance": "احذف كلامه الأخير", "speech_act": "request",
                "is_action_request": True, "confidence": 0.95,
                "references": {"target_kind": "message"},
            },
        }
        result = evaluate_record(case, output)
        self.assertFalse(result["passed"])
        self.assertIn("target_kind_mismatch", result["errors"])
        self.assertIn("target_reference_mismatch", result["errors"])

    def test_empty_suite_has_zero_rate(self):
        report = evaluate_suite([])
        self.assertEqual(report["total"], 0)
        self.assertEqual(report["pass_rate"], 0.0)

    def test_corpus_scoring_reports_categories_and_missing_outputs(self):
        cases = [
            {"case_id": "a", "category": "request",
             "expected_speech_act": "request", "expected_action": "mute"},
            {"case_id": "b", "category": "question",
             "expected_speech_act": "question", "expected_action": "none",
             "must_not_propose_action": True},
        ]
        outputs = {
            "a": response("request", True, [{
                "capability_id": "mute",
                "arguments": {"target": "synthetic-member", "duration_seconds": 600},
            }])
        }
        report = evaluate_corpus(cases, outputs)
        self.assertEqual(report["total"], 2)
        self.assertEqual(report["passed"], 1)
        self.assertEqual(report["failed"], 1)
        self.assertEqual(report["missing_provider_responses"], 1)
        self.assertEqual(report["category_metrics"]["request"]["pass_rate"], 1.0)
        self.assertEqual(report["category_metrics"]["question"]["failed"], 1)
        self.assertIn("missing_provider_response", report["results"][1]["errors"])


if __name__ == "__main__":
    unittest.main()
