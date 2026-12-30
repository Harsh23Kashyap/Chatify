import ast
import pathlib
import unittest


class AboutContinuity(unittest.TestCase):
    def test_catalog_keeps_existing_items(self):
        web = pathlib.Path(__file__).resolve().parents[1] / 'chatify/web'
        catalog = (web / 'featurecatalog.js').read_text()
        rows = ast.literal_eval(catalog.split('=', 1)[1].strip().rstrip(';'))
        self.assertEqual(len(rows), 23)
        self.assertEqual(len({row[0] for row in rows}), len(rows))
        self.assertEqual({row[3] for row in rows}, {
            'ask-evidence', 'bring-sources', 'customize', 'build-share', 'run-limits'
        })
        self.assertIn('@keyframes feature-reveal', (web / 'about.css').read_text())
