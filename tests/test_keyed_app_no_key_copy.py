"""A gallery app whose only source needs a key must say so when it has no evidence.

The 19 Dec review hit this on NewsNerd: with no key the starter answered
"No matching news evidence was found. Try a shorter keyword query or check the
configured key", which blames the visitor's wording for a missing credential.
Every app whose sources carry api_key_env has to tell the visitor the key is
what is missing, and point at Configuration, instead of suggesting the question
was wrong.
"""
import pathlib
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
APPS = ROOT / "apps"


def configs():
    for path in sorted(APPS.glob("*/app*.yaml")):
        try:
            yield path, yaml.safe_load(path.read_text())
        except yaml.YAMLError as error:  # a broken config is a finding of its own
            raise AssertionError(f"{path} does not parse: {error}")


def keyed(config):
    return [s for s in (config.get("sources") or []) if isinstance(s, dict) and s.get("api_key_env")]


def no_evidence(config):
    return str(((config.get("prompt") or {}).get("no_evidence")) or "")


class KeyedAppNoKeyCopy(unittest.TestCase):
    def test_every_keyed_app_names_the_key_it_is_missing(self):
        checked = 0
        for path, config in configs():
            if not keyed(config):
                continue
            checked += 1
            with self.subTest(app=path.parent.name, file=path.name):
                text = no_evidence(config)
                self.assertTrue(text, f"{path} has a keyed source but no no_evidence copy")
                self.assertIn("key", text.lower(), f"{path} does not tell the visitor a key is missing")
                self.assertIn("Configuration", text, f"{path} does not say where to add the key")
        self.assertGreater(checked, 0, "no keyed app was found to check")

    def test_keyed_apps_do_not_blame_the_question(self):
        for path, config in configs():
            if not keyed(config):
                continue
            with self.subTest(app=path.parent.name, file=path.name):
                text = no_evidence(config).lower()
                for blame in ("shorter keyword", "shorter query", "check the configured key"):
                    self.assertNotIn(blame, text, f"{path} still suggests the question was wrong")

    def test_newsnerd_offers_its_own_guide(self):
        for name in ("app.yaml", "app-gnews.yaml", "app-newsapi.yaml"):
            path = APPS / "newsnerd-sample" / name
            with self.subTest(file=name):
                text = no_evidence(yaml.safe_load(path.read_text()))
                self.assertIn("news API key", text)
                self.assertIn("own guide", text)

    def test_weatherchat_keeps_the_place_example(self):
        text = no_evidence(yaml.safe_load((APPS / "weatherchat" / "app.yaml").read_text()))
        self.assertIn("WeatherAPI key", text)
        self.assertIn("Weather in Bangalore today", text, "the place guidance has to survive")


if __name__ == "__main__":
    unittest.main()
