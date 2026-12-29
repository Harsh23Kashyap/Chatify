"""The removal note names claims, not source titles, and no drop goes unmentioned."""
import unittest

from chatify.pipeline import Engine, removed_note, title_or_fragment


class TitleOrFragmentTests(unittest.TestCase):
    def test_a_source_title_with_a_pipe_is_not_a_claim(self):
        self.assertTrue(title_or_fragment("Physical Activity Guidelines for Americans | Executive Summary"))

    def test_a_bare_title_is_not_a_claim(self):
        self.assertTrue(title_or_fragment("Executive Summary"))

    def test_a_sentence_is_a_claim(self):
        self.assertFalse(title_or_fragment("Vigorous activity should be spread across the week."))


class RemovedNoteTests(unittest.TestCase):
    def test_a_source_title_is_counted_not_quoted(self):
        note = removed_note(["Physical Activity Guidelines for Americans | Executive Summary",
                             "Vigorous activity should be spread across the week."])
        self.assertNotIn("Physical Activity Guidelines", note)
        self.assertIn("1 table or title fragment", note)
        self.assertIn("Vigorous activity should be spread across the week", note)

    def test_figures_are_elided_when_asked(self):
        note = removed_note(["Group A lost 4.87 kg versus 2.82 kg in group B."], mask_numbers=True)
        self.assertNotIn("4.87", note)
        self.assertIn("Group A lost", note)
        self.assertIn("in group B", note)


class SilentDropTests(unittest.TestCase):
    def test_a_dropped_number_sentence_is_named_in_the_answer(self):
        e = Engine.__new__(Engine)
        ans = "**Possibly, in adults.** [1] Group A lost 4.87 kg versus 2.82 kg in group B. Other work is needed [1]."
        ledger = [{"claim": "Group A lost 4.87 kg versus 2.82 kg in group B.", "cites": []},
                  {"claim": "Other work is needed [1].", "cites": [1]}]
        e.tidy = lambda a, ev: (a, ev)
        e.ledger = lambda a, ev, q: [{"claim": a, "cites": [1]}]
        out, ev, led = e._drop_uncited_numbers(ans, [{"n": 1}], ledger, "")
        self.assertNotIn("4.87", out)                       # the unverified figure stays out
        self.assertIn("could not be verified", out)          # but the removal is explained
        self.assertIn("Group A lost", out)                   # and the sentence is identifiable
        self.assertIn("Other work is needed", out)


if __name__ == "__main__":
    unittest.main()
