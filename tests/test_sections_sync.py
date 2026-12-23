"""The browser's section list must match the server's, or Build with AI returns HTTP 400.

The 18 December report from the scoring sheet is the case this guards: web/build.js
SECTIONS_ALL lacked "agent" while appbuilder.SECTIONS had it, so every build and every
draft validation failed until the browser's request was patched by hand.

What the client must carry is derived from the code, never hardcoded. The client names
every section the background builder drafts (buildjobs.BUILT_SECTIONS) and every area
the builder fills on top of the schema (appbuilder.EXTRAS); it may leave out only the
sections the builder neither drafts nor fills. Today that is one section, "agent":
buildjobs.PARTS excludes it on purpose, and appbuilder.review() fails a draft that omits
a selected section, so asking the client for it would break drafts that leave it out.
The day agent mode gains a builder surface, BUILT_SECTIONS grows, the omission set
shrinks, and this test starts requiring it without anyone editing the expectation.
"""
import re, unittest
from pathlib import Path
from chatify import appbuilder, buildjobs

ROOT = Path(__file__).resolve().parents[1]


def client_sections():
    js = (ROOT / "chatify" / "web" / "build.js").read_text(encoding="utf-8")
    m = re.search(r"SECTIONS_ALL\s*=\s*\[([^\]]*)\]", js)
    assert m, "SECTIONS_ALL not found in web/build.js"
    return [x.strip().strip("'\"") for x in m.group(1).split(",") if x.strip()]


def dialog_sections():
    js = (ROOT / "chatify" / "web" / "appbuilder.js").read_text(encoding="utf-8")
    m = re.search(r"const all\s*=\s*\[([^\]]*)\]", js)
    assert m, "const all not found in web/appbuilder.js"
    return [x.strip().strip("'\"") for x in m.group(1).split(",") if x.strip()]


def omission_set():
    """Sections the client may leave out, computed from the builder's own lists."""
    return set(appbuilder.SECTIONS) - set(buildjobs.BUILT_SECTIONS) - set(appbuilder.EXTRAS) - {"schema_version"}


class SectionsSync(unittest.TestCase):
    def test_client_and_server_section_lists_match(self):
        client = set(client_sections())
        self.assertEqual(
            sorted(set(appbuilder.SECTIONS) - client),
            sorted(omission_set()),
            "client leaves out a section the builder drafts or fills, or leaves out more than the builder allows",
        )

    def test_client_selects_every_built_section(self):
        missing = sorted(set(buildjobs.BUILT_SECTIONS) - set(client_sections()))
        self.assertEqual(missing, [], "client does not select every built section: " + ", ".join(missing))

    def test_client_names_no_section_the_server_rejects(self):
        unknown = sorted(set(client_sections()) - set(appbuilder.SECTIONS))
        self.assertEqual(unknown, [], "client names sections the server rejects: " + ", ".join(unknown))

    def test_build_page_and_dialog_lists_agree(self):
        self.assertEqual(sorted(client_sections()), sorted(dialog_sections()))

    def test_no_duplicates_on_either_side(self):
        self.assertEqual(len(client_sections()), len(set(client_sections())))
        self.assertEqual(len(appbuilder.SECTIONS), len(set(appbuilder.SECTIONS)))
        self.assertEqual(len(dialog_sections()), len(set(dialog_sections())))


if __name__ == "__main__":
    unittest.main()
