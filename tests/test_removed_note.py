"""The removal note names what was removed instead of leaving a dead end."""
import unittest

from chatify.pipeline import removed_note


class RemovedNoteTests(unittest.TestCase):
    def test_names_the_removed_claims(self):
        note = removed_note(["Artemis II launched in 2024.", "It will fly on April 1, 2026."])
        self.assertIn("part of the answer could not be verified", note)
        self.assertIn("Artemis II launched in 2024", note)
        self.assertIn("It will fly on April 1, 2026", note)

    def test_keeps_the_original_phrase_so_older_readers_still_match(self):
        self.assertEqual(
            removed_note([]),
            "Note: part of the answer could not be verified against the sources and was removed.")

    def test_an_uncited_lead_in_is_counted_not_quoted(self):
        note = removed_note(["Here is what the retrieved sources show about vitamin D"])
        self.assertIn("1 uncited lead-in", note)
        self.assertNotIn("Here is what", note)

    def test_shortens_a_long_claim_and_counts_the_rest(self):
        note = removed_note(["x" * 200, "second claim", "third claim", "fourth claim"])
        self.assertIn("\u2026", note)
        self.assertIn("and 2 more", note)
        self.assertNotIn("fourth claim", note)

    def test_blank_claims_are_not_named(self):
        note = removed_note(["   ", "a kept sentence"])
        self.assertIn("a kept sentence", note)
        self.assertNotIn("\u201c\u201d", note)


if __name__ == "__main__":
    unittest.main()
