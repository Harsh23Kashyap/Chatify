"""Agent mode sub-questions must be clean, and a model-written sub-question must stay on the question it came from."""
import re
import unittest
from chatify import schema
from chatify.pipeline import Engine
from chatify.store import Store


class Model:
    def __init__(self, reply):
        self.reply, self.calls = reply, []
    def complete(self, messages):
        self.calls.append(messages)
        return self.reply


def engine(agent=None, provider="mock", model=None):
    raw = {}
    if agent is not None:
        raw["agent"] = agent
    cfg = schema.validate(raw)
    cfg["provider"]["type"] = provider
    return Engine(cfg, Store(":memory:"), provider=model or object())


def splitter(limit=5):
    return engine({"enabled": True, "max_subquestions": limit})


def planner(reply, limit=5):
    return engine({"enabled": True, "max_subquestions": limit}, provider="openai", model=Model(reply))


class FallbackSplitIsClean(unittest.TestCase):
    """The mock splitter used to hand back pieces that still carried their joining comma."""

    def test_trailing_comma_removed_before_question_mark(self):
        parts = splitter().agent_plan("What is stir fry, and how long does it take?")
        self.assertEqual(parts[0], "What is stir fry?")

    def test_no_part_ends_with_comma_question_mark(self):
        parts = splitter().agent_plan("What is stir fry, and how long does it take?")
        for part in parts:
            self.assertIsNone(re.search(r",\s*\?$", part), part)

    def test_statement_part_loses_trailing_comma(self):
        parts = splitter().agent_plan("Summarize the policy, and what is the refund window?")
        self.assertEqual(parts[0], "Summarize the policy")

    def test_leading_conjunction_dropped(self):
        parts = splitter().agent_plan("Summarize the policy; and what is the refund window?")
        self.assertEqual(parts[1], "what is the refund window?")

    def test_leading_conjunction_dropped_after_question_mark(self):
        parts = splitter().agent_plan("What is the limit; and how do I raise it?")
        self.assertEqual(parts[1], "how do I raise it?")

    def test_space_before_comma_cleaned(self):
        parts = splitter().agent_plan("What is stir fry , and how long does it take?")
        self.assertEqual(parts[0], "What is stir fry?")

    def test_no_part_carries_edge_punctuation(self):
        for q in ("What is stir fry, and how long does it take?",
                  "Summarize the policy; and what is the refund window?",
                  "What is the limit; and how do I raise it?"):
            for part in splitter().agent_plan(q):
                body = part[:-1] if part.endswith("?") else part
                self.assertEqual(body, body.strip(" ,;:."), part)

    def test_duplicate_after_cleanup_is_dropped(self):
        self.assertEqual(splitter().agent_plan("What is stir fry,? what is stir fry?"), [])


class ModelSubQuestionsStayOnTopic(unittest.TestCase):
    """A model-written sub-question that shares nothing with the question is drift, not coverage."""

    Q = "What is the rate limit? How do I rotate the key?"

    def test_off_topic_part_dropped(self):
        plan = planner("What is the rate limit?\nHow do I rotate the key?\nWhat are the best pizza toppings in Naples?").agent_plan(self.Q)
        self.assertEqual(plan, ["What is the rate limit?", "How do I rotate the key?"])

    def test_all_parts_off_topic_falls_back_to_the_splitter(self):
        plan = planner("What are the best pizza toppings in Naples?\nHow tall is Mount Everest?").agent_plan(self.Q)
        self.assertEqual(plan, ["What is the rate limit?", "How do I rotate the key?"])

    def test_stopword_overlap_does_not_count(self):
        self.assertEqual(planner("What is it?").agent_plan("What is the rate limit?"), [])

    def test_drift_that_drops_the_subject_is_rejected(self):
        self.assertEqual(planner("How do I rotate the key?").agent_plan("How long does a vegetable stir fry take on a weeknight?"), [])

    def test_on_topic_rewrite_survives_next_to_drift(self):
        plan = planner("What is the rate limit per minute?\nWhat are the best pizza toppings in Naples?").agent_plan(self.Q)
        self.assertEqual(plan, ["What is the rate limit per minute?"])


if __name__ == "__main__":
    unittest.main()
