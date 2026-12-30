"""A regulation article keeps its title with its text, so the definition is reachable."""
import pathlib
import unittest

from chatify.connectors.local_files import LocalFiles

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCES = ROOT / 'apps' / 'formulaone' / 'sources'
QUESTION = ('What do the 2026 technical rules say about adjustable front and rear wings '
            'and their modes?')


def regulator():
    return LocalFiles({'id': 'fia-regulations', 'label': 'FIA', 'path': str(SOURCES)}, base_dir=str(ROOT))


class ArticleAwareChunks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lf = regulator()
        cls.lf.refresh()

    def test_the_definition_keeps_its_article_title(self):
        # 29 Dec review: the app reported that the regulations give no detail about
        # adjustable front wings, while C3.10.10 defines the system. A fixed-size split
        # had cut the title away from the sentence that defines it.
        starts = [d['text'].split('\n', 1)[0] for d in self.lf.docs]
        self.assertTrue(any(s.startswith('C3.10.10 Front Wing Adjuster System') for s in starts))

    def test_the_wings_question_reaches_both_definitions(self):
        hits = self.lf.search(QUESTION, k=6, documents=['fia-technical.md'])
        texts = [h['text'] for h in hits]
        self.assertTrue(any(t.startswith('C3.10.10') for t in texts),
                        'the front wing adjuster definition is in the top 6')
        self.assertTrue(any(t.startswith('C3.11.6') for t in texts),
                        'the rear wing adjuster definition is in the top 6')

    def test_a_common_word_in_a_heading_is_not_a_match(self):
        # "Formula One" is in half the corpus, so an engine-oil article must not outrank
        # the sporting articles for a question about pit stops.
        hits = self.lf.search('sporting rules pit stops Formula One', k=2)
        self.assertTrue(all('sporting' in h['id'] for h in hits), [h['id'] for h in hits])


if __name__ == '__main__':
    unittest.main()
