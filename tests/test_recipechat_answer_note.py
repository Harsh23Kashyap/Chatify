import unittest
from pathlib import Path
import yaml


class RecipeChatAnswerNote(unittest.TestCase):
    def test_no_unconditional_method_claim_is_shown_for_every_answer(self):
        path = Path(__file__).resolve().parents[1] / 'apps/recipechat/app.yaml'
        source = path.read_text()
        self.assertNotIn('answer_note:', source)
        system = yaml.safe_load(source)['prompt']['system']
        self.assertIn('Begin with the dish and its citation', system)
        self.assertIn('If the evidence has ingredients but no preparation steps', system)
        self.assertIn('only when a numbered passage explicitly describes preparation steps', system)
        self.assertIn('Do not add cooking verbs or steps from general knowledge', system)
        self.assertIn('If a source flags conflicting quantities', system)


if __name__ == '__main__':
    unittest.main()
