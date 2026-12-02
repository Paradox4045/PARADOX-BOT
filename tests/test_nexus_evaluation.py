import unittest

from nexus_evaluation import evaluate_record, evaluate_suite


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
                # Deliberately include a hallucinated action plan: the speech-act
                # gate must prevent it becoming an approval proposal.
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

    def test_empty_suite_has_zero_rate(self):
        report = evaluate_suite([])
        self.assertEqual(report["total"], 0)
        self.assertEqual(report["pass_rate"], 0.0)


if __name__ == "__main__":
    unittest.main()
