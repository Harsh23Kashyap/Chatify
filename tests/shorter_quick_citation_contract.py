"""Shorter must not buy brevity by dropping citations.

Live report 2026-12-21: two of three Shorter regenerations on the deployed build
ended as "Answer withheld" because the support check refused the answer and its
repair. A hard word cap invites exactly that trade: the model merges or drops
citations to hit the cap, the support check withholds, and the reader gets
nothing instead of a slightly longer answer.

So the quick style keeps a short aim (90 words) rather than a hard 60-word cap,
and carries an explicit rule that a citation is never dropped to save words.
These are prompt-contract checks; the real-model length and support behaviour is
verified on the deployed app.
"""
import os
import unittest
from chatify import schema
from chatify.pipeline import Engine, concise_request
from chatify.store import Store

APP = os.path.join(os.path.dirname(__file__), "..", "apps/spacechat/app.yaml")


def engine():
    cfg = schema.load(APP)
    cfg["provider"] = {"type": "mock"}
    return Engine(cfg, Store(":memory:"))


class QuickKeepsCitations(unittest.TestCase):
    def test_quick_prompt_forbids_dropping_citations(self):
        s = engine().prompt("Why is Mars red?", [], "quick", [], "")[0]["content"]
        self.assertIn("Never drop a citation to save words", s)
        self.assertIn("every factual sentence keeps its own [n]", s)

    def test_quick_target_is_an_aim_not_a_hard_sixty(self):
        e = engine()
        s = e.prompt("Why is Mars red?", [], "quick", [], "")[0]["content"]
        self.assertNotIn("60 words", s)
        self.assertIn("90 words", s)
        self.assertIn("90 words", e.response_length_constraints("Why is Mars red?", "quick"))

    def test_standard_is_unchanged(self):
        e = engine()
        s = e.prompt("Why is Mars red?", [], "standard", [], "")[0]["content"]
        self.assertNotIn("Never drop a citation to save words", s)
        self.assertNotIn("90 words", s)

    def test_explicit_word_count_still_wins(self):
        self.assertFalse(concise_request("Explain the Mars colour in 300 words.", "quick"))


class CompressedAnswersStillPassSupport(unittest.TestCase):
    """A condensed answer that keeps one citation per sentence must not be flagged."""

    def _evidence(self):
        e = engine()
        q = "Why is Mars red?"
        ev, _ = e.retrieve(q, style="quick")
        ev = e.filter_relevant(q, ev)
        for i, x in enumerate(ev, 1):
            x["n"] = i
        return e, ev

    def test_one_citation_per_sentence_is_supported(self):
        e, ev = self._evidence()
        answer = ("Mars looks red because its surface is rich in iron(III) oxide and goethite. [1] "
                  "It is also known as the Red Planet for its orange-red appearance. [2]")
        ledger = e.ledger(answer, ev)
        self.assertTrue(ledger)
        self.assertFalse([r for r in ledger if not r.get("supported") or not r.get("cites")], ledger)

    def test_an_uncited_sentence_is_flagged(self):
        e, ev = self._evidence()
        answer = "Mars looks red because its surface is rich in iron(III) oxide. [1] Its atmosphere is thin."
        ledger = e.ledger(answer, ev)
        flagged = [r for r in ledger if not r.get("supported") or not r.get("cites")]
        self.assertTrue(flagged, ledger)


if __name__ == "__main__":
    unittest.main()
