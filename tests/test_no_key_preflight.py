"""A missing model key is reported before any retrieval runs."""
import unittest
from unittest import mock
from chatify import pipeline, providers, schema
from chatify.store import Store
from gate_support import NoKeyGate


def engine():
    return pipeline.Engine(schema.validate({"provider": {"type": "openai", "model": "gpt-4o-mini",
                                                         "api_key_env": "OPENAI_API_KEY"}}),
                           Store(":memory:"))


class NoKeyPreflight(NoKeyGate):
    real_key_gate = True  # the gate's own case, so it sees the real rule
    def test_missing_key_short_circuits_before_retrieval(self):
        e = engine()
        with mock.patch.object(providers, "_key", return_value=""), \
             mock.patch.object(pipeline.Engine, "retrieve", side_effect=AssertionError("retrieval must not run")):
            events = list(e.ask_stream("local", None, "How are answers cited?"))
        stages = [d.get("stage") for k, d in events if k == "progress"]
        done = [d for k, d in events if k == "done"][0]
        self.assertEqual(events[0][1]["stage"], "key", "the first thing reported must be the key check")
        self.assertNotIn("sources", stages, "no source retrieval may run without a key")
        self.assertEqual(done["model_status"], "no_key")
        self.assertEqual(done["response_kind"], "no_key")
        self.assertEqual(done["evidence"], [])
        self.assertEqual(done["followups"], [])

    def test_key_present_still_retrieves(self):
        e = engine()
        called = {}
        def fake_retrieve(*a, **k):
            called["yes"] = True
            return ([], {})
        with mock.patch.object(providers, "_key", return_value="sk-test"), \
             mock.patch.object(pipeline.Engine, "retrieve", side_effect=fake_retrieve):
            list(e.ask_stream("local", None, "What is Chatify?"))
        self.assertTrue(called.get("yes"), "retrieval must run when a key is present")

    def test_preview_request_skips_the_key_gate(self):
        e = engine()
        with mock.patch.object(providers, "_key", return_value=""), \
             mock.patch.object(pipeline.Engine, "retrieve", return_value=([], {})):
            events = list(e.ask_stream("local", None, "What is Chatify?", force_preview=True))
        done = [d for k, d in events if k == "done"][0]
        self.assertNotEqual(done["response_kind"], "no_key", "an explicit source-only request must not be refused")


if __name__ == "__main__":
    unittest.main()
