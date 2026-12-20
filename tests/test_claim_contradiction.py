"""An answer that cites a passage and then says the opposite of it.

Reported on the hosted demo (19 Dec review, item 6b): the SpaceChat answer said
"Artemis II has not flown yet; it is scheduled to send four astronauts on a
lunar flyby in 2026 [1]" while its only cited passage read "As of 2026, it has
flown two successful missions, Artemis I and Artemis II". The corpus and NASA
agree with each other (NASA release 26-026, 1 April 2026, records the launch), so
the defect is the answer against its own citation, not a stale source.

What these tests can and cannot prove: the local claim ledger is lexical, so it
marks a contradicting claim as supported. The only thing that can catch this is
the model support check, so the check must be asked the right question and its
verdict must reach the reader. Whether a given model notices is not something an
offline test can establish.
"""
import unittest
from unittest.mock import Mock
from chatify import schema
from chatify.pipeline import Engine
from chatify.store import Store

EV = [{'n': 1, 'title': 'Artemis program', 'year': '2026',
       'text': 'As of 2026, it has flown two successful missions, Artemis I and Artemis II, with three more planned through the end of 2028.'}]
ANSWER = 'Artemis II has not flown yet; it is scheduled to send four astronauts on a lunar flyby in 2026 [1].'


class ClaimContradiction(unittest.TestCase):
    def engine(self):
        e = Engine(schema.validate({}), Store(':memory:'))
        e.cfg['provider']['type'] = 'openai'
        e.prompts.save('faithfulness', on=True)
        return e

    def test_default_support_check_asks_about_the_opposite_of_the_passage(self):
        from chatify.prompts import STAGES
        default = STAGES['faithfulness']['default']
        self.assertIn('asserts the opposite of what its cited passage says', default)
        self.assertIn('says an event happened and the answer says it has not', default)

    def test_ledger_alone_does_not_catch_a_contradiction(self):
        # Pins the gap on purpose: the lexical ledger accepts a valid citation,
        # so nothing local stops this sentence. If a deterministic contradiction
        # check is ever added, this test is the one to change.
        rows = Engine.ledger('Artemis II has not flown yet [1].', EV, 'Has Artemis II flown yet?')
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]['supported'], 'the ledger is expected to miss this; the model check is the guard')
        self.assertEqual(rows[0]['bad_numbers'], [])

    def test_contradiction_verdict_reaches_the_reader(self):
        e = self.engine()
        e.provider = Mock()
        e.provider.complete.return_value = 'UNSUPPORTED: the answer says Artemis II has not flown while [1] says it has flown'
        note = e.check_support(ANSWER, EV, context='')
        self.assertIn('may not fully support this', note)
        self.assertIn('Artemis II has not flown', note)
        system, user = [m['content'] for m in e.provider.complete.call_args.args[0]]
        self.assertIn('asserts the opposite of what its cited passage says', system)
        self.assertIn(ANSWER, user)

    def test_the_checker_reads_only_the_passages_the_answer_cites(self):
        # Cost control for the demo: the verdict is short, so it must not wait on
        # every retrieved passage. Uncited answers still send everything.
        e = self.engine()
        e.provider = Mock()
        e.provider.complete.return_value = 'OK'
        extra = [{'n': 2, 'title': 'Unrelated', 'year': '2026', 'text': 'Passage the answer never cites.'}]
        e.check_support(ANSWER, EV + extra, context='')
        user = e.provider.complete.call_args.args[0][1]['content']
        self.assertIn('Artemis program', user)
        self.assertNotIn('Passage the answer never cites', user)
        e.check_support('A claim with no citation at all.', EV + extra, context='')
        user = e.provider.complete.call_args.args[0][1]['content']
        self.assertIn('Passage the answer never cites', user)

    def test_gallery_apps_run_the_support_check_without_opting_in(self):
        cfg = schema.validate({})
        cfg['_shared_gallery_builtin'] = True
        gallery = Engine(cfg, Store(':memory:'))
        gallery.cfg['provider']['type'] = 'openai'
        self.assertTrue(gallery.prompts.enabled('faithfulness') is False, 'the default stays off')
        self.assertTrue(gallery._llm_on('faithfulness'), 'the shared demo still runs the check')

    def test_owner_apps_keep_the_fast_path(self):
        owner = Engine(schema.validate({}), Store(':memory:'))
        owner.cfg['provider']['type'] = 'openai'
        self.assertFalse(owner._llm_on('faithfulness'))

    def test_an_explicit_off_still_wins_on_the_demo(self):
        cfg = schema.validate({})
        cfg['_shared_gallery_builtin'] = True
        gallery = Engine(cfg, Store(':memory:'))
        gallery.cfg['provider']['type'] = 'openai'
        gallery.prompts.save('faithfulness', on=False)
        self.assertFalse(gallery._llm_on('faithfulness'))

    def test_mock_provider_never_runs_the_check(self):
        cfg = schema.validate({})
        cfg['_shared_gallery_builtin'] = True
        gallery = Engine(cfg, Store(':memory:'))
        gallery.cfg['provider']['type'] = 'mock'
        self.assertFalse(gallery._llm_on('faithfulness'))

    def test_support_check_is_off_until_an_app_turns_it_on(self):
        # The hosted SpaceChat never ran the check, which is why the reader saw
        # only the generic not-independently-verified note. Enabling it is a
        # product decision (one more model call per answer), not a default.
        self.assertFalse(Engine(schema.validate({}), Store(':memory:')).prompts.enabled('faithfulness'))


if __name__ == '__main__':
    unittest.main()
