"""Guard the shared cascade against growing another override stack."""
import re
import unittest
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "chatify" / "web"
TYPE_FILES = ("style.css", "designsystem.css", "settings.css", "builderstudio.css")


class SharedStyleBudget(unittest.TestCase):
    def test_css_budget(self):
        sources = [p.read_text() for p in WEB.rglob("*.css")]
        inline = [css for page in WEB.glob("*.html") for css in
                  re.findall(r"<style[^>]*>(.*?)</style>", page.read_text(), re.S)]
        self.assertLessEqual(sum(len(s.splitlines()) for s in sources + inline), CSS_LINES)
        self.assertLessEqual(sum(s.count("!important") for s in sources + inline), CSS_IMPORTANTS)

    def test_page_stylesheets_share_the_layer_order(self):
        entry = (WEB / "ui.css").read_text()
        self.assertIn("@layer tokens, base, components, surfaces, utilities;", entry)
        for page in WEB.glob("*.html"):
            with self.subTest(page=page.name):
                links = re.findall(r'<link rel="stylesheet" href="/([^"]+)"', page.read_text())
                self.assertEqual(len(links), 1)
                self.assertTrue((WEB / links[0]).read_text().startswith('@import "ui.css";'))
        for sheet in WEB.glob("*.css"):
            self.assertNotRegex(sheet.read_text(), r"var\(--(?:cream|paper)\b", sheet.name)

    def test_type_declarations_use_the_shared_scale(self):
        for name in TYPE_FILES:
            for size in re.findall(r"font-size:\s*([^;}!]+)", (WEB / name).read_text()):
                with self.subTest(sheet=name, size=size):
                    self.assertTrue(size == "0" or "var(--ui-type-" in size)


CSS_LINES = 7443
CSS_IMPORTANTS = 30
