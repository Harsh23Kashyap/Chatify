"""A document connector is also searched with a query built from its own section titles.

29 Dec review: "In a two-column table, compare how the front and rear wings contribute
to downforce in Formula One cars" retrieved only Crossref papers on the hosted app while
the FIA regulation was configured and indexed. The rewrite and the keyword ladder both
speak the asker's vocabulary; a title the document gave itself reaches the passage the
question's words do not. These cases pin the query built from those titles, with a fixed
list so no model is involved.
"""
import unittest

from chatify.pipeline import document_queries

WINGS = 'In a two-column table, compare how the front and rear wings contribute to downforce in Formula One cars. Cite your sources.'


class FakeDocumentConnector:
    def __init__(self, titles):
        self._titles = titles

    def section_titles(self):
        return list(self._titles)


class PlainConnector:
    pass


class DocumentVocabularyQueryTests(unittest.TestCase):
    def test_a_title_that_shares_the_questions_words_becomes_a_query(self):
        conn = FakeDocumentConnector(['Front Wing (FW)', 'Rear Wing (RW)', 'Brake System'])
        got = document_queries(conn, WINGS, ['In a two-column table, compare how the front and rear wings contribute'])
        self.assertIn('Front Wing (FW)', got)
        self.assertIn('Rear Wing (RW)', got)
        self.assertNotIn('Brake System', got, 'a title sharing no word with the question is not a query')

    def test_a_connector_without_titles_contributes_nothing(self):
        self.assertEqual(document_queries(PlainConnector(), WINGS), [])

    def test_a_title_already_in_the_query_set_is_not_repeated(self):
        conn = FakeDocumentConnector(['Front Wing (FW)'])
        got = document_queries(conn, WINGS, ['front wing (fw)'])
        self.assertEqual(got, [])

    def test_the_limit_is_respected(self):
        conn = FakeDocumentConnector(['Front Wing (FW)', 'Rear Wing (RW)', 'Wing Mirror', 'Wing Endplate'])
        self.assertEqual(len(document_queries(conn, WINGS, [], limit=2)), 2)

    def test_a_question_with_no_words_shares_nothing(self):
        conn = FakeDocumentConnector(['Front Wing (FW)'])
        self.assertEqual(document_queries(conn, '?', []), [])


if __name__ == '__main__':
    unittest.main()
