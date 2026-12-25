"""Three passages from one file must export as three distinguishable entries."""
import unittest

from chatify.exports import chat_markdown

DOC = 'apps/spacechat/docs/02-artemis.md'
EV = [
    {'n': 1, 'title': 'Artemis program', 'url': '', 'document': DOC, 'section': 'Overview',
     'text': 'The Artemis program is a Moon exploration program led by NASA.'},
    {'n': 2, 'title': 'Artemis program', 'url': '', 'document': DOC, 'section': 'SLS missions',
     'text': 'Artemis II (April 1, 2026) was the first crewed test flight of SLS and Orion.'},
    {'n': 3, 'title': 'Artemis program', 'url': '', 'document': DOC, 'section': 'Overview',
     'text': 'NASA plans approximately annual lunar landings thereafter.'},
]


class ExportIdentity(unittest.TestCase):
    def markdown(self, evidence=EV):
        return chat_markdown('SpaceChat', [{'question': 'When did Artemis II fly?', 'answer': 'April 1, 2026 [1]', 'evidence': evidence}])

    def test_the_document_path_and_section_appear(self):
        md = self.markdown()
        self.assertIn(DOC, md)
        self.assertIn('Overview', md)
        self.assertIn('SLS missions', md)

    def test_three_passages_from_one_file_are_distinguishable(self):
        md = self.markdown()
        entries = [line for line in md.splitlines() if line.startswith(('1. ', '2. ', '3. '))]
        self.assertEqual(len(entries), 3)
        # Each numbered entry carries its own citation number.
        self.assertEqual([e.split(' ')[1] for e in entries], ['[1]', '[2]', '[3]'])
        # Each passage names its own opening, so two entries from the same section differ.
        self.assertIn('Passage 1 of 3 from this source', md)
        self.assertIn('Passage 2 of 3 from this source', md)
        self.assertIn('Passage 3 of 3 from this source', md)
        self.assertIn('Artemis II (April 1, 2026)', md)
        self.assertIn('annual lunar landings', md)

    def test_a_single_passage_from_a_file_keeps_the_short_form(self):
        md = self.markdown([EV[0]])
        self.assertIn('1. [1] Artemis program', md)
        self.assertNotIn('Passage 1 of 1', md, 'no passage counter when there is nothing to tell apart')


if __name__ == '__main__':
    unittest.main()
