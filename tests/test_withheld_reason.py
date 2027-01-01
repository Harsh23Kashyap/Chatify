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
        e.provider.complete.side_effect = lambda *a, **k: BAD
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
        for streaming in (True, False):
            with self.subTest(streaming=streaming):
                e, result = self.ask(streaming)
                self.assertEqual(result['model_status'], 'invalid_answer')
                saved = e.store.turn('u', result['id'])
                for turn in (result, saved):
                    record = turn.get('withheld')
                    self.assertIsInstance(record, dict, 'a withheld turn must say why it was withheld')
                    self.assertIn(record['reason'], ('provider_error', 'invalid_contract', 'short_candidate', 'no_selected_evidence', 'local_ledger_rejected', 'recheck_rejected'))
                    self.assertEqual(record['citations'], [1])
                    self.assertTrue(record['claim'], 'the sentence that failed the check is kept with the turn')
                    self.assertLessEqual(len(record['claim']), 300)
                    self.assertIn('apply the F2', record['claim'])
                    # One sentence, not the rejected draft.
                    self.assertNotIn('\n', record['claim'])

    def test_claim_and_citations_come_from_the_same_failed_row(self):
        rows = Engine.ledger('Fruit yield increased. [1] Yield grew by 900 kg. [2] [9] Secret draft ending.',
                             EV + [dict(EV[0], n=2)])
        record = Engine._withhold_record('local_ledger_rejected', rows)
        self.assertEqual(record['claim'], 'Yield grew by 900 kg.')
        self.assertEqual(record['citations'], [2])
        self.assertEqual(record['invalid_citations'], [9])

    def test_app_counts_visible_turns_without_exposing_other_chats(self):
        store = Store(':memory:')
        def add(chat, record=None):
            return store.add_turn(chat, None, 'Q', 'Q', 'A', [], [], 'standard',
                                  model_status='invalid_answer', withheld=record)
        chat = store.new_chat('u')
        legacy = add(chat)
        self.assertIsNone(store.turn('u', legacy)['withheld'])
        record = {'reason': 'no_citations', 'claim': 'First.', 'citations': []}
        turn = add(chat, record)
        target = add(chat)
        add(store.new_chat('other'), {'reason': 'provider_error', 'claim': 'Private.'})
        self.assertEqual(store.stats('u')['verdict_counts'], {'no_citations': 1})
        self.assertEqual(store.verdict_counts(), {'no_citations': 1, 'provider_error': 1})
        self.assertEqual(Store(':memory:').verdict_counts(), {})
        branch = store.branch('u', target, 'New question')['chat']
        self.assertEqual(store.turns('u', branch)[1]['withheld'], record)
        store.delete_turn('u', turn)
        self.assertEqual(store.stats('u')['verdict_counts'], {'no_citations': 1})
        store.delete_chat('u', branch)
        self.assertEqual(store.stats('u')['verdict_counts'], {})

    def test_skip_section_label(self):
        rows = Engine.ledger('Summary: Unsupported sentence. [999]', [])
        record = Engine._withhold_record('no_citations', rows)
        self.assertEqual(record['claim'], 'Unsupported sentence.')
        self.assertEqual(record['invalid_citations'], [999])

    def test_preserve_abbreviations_inside_ledger_sentence(self):
        rows = Engine.ledger('An example e.g. this false claim. [999] Other text.', [])
        record = Engine._withhold_record('no_citations', rows)
        self.assertEqual(record['claim'], 'An example e.g. this false claim.')

    def test_diagnostic_excludes_lowercase_sentence_after_citation(self):
        rows = Engine.ledger('Wrong conclusion. [999] eBay was named separately. [888]', [], diagnostic=True)
        record = Engine._withhold_record('no_citations', rows)
        self.assertEqual(record['claim'], 'Wrong conclusion.')
        self.assertEqual(record['invalid_citations'], [999])

    def test_diagnostic_preserves_adjacent_citations_at_end_of_line(self):
        rows = Engine.ledger('Wrong conclusion. [999] [888]\n', [], diagnostic=True)
        record = Engine._withhold_record('no_citations', rows)
        self.assertEqual(record['claim'], 'Wrong conclusion.')
        self.assertEqual(record['invalid_citations'], [999, 888])

    def test_diagnostic_preserves_citations_inside_table_row(self):
        rows = Engine.ledger('| Result. [999] | Estimate |', [], diagnostic=True)
        record = Engine._withhold_record('no_citations', rows)
        self.assertIn('Estimate', record['claim'])
        self.assertEqual(record['invalid_citations'], [999])

    def test_keep_negative_sign_in_failed_claim(self):
        rows = Engine.ledger('-10 degrees was observed.', [], diagnostic=True)
        record = Engine._withhold_record('no_citations', rows)
        self.assertEqual(record['claim'], '-10 degrees was observed.')

    def test_link_can_start_the_next_sentence_after_citations(self):
        rows = Engine.ledger('First. [9] [8] [Another](https://example.org) claim. [7]', [], diagnostic=True)
        record = Engine._withhold_record('no_citations', rows)
        self.assertEqual(record['claim'], 'First.')
        self.assertEqual(record['invalid_citations'], [9, 8])

    def test_keep_short_and_non_latin_failed_claims(self):
        for claim in ('pH is 7.', '水は安全です。'):
            rows = Engine.ledger(claim, [], diagnostic=True)
            self.assertEqual(Engine._withhold_record('no_citations', rows)['claim'], claim)

    def test_match_verifier_quote_with_inline_citation(self):
        rows = Engine.ledger('Fruit grew. [1] Trees grew [1].', EV)
        record = Engine._withhold_record('recheck_rejected', rows, 'UNSUPPORTED: Trees grew [1].')
        self.assertEqual(record['claim'], 'Trees grew.')
        self.assertEqual(record['citations'], [1])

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
