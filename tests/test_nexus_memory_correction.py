import unittest

from nexus_memory_correction import parse_memory_correction


class TestMemoryCorrectionParser(unittest.TestCase):
    def test_parses_explicit_arabic_replacement(self):
        result = parse_memory_correction(
            "صحّح المعلومة السابقة: لون الاختبار المفضل عندي صار الأزرق، "
            "واستبدل البنفسجي بالأزرق."
        )
        self.assertEqual(
            result,
            {
                "statement": "لون الاختبار المفضل عندي صار الأزرق",
                "old_value": "البنفسجي",
                "new_value": "الأزرق",
            },
        )

    def test_ignores_vague_or_non_replacement_messages(self):
        self.assertIsNone(parse_memory_correction("صحح المعلومة السابقة"))
        self.assertIsNone(parse_memory_correction("أنا أحب اللون الأزرق"))

    def test_rejects_replacement_when_new_value_is_not_in_updated_statement(self):
        self.assertIsNone(
            parse_memory_correction(
                "صحح المعلومة: لوني المفضل صار أخضر، واستبدل البنفسجي بالأزرق."
            )
        )
