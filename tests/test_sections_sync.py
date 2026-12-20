"""The browser's section list must match the server's, or Build with AI returns HTTP 400.

The 18 December report from the scoring sheet is the case this guards: web/build.js
SECTIONS_ALL lacked "agent" while appbuilder.SECTIONS had it, so every build and every
draft validation failed until the browser's request was patched by hand.
"""
import re, unittest
from pathlib import Path
from chatify import appbuilder

ROOT = Path(__file__).resolve().parents[1]


def client_sections():
    js = (ROOT / "chatify" / "web" / "build.js").read_text(encoding="utf-8")
    m = re.search(r"SECTIONS_ALL\s*=\s*\[([^\]]*)\]", js)
    assert m, "SECTIONS_ALL not found in web/build.js"
    return [x.strip().strip("'\"") for x in m.group(1).split(",") if x.strip()]


class SectionsSync(unittest.TestCase):
    def test_client_and_server_section_lists_match(self):
        self.assertEqual(sorted(client_sections()), sorted(appbuilder.SECTIONS))

    def test_no_duplicates_on_either_side(self):
        self.assertEqual(len(client_sections()), len(set(client_sections())))
        self.assertEqual(len(appbuilder.SECTIONS), len(set(appbuilder.SECTIONS)))


if __name__ == "__main__":
    unittest.main()
