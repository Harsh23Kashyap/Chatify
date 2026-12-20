"""The support check must accept a simpler name for a named substance.

Reported live (20 Dec): SpaceChat withheld "Why does Mars look red?" even though
the retrieved passage gave the cause. The checker rejected the answer because it
said "commonly known as rust" where the passage says "iron(III) oxide (nanophase
Fe2O3) and goethite", so a correct plain-language answer failed as unsupported
precision. The prompt now allows a simpler name for a specific substance when the
mechanism matches, and asks for the passage's own words before a contradiction,
so a rejection can be inspected.

These tests pin the prompt contract and keep the check fail-closed: a genuine
gap is still reported, and a rejected repair still withholds.
"""
import unittest

from chatify import schema
from chatify.pipeline import Engine
from chatify.prompts import STAGES
from chatify.store import Store


class ParaphraseAllowance(unittest.TestCase):
    def setUp(self):
        self.text = STAGES['faithfulness']['default']

    def test_simpler_name_for_a_named_substance_is_supported(self):
        self.assertIn('simpler plain-language name for a specific substance or process', self.text)
        self.assertIn('the mechanism is the same one the passage gives', self.text)
        self.assertIn('iron(III) oxide', self.text)
        self.assertIn('rust', self.text)

    def test_allowance_is_narrow(self):
        # Not general permission to gloss: no added claim, quantity, date or scope.
        self.assertIn('This covers a simpler name for a named substance or process only', self.text)
        self.assertIn('not permission to generalise', self.text)
        self.assertIn('quantity, date, effect or scope the passage does not give', self.text)

    def test_contradiction_must_quote_the_passage(self):
        self.assertIn("quote the passage's own words", self.text)
        self.assertIn('copied exactly', self.text)
        self.assertIn('Do not report a claim as unsupported without such a quote', self.text)


class StillFailClosed(unittest.TestCase):
    """A real gap keeps its rejection, and a rejected repair still withholds."""

    def engine(self, reply):
        cfg = schema.validate({'sources': [], 'provider': {'type': 'openai', 'model': 'm', 'base_url': 'http://x'},
                               'storage': {'path': ':memory:'}})
        cfg['_dir'] = ''
        engine = Engine(cfg, Store(':memory:'))
        engine.prompts._d = {'text': {}, 'on': {'faithfulness': True}}
        engine.provider.complete = lambda messages, **kw: reply
        return engine

    EV = [{'n': 1, 'title': 'Mars', 'text': 'The red-orange appearance of the Martian surface is caused by '
                                             'iron(III) oxide (nanophase Fe2O3) and goethite.'}]

    def test_real_gap_is_still_reported(self):
        engine = self.engine('UNSUPPORTED: the answer states a mass in kilograms that no passage gives.')
        note = engine.check_support('Mars has a mass of 6.4e23 kg [1].', self.EV)
        self.assertTrue(note.startswith('Note: the sources may not fully support this:'), note)

    def test_supported_answer_passes(self):
        engine = self.engine('OK')
        self.assertEqual(engine.check_support('Mars looks red because of iron oxide [1].', self.EV), '')

    def test_rejected_repair_still_withholds(self):
        # The Mars mechanism exactly: a repaired candidate that is locally clean
        # is still withheld when the support recheck rejects it. The allowance for
        # a simpler name must not turn this into an accepted answer.
        engine = self.engine(None)
        replies = iter(['Mars looks red because of iron(III) oxide on its surface [1].',
                        'UNSUPPORTED: the passage gives no such claim.'])
        engine.provider.complete = lambda messages, **kw: next(replies)
        diag = {}
        answer, evidence, ledger, note = engine.repair_support(
            'Mars looks red because it is covered in rust [1].', self.EV, 'Why does Mars look red?',
            'Note: the sources may not fully support this: unsupported precision in rust', diag=diag)
        self.assertEqual(note, 'Note: an unsupported answer was withheld because its repair could not be verified against the sources.')
        self.assertEqual(diag.get('reason'), 'recheck_rejected')


if __name__ == '__main__':
    unittest.main(verbosity=2)
