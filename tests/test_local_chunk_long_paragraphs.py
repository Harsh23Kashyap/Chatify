"""A document with no blank lines must not become one oversized chunk.

A constants table, or any long section written without paragraph breaks, used to come back from
`chunks()` as a single string of the whole file. Retrieval then handed the model a chunk that was
cut before the rows it needed, and questions about those rows came back as "the supplied passage
does not include" - a wrong refusal rather than an honest abstention.
"""
import unittest

from chatify.connectors.local_files import _markdown_section_chunks, chunks

BUDGET = 900

# Shaped like the NIST CODATA table: one row per line, no blank lines anywhere.
TABLE_ROWS = [
    "Newtonian constant of gravitation      6.674 30 e-11   0.000 15 e-11   J m kg^-1",
    "elementary charge                      1.602 176 634 e-19 (exact)       C",
    "speed of light in vacuum               299 792 458 (exact)              m s^-1",
    "Planck constant                        6.626 070 15 e-34 (exact)        J Hz^-1",
    "Avogadro constant                      6.022 140 76 e23 (exact)         mol^-1",
    "Boltzmann constant                     1.380 649 e-23 (exact)           J K^-1",
]
TABLE = "\n".join(TABLE_ROWS * 8)   # 48 rows, well over one chunk, no blank line


class LongParagraphChunkTests(unittest.TestCase):
    def test_short_document_is_one_chunk(self):
        text = "Stir frying is a quick method.\n\nUse a hot wok."
        self.assertEqual(chunks(text), ["Stir frying is a quick method.\n\nUse a hot wok."])

    def test_paragraphs_are_grouped_up_to_the_budget(self):
        text = "\n\n".join(["alpha " * 20, "beta " * 20])
        self.assertEqual(len(chunks(text)), 1)

    def test_blank_line_free_text_splits(self):
        self.assertGreater(len(chunks(TABLE)), 1)

    def test_no_chunk_exceeds_the_budget(self):
        for chunk in chunks(TABLE):
            self.assertLessEqual(len(chunk), BUDGET)

    def test_every_table_row_stays_whole(self):
        joined = "\n".join(chunks(TABLE))
        for row in TABLE_ROWS:
            self.assertIn(row, joined)

    def test_the_gravitation_row_is_inside_a_bounded_chunk(self):
        found = [c for c in chunks(TABLE) if "6.674 30 e-11" in c]
        self.assertTrue(found, "the gravitation row reached no chunk")
        for chunk in found:
            self.assertLessEqual(len(chunk), BUDGET)

    def test_consecutive_chunks_share_context(self):
        pieces = chunks(TABLE)
        tail_words = set(pieces[0].split()[-4:])
        head_words = set(pieces[1].split()[:12])
        self.assertTrue(tail_words & head_words, "no overlap between consecutive chunks")

    def test_wide_single_line_splits_on_words(self):
        line = " ".join("word%d" % i for i in range(600))
        pieces = chunks(line)
        self.assertGreater(len(pieces), 1)
        for piece in pieces:
            self.assertLessEqual(len(piece), BUDGET)
        self.assertLessEqual(set(line.split()), set(" ".join(pieces).split()))

    def test_no_words_are_lost(self):
        joined = " ".join(chunks(TABLE))
        self.assertLessEqual(set(TABLE.split()), set(joined.split()))

    def test_no_empty_chunks(self):
        for chunk in chunks(TABLE):
            self.assertTrue(chunk.strip())

    def test_custom_budget_is_respected(self):
        for chunk in chunks(TABLE, size=200):
            self.assertLessEqual(len(chunk), 200)

    def test_blank_lines_around_the_table_are_ignored(self):
        padded = "\n\n" + TABLE + "\n\n"
        self.assertEqual(chunks(padded), chunks(TABLE))

    def test_long_prose_without_newlines_splits(self):
        prose = ("A long paragraph of ordinary prose that keeps going without a paragraph break. " * 30).strip()
        pieces = chunks(prose)
        self.assertGreater(len(pieces), 1)
        for piece in pieces:
            self.assertLessEqual(len(piece), BUDGET)

    def test_two_long_paragraphs_each_split(self):
        para = ("Sentence about constants and units. " * 40).strip()
        pieces = chunks(para + "\n\n" + para)
        self.assertGreaterEqual(len(pieces), 2)
        for piece in pieces:
            self.assertLessEqual(len(piece), BUDGET)

    def test_long_paragraph_followed_by_a_short_one_keeps_both(self):
        para = ("Row of a table that has no blank line after it. " * 40).strip()
        pieces = chunks(para + "\n\nClosing note.")
        self.assertIn("Closing note.", pieces[-1])
        for piece in pieces:
            self.assertLessEqual(len(piece), BUDGET)

    def test_a_long_single_line_json_blob_splits(self):
        blob = '{"entries":[' + ",".join('{"name":"entry%d","value":%d}' % (i, i) for i in range(200)) + "]}"
        pieces = chunks(blob)
        self.assertGreater(len(pieces), 1)
        for piece in pieces:
            self.assertLessEqual(len(piece), BUDGET)


