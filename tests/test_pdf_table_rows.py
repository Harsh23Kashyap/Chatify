"""A PDF answer keeps every table row, without Markdown markers or stray pipes."""
import io, unittest

from pypdf import PdfReader

from chatify.exports import pdf_bytes


def text_of(answer):
    turn = {'question': 'Compare', 'answer': answer,
            'evidence': [{'n': 1, 'title': 'Source', 'url': 'https://example.invalid'}]}
    return '\n'.join(p.extract_text() for p in PdfReader(io.BytesIO(pdf_bytes('Chat', turn))).pages)


class PDFTableRows(unittest.TestCase):
    def test_a_blank_line_between_rows_does_not_end_the_table(self):
        answer = ('| **Detail** | **Information** |\n| --- | --- |\n'
                  '| Moderate | 150 minutes [1] |\n\n| Vigorous | 75 minutes [1] |\n\n'
                  '| Spread | Across the week [1] |')
        text = text_of(answer)
        for part in ('Detail', 'Information', 'Moderate', '150 minutes', 'Vigorous', '75 minutes', 'Spread', 'Across the week'):
            self.assertIn(part, text)
        self.assertNotIn('**', text)
        self.assertNotIn('| Moderate |', text)

    def test_a_repeated_delimiter_row_is_not_a_record(self):
        answer = '| A | B |\n| --- | --- |\n| one | two [1] |\n| --- | --- |\n| three | four [1] |'
        text = text_of(answer)
        for part in ('one', 'two', 'three', 'four'):
            self.assertIn(part, text)
        self.assertNotIn('---', text)

    def test_prose_after_the_table_is_not_swallowed(self):
        answer = '| A | B |\n| --- | --- |\n| one | two [1] |\n\nA closing sentence [1].'
        text = text_of(answer)
        self.assertIn('one', text)
        self.assertIn('A closing sentence', text)


if __name__ == '__main__':
    unittest.main()


class WideTableStaysLabeled(unittest.TestCase):
    def test_four_columns_stay_labeled_rows(self):
        answer = '| A | B | C | D |\n| --- | --- | --- | --- |\n| one | two | three | four [1] |'
        text = text_of(answer)
        self.assertIn('A: one; B: two; C: three; D: four [1]', text)
