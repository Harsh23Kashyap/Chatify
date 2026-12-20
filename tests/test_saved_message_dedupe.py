import os, unittest

JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chatify", "web", "appbuilder.js"), encoding="utf-8").read()


class SavedMessageDedupeTests(unittest.TestCase):
    """Static guards. Real-browser check on the fixture server: after Update, the top notice is gone and the
    'Configuration saved' card hides about 8 s later, leaving the heading, summary and footer line."""

    def test_plain_saved_notice_cleared_after_save(self):
        self.assertIn("/^Configuration saved\\./.test(draftNotice.textContent))draftNotice.textContent=''", JS)

    def test_only_on_save_step_and_saved_draft(self):
        self.assertIn("if(currentDraftSaved()&&currentStep===2&&", JS)

    def test_hosted_notice_kept(self):
        self.assertIn("!savedHosted&&/^Configuration saved", JS)

    def test_notice_hidden_logic_still_follows_text(self):
        self.assertIn("draftNotice.hidden=!draftNotice.textContent;", JS)

    def test_saved_card_observer_exists(self):
        self.assertIn("savedCardTimer", JS)

    def test_saved_card_timer_is_eight_seconds(self):
        i = JS.index("savedCardTimer=setTimeout")
        self.assertIn("},8000)", JS[i:i + 220])

    def test_only_saved_heading_is_timed(self):
        self.assertEqual(JS.count("completionHeading.textContent==='Configuration saved'"), 2)

    def test_timer_cleared_on_each_change(self):
        self.assertIn("clearTimeout(savedCardTimer)", JS)

    def test_error_and_unknown_cards_not_timed(self):
        i = JS.index("let savedCardTimer")
        block = JS[i:i + 520]
        for word in ("Action needs attention", "Status needs checking"):
            with self.subTest(word=word):
                self.assertNotIn(word, block)

    def test_observer_defined_before_actionstate(self):
        self.assertLess(JS.index("let savedCardTimer"), JS.index("actionState=(state,text,successHeading)=>{"))


if __name__ == '__main__':
    unittest.main()
