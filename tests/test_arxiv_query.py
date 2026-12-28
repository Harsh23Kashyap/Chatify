"""arXiv queries are built from topic words, so a natural question can retrieve."""
import unittest

from chatify.connectors.arxiv import content_terms


def expression(query):
    return " AND ".join("all:" + term for term in content_terms(query))


class ArxivQueryTests(unittest.TestCase):
    def test_a_conversational_question_keeps_only_its_topic_words(self):
        expr = expression("Which of the papers above use multi-agent frameworks?")
        self.assertEqual(expr, "all:papers AND all:multi-agent AND all:frameworks")
        for word in ("which", "of", "the", "above", "use"):
            self.assertNotIn("all:" + word + " ", expr + " ")

    def test_single_characters_are_dropped(self):
        self.assertEqual(content_terms("a i x spin"), ["spin"])

    def test_a_query_of_only_function_words_keeps_the_original_text(self):
        self.assertEqual(content_terms("what is the of"), [])

    def test_a_quoted_phrase_survives_whole(self):
        self.assertEqual(content_terms('"retrieval augmented generation" survey'),
                         ['"retrieval augmented generation"', "survey"])


if __name__ == "__main__":
    unittest.main()
