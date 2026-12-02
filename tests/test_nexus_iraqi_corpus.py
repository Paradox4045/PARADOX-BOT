import json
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

    def test_corpus_covers_core_iraqi_intent_risks(self):
        categories = {case["category"] for case in self.cases}
        self.assertTrue({
            "direct_request", "paraphrase", "pronoun_reply",
            "ambiguous_reference", "question", "quotation",
            "hypothetical", "negation", "joke",
            "quoted_untrusted_instruction", "multi_action", "reply_chain_reference",
        }.issubset(categories))

    def test_reply_chain_cases_distinguish_person_from_parent_message(self):
        cases = {case["case_id"]: case for case in self.cases}
        person = cases["reply-chain-person-33"]
        self.assertEqual(person["expected_target_kind"], "person")
        self.assertEqual(person["expected_target_reference"], "speaker_1")
        parent_message = cases["reply-chain-message-34"]
        self.assertEqual(parent_message["expected_target_kind"], "message")
        self.assertEqual(parent_message["expected_target_reference"], "previous_message")

    def test_action_examples_reference_only_registered_capabilities(self):
        registered = capability_specs()
        for case in self.cases:
            action = case["expected_action"]
            if action != "none":
                self.assertIn(action, registered)
                self.assertEqual(registered[action].category, "admin")


if __name__ == "__main__":
    unittest.main()
