import unittest

from game_question_bank import (
    QUESTION_HISTORY_LIMIT,
    GAME_BANK_TOTAL,
    GAME_QUESTIONS,
    WHO_QUESTIONS,
    WORD_QUESTIONS,
    FAKKIK_QUESTIONS,
    RIDDLE_QUESTIONS,
    PUZZLE_QUESTIONS,
    MATH_QUESTIONS,
    TRUTH_PROMPTS,
    DARE_PROMPTS,
    choose_fresh_question,
    question_fingerprint,
)


class GameQuestionBankTests(unittest.TestCase):
    def test_total_question_bank_has_exactly_two_thousand_items(self):
        self.assertEqual(GAME_BANK_TOTAL, 2000)

    def test_every_pool_has_more_than_twenty_unique_questions(self):
        pools = (
            GAME_QUESTIONS,
            WHO_QUESTIONS,
            WORD_QUESTIONS,
            FAKKIK_QUESTIONS,
            RIDDLE_QUESTIONS,
            PUZZLE_QUESTIONS,
            MATH_QUESTIONS,
            TRUTH_PROMPTS,
            DARE_PROMPTS,
        )
        for pool in pools:
            fingerprints = [question_fingerprint(item) for item in pool]
            self.assertGreaterEqual(len(fingerprints), QUESTION_HISTORY_LIMIT + 1)
            self.assertEqual(len(fingerprints), len(set(fingerprints)))

    def test_twenty_recent_questions_are_not_repeated(self):
        pool = [{"q": f"سؤال تجريبي رقم {index}", "a": str(index)} for index in range(25)]
        group = {}
        selected = [
            choose_fresh_question(group, "riddle", pool)
            for _ in range(QUESTION_HISTORY_LIMIT)
        ]
        self.assertEqual(
            len({question_fingerprint(item) for item in selected}),
            QUESTION_HISTORY_LIMIT,
        )
        self.assertEqual(
            len(group["game_question_history"]["riddle"]),
            QUESTION_HISTORY_LIMIT,
        )
        next_item = choose_fresh_question(group, "riddle", pool)
        self.assertNotIn(
            question_fingerprint(next_item),
            {question_fingerprint(item) for item in selected},
        )

    def test_history_is_isolated_between_groups(self):
        pool = [{"q": f"سؤال {index}", "a": str(index)} for index in range(24)]
        first_group = {}
        second_group = {}
        first = choose_fresh_question(first_group, "general", pool)
        second = choose_fresh_question(second_group, "general", pool)
        self.assertEqual(
            first_group["game_question_history"]["general"],
            [question_fingerprint(first)],
        )
        self.assertEqual(
            second_group["game_question_history"]["general"],
            [question_fingerprint(second)],
        )

    def test_history_is_isolated_between_game_categories(self):
        pool = [{"q": f"سؤال {index}", "a": str(index)} for index in range(24)]
        group = {}
        choose_fresh_question(group, "truth", pool)
        choose_fresh_question(group, "dare", pool)
        self.assertIn("truth", group["game_question_history"])
        self.assertIn("dare", group["game_question_history"])
        self.assertEqual(len(group["game_question_history"]["truth"]), 1)
        self.assertEqual(len(group["game_question_history"]["dare"]), 1)

    def test_legacy_or_malformed_history_is_repaired(self):
        group = {"game_question_history": None}
        pool = [{"q": f"سؤال {index}", "a": str(index)} for index in range(22)]
        selected = choose_fresh_question(group, "math", pool)
        self.assertIn(
            question_fingerprint(selected),
            group["game_question_history"]["math"],
        )


if __name__ == "__main__":
    unittest.main()
