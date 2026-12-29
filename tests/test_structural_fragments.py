"""A lead-in, a list label or a table pipe is structure, not an uncited claim.

The 29 December review's dominant failure: whole answers withheld because the
sentence introducing a list carried no citation. These cases pin that the class
is not treated as an uncited claim, and that a substantive uncited sentence
still is.
"""
import unittest
from unittest.mock import Mock

from chatify import schema
from chatify.pipeline import Engine
from gate_support import gate_off
from chatify.store import Store

EV = [{'n': 1, 'title': 'Spaghetti alla Carbonara', 'year': '',
       'text': 'Ingredients: 320g spaghetti, 6 egg yolks, 150g bacon, 50g pecorino. Method: boil the water, fry the bacon, mix the eggs through off the heat.'}]
LEAD_IN = 'To make Spaghetti Carbonara, you will need the following ingredients and follow these steps:'
CITED = 'Boil the water, fry the bacon and mix the eggs through off the heat. [1]'
UNCITED_CLAIM = 'Carbonara was invented in the United States during the second world war by a chef.'


class StructuralFragmentTests(unittest.TestCase):
    def test_the_fragments_the_review_named_are_structure(self):
        for text in (LEAD_IN, '|', '|---|---|', '## Method', 'Ingredients:'):
            self.assertTrue(Engine.structural_fragment(text), text)

    def test_a_real_sentence_is_not_structure(self):
        for text in (CITED, UNCITED_CLAIM, 'The halo is a cockpit protection system. [1]',
                     'Here are several excellent papers that guarantee success.'):
            self.assertFalse(Engine.structural_fragment(text), text)

    def engine(self):
        e = Engine(schema.validate({}), Store(':memory:'))
        e.cfg['provider']['type'] = 'openai'
        e.cfg['memory']['enabled'] = False
        e.prompts.save('faithfulness', on=True)
        gate_off(e)
        e.provider = Mock()
        return e

    def test_the_ledger_does_not_call_the_lead_in_uncited(self):
        rows = Engine.ledger(LEAD_IN + '\n\n' + CITED, EV, 'how do I make carbonara?')
        lead = [r for r in rows if r['claim'].startswith('To make')]
        self.assertEqual(len(lead), 1)
        self.assertFalse(lead[0]['uncited'])
        self.assertTrue(all(not r['uncited'] for r in rows if r['claim'] == CITED.replace(' [1]', '')))

    def test_a_substantive_uncited_sentence_is_still_uncited(self):
        rows = Engine.ledger(LEAD_IN + '\n\n' + CITED + '\n\n' + UNCITED_CLAIM, EV, 'how do I make carbonara?')
        flagged = [r for r in rows if r['uncited']]
        self.assertEqual([r['claim'] for r in flagged], [UNCITED_CLAIM])

    def test_a_lead_in_is_its_own_row_and_not_glued_to_the_first_item(self):
        rows = Engine.ledger(LEAD_IN + '\n\n' + CITED, EV, 'how do I make carbonara?')
        claims = [r['claim'] for r in rows]
        self.assertIn(LEAD_IN, claims)
        self.assertIn(CITED.replace(' [1]', ''), claims)


if __name__ == '__main__':
    unittest.main()
