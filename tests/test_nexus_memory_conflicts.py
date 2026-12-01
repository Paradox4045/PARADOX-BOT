import unittest

from nexus_memory_conflicts import resolve_memory_matches, describe_memory_record


class TestMemoryConflictResolution(unittest.TestCase):
    def test_conflicting_answers_are_not_selected_automatically(self):
        records = [
            {
                "content": "لون الاختبار المفضل للمستخدم هو الأزرق",
                "category": "preference",
                "updated_at": "2026-11-30T10:00:00+00:00",
            },
            {
                "content": "بذاكرتك الدائمة أن لون الاختبار المفضل عندي هو البنفسجي",
                "category": "general",
                "updated_at": "2026-11-29T10:00:00+00:00",
            },
        ]
        status, matches = resolve_memory_matches(
            "نيكسوس شنو لون الاختبار المفضل عندي؟", records
        )
        self.assertEqual(status, "conflict")
        self.assertEqual(len(matches), 2)

    def test_same_answer_variants_collapse_to_newest_record(self):
        records = [
            {
                "content": "لون الاختبار المفضل للمستخدم هو الأزرق",
                "updated_at": "2026-11-29T10:00:00+00:00",
            },
            {
                "content": "لون الاختبار المفضل عندي هو الأزرق",
                "updated_at": "2026-11-30T10:00:00+00:00",
            },
        ]
        status, matches = resolve_memory_matches(
            "شنو لون الاختبار المفضل عندي؟", records
        )
        self.assertEqual(status, "match")
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["updated_at"], "2026-11-30T10:00:00+00:00")

    def test_unrelated_records_do_not_create_false_conflict(self):
        records = [
            {"content": "لون الاختبار المفضل هو الأزرق"},
            {"content": "أحب ألعاب كرة القدم"},
        ]
        status, matches = resolve_memory_matches("لون الاختبار المفضل", records)
        self.assertEqual(status, "match")
        self.assertEqual(matches[0]["content"], "لون الاختبار المفضل هو الأزرق")

    def test_record_metadata_is_displayed_when_available(self):
        details = describe_memory_record({
            "category": "preference",
            "updated_at": "2026-11-30T10:00:00+00:00",
        })
        self.assertIn("preference", details)
        self.assertIn("2026-11-30", details)


if __name__ == "__main__":
    unittest.main()
