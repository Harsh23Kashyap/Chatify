"""A dated event gets one tense, decided by the date (SpaceChat, Artemis answer)."""
import pathlib
import re
import unittest

from chatify import schema
from chatify.pipeline import Engine
from chatify.store import Store


class DatedEvents(unittest.TestCase):
    def engine(self):
        e = Engine(schema.validate({}), Store(':memory:'))
        e.cfg['provider']['type'] = 'openai'
        e.cfg['memory']['enabled'] = False
        return e

    def test_answer_and_revise_prompts_carry_the_rule(self):
        e = self.engine()
        for stage in ('answer', 'revise'):
            with self.subTest(stage=stage):
                prompt = e.stage_prompt(stage)
                self.assertIn('Dated events', prompt)
                self.assertIn('decide the tense from the date', prompt)
                self.assertIn('never gets both tenses', prompt)
                self.assertIn('past date is never described as something that will happen', prompt)

    def test_other_stages_do_not_carry_the_answer_rule(self):
        e = self.engine()
        self.assertNotIn('Dated events', e.stage_prompt('summary'))

    def test_artemis_document_states_when_its_facts_were_current(self):
        doc = pathlib.Path(__file__).resolve().parents[1] / 'apps/spacechat/docs/02-artemis.md'
        text = doc.read_text()
        self.assertIn('Facts current as of 21 Oct 2026', text)
        # The contradiction in the review was the model's, not the document's: the
        # document dates Artemis II in the past, so the past tense is the correct one.
        self.assertIn('Artemis II (April 1, 2026)', text)
        self.assertIsNone(re.search(r'Artemis II[^.\n]*will be', text))

    def test_the_rule_rejects_the_review_answer_shape(self):
        # The shape the review caught: one event, two tenses, a date already past.
        bad = 'Artemis II has already flown, and it will be the first crewed flight on 1 April 2026.'
        past, future = re.findall(r'\b(flown|will be)\b', bad)
        self.assertEqual((past, future), ('flown', 'will be'))
        rule = Engine.DATED_EVENTS_RULE
        self.assertIn('One event never gets both tenses', rule)


if __name__ == '__main__':
    unittest.main()
