import unittest

from nexus_brain import (
    allowed_admin_actions,
    admin_capability_manifest,
    build_admin_intent_prompt,
    build_cognitive_guidance,
    normalize_intent_text,
)


class NexusBrainTests(unittest.TestCase):
    def test_capability_registry_is_the_source_of_allowed_actions(self):
        actions = allowed_admin_actions()
        self.assertEqual(
            actions,
            {"mute", "unmute", "ban", "delete_last", "emergency_on", "emergency_off", "set_chat_permissions"},
        )
        self.assertIn("emergency_on", admin_capability_manifest())

    def test_prompt_schema_is_generated_from_registry(self):
        prompt = build_admin_intent_prompt(["عضو: هلا"], "", "يا نيكسوس فعل الطوارئ")
        self.assertIn("emergency_on", prompt)
        self.assertIn("set_chat_permissions", prompt)
        self.assertIn("permissions", prompt)
        self.assertIn("القدرات الإدارية المتاحة حالياً", prompt)
        self.assertIn("لا تنفذ أي شيء", prompt)

    def test_brain_guidance_covers_context_and_uncertainty(self):
        guidance = build_cognitive_guidance()
        self.assertIn("سياق وذاكرة مستقلان", guidance)
        self.assertIn("لا تخمّن", guidance)

    def test_arabic_normalization_preserves_negation(self):
        self.assertIn("لا", normalize_intent_text("لَا تَكْتُم"))
        self.assertEqual(normalize_intent_text("إحذفـه"), "احذفه")


if __name__ == "__main__":
    unittest.main()