PROVENANCE = ["Source: https://example.org/constants",
              "Fetched: 2026-11-01. Exact selected excerpts, not the full source.",
              "Scope: Demo constants only, not a field prescription."]
TABLE_HEADER = ["| constant | value |", "|---|---|"]
MARKDOWN_TABLE = "\n".join(
    TABLE_HEADER + ["| row%d | %s%d |" % (i, "x " * 20, i) for i in range(30)])


class ProvenanceTableAndGuardTests(unittest.TestCase):
    """Review follow-ups: scope and table headers survive every split piece."""

    def test_provenance_repeated_atop_every_split_piece(self):
        text = "\n".join(PROVENANCE) + "\n" + MARKDOWN_TABLE
        for pieces in (chunks(text), _markdown_section_chunks(text)):
            self.assertGreater(len(pieces), 1)
            for piece in pieces:
                self.assertLessEqual(len(piece), BUDGET)
                self.assertEqual(piece.splitlines()[:3], PROVENANCE)

    def test_table_header_repeated_atop_every_split_piece(self):
        text = "\n".join(PROVENANCE) + "\n" + MARKDOWN_TABLE
        for piece in chunks(text):
            self.assertEqual(piece.splitlines()[3:5], TABLE_HEADER)
        for piece in chunks(MARKDOWN_TABLE):
            self.assertEqual(piece.splitlines()[:2], TABLE_HEADER)

    def test_overlap_is_whole_lines_never_a_mid_row_tail(self):
        rows = ["row%02d " % i + "y" * 60 for i in range(40)]
        pieces = chunks("\n".join(rows))
        self.assertGreater(len(pieces), 1)
        for piece in pieces:
            for line in piece.splitlines():
                self.assertIn(line, rows)  # no line is a cut-through row tail
        for previous, piece in zip(pieces, pieces[1:]):
            # The last whole row of a piece reappears among the first two
            # lines of the next: overlap is 1-2 whole lines.
            self.assertIn(previous.splitlines()[-1], piece.splitlines()[:2])

    def test_crlf_input_leaves_no_carriage_return(self):
        text = ("\r\n".join(PROVENANCE) + "\r\n"
                + MARKDOWN_TABLE.replace("\n", "\r\n"))
        pieces = _markdown_section_chunks(text)
        self.assertGreater(len(pieces), 1)
        for piece in pieces:
            self.assertNotIn("\r", piece)
            self.assertEqual(piece.splitlines()[:3], PROVENANCE)
            self.assertEqual(piece.splitlines()[3:5], TABLE_HEADER)
        for piece in chunks(TABLE.replace("\n", "\r\n")):
            self.assertNotIn("\r", piece)

    def test_invalid_size_and_overlap_are_rejected(self):
        for kwargs in ({"size": 0}, {"size": -5},
                       {"size": 200, "overlap": 200},
                       {"size": 200, "overlap": 201},
                       {"size": 200, "overlap": -1}):
            with self.subTest(**kwargs):
                with self.assertRaises(ValueError):
                    chunks("hello world", **kwargs)
        with self.assertRaises(ValueError):
            _markdown_section_chunks("hello world", size=0)

    def test_a_single_row_longer_than_the_budget_splits_within_it(self):
        row = "| wide | " + " ".join("cell%d" % i for i in range(300)) + " |"
        pieces = chunks(row)
        self.assertGreater(len(pieces), 1)
        for piece in pieces:
            self.assertLessEqual(len(piece), BUDGET)
        self.assertLessEqual(set(row.split()), set(" ".join(pieces).split()))

    def test_a_single_unspaced_row_longer_than_the_budget_is_cut(self):
        row = "|" + "z" * 2500 + "|"
        pieces = chunks(row)
        self.assertGreater(len(pieces), 1)
        for piece in pieces:
            self.assertLessEqual(len(piece), BUDGET)
        self.assertEqual("".join(pieces).replace(" ", ""), row)

    def test_short_provenance_document_is_unchanged(self):
        text = "\n".join(PROVENANCE) + "\nOne short excerpt."
        self.assertEqual(chunks(text), [text])


if __name__ == "__main__":
    unittest.main()
