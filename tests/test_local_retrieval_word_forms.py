"""A question's word form must not decide which passage answers it."""
import tempfile, unittest
from pathlib import Path
from chatify.connectors.local_files import LocalFiles

FACTS = """# Mars: appearance and colour

Mars looks orange-red from Earth because its surface is covered in iron oxide dust, the same rust that forms on
iron. Wind lifts this fine dust into the thin atmosphere, so the whole disc takes on a reddish-orange colour.
"""

FICTION = {
    "red_faction.md": "# Red Faction (video game)\n\nRed Faction is a first-person shooter set in a mining colony on Mars.\n",
    "mars_trilogy.md": "# The Mars Trilogy (novel series)\n\nRed Mars follows the first settlers who terraform the planet.\n",
}

class WordForms(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        Path(self.dir, "mars_facts.md").write_text(FACTS)
        for name, text in FICTION.items():
            Path(self.dir, name).write_text(text)
        self.files = LocalFiles({"id": "docs", "label": "My documents", "type": "local_files", "path": self.dir}, self.dir)
        self.files.refresh()

    def test_question_word_form_does_not_lose_to_short_entity_pages(self):
        hits = self.files.search("Why does Mars look red?", k=4)
        self.assertTrue(hits, "the question finds something")
        self.assertEqual(hits[0]["title"], "Mars: appearance and colour")
        self.assertGreater(hits[0]["score"], 2 * hits[1]["score"], "the answering passage wins by a clear margin")

    def test_named_page_still_ranks_first(self):
        hits = self.files.search("What is Red Faction?", k=4)
        self.assertEqual(hits[0]["title"], "Red Faction (video game)")

if __name__ == "__main__":
    unittest.main()
