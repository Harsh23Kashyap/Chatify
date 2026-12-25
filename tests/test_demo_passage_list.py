"""Demo mode has no model: its reply is a labelled list of quoted passages."""
import unittest

from chatify import schema
from chatify.pipeline import Engine
from chatify.store import Store
from chatify import providers

ROWS = [
    {'n': 1, 'title': 'Bird migration', 'text': 'Bird migration is the seasonal movement of birds between breeding and wintering grounds.'},
    {'n': 2, 'title': 'Why birds migrate', 'text': 'Most birds migrate to follow food and to reach breeding grounds.'},
]


class DemoPassageList(unittest.TestCase):
    def answer(self, question='Why do some birds migrate?'):
        e = Engine(schema.validate({}), Store(':memory:'))
        return e.provider.complete(e.prompt(question, ROWS, 'standard', [], ''))

    def test_the_reply_says_it_is_passages_not_an_answer(self):
        out = self.answer()
        self.assertTrue(out.startswith(providers.Mock.LABEL), out[:80])
        self.assertIn('not an answer', out)

    def test_the_best_matching_passage_leads(self):
        out = self.answer()
        self.assertIn('[2]', out)
        self.assertLess(out.index('[2]'), out.index('[1]'), 'the passage that matches the question must come first: ' + out)

    def test_a_passage_that_does_not_match_still_never_pretends_to_answer(self):
        out = self.answer('What is the capital of France?')
        self.assertTrue(out.startswith(providers.Mock.LABEL))


if __name__ == '__main__':
    unittest.main()
