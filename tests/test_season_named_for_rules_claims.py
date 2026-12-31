"""A rules answer must name the season, and never present a superseded rule as current."""
import unittest

from chatify import schema
from chatify.pipeline import Engine
from chatify.store import Store


def system_for(question):
    e = Engine(schema.validate({'sources': []}), Store(':memory:'))
    return e.prompt(question, [], 'standard', [], '')[0]['content']


class SeasonForRulesClaims(unittest.TestCase):
    def test_a_rules_question_is_told_to_name_the_season(self):
        s = system_for('Is DRS still used under the 2026 Formula 1 rules?')
        self.assertIn('name the season or edition', s)
        self.assertIn('superseded rule', s)

    def test_a_current_state_question_counts(self):
        self.assertIn('name the season or edition', system_for('Is that allowed this season?'))

    def test_an_unrelated_question_is_untouched(self):
        self.assertNotIn('name the season or edition', system_for('Summarise this poem about winter.'))

    def test_the_old_rule_is_still_answered_as_history(self):
        s = system_for('What are the regulations for pit stops?')
        self.assertIn('present the earlier rule only as history', s)


if __name__ == '__main__':
    unittest.main()
