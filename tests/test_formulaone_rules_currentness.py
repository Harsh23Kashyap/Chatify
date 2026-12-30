"""The Formula One starter must distinguish current rules from historical systems."""
import pathlib
import unittest

from chatify import schema


ROOT = pathlib.Path(__file__).resolve().parents[1]


class FormulaOneCurrentnessTests(unittest.TestCase):
    def test_starter_asks_about_the_2026_active_aerodynamics_rules(self):
        cfg = schema.load(str(ROOT / "apps/formulaone/app.yaml"))
        self.assertIn("active aerodynamics", cfg["app"]["examples"][0].lower())
        self.assertIn("2026", cfg["app"]["examples"][0])

    def test_removed_or_replaced_systems_are_labeled_as_historical(self):
        cfg = schema.load(str(ROOT / "apps/formulaone/app.yaml"))
        system = cfg["prompt"]["system"].lower()
        self.assertIn("removed or replaced", system)
        self.assertIn("historical systems", system)
        self.assertIn("current season", system)

    def test_sporting_rule_session_and_race_exception_are_preserved(self):
        cfg = schema.load(str(ROOT / "apps/formulaone/app.yaml"))
        system = cfg["prompt"]["system"].lower()
        for phrase in (
            "preserve every rule's session, phase and condition",
            "do not generalize a free-practice rule",
            "in b6.3.5",
            "applies during free practice sessions",
            "in b6.3.6",
            "has an exception when intermediate or wet-weather tyres were used during the race",
            "mechanism is not established by the cited passages",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, system)


if __name__ == "__main__":
    unittest.main()
