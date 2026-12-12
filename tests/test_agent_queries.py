"""Agent mode must add sub-questions on top of the normal queries, and the fallback split must stay clean."""
import unittest
from chatify import schema
from chatify.pipeline import Engine
from chatify.store import Store

WIKI = [{"id": "wikipedia", "type": "wikipedia", "label": "Wikipedia", "lang": "en"}]
LONG = "How long does a vegetable stir fry take on a weeknight? What oil works best for a wok?"


class Model:
    def __init__(self, reply):
        self.reply, self.calls = reply, []
    def complete(self, messages):
        self.calls.append(messages)
        return self.reply


def engine(agent=None, sources=None, provider="mock", model=None, rewrite=None):
    raw = {}
    if agent is not None:
        raw["agent"] = agent
    if sources:
        raw["sources"] = sources
    cfg = schema.validate(raw)
    cfg["provider"]["type"] = provider
    if rewrite is not None:
        cfg["retrieval"]["query_rewrite"] = rewrite
    return Engine(cfg, Store(":memory:"), provider=model or object())


class AgentKeepsBaseQueries(unittest.TestCase):
    def test_agents_on_still_emits_keyword_ladder(self):
        on = engine({"enabled": True}, WIKI).queries(LONG)
        off = engine(None, WIKI).queries(LONG)
        for q in off:
            self.assertIn(q, on)

    def test_agents_on_adds_sub_questions_after_base(self):
        on = engine({"enabled": True}, WIKI).queries(LONG)
        off = engine(None, WIKI).queries(LONG)
        self.assertEqual(on[:len(off)], off)
        self.assertGreater(len(on), len(off))

    def test_whole_question_stays_first(self):
        on = engine({"enabled": True}, WIKI).queries(LONG)
        self.assertEqual(on[0], LONG)

    def test_sub_questions_present(self):
        on = engine({"enabled": True}, WIKI).queries(LONG)
        self.assertIn("What oil works best for a wok?", on)

    def test_agents_off_unchanged(self):
        self.assertEqual(engine(None, WIKI).queries("Tomato?"), engine({"enabled": False}, WIKI).queries("Tomato?"))

    def test_no_duplicate_queries_with_agents_on(self):
        on = engine({"enabled": True}, WIKI).queries(LONG)
        keys = [Engine._query_key(q) for q in on]
        self.assertEqual(len(keys), len(set(keys)))

    def test_model_rewrite_survives_agents_on(self):
        m = Model("alpha beta\ngamma")
        e = engine({"enabled": True}, provider="openai", model=m, rewrite=True)
        qs = e.queries("What is it? How do I use it?")
        self.assertIn("alpha beta", qs)
        self.assertIn("gamma", qs)


class FallbackSplitPunctuation(unittest.TestCase):
    def split(self, q):
        return engine({"enabled": True, "max_subquestions": 5}).agent_plan(q)

    def test_statement_part_gets_no_question_mark(self):
        parts = self.split("Summarize the policy; what is the refund window?")
        self.assertEqual(parts[0], "Summarize the policy")
        self.assertEqual(parts[1], "what is the refund window?")

    def test_question_words_get_question_mark(self):
        for part in self.split("What is the limit and how do I raise it?"):
            self.assertTrue(part.endswith("?"), part)

    def test_no_double_question_mark(self):
        for part in self.split("What is it? How does it work?"):
            self.assertFalse(part.endswith("??"), part)

    def test_duplicate_with_different_punctuation_dropped(self):
        self.assertEqual(self.split("What is it? what is it."), [])

    def test_duplicate_with_trailing_spaces_dropped(self):
        self.assertEqual(self.split("What is the fee?  what is the fee ?"), [])


if __name__ == "__main__":
    unittest.main()
