"""A passage list is not an answer, so it must not be verified as one.

Reported while diagnosing the Mars false positive: one withhold came back as
`local_ledger_rejected` where the draft had already degraded to "The answer
could not be fully checked. Here are the cited source passages instead." The
support check then read that passage list as a set of uncited claims, the repair
ran on it, and the reader got a refusal in place of an honest passage list on a
question whose evidence was fine.

The fallback now marks the answer as degraded, which skips the support check and
the repair: the text already says it could not be checked, so there is nothing to
verify and nothing to withhold. A real gap in a real answer still withholds.
"""
import unittest
from unittest.mock import Mock, patch

from chatify import schema
from chatify.pipeline import Engine, _DEGRADED_WHY
from chatify.store import Store

EV = [{'n': 1, 'title': 'Mars', 'year': '2026',
       'text': 'Mars is approximately half the diameter of Earth or twice that of the Moon. '
               'The red-orange appearance of the Martian surface is caused by iron(III) oxide.'}]
# Two uncited numeric sentences: enough for _drop_uncited_numbers to gut the
# answer and substitute the passage list.
GUTTED = ('Mars is a rocky planet [1]. Mars is 6,779 km across. It has 2 moons. '
          'Its atmosphere is 95 percent carbon dioxide.')
BAD = 'Mars looks red because of methane ice [1].'
WITHHELD = 'Note: an unsupported answer was withheld because its repair could not be verified against the sources.'


class DegradedAnswer(unittest.TestCase):
    def engine(self):
        e = Engine(schema.validate({'provider': {'type': 'openai', 'model': 'm', 'base_url': 'http://x'}}),
                   Store(':memory:'))
        e.cfg['provider']['type'] = 'openai'
        e.cfg['memory']['enabled'] = False
        e.provider = Mock()
        return e

    def test_recognises_the_fallback_and_nothing_else(self):
        self.assertTrue(Engine._degraded_answer(_DEGRADED_WHY))
        self.assertTrue(Engine._degraded_answer('\n' + _DEGRADED_WHY + '\n\n- Mars is a planet [1].'))
        self.assertFalse(Engine._degraded_answer('Mars looks red because of iron oxide [1].'))
        self.assertFalse(Engine._degraded_answer(''))

    def test_degraded_answer_is_not_verified_and_not_withheld(self):
        e = self.engine()
        chat = e.store.new_chat('u')
        e.provider.stream.return_value = iter([GUTTED])
        e.provider.complete.return_value = '{"replacements": {}}'
        with patch.object(e, 'retrieve', return_value=(EV, {})), \
             patch.object(e, 'filter_relevant', side_effect=lambda q, x: x), \
             patch.object(e, 'revise', side_effect=lambda a, *args, **kw: a), \
             patch.object(e, 'check_support', return_value='Note: the sources may not fully support this: x') as check, \
             patch.object(e, 'followups', return_value=[]):
            events = list(e.ask_stream('u', chat, 'How big is Mars?'))
        result = next(v for k, v in events if k == 'done')
        self.assertNotEqual(result['model_status'], 'invalid_answer')
        self.assertIn('could not be fully checked', result['answer'])
        self.assertNotIn('withheld', result['answer'])
        check.assert_not_called()

    def test_real_gap_in_a_real_answer_still_withholds(self):
        e = self.engine()
        e.provider.complete.return_value = '{"replacements": {}}'
        e.check_support = Mock(return_value='Note: the sources may not fully support this: methane ice is not in the passage')
        answer, evidence, ledger, note = e.repair_support(
            BAD, EV, 'Why does Mars look red?',
            'Note: the sources may not fully support this: methane ice is not in the passage')
        self.assertEqual(note, WITHHELD)
        self.assertIn('I could not verify an answer', answer)


if __name__ == '__main__':
    unittest.main(verbosity=2)
