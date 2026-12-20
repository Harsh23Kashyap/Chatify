"""A reader's word for the source's word must still find the passage.

Live report 2026-12-21 (SpaceChat): "What are Mars's moons called?" was withheld
although the source answers it, because the source says "natural satellites" and
keyword retrieval plus the relevance gate only knew the reader's word "moons".

These are retrieval checks against the app's own source file. No model calls.
"""
import os
import unittest
from chatify import schema, synonyms
from chatify.pipeline import Engine
from chatify.store import Store

APP = os.path.join(os.path.dirname(__file__), "..", "apps/spacechat/app.yaml")


def engine():
    cfg = schema.load(APP)
    cfg["provider"] = {"type": "mock"}
    return Engine(cfg, Store(":memory:"))


def texts(ev):
    return " ".join((e.get("text") or "") for e in ev).lower()


class SynonymMap(unittest.TestCase):
    def test_reader_word_becomes_a_search_variant(self):
        v = synonyms.variants("What are Mars's moons called?")
        self.assertTrue(any("satellites" in x for x in v), v)

    def test_source_word_maps_back_to_the_reader_word(self):
        v = synonyms.variants("How many natural satellites does Mars have?")
        self.assertTrue(any("moons" in x for x in v), v)

    def test_question_without_a_pair_is_untouched(self):
        self.assertEqual(synonyms.variants("Why does Mars look red?"), [])
        self.assertEqual(synonyms.terms("Why does Mars look red?"), [])

    def test_gate_vocabulary_matches_the_search_vocabulary(self):
        self.assertIn("satellite", synonyms.terms("What are Mars's moons called?"))


class MoonsAreFound(unittest.TestCase):
    def test_moons_question_retrieves_the_answering_passage(self):
        e = engine()
        q = "What are Mars's moons called?"
        ev, _ = e.retrieve(q, style="standard")
        ev = e.filter_relevant(q, ev)
        self.assertIn("phobos and deimos", texts(ev))

    def test_how_many_moons_also_finds_it(self):
        e = engine()
        q = "How many moons does Mars have?"
        ev, _ = e.retrieve(q, style="standard")
        ev = e.filter_relevant(q, ev)
        self.assertIn("phobos and deimos", texts(ev))


class IssAlias(unittest.TestCase):
    def test_iss_expands_to_the_source_wording(self):
        v = synonyms.variants("How far is the ISS from Earth?")
        self.assertTrue(any("International space station" in x for x in v), v)

    def test_the_answering_chunk_is_found_by_the_expanded_query(self):
        e = engine()
        conn = e.connectors["reference"]
        hits = conn.search("How far is the International space station from Earth?", 8)
        self.assertTrue([h for h in hits if "400 kilometres" in (h.get("text") or "")], [h.get("id") for h in hits])

    def test_the_gate_now_keeps_it(self):
        # This was the documented limit: the chunk was found by the alias query but
        # the relevance gate's relative cutoff dropped it, because every passage was
        # judged against one question form. The gate now judges each form (the
        # reader's question, the gate vocabulary and the synonym variants) and keeps
        # the union, so the answering passage survives.
        e = engine()
        q = "How far is the ISS from Earth?"
        ev, _ = e.retrieve(q, style="standard")
        blob = " ".join((x.get("text") or "") for x in ev).lower()
        self.assertIn("400 kilometres", blob)


class UnsupportedControlsStayHonest(unittest.TestCase):
    def test_question_the_source_cannot_answer_still_retrieves_nothing(self):
        e = engine()
        ev, _ = e.retrieve("What is the capital of France?", style="standard")
        ev = e.filter_relevant("What is the capital of France?", ev)
        self.assertEqual(ev, [])

    def test_synonyms_do_not_inject_the_moons_passage_into_other_questions(self):
        e = engine()
        for q in ("Why does Mars look red?", "What is Mars's surface gravity?"):
            with self.subTest(q=q):
                ev, _ = e.retrieve(q, style="standard")
                ev = e.filter_relevant(q, ev)
                self.assertNotIn("phobos and deimos", texts(ev))

    def test_ordinary_question_keeps_its_evidence(self):
        e = engine()
        q = "Why does Mars look red?"
        ev, _ = e.retrieve(q, style="standard")
        ev = e.filter_relevant(q, ev)
        self.assertTrue(ev)
        self.assertIn("red planet", texts(ev))

    def test_queries_without_a_pair_are_unchanged(self):
        e = engine()
        self.assertEqual(e.queries("Why does Mars look red?"), e._base_queries_plain("Why does Mars look red?"))


if __name__ == "__main__":
    unittest.main()
