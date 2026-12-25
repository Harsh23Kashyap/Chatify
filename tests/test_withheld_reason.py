"""A withheld answer keeps the reason and the failed sentence with the turn."""
import unittest
from unittest.mock import Mock, patch
from chatify import schema
from chatify.pipeline import Engine
from chatify.store import Store

BAD = 'For your farm, apply the F2 recommended NPK dose. [1]'
EV = [{'n': 1, 'title': 'Tomato trial', 'year': '2026', 'text': 'Fruit yield increased with fertilization at F2 and F3 doses.'}]
NOTE = 'Note: the sources may not fully support this: farm recommendation not established'


class WithheldReason(unittest.TestCase):
    def engine(self):
        e = Engine(schema.validate({}), Store(':memory:'))
        e.cfg['provider']['type'] = 'openai'
        e.cfg['memory']['enabled'] = False
        e.provider = Mock()
        e.missing_key = lambda: False  # this case is about the withhold record, not the key gate
        return e

    def ask(self, streaming=True):
        e = self.engine()
        chat = e.store.new_chat('u')
        e.provider.complete.side_effect = lambda *a, **k: '{"replacements":{}}'
        e.provider.stream.side_effect = lambda *a, **k: iter([BAD[:25], BAD[25:]])
        with patch.object(e, 'retrieve', return_value=(EV, {})), \
             patch.object(e, 'filter_relevant', side_effect=lambda q, x: x), \
             patch.object(e, 'revise', side_effect=lambda a, *args, **kw: a), \
             patch.object(e, '_fix', side_effect=lambda a, v, l, *args, **kw: (a, v, l)), \
             patch.object(e, 'check_support', return_value=NOTE), \
             patch.object(e, 'followups', return_value=[]):
            if streaming:
                events = list(e.ask_stream('u', chat, 'Farm dosage?'))
                result = next(v for k, v in events if k == 'done')
            else:
                result = e.ask('u', chat, 'Farm dosage?')
        return e, result

    def test_the_turn_keeps_the_reason_and_the_failed_sentence(self):
        for streaming in (True,):
            with self.subTest(streaming=streaming):
                e, result = self.ask(streaming)
                self.assertEqual(result['model_status'], 'invalid_answer')
                saved = e.store.turn('u', result['id'])
                for turn in (result, saved):
                    record = turn.get('withheld')
                    self.assertIsInstance(record, dict, 'a withheld turn must say why it was withheld')
                    self.assertIn(record['reason'], ('provider_error', 'invalid_contract', 'short_candidate', 'no_selected_evidence', 'local_ledger_rejected', 'recheck_rejected'))
                    self.assertTrue(record['claim'], 'the sentence that failed the check is kept with the turn')
                    self.assertLessEqual(len(record['claim']), 300)
                    self.assertIn('apply the F2', record['claim'])
                    # One sentence, not the rejected draft.
                    self.assertNotIn('\n', record['claim'])

    def test_a_usable_answer_carries_no_withhold_record(self):
        e = self.engine()
        chat = e.store.new_chat('u')
        good = 'Fruit yield increased with fertilization at F2 and F3 doses. [1]'
        e.provider.complete.return_value = good
        e.provider.stream.side_effect = lambda *a, **k: iter([good])
        with patch.object(e, 'retrieve', return_value=(EV, {})), \
             patch.object(e, 'filter_relevant', side_effect=lambda q, x: x), \
             patch.object(e, 'revise', side_effect=lambda a, *args, **kw: a), \
             patch.object(e, '_fix', side_effect=lambda a, v, l, *args, **kw: (a, v, l)), \
             patch.object(e, 'check_support', return_value=''), \
             patch.object(e, 'followups', return_value=[]):
            result = e.ask('u', chat, 'Study finding?')
        self.assertIsNone(result.get('withheld'))
        self.assertIsNone(e.store.turn('u', result['id']).get('withheld'))


if __name__ == '__main__':
    unittest.main()
