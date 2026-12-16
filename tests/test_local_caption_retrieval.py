import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from chatify.connectors.local_files import LocalFiles
from chatify.pipeline import Engine


class LocalCaptionRetrievalTests(unittest.TestCase):
    def setUp(self):
        fixture = tempfile.TemporaryDirectory()
        self.addCleanup(fixture.cleanup)
        for name, text in {
            "a-prose.txt": "Prose mentions Figure 1, Figure 1 and Figure 1 in passing.",
            "b-other.txt": "FIG. 10. A different plot.",
            "c-table.txt": "TABLE 1. A summary, not the figure.",
            "d-figure.txt": "FIG. 1. A pair of gravitational wave traces.",
            "e-other-table.txt": "Tab. 2. Measured signal strengths.",
        }.items():
            (Path(fixture.name) / name).write_text(text, encoding="utf-8")
        self.source = LocalFiles({"id": "local", "label": "Local", "path": fixture.name})

    def test_full_word_query_prefers_numbered_caption_to_prose(self):
        result = self.source.search("What does Figure 1 show?", k=1)
        self.assertEqual(result[0]["document"], "d-figure.txt")
        self.assertIn("gravitational wave traces", result[0]["text"])

    def test_abbreviated_query_matches_full_word_caption(self):
        result = self.source.search("What is in tab.1?", k=1)
        self.assertEqual(result[0]["document"], "c-table.txt")

    def test_document_scope_is_not_overridden_by_caption_priority(self):
        result = self.source.search("Summarize Table 2", k=1, documents={"e-other-table.txt"})
        self.assertEqual(result[0]["document"], "e-other-table.txt")

    def test_number_ten_does_not_match_number_one(self):
        result = self.source.search("Explain Figure 10", k=1)
        self.assertEqual(result[0]["document"], "b-other.txt")

    def test_uploaded_caption_keeps_source_url(self):
        rows = [
            {"id": "prose", "name": "Notes", "text": "Prose mentions Figure 1 repeatedly."},
            {"id": "paper", "name": "Paper", "text": "FIG. 1. Twin pulses.", "source_url": "https://example.test/paper"},
        ]
        app = SimpleNamespace(store=SimpleNamespace(uploads=lambda owner: rows))
        result = Engine._uploads_evidence(app, "fixture-owner", "What does Figure 1 show?", k=1)
        self.assertEqual(result[0]["url"], "https://example.test/paper")
        self.assertIn("Twin pulses", result[0]["text"])
