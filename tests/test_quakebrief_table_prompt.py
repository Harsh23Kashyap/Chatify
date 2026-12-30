from pathlib import Path
import unittest
import yaml

ROOT = Path(__file__).resolve().parents[1]

class QuakeBriefTablePrompt(unittest.TestCase):
    def test_user_requested_tables_are_allowed_across_answer_prompt_layers(self):
        app = yaml.safe_load((ROOT / 'apps/quakebrief/app.yaml').read_text(encoding='utf-8'))
        prompts = [app['prompt']['system'], app['pipeline_prompts']['text']['answer']]
        for prompt in prompts:
            self.assertRegex(prompt, r'(?:If|When) the user asks for a table')
            self.assertIn('one event per row', prompt)
            self.assertIn('cite', prompt.lower())
            self.assertNotIn('not a table', prompt.lower())

if __name__ == '__main__':
    unittest.main()
