import pathlib, unittest
from chatify.connectors.local_files import document_date, document_attribution
ROOT=pathlib.Path(__file__).resolve().parents[1]
class BriefGaps(unittest.TestCase):
 def test_facts_current_as_of(self):
  self.assertEqual(document_date("# X\n\nFacts current as of 21 Oct 2026 (fetched then).\n"),("2026-10-21","facts current as of"))
 def test_no_key_search_sources_only(self):
  s=(ROOT/"chatify/web/app.js").read_text()
  self.assertIn('tip("Search the sources only"',s); self.assertIn("S.previewOnce = true",s)
  self.assertIn("facts current as of",s)
 def test_focus_ring_neutral(self):
  s=(ROOT/"chatify/web/designsystem.css").read_text()
  line=[l for l in s.splitlines() if ".composer .box:focus-within" in l][0]
  self.assertNotIn("--ui-action",line)
if __name__=="__main__": unittest.main()
class BriefB11C6(unittest.TestCase):
 def test_shared_gate_shell(self):
  s=(ROOT/"chatify/web/shared-settings.html").read_text()
  self.assertIn('/page-shared-settings.css',s);self.assertIn('@import "designsystem.css"',(ROOT/"chatify/web/ui.css").read_text());self.assertIn('header class="site"',s);self.assertNotIn('#b34329',s)
 def test_pdf_caveat_footer_and_links(self):
  s=(ROOT/"chatify/exports.py").read_text()
  self.assertIn("answer_note(turn))",s);self.assertIn("kind=='url'",s);self.assertIn("'url':('',9,14",s);self.assertNotIn("'url':('','9'",s)
  from chatify.exports import _answer_pdf_line
  self.assertEqual(_answer_pdf_line("Use `code`"),('body','Use code'))
  srv=(ROOT/"chatify/server.py").read_text();self.assertNotIn('filename="answer.pdf"',srv)

class Brief117Ci(unittest.TestCase):
 def test_literal_code_not_rewritten(self):
  from chatify.exports import _answer_pdf_line
  self.assertEqual(_answer_pdf_line("`**literal**`"),("body","`**literal**`"))
 def test_fetched_date_keeps_human_format(self):
  raw="# Mars\n\nSource: Wikipedia, https://en.wikipedia.org/wiki/Mars\nFetched 21 Oct 2026.\n\nBody."
  self.assertEqual(document_attribution(raw)[2],"21 Oct 2026")
