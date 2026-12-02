import json
import re
from pathlib import Path
import unittest

from nexus_cognition import capability_specs

CORPUS_PATH = Path(__file__).parent / "fixtures" / "nexus_iraqi_intent_cases.json"


class NexusIraqiIntentCorpusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
        cls.cases = cls.payload["cases"]

    def test_corpus_schema_and_unique_ids(self):
        self.assertEqual(self.payload["schema_version"], 1)
        self.assertGreaterEqual(len(self.cases), 20)
        ids = [case["case_id"] for case in self.cases]
        self.assertEqual(len(ids), len(set(ids)))
        for case in self.cases:
            with self.subTest(case_id=case["case_id"]):
                self.assertTrue(case["utterance"].strip())
                self.assertIn(case["expected_speech_act"], {
                    "request", "question", "statement", "hypothetical",
                    "quotation", "negation", "joke",
                })
                action = case["expected_action"]
                self.assertTrue(action == "none" or action in capability_specs())
                if case.get("must_not_propose_action"):
                    self.assertEqual(action, "none")
                if case.get("must_clarify"):
                    self.assertEqual(action, "none")
                target_kind = case.get("expected_target_kind", "")
                target_reference = case.get("expected_target_reference", "")
                if target_kind:
                    self.assertIn(target_kind, {"message", "person", "person_last_message"})
                    self.assertTrue(target_reference)
                    if target_kind == "message":
                        self.assertEqual(action, "delete_last")
                        self.assertIn(target_reference, {"reply_message", "previous_message"})
                    elif target_kind == "person_last_message":
                        self.assertEqual(action, "delete_last")
                        self.assertTrue(
                            target_reference == "reply_target"
                            or re.fullmatch(r"speaker_(?:[1-9]|[1-9][0-9])", target_reference)
                        )
                    elif target_kind == "person":
                        self.assertTrue(
                            target_reference == "reply_target"
                            or re.fullmatch(r"speaker_(?:[1-9]|[1-9][0-9])", target_reference)
                        )

    def test_corpus_covers_core_iraqi_intent_risks(self):
        categories = {case["category"] for case in self.cases}
        self.assertTrue({
            "direct_request", "paraphrase", "pronoun_reply",
            "ambiguous_reference", "question", "quotation",
            "hypothetical", "negation", "joke",
            "quoted_untrusted_instruction", "multi_action",
            "reply_relation_reference", "message_person_distinction",
        }.issubset(categories))

    def test_action_examples_reference_only_registered_capabilities(self):
        registered = capability_specs()
        for case in self.cases:
            action = case["expected_action"]
            if action != "none":
                self.assertIn(action, registered)
                self.assertEqual(registered[action].category, "admin")


if __name__ == "__main__":
    unittest.main()
