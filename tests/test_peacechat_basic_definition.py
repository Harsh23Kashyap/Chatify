"""A supported one-sentence definition should not require success analysis."""
import pathlib
import unittest

from chatify import schema


ROOT = pathlib.Path(__file__).resolve().parents[1]


class PeaceChatBasicDefinitionPrompt(unittest.TestCase):
    def setUp(self):
        self.cfg = schema.load(str(ROOT / "apps/peacechat/app.yaml"))

    def test_system_answers_narrow_definition_questions_from_supported_facts(self):
        system = self.cfg["prompt"]["system"].lower()
        self.assertIn("start by answering the exact question", system)
        self.assertIn("basic identification or definition question", system)
        self.assertIn("only when the question asks for that analysis", system)
        self.assertIn("cite every claim with [n]", system)

    def test_standard_style_does_not_force_a_list_for_a_definition(self):
        standard = self.cfg["prompt"]["style"]["standard"].lower()
        self.assertIn("direct, concise answer", standard)
        self.assertIn("only when it helps answer", standard)


if __name__ == "__main__":
    unittest.main()
