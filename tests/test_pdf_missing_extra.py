import unittest
from unittest.mock import patch
from chatify import exports

class PdfMissingExtra(unittest.TestCase):
    def test_missing_extra_is_actionable_not_server_error(self):
        # Without the documents extra the PDF button must explain the fix
        # (400-mapped ValueError), not surface a bare 500 "Server error",
        # and must name the real package (chatify-app, not chatify).
        turn = {'question': 'q', 'answer': 'a', 'evidence': []}
        with patch.object(exports, 'FPDF', None):
            with self.assertRaises(ValueError) as cm:
                exports.pdf_bytes('Chat', turn)
        self.assertIn("chatify-app[documents]", str(cm.exception))
