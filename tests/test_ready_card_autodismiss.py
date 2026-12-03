import os, unittest

JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chatify", "web", "appbuilder.js"), encoding="utf-8").read()
I = JS.index("completionKey=key;if(data.state==='done')")
BLOCK = JS[I:I + 330]


class ReadyCardAutoDismissTests(unittest.TestCase):
    """Static guards. Real-browser check: card visible after build, gone 10 s later (fixture server)."""

    def test_only_done_state_auto_dismisses(self):
        self.assertIn("if(data.state==='done')", BLOCK)

    def test_delay_is_eight_seconds(self):
        self.assertIn("},8000)", BLOCK)

    def test_dismiss_only_if_same_build_still_showing(self):
        self.assertIn("completionKey===doneKey", BLOCK)

    def test_dismiss_only_if_card_still_in_done_state(self):
        self.assertIn("completion.dataset.state==='done'", BLOCK)

    def test_hides_not_removes(self):
        self.assertIn("completion.hidden=true", BLOCK)

    def test_partial_and_failed_cards_not_auto_hidden(self):
        for state in ("partial", "failed", "error", "cancelled"):
            with self.subTest(state=state):
                self.assertNotIn("data.state==='%s'){const doneKey" % state, JS)

    def test_dismiss_button_still_exists(self):
        self.assertIn("completionDismiss.hidden=false", JS)

    def test_running_card_not_timed(self):
        j = JS.index("Working on:")
        self.assertNotIn("setTimeout", JS[j:j + 400])


if __name__ == '__main__':
    unittest.main()
