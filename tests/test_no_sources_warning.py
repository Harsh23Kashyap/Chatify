import os, re, unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chatify", "web")
JS = open(os.path.join(ROOT, "appbuilder.js"), encoding="utf-8").read()
CSS = open(os.path.join(ROOT, "builderstudio.css"), encoding="utf-8").read()


class NoSourcesWarningTests(unittest.TestCase):
    """Static guards. The visible result was checked in a real browser against the fixture server (screenshot w3_review)."""

    def test_warning_class_present(self):
        self.assertIn("builder-no-sources-warning", JS)

    def test_warning_is_a_div_not_a_p(self):
        # The draft summary status line is found with querySelector('p'); a p here would steal it.
        self.assertIn("noSourcesWarn=el('div')", JS)
        self.assertNotIn("noSourcesWarn=el('p')", JS)

    def test_shown_only_when_sources_array_is_empty(self):
        self.assertIn("Array.isArray(canonical.sources)&&canonical.sources.length===0", JS)

    def test_not_shown_before_review_step(self):
        self.assertIn("currentStep>=1", JS)

    def test_hidden_toggle_follows_state(self):
        self.assertIn("noSourcesWarn.hidden=!noSources", JS)

    def test_text_cleared_when_not_needed(self):
        self.assertIn("noSourcesWarn.textContent=noSources?", JS)

    def test_placed_right_after_title(self):
        self.assertIn("draftSummary.querySelector('h4').after(noSourcesWarn)", JS)

    def test_message_says_what_to_do(self):
        for phrase in ("no sources", "nothing to cite", "Wikipedia", "arXiv", "your own documents"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, JS)

    def test_role_note_for_assistive_tech(self):
        self.assertIn("noSourcesWarn.setAttribute('role','note')", JS)

    def test_css_wraps_text_and_respects_hidden(self):
        self.assertIn(".builder-no-sources-warning{", CSS)
        self.assertRegex(CSS, r"\.builder-no-sources-warning\[hidden\]\{display:none\}")
        self.assertIn("white-space:normal", CSS)

    def test_warning_created_once(self):
        self.assertEqual(JS.count("el('div');noSourcesWarn.className"), 1)

    def test_summary_status_line_still_first_p(self):
        self.assertIn("draftSummary.append(el('h4','Current draft'),el('p'),el('small'))", JS)


if __name__ == '__main__':
    unittest.main()
