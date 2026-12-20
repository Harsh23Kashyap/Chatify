"""Shorter must be a condensation, not a rewording of the same length.

Live report 2026-12-21 (SpaceChat, "Why does Mars look red?"): the Shorter answer
kept the earlier two sentences and its colour list with only wording changes,
because the quick style carried no length request of its own. These are prompt
contract checks; the real-model length check runs on the deployed app.
"""
import unittest
from chatify import schema
from chatify.pipeline import Engine, concise_request
from chatify.store import Store


class ShorterIsShorter(unittest.TestCase):
    def test_quick_style_is_a_length_request(self):
        self.assertTrue(concise_request("Why does Mars look red?", "quick"))
        self.assertFalse(concise_request("Why does Mars look red?", "standard"))

    def test_quick_prompt_asks_for_a_condensation_not_a_rewording(self):
        e = Engine(schema.validate({}), Store(":memory:"))
        s = e.prompt("Why does Mars look red?", [], "quick", [], "")[0]["content"]
        for phrase in ("This is a Shorter answer", "never restate the question",
                       "90 words", "Drop the list", "single most important supporting fact"):
            self.assertIn(phrase, s)
        self.assertNotIn("at most 120 words", s)
        self.assertNotIn("60 words", s)

    def test_standard_prompt_is_not_forced_short(self):
        e = Engine(schema.validate({}), Store(":memory:"))
        s = e.prompt("Why does Mars look red?", [], "standard", [], "")[0]["content"]
        self.assertNotIn("This is a Shorter answer", s)
        self.assertNotIn("90 words", s)

    def test_explicit_word_count_still_wins_over_quick(self):
        self.assertFalse(concise_request("Explain the Mars colour in 300 words.", "quick"))

    def test_revise_and_length_cap_keep_the_quick_target(self):
        e = Engine(schema.validate({}), Store(":memory:"))
        for text in (e.answer_constraints("Why does Mars look red?", "quick"),
                     e.response_length_constraints("Why does Mars look red?", "quick")):
            self.assertIn("90 words", text)


if __name__ == "__main__":
    unittest.main()
