"""QA slice A (2026-12-26): related questions, abstention, cancel, partial failure."""
import unittest
from unittest.mock import Mock
from chatify import schema
from chatify.pipeline import Engine
from chatify.store import Store

EV = [{"n": 1, "title": "About", "text": "Chatify answers cite the exact passages used.",
       "url": "about.md", "source": "docs", "year": ""}]
RELATED = ["Which passages does an answer cite?"]


def engine(answer="Chatify answers cite the exact passages used [1]."):
    cfg = schema.validate({"provider": {"type": "openai", "model": "gpt-4o-mini"},
                           "memory": {"enabled": False}, "sources": []})
    e = Engine(cfg, Store(":memory:"))
    e._llm_on = lambda key: False
    e.missing_key = lambda: False
    e.provider = Mock()
    e.provider.complete.return_value = answer
    e.provider.stream.return_value = iter([answer])
    e.retrieve = lambda *a, **kw: (list(EV), {})
    e.filter_relevant = lambda q, x, **kw: x
    e.check_support = lambda *a, **kw: ""
    e.followups = Mock(return_value=list(RELATED))
    return e


def done(e, chat, **kw):
    return [d for k, d in e.ask_stream("u", chat, "How are answers cited?", **kw) if k == "done"]


class RelatedPersistence(unittest.TestCase):
    def test_related_saved_with_turn(self):
        e = engine(); chat = e.store.new_chat("u")
        r = done(e, chat)[0]
        self.assertEqual(r["followups"], RELATED)
        self.assertEqual(e.store.get_state("u", "followups-" + r["id"]), RELATED)

    def test_abstention_related_uses_retrieved_passages(self):
        # A real abstention clears evidence from the answer; related
        # suggestions ("what the sources do cover") must still be built
        # from the retrieved passages instead of being dead code.
        e = engine("ABSTAIN\nThe sources do not cover this.")
        r = done(e, e.store.new_chat("u"))[0]
        self.assertEqual(r["model_status"], "abstained")
        self.assertEqual(r["evidence"], [])
        self.assertEqual(r["followups"], RELATED)
        self.assertTrue(e.followups.call_args[0][2])  # evidence passed through

    def test_followup_failure_does_not_lose_answer(self):
        e = engine(); e.followups = Mock(side_effect=RuntimeError("boom"))
        chat = e.store.new_chat("u")
        r = done(e, chat)[0]
        self.assertEqual(r["followups"], [])
        self.assertEqual(len(e.store.turns("u", chat)), 1)

    def test_cancelled_reply_is_not_saved(self):
        e = engine(); chat = e.store.new_chat("u")
        events = list(e.ask_stream("u", chat, "How are answers cited?",
                                   cancelled=lambda: True))
        self.assertEqual([k for k, _ in events if k == "done"], [])
        self.assertIn(("error", "Stopped"), events)
        self.assertEqual(e.store.turns("u", chat), [])


if __name__ == "__main__":
    unittest.main()
