"""A source preview never shows a bullet whose whole body is the citation marker."""
import unittest

from chatify.pipeline import Engine


class FallbackPreviewBody(unittest.TestCase):
    def test_a_source_with_no_text_says_so_instead_of_a_bare_marker(self):
        # 19 Dec review, built-app source-only results: the first result was titled
        # "Meteor" and its body was just "[1]".
        ev = [{'n': 1, 'title': 'Meteor', 'text': '', 'source': 'wiki'},
              {'n': 2, 'title': 'Meteorite', 'text': 'A meteorite is a fragment that survives impact.', 'source': 'wiki'}]
        out = Engine.fallback_answer(ev, question='What is a meteor?')
        self.assertNotIn('-  [1]', out)
        self.assertIn('No passage text was supplied for this source. [1]', out)
        self.assertIn('A meteorite is a fragment that survives impact. [2]', out)

    def test_whitespace_only_text_is_treated_as_no_text(self):
        ev = [{'n': 1, 'title': 'Meteor', 'text': '   \n  ', 'source': 'wiki'}]
        self.assertIn('No passage text was supplied', Engine.fallback_answer(ev, question='What is a meteor?'))

    def test_a_real_passage_is_untouched(self):
        ev = [{'n': 1, 'title': 'Meteor', 'text': 'A meteor is a space rock that enters the atmosphere.', 'source': 'wiki'}]
        out = Engine.fallback_answer(ev, question='What is a meteor?')
        self.assertIn('A meteor is a space rock that enters the atmosphere. [1]', out)
        self.assertNotIn('No passage text was supplied', out)


if __name__ == '__main__':
    unittest.main()
