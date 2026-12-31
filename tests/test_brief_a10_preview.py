"""A10: Demo/preview turns quote the matched passage, labelled not-an-answer,
with no Related questions under them (brief done-when: bird fixture returns
the food/daylight/breeding sentence cited; no Related)."""
import unittest
from unittest.mock import Mock, patch

from chatify import providers, schema
from chatify.pipeline import Engine
from chatify.store import Store

Q = "Why do some birds migrate?"
ROWS = [
    {'n': 1, 'title': 'Mars birds novel', 'url': '', 'source': 'docs', 'year': '',
     'text': 'A novel about birds on Mars. The hero migrates between domes.'},
    {'n': 2, 'title': 'Bird migration', 'url': '', 'source': 'docs', 'year': '',
     'text': 'Bird migration is the seasonal movement of birds between regions. '
             'Most birds migrate to follow food, daylight and breeding grounds as seasons change. '
             'Some species travel thousands of kilometres.'},
]


class DemoMatchedSentence(unittest.TestCase):
    def test_demo_quotes_matched_sentence_not_definition(self):
        e = Engine(schema.validate({}), Store(':memory:'))
        out = e.provider.complete(e.prompt(Q, ROWS, 'standard', [], ''))
        self.assertTrue(out.startswith(providers.Mock.LABEL), out)
        self.assertIn('follow food, daylight and breeding grounds', out)
        self.assertNotIn('seasonal movement of birds between regions', out)
        self.assertLess(out.index('[2]'), out.index('[1]'), out)


class PreviewOrder(unittest.TestCase):
    def test_source_preview_highest_overlap_first_labelled(self):
        out = Engine.source_preview(None, ROWS, question=Q)
        self.assertIn('not a verified answer', out)
        self.assertLess(out.index('Source [2]'), out.index('Source [1]'), out)

    def test_fallback_highest_overlap_first_labelled(self):
        out = Engine.fallback_answer(ROWS, question=Q)
        self.assertIn('source preview, not a model answer', out)
        self.assertLess(out.index('[2]'), out.index('[1]'), out)

    def test_fallback_skips_empty_title_only_result_when_passage_text_is_available(self):
        rows = [
            {"n": 1, "title": "Meteor", "text": "", "content_kind": "title_only"},
            {"n": 2, "title": "Meteoroid", "text": "A meteor is the visible streak of light produced when a meteoroid enters Earth’s atmosphere."},
            {"n": 3, "title": "Missile", "text": "A missile is a guided weapon."},
        ]
        out = Engine.fallback_answer(rows, question="What is a meteor?")
        self.assertIn("A meteor is the visible streak of light", out)
        self.assertNotIn("Title only; no abstract or article text supplied.  [1]", out)
        self.assertLess(out.index("[2]"), out.index("[3]"))

    def test_fallback_recency_keeps_date_order(self):
        # Explicit-newest ordering stays authoritative over lexical overlap.
        ev = [dict(ROWS[0], year='2026'), dict(ROWS[1], year='2020')]
        out = Engine.fallback_answer(ev, question='What is the latest on why birds migrate?')
        self.assertLess(out.index('[1]'), out.index('[2]'), out)


class NoRelatedUnderPreview(unittest.TestCase):
    def test_followups_blocked_for_preview_labels(self):
        for ans in (
            providers.Mock.LABEL + ' Most birds migrate to follow food [2].',
            'The answer could not be verified. These are retrieved source passages, '
            'not a verified answer. > text [2]',
            'The AI model did not return an answer, so this is a source preview, '
            'not a model answer: passages [2]',
            'The answer could not be fully checked. Here are the cited source '
            'passages instead. - text [2]',
        ):
            self.assertFalse(Engine._followups_allowed(ans, ROWS, 'ok'), ans[:60])
        self.assertTrue(Engine._followups_allowed('Birds migrate for food [2].', ROWS, 'ok'))

    def test_demo_turn_is_source_preview_and_persists_kind(self):
        e = Engine(schema.validate({'memory': {'enabled': False}, 'sources': []}),
                   Store(':memory:'))
        e.check_question = lambda *a: ''
        with patch.object(e, 'retrieve', return_value=(list(ROWS), {})), \
             patch.object(e, 'filter_relevant', side_effect=lambda q, x, **kw: x):
            r = [d for k, d in e.ask_stream('u', e.store.new_chat('u'), Q)
                 if k == 'done'][0]
        self.assertEqual(r['response_kind'], 'source_preview', r['answer'])
        self.assertEqual(r['followups'], [])
        self.assertIn('follow food, daylight and breeding grounds', r['answer'])
        # Reload must not resurrect the preview as a usable answer.
        self.assertEqual(e.store.get_state('u', 'reply-kind-' + r['id']),
                         'source_preview')

    def test_preview_only_turn_persists_kind(self):
        cfg = schema.validate({'prompt': {'source_preview_only': True},
                               'memory': {'enabled': False}, 'sources': []})
        e = Engine(cfg, Store(':memory:'))
        e.check_question = lambda *a: ''
        e.provider.complete = Mock(side_effect=AssertionError('must not generate'))
        with patch.object(e, 'retrieve', return_value=(list(ROWS), {})), \
             patch.object(e, 'filter_relevant', side_effect=lambda q, x, **kw: x):
            r = e.ask('u', e.store.new_chat('u'), Q)
        self.assertEqual(r['response_kind'], 'source_preview')
        self.assertEqual(r['followups'], [])
        self.assertLess(r['answer'].index('Source [2]'),
                        r['answer'].index('Source [1]'), r['answer'])
        self.assertEqual(e.store.get_state('u', 'reply-kind-' + r['id']),
                         'source_preview')


if __name__ == '__main__':
    unittest.main()
