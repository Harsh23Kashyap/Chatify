from pathlib import Path
import unittest

from chatify.connectors.local_files import LocalFiles
from chatify.pipeline import relevance_gate

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'apps/spacechat/docs'

class SpaceChatPerseverance(unittest.TestCase):
    def test_initial_and_followup_queries_retrieve_dated_nasa_record(self):
        source = LocalFiles({'id': 'reference', 'label': 'Public reference texts', 'path': str(DOCS)}, str(ROOT))
        initial = source.search('What is the Perseverance rover studying on Mars?', 8)
        followup = source.search('What samples is Perseverance collecting?', 8)
        for rows in (initial, followup):
            self.assertTrue(rows)
            text = '\n'.join(row['text'] for row in rows)
            self.assertIn('Perseverance', text)
            self.assertIn('sample', text.lower())
            self.assertIn('NASA’s Mars Rovers Close Out Year of Records, New Science', text)
            self.assertIn('2026-12-08', text)

    def test_named_mission_prompt_keeps_mission_evidence_primary(self):
        source = LocalFiles({'id': 'reference', 'label': 'Public reference texts', 'path': str(DOCS)}, str(ROOT))
        question = 'What samples is Perseverance collecting?'
        found = [{**row, 'n': n} for n, row in enumerate(source.search(question, 8), 1)]
        kept = relevance_gate(question, found, public_ids=set())
        self.assertTrue(kept)
        self.assertTrue(all('perseverance' in (row['title'] + ' ' + row['text']).lower() for row in kept))

if __name__ == '__main__':
    unittest.main()
