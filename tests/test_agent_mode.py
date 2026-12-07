"""Optional agent mode: a compound question is split into focused sub-questions before retrieval. Off by default."""
import unittest
from chatify import schema, providers
from chatify.pipeline import Engine
from chatify.store import Store


class Recorder:
    """Connector that records every query it receives."""
    def __init__(self):
        self.queries = []
    def search(self, query, k, **kw):
        self.queries.append(query)
        return [{"id": "r%d" % len(self.queries), "title": "Note on " + query[:30], "text": "Passage about " + query,
                 "url": "https://example.test/%d" % len(self.queries), "authors": "", "year": "", "venue": "", "source": "docs", "score": 1.0}]


class Model:
    def __init__(self, reply=None, error=None):
        self.reply, self.error, self.calls = reply, error, []
    def complete(self, messages):
        self.calls.append(messages)
        if self.error:
            raise providers.ProviderError("down")
        return self.reply


def engine(agent=None, provider_type="mock", model=None):
    raw = {}
    if agent is not None:
        raw["agent"] = agent
    cfg = schema.validate(raw)
    cfg["provider"]["type"] = provider_type
    return Engine(cfg, Store(":memory:"), provider=model or object(), connectors={})


Q = "What is the rate limit? How do I rotate the key?"


class Config(unittest.TestCase):
    def test_off_by_default(self):
        self.assertFalse(schema.validate({})["agent"]["enabled"])

    def test_default_limit_is_three(self):
        self.assertEqual(schema.validate({})["agent"]["max_subquestions"], 3)

    def test_accepts_valid_block(self):
        self.assertTrue(schema.validate({"agent": {"enabled": True, "max_subquestions": 2}})["agent"]["enabled"])

    def test_rejects_unknown_key(self):
        with self.assertRaises(schema.ConfigError):
            schema.validate({"agent": {"enabled": True, "tools": ["x"]}})

    def test_rejects_non_boolean_enabled(self):
        with self.assertRaises(schema.ConfigError):
            schema.validate({"agent": {"enabled": "yes"}})

    def test_rejects_bad_limits(self):
        for bad in (0, 6, 2.5, True, "3"):
            with self.subTest(bad=bad), self.assertRaises(schema.ConfigError):
                schema.validate({"agent": {"enabled": True, "max_subquestions": bad}})

    def test_rejects_non_mapping(self):
        with self.assertRaises(schema.ConfigError):
            schema.validate({"agent": True})

    def test_editor_schema_lists_agent_block(self):
        from chatify.configdoctor import editor_schema
        self.assertIn("agent", editor_schema()["properties"])


class BuildWithAI(unittest.TestCase):
    def test_agent_block_is_not_a_model_written_build_part(self):
        from chatify import buildjobs
        self.assertNotIn("config:agent", [name for name, _ in buildjobs.PARTS])

    def test_other_config_blocks_are_still_build_parts(self):
        from chatify import buildjobs
        self.assertIn("config:provider", [name for name, _ in buildjobs.PARTS])


class Planning(unittest.TestCase):
    def test_off_returns_no_plan(self):
        self.assertEqual(engine().agent_plan(Q), [])

    def test_off_queries_unchanged(self):
        self.assertEqual(engine().queries(Q), [Q])

    def test_splits_on_question_marks(self):
        self.assertEqual(engine({"enabled": True}).agent_plan(Q), ["What is the rate limit?", "How do I rotate the key?"])

    def test_splits_on_and_before_question_word(self):
        plan = engine({"enabled": True}).agent_plan("What is the limit and how do I raise it?")
        self.assertEqual(len(plan), 2)
        self.assertTrue(plan[1].lower().startswith("how do i raise it"))

    def test_does_not_split_plain_and(self):
        self.assertEqual(engine({"enabled": True}).agent_plan("Compare salt and pepper in cooking"), [])

    def test_single_question_makes_no_plan(self):
        self.assertEqual(engine({"enabled": True}).agent_plan("What is the rate limit?"), [])

    def test_limit_caps_sub_questions(self):
        plan = engine({"enabled": True, "max_subquestions": 2}).agent_plan("A one? B two? C three? D four?")
        self.assertEqual(len(plan), 2)

    def test_empty_question(self):
        self.assertEqual(engine({"enabled": True}).agent_plan("   "), [])

    def test_queries_search_whole_question_then_parts(self):
        qs = engine({"enabled": True}).queries(Q)
        self.assertEqual(qs[0].rstrip("?"), Q.rstrip("?"))
        self.assertEqual(len(qs), 3)

    def test_duplicates_are_dropped(self):
        self.assertEqual(engine({"enabled": True}).agent_plan("What is it? what is it?"), [])


class WithModel(unittest.TestCase):
    def test_model_plan_is_used(self):
        m = Model("What is the rate limit?\nHow do I rotate the key?")
        plan = engine({"enabled": True}, "openai", m).agent_plan(Q)
        self.assertEqual(plan, ["What is the rate limit?", "How do I rotate the key?"])
        self.assertEqual(len(m.calls), 1)

    def test_model_prompt_states_the_limit_and_keeps_question_as_data(self):
        m = Model("a\nb")
        engine({"enabled": True, "max_subquestions": 2}, "openai", m).agent_plan(Q)
        self.assertIn("at most 2", m.calls[0][0]["content"])
        self.assertEqual(m.calls[0][1]["content"], Q)

    def test_bad_model_output_falls_back_to_split(self):
        m = Model("1. rate limit\n2. rotate\n3. x\n4. y")
        self.assertEqual(len(engine({"enabled": True}, "openai", m).agent_plan(Q)), 2)

    def test_provider_error_falls_back_to_split(self):
        self.assertEqual(len(engine({"enabled": True}, "openai", Model(error=True)).agent_plan(Q)), 2)

    def test_model_returning_question_unchanged_means_no_plan_from_model(self):
        m = Model("What is the rate limit?")
        self.assertEqual(engine({"enabled": True}, "openai", m).agent_plan("What is the rate limit?"), [])

    def test_off_never_calls_model(self):
        m = Model("a\nb")
        engine(None, "openai", m).agent_plan(Q)
        self.assertEqual(m.calls, [])


class EndToEnd(unittest.TestCase):
    def run_retrieve(self, agent):
        cfg = schema.validate({"agent": agent} if agent is not None else {})
        cfg["sources"] = [{"id": "docs", "type": "local_files", "path": "."}]
        rec = Recorder()
        e = Engine(cfg, Store(":memory:"), provider=object(), connectors={"docs": rec})
        found, errors = e.retrieve(Q)
        return rec, found

    def test_agent_on_searches_each_sub_question(self):
        rec, found = self.run_retrieve({"enabled": True})
        joined = " ".join(rec.queries).lower()
        self.assertIn("rate limit", joined)
        self.assertIn("rotate the key", joined)
        self.assertGreaterEqual(len(rec.queries), 3)

    def test_agent_off_searches_once_per_default_ladder(self):
        rec, _ = self.run_retrieve(None)
        self.assertEqual(len(rec.queries), 1)

    def test_agent_on_keeps_evidence_deduplicated(self):
        _, found = self.run_retrieve({"enabled": True})
        urls = [x["url"] for x in found]
        self.assertEqual(len(urls), len(set(urls)))


if __name__ == "__main__":
    unittest.main()
