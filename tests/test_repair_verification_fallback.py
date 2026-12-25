"""Issue #18: a failed repair must not convert a supported answer into a refusal.

Mocked model only; no live provider calls. Two bounded fallbacks are pinned:

1. Semantic (faithfulness) flag, repair fails before candidate recheck, the
   original answer is deterministic-ledger clean, and a fresh support check
   of the original passes -> the original answer is returned.
2. Local-ledger-only flag (the semantic check passed or is off; only uncited
   or precision rows were flagged), repair fails -> the ledger-supported
   sentences are returned and the flagged sentences are dropped, with a note.

Genuinely unsupported answers (fresh check still flags the original, invented
numbers/citations, candidate rejected by the recheck) stay withheld.
"""
import unittest
from unittest.mock import Mock, patch

from chatify import schema, providers
from chatify.pipeline import Engine
from gate_support import gate_off
from chatify.store import Store

EV = [{'n': 1, 'title': 'Vitamin D trial', 'year': '2026',
       'text': 'Vitamin D supplementation raised serum levels by 10 ng/mL in adults over 12 weeks. Fractures were not assessed.'}]
SUPPORTED = 'Vitamin D supplementation raised serum levels by 10 ng/mL over 12 weeks. [1]'
NOTE = 'Note: the sources may not fully support this: supplementation claim'
WITHHELD = 'Note: an unsupported answer was withheld because its repair could not be verified against the sources.'


