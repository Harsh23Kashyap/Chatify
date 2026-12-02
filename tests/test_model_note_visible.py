import os, unittest

JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chatify", "web", "appbuilder.js"), encoding="utf-8").read()


class ModelNoteVisibleTests(unittest.TestCase):
    """Static guards. The visual proof is a real-browser run, reported separately."""

    def test_note_scrolled_into_view_after_load(self):
        self.assertIn("modelNote.scrollIntoView({block:'nearest'})", JS)

    def test_scroll_runs_in_finally_so_errors_are_visible_too(self):
        i = JS.index("finally{loadModels.disabled=false;")
        self.assertIn("scrollIntoView", JS[i:i + 200])

    def test_note_announced_as_status(self):
        self.assertIn("modelNote.setAttribute('role','status')", JS)

    def test_scroll_guarded_for_old_browsers(self):
        self.assertIn("typeof modelNote.scrollIntoView==='function'", JS)

    def test_button_still_reenabled(self):
        self.assertIn("loadModels.disabled=false", JS)

    def test_result_and_error_text_unchanged(self):
        self.assertIn("model identifiers. Choose one or type your own. No model has been tested.", JS)
        self.assertIn("modelNote.textContent=error.message", JS)


if __name__ == '__main__':
    unittest.main()
