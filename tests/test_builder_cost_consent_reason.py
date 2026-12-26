"""The Build with AI consent has to say what the request will cost, and why it cannot be priced.

The 19 Dec review (line 58) asked the consent to name the model, say whether the
requests are free or paid, give an estimated request count and cost range where
that is known, and say plainly when an estimate is unavailable. Chatify cannot
know the count before the build: it depends on how many areas the draft leaves
open, and prices differ by provider and model. So the panel says that, and it
must not print a number it cannot stand behind.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def cost_note():
    source = (ROOT / "chatify/web/appbuilder.js").read_text()
    start = source.index("const costNote=()=>{")
    end = source.index("\n", start)
    return source[start:end]


class BuilderCostConsent(unittest.TestCase):
    def test_consent_names_the_model(self):
        note = cost_note()
        self.assertIn("providerLabel(st.provider)+' '+st.model", note)
        self.assertIn("'your selected model'", note)

    def test_consent_separates_free_from_paid(self):
        note = cost_note()
        self.assertIn("no provider bills these requests", note)
        self.assertIn("may cost money, billed by your provider", note)
        self.assertIn("may cost money, depending on your provider", note)

    def test_consent_says_why_no_estimate_is_given(self):
        note = cost_note()
        self.assertIn("cannot estimate how many requests a build will use or what they will cost", note)
        self.assertIn("the number depends on how many areas your draft leaves the build to work through", note)
        self.assertIn("prices differ by provider and model", note)

    def test_consent_does_not_invent_a_number_or_price(self):
        note = cost_note()
        self.assertNotRegex(note, r"\$\s?\d")
        self.assertNotRegex(note, r"\b\d+\s*(requests|dollars|cents)\b")

    def test_consent_warns_about_keys_and_private_data(self):
        self.assertIn("Do not enter keys or private data", cost_note())


if __name__ == "__main__":
    unittest.main()
