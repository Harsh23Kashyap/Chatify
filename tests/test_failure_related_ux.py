"""Lane C (2026-12-20 demo review): failure UX, related-question suppression,
claim-date consistency and starter answerability. Mocked providers only."""
import os, sys, unittest
from unittest.mock import Mock
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from chatify import schema
from chatify.pipeline import Engine
from chatify.store import Store

EV = [{"n": 1, "title": "About this site", "text": "Chatify answers cite the exact passages used.",
       "url": "about.md", "source": "docs", "year": ""},
      {"n": 2, "title": "Mars trilogy", "text": "A science fiction trilogy about Mars.",
       "url": "mars.md", "source": "docs", "year": ""}]


def engine(answer="Chatify answers cite the exact passages used [1].", provider_type="openai"):
    cfg = schema.validate({"provider": {"type": provider_type, "model": "gpt-4o-mini"},
                           "memory": {"enabled": False}, "sources": []})
    e = Engine(cfg, Store(":memory:"))
    e._llm_on = lambda key: False
    e.missing_key = lambda: False  # these cases are about answer status, not the key gate
    e.provider = Mock()
    e.provider.complete.return_value = answer
    e.provider.stream.return_value = iter([answer])
    e.retrieve = lambda *a, **kw: (list(EV), {})
    e.filter_relevant = lambda q, x, **kw: x
    e.check_support = lambda *a, **kw: ""
    return e


def done(e, q="How are answers cited?"):
    return [d for k, d in e.ask_stream("u", e.store.new_chat("u"), q) if k == "done"][0]


class FollowupSuppression(unittest.TestCase):
    def test_no_template_followups_from_titles(self):
        # Mock/demo and model-silent paths used to invent heading questions
        # ("What else is covered under About this site?", "How is X explained?")
        # and off-topic title questions (Mars trilogy). No model, no related.
        eng = Engine.__new__(Engine); eng.cfg = {"provider": {"type": "mock"}}
        self.assertEqual(eng.followups("How are answers cited?",
                                       "Answers cite passages [1].", EV), [])

    def test_pick_followups_rejects_meta_and_filename_questions(self):
        cands = ["What else is covered under About this site?",
                 "How is What you can do here explained?",
                 "What does the source say about 01-how-newsnerd-works?",
                 "What are the main limits of the evidence in your last answer?",
                 "Which passages does an answer cite?"]
        out = Engine.pick_followups(cands, "How are answers cited?", [], EV)
        self.assertEqual(out, ["Which passages does an answer cite?"])

    def test_withheld_answer_gets_no_followups_and_failure_status(self):
        # Repair-withheld turns keep evidence for source cards; they must not
        # look like successful answers (Copy/Related in the UI key off this).
        e = engine()
        e.followups = Mock(side_effect=AssertionError("followups on withheld"))
        e.check_support = lambda *a, **kw: "Note: the sources may not fully support this: x"
        e.repair_support = lambda answer, evidence, q, note, **kw: (
            "I could not verify an answer from the retrieved sources.", evidence, [],
            "Note: an unsupported answer was withheld because its repair could not be verified against the sources.")
        r = done(e)
        self.assertEqual(r["followups"], [])
        self.assertEqual(r["model_status"], "invalid_answer")

    def test_provider_failure_gets_no_followups(self):
        from chatify import providers
        e = engine()
        e.followups = Mock(side_effect=AssertionError("followups on failure"))
        e.provider.stream.side_effect = providers.ProviderError("connection refused")
        r = done(e)
        self.assertEqual(r["model_status"], "unreachable")
        self.assertEqual(r["followups"], [])

    def test_abstention_followups_gate(self):
        # Merged abstention work: suggestions after an abstention are what
        # the sources do cover, so the gate allows them with evidence and
        # still blocks withheld/failure statuses.
        self.assertTrue(Engine._followups_allowed("I could not find evidence.", EV, "abstained"))
        self.assertFalse(Engine._followups_allowed("I could not find evidence.", [], "abstained"))
        self.assertFalse(Engine._followups_allowed("x", EV, "invalid_answer"))
        self.assertFalse(Engine._followups_allowed("x", EV, "unreachable"))
        self.assertTrue(Engine._followups_allowed("Answer [1].", EV, "ok"))

    def test_no_evidence_gets_no_followups(self):
        e = engine(); e.retrieve = lambda *a, **kw: ([], {})
        e.followups = Mock(side_effect=AssertionError("followups on no evidence"))
        r = done(e, "What else is covered under About this site?")
        self.assertEqual(r["followups"], [])


class ClaimDateConsistency(unittest.TestCase):
    EVD = [{"n": 1, "title": "Artemis program", "year": "",
            "text": "Artemis II is the first crewed flight of the program, planned for 2026. "
                    "Artemis I flew uncrewed in 2022; 1 Orion capsule is used."}]

    def test_full_date_not_in_cited_passage_is_flagged(self):
        # Day and year tokens each occur in the passage, but not as this date.
        bad = Engine.bad_numbers("Artemis II will fly on April 1, 2026.", [1], self.EVD)
        self.assertTrue(any("2026" in b and "April" in b for b in bad), bad)
        row = Engine.ledger("Artemis II will fly on April 1, 2026 [1].", self.EVD)[0]
        self.assertFalse(row["supported"])

    def test_full_date_in_cited_passage_in_any_format_passes(self):
        ev = [dict(self.EVD[0], text="Artemis II launches on 2026-04-01 from Florida.")]
        self.assertEqual(Engine.bad_numbers("Artemis II will fly on April 1, 2026.", [1], ev), [])
        ev2 = [dict(self.EVD[0], text="Signed on 10 April 1998 in Belfast.")]
        self.assertEqual(Engine.bad_numbers("It was signed on April 10, 1998.", [1], ev2), [])

    def test_date_in_question_is_not_flagged(self):
        self.assertEqual(Engine.bad_numbers("Yes, April 1, 2026 is the date you named.",
                                            [1], self.EVD, asked="Is it April 1, 2026?"), [])


class StarterAnswerability(unittest.TestCase):
    def test_hosted_starters_retrieve_evidence_in_every_style(self):
        cfg = schema.load(os.path.join(os.path.dirname(__file__), "..", "apps/hosted/app.yaml"))
        cfg["provider"] = {"type": "mock"}
        e = Engine(cfg, Store(":memory:"))
        for style in ("quick", "standard", "deep"):
            for q in cfg["app"]["examples"]:
                ev, _ = e.retrieve(q, style=style)
                ev = e.filter_relevant(q, ev)
                self.assertTrue(ev, (style, q))
                if q == "How are answers cited?":
                    blob = " ".join(x["text"] for x in ev).lower()
                    self.assertIn("exact passages", blob, (style, [x["title"] for x in ev]))


class HumanWording(unittest.TestCase):
    def test_unverified_note_is_domain_neutral(self):
        from chatify.answer_status import UNVERIFIED_NOTE
        self.assertNotIn("outcome actually studied", UNVERIFIED_NOTE)
        self.assertIn("Not independently verified", UNVERIFIED_NOTE)
        from chatify.answer_status import answer_note
        self.assertEqual(answer_note({"evidence": EV, "model_status": "invalid_answer"}), "")
        self.assertEqual(answer_note({"evidence": EV, "response_kind": "source_preview"}), "")
        self.assertEqual(answer_note({"evidence": EV, "model_status": "abstained"}), "")
        self.assertTrue(answer_note({"evidence": EV, "model_status": "ok"}))


if __name__ == "__main__":
    unittest.main()