class RepairVerificationFallback(unittest.TestCase):
    def engine(self, faithfulness=True):
        e = Engine(schema.validate({}), Store(':memory:'))
        e.cfg['provider']['type'] = 'openai'
        e.cfg['memory']['enabled'] = False
        if faithfulness:
            e.prompts.save('faithfulness', on=True)
        gate_off(e)  # this case is about repair verification, not the key gate
        e.provider = Mock()
        return e

    # --- semantic flag: original fallback ---------------------------------
    def test_failed_repair_returns_ledger_clean_original_when_fresh_check_passes(self):
        for repair_result in ('{"replacements":{}}', 'short',
                              'No citation in this long enough repair response about vitamin D supplementation today.',
                              'Supplementation raised serum levels by 999 ng/mL. [1]'):
            with self.subTest(repair_result=repair_result):
                e = self.engine()
                e.provider.complete.return_value = repair_result
                e.check_support = Mock(return_value='')
                a, ev, led, n = e.repair_support(SUPPORTED, EV, 'Vitamin D?', NOTE)
                self.assertEqual(a, SUPPORTED)
                self.assertEqual(ev, EV)
                self.assertEqual(n, '')
                self.assertTrue(led and all(r['supported'] and not r['uncited'] for r in led))
                e.check_support.assert_called_once_with(SUPPORTED, EV, context='')

    def test_repair_provider_error_returns_original_when_fresh_check_passes(self):
        e = self.engine()
        e.provider.complete.side_effect = providers.ProviderError('unavailable')
        e.check_support = Mock(return_value='')
        a, ev, led, n = e.repair_support(SUPPORTED, EV, 'Vitamin D?', NOTE)
        self.assertEqual(a, SUPPORTED)
        self.assertEqual(n, '')

    def test_original_still_withheld_when_fresh_check_flags_it_again(self):
        for verdict in (NOTE,
                        'Note: the support check returned an invalid result; support was not verified.',
                        'Note: the support check could not be completed; support was not verified.'):
            with self.subTest(verdict=verdict):
                e = self.engine()
                e.provider.complete.return_value = '{"replacements":{}}'
                e.check_support = Mock(return_value=verdict)
                a, ev, led, n = e.repair_support(SUPPORTED, EV, 'Vitamin D?', NOTE)
                self.assertNotIn('raised serum levels', a)
                self.assertEqual(led, [])
                self.assertEqual(n, WITHHELD)

    def test_no_original_fallback_when_faithfulness_check_is_disabled(self):
        # check_support() returns '' when disabled; that is not a pass.
        e = self.engine(faithfulness=False)
        e.provider.complete.return_value = '{"replacements":{}}'
        e.check_support = Mock(return_value='')
        a, ev, led, n = e.repair_support(SUPPORTED, EV, 'Vitamin D?', NOTE)
        self.assertEqual(n, WITHHELD)
        e.check_support.assert_not_called()

    def test_no_original_fallback_when_original_ledger_is_not_clean(self):
        e = self.engine()
        e.provider.complete.return_value = '{"replacements":{}}'
        e.check_support = Mock(return_value='')
        original = 'Here is what the retrieved sources show about vitamin D supplementation.\n\n' + SUPPORTED
        a, ev, led, n = e.repair_support(original, EV, 'Vitamin D?', NOTE)
        self.assertEqual(n, WITHHELD)
        e.check_support.assert_not_called()

    def test_candidate_recheck_rejection_is_not_overridden_by_original_fallback(self):
        # Two semantic rejections (original, then repaired candidate) withhold;
        # no third check is spent trying to resurrect the original.
        e = self.engine()
        e.provider.complete.return_value = SUPPORTED
        e.check_support = Mock(side_effect=[NOTE, ''])
        a, ev, led, n = e.repair_support(SUPPORTED, EV, 'Vitamin D?', NOTE)
        self.assertEqual(n, WITHHELD)
        e.check_support.assert_called_once()

    # --- local-ledger-only flag: supported-subset fallback ----------------
    def test_local_only_flag_returns_supported_sentences_when_repair_fails(self):
        e = self.engine(faithfulness=False)
        e.provider.complete.return_value = '{"replacements":{}}'
        e.check_support = Mock(return_value='')
        original = ('Here is what the retrieved sources show about vitamin D supplementation.\n\n'
                    + SUPPORTED + '\n\nTalk with your clinician about whether this applies to your situation.')
        a, ev, led, n = e.repair_support(
            original, EV, 'Vitamin D?',
            'Note: the sources may not fully support this: missing citations or unsupported precision in intro',
            local_flags_only=True)
        self.assertIn('raised serum levels by 10 ng/mL', a)
        self.assertNotIn('Here is what', a)
        self.assertNotIn('clinician', a)
        self.assertIn('part of the answer could not be verified', n)
        self.assertTrue(led and all(r['supported'] and not r['uncited'] for r in led))
        e.check_support.assert_not_called()

    def test_local_only_flag_with_invented_number_still_withholds(self):
        e = self.engine(faithfulness=False)
        e.provider.complete.return_value = '{"replacements":{}}'
        original = 'Supplementation raised serum levels by 999 ng/mL. [1]\n\n' + SUPPORTED
        a, ev, led, n = e.repair_support(
            original, EV, 'Vitamin D?',
            'Note: the sources may not fully support this: missing citations or unsupported precision in number',
            local_flags_only=True)
        self.assertEqual(n, WITHHELD)
        self.assertEqual(led, [])

    def test_local_only_flag_with_unknown_citation_still_withholds(self):
        e = self.engine(faithfulness=False)
        e.provider.complete.return_value = '{"replacements":{}}'
        original = 'Supplementation prevents fractures. [999]\n\n' + SUPPORTED
        a, ev, led, n = e.repair_support(
            original, EV, 'Vitamin D?',
            'Note: the sources may not fully support this: missing citations or unsupported precision in cite',
            local_flags_only=True)
        self.assertEqual(n, WITHHELD)
        self.assertEqual(led, [])

    def test_local_only_flag_with_no_supported_sentences_still_withholds(self):
        e = self.engine(faithfulness=False)
        e.provider.complete.return_value = '{"replacements":{}}'
        original = 'Here is what the retrieved sources show about vitamin D supplementation today.'
        a, ev, led, n = e.repair_support(
            original, EV, 'Vitamin D?',
            'Note: the sources may not fully support this: missing citations or unsupported precision in intro',
            local_flags_only=True)
        self.assertEqual(n, WITHHELD)

    def test_local_only_subset_survives_candidate_recheck_rejection(self):
        e = self.engine()
        e.provider.complete.return_value = SUPPORTED
        e.check_support = Mock(return_value=NOTE)
        original = ('Here is what the retrieved sources show about vitamin D supplementation.\n\n'
                    + SUPPORTED)
        a, ev, led, n = e.repair_support(
            original, EV, 'Vitamin D?',
            'Note: the sources may not fully support this: missing citations or unsupported precision in intro',
            local_flags_only=True)
        self.assertIn('raised serum levels by 10 ng/mL', a)
        self.assertIn('part of the answer could not be verified', n)

    # --- end to end through ask(): synthetic local flag wiring ------------
    def test_ask_returns_supported_sentences_when_local_repair_fails(self):
        e = self.engine(faithfulness=False)
        chat = e.store.new_chat('u')
        original = ('Here is what the retrieved sources show about vitamin D supplementation.\n\n'
                    + SUPPORTED)
        # Generation, then a repair attempt that returns an invalid contract.
        e.provider.complete.side_effect = [original, '{"replacements":{}}']
        with patch.object(e, 'retrieve', return_value=(EV, {})), \
             patch.object(e, 'filter_relevant', side_effect=lambda q, x: x), \
             patch.object(e, 'revise', side_effect=lambda a, *args, **kw: a), \
             patch.object(e, '_fix', side_effect=lambda a, v, l, *args, **kw: (a, v, l)), \
             patch.object(e, 'followups', return_value=[]):
            r = e.ask('u', chat, 'What does vitamin D supplementation do?')
        self.assertIn('raised serum levels by 10 ng/mL', r['answer'])
        self.assertNotIn('Here is what', r['answer'])
        self.assertNotIn('withheld', r['answer'])
        self.assertIn('part of the answer could not be verified', r['answer'])


if __name__ == '__main__':
    unittest.main()
