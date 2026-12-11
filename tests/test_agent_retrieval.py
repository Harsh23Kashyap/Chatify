"""Agent mode has to retrieve the passage each sub-question needs, not one section per document."""
import unittest
from chatify import schema
from chatify.connectors.local_files import chunks
from chatify.pipeline import Engine
from chatify.store import Store

OWNER = "alice"
Q = "What is the rate limit and how do I rotate the key?"

RATE = """## Rate limits

Every key gets 500 requests per minute, measured over a sliding sixty second window. A short burst of up to
fifty requests is allowed above the minute limit before the server answers with HTTP 429 and a Retry-After
header. The limit is applied per key, not per account, so two keys inside one account each carry their own
allowance of five hundred. Clients that keep retrying without honouring Retry-After are blocked for five
minutes and the block is recorded against the key that caused it, which shows up on the usage page the next
morning.
"""

ROTATE = """## Rotating a key

To rotate the key, open the developer settings page, choose Create key, and copy the new secret once. Deploy
the new secret to every service that calls the service, wait for the health check to report green, then revoke
the old key from that same page. The old secret keeps working until you revoke it, so a rotation that skips the
revoke step quietly leaves two live secrets in circulation. Revoking a key invalidates every request still
using it immediately, so rotate before the busy window rather than in the middle of it.
"""

BILL = """## Billing

Invoices are issued on the first day of each month and charged to the card on file. A failed charge retries
three times over ten days before the workspace is suspended for non payment, and the suspension notice goes to
the billing address on the account. Plan changes are prorated to the day, so an upgrade mid month is charged
for the remaining days only, and a downgrade takes effect at the start of the next cycle rather than
immediately.
"""

SUPPORT = """## Support

Support is answered in the community forum on weekdays, and the enterprise plan adds a named contact with a
four hour response target for outages. Ordinary questions usually get an answer within a working day, while
anything about a suspected data loss is escalated to the on call engineer straight away. The forum archive is
searchable and is usually faster than waiting for a reply to a new thread, so search it before posting a
question that has probably been answered already.
"""

TWO = "# Guide\n\n" + RATE + "\n" + ROTATE + "\n" + BILL
FOUR = TWO + "\n" + SUPPORT
FOUR_Q = ("What is the rate limit? How do I rotate the key? When am I billed? "
          "Who do I contact for support?")


def engine(agent=None, text=TWO, source_url=""):
    raw = {"app": {"title": "Retrieval"}, "provider": {"type": "mock"}}
    if agent is not None:
        raw["agent"] = agent
    cfg = schema.validate(raw)
    store = Store(":memory:")
    store.add_upload(OWNER, "api-guide.md", text, source_url)
    return Engine(cfg, store)


def on(text=TWO):
    return engine({"enabled": True, "max_subquestions": 5}, text)


def off(text=TWO):
    return engine(None, text)


class CorpusShape(unittest.TestCase):
    """The fixture only means something if each section is its own chunk."""

    def test_each_section_is_a_separate_chunk(self):
        self.assertEqual(len(chunks(TWO)), 3)
        self.assertEqual(len(chunks(FOUR)), 4)


class SecondPassageIsRetrieved(unittest.TestCase):
    def test_agents_on_returns_both_sections(self):
        got, _ = on().retrieve(Q, owner=OWNER)
        self.assertEqual(len(got), 2)

    def test_agents_on_returns_both_chunk_ids(self):
        got, _ = on().retrieve(Q, owner=OWNER)
        self.assertEqual({e["id"].rsplit("#", 1)[1] for e in got}, {"0", "1"})

    def test_rotation_passage_is_actually_present(self):
        got, _ = on().retrieve(Q, owner=OWNER)
        self.assertTrue(any("revoke" in e["text"].lower() for e in got))

    def test_agents_on_retrieves_more_than_agents_off(self):
        more, _ = on().retrieve(Q, owner=OWNER)
        fewer, _ = off().retrieve(Q, owner=OWNER)
        self.assertGreater(len(more), len(fewer))

    def test_second_passage_survives_the_relative_bar(self):
        got, _ = on().retrieve(Q, owner=OWNER)
        scores = [e["score"] for e in got]
        self.assertEqual(len(scores), 2)
        self.assertGreater(max(scores), min(scores))

    def test_deep_style_also_returns_both_sections(self):
        got, _ = on().retrieve(Q, owner=OWNER, style="deep")
        self.assertEqual(len(got), 2)

    def test_upload_with_an_origin_url_keeps_both_sections(self):
        got, _ = engine({"enabled": True, "max_subquestions": 5},
                        source_url="https://example.test/api-guide").retrieve(Q, owner=OWNER)
        self.assertEqual(len(got), 2)

    def test_unrelated_section_is_not_readmitted(self):
        got, _ = on().retrieve(Q, owner=OWNER)
        self.assertFalse(any("invoices are issued" in e["text"].lower() for e in got))

    def test_four_part_question_gets_four_sections(self):
        got, _ = on(FOUR).retrieve(FOUR_Q, owner=OWNER)
        self.assertEqual(len(got), 4)

    def test_every_sub_question_has_its_passage(self):
        got, _ = on(FOUR).retrieve(FOUR_Q, owner=OWNER)
        blob = " ".join(e["text"].lower() for e in got)
        for needle in ("retry-after", "revoke", "invoices are issued", "community forum"):
            self.assertIn(needle, blob)


class PlanIsPassedThrough(unittest.TestCase):
    """The plan the search used is the plan the gate uses, so the model is asked once per search."""

    def test_helper_uses_the_given_plan(self):
        self.assertIn("What is the rate limit?", on()._queries_with(Q, ["What is the rate limit?"]))

    def test_helper_appends_the_plan_after_the_base_queries(self):
        e = on()
        qs = e._queries_with(Q, ["how do I rotate the key?"])
        self.assertEqual(qs[0], Q)
        self.assertIn("how do I rotate the key?", qs)

    def test_helper_with_the_computed_plan_matches_queries(self):
        e = on()
        self.assertEqual(e._queries_with(Q, e.agent_plan(Q)), e.queries(Q))


if __name__ == "__main__":
    unittest.main()
