"""The follow-up counts reach the support diagnostics, and only the counts do."""
import io
import logging
import os
import unittest
from unittest import mock

from chatify.pipeline import Engine


class FollowupDiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.buf = io.StringIO()
        handler = logging.StreamHandler(self.buf)
        self.log = logging.getLogger("chatify.support")
        self.log.addHandler(handler)
        self.log.setLevel(logging.WARNING)

    def tearDown(self):
        for h in list(self.log.handlers):
            if isinstance(h, logging.StreamHandler) and getattr(h, "stream", None) is self.buf:
                self.log.removeHandler(h)

    def test_counts_are_recorded_when_diagnostics_are_on(self):
        with mock.patch.dict(os.environ, {"CHATIFY_SUPPORT_DIAGNOSTICS": "1"}):
            Engine._support_diagnostic("followups", "counts", candidates=4, picked=3, shown=0)
        out = self.buf.getvalue()
        self.assertIn('"candidates": 4', out)
        self.assertIn('"picked": 3', out)
        self.assertIn('"shown": 0', out)
        self.assertIn('"stage": "followups"', out)

    def test_nothing_is_recorded_when_diagnostics_are_off(self):
        with mock.patch.dict(os.environ, {"CHATIFY_SUPPORT_DIAGNOSTICS": "0"}):
            Engine._support_diagnostic("followups", "counts", candidates=4, picked=3, shown=0)
        self.assertEqual(self.buf.getvalue().strip(), "")

    def test_only_count_keys_are_recorded(self):
        with mock.patch.dict(os.environ, {"CHATIFY_SUPPORT_DIAGNOSTICS": "1"}):
            Engine._support_diagnostic("followups", "counts", candidates=2, picked=1, shown=1, question="what is mars")
        out = self.buf.getvalue()
        self.assertNotIn("mars", out)
        self.assertIn('"candidates": 2', out)


if __name__ == "__main__":
    unittest.main()
