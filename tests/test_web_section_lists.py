"""The browser section lists must match the server section list.

buildjobs.start requires the posted section list to equal appbuilder.SECTIONS
exactly, so a section that reaches the schema without reaching the web clients
makes every Build with AI start fail with "Background build currently generates
a complete app". The settings dialog and the build page name their sections in
their own hardcoded lists; the import inventory labels them in another. Keep
them in step here instead of only in the browser suite.
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from chatify import appbuilder, schema

WEB = ROOT / 'chatify/web'


def js_array(name, source):
    match = re.search(name + r"\s*=\s*\[([^\]]*)\]", source)
    if match is None:
        raise AssertionError(name + ' not found')
    return re.findall(r"'([^']+)'", match.group(1))


def js_object_keys(name, source):
    match = re.search(name + r"=\{(.*?)\};", source, re.S)
    if match is None:
        raise AssertionError(name + ' not found')
    return re.findall(r"(\w+):'", match.group(1))


class WebSectionLists(unittest.TestCase):
    def test_builder_dialog_sections_match_server(self):
        sections = js_array('const all', (WEB / 'appbuilder.js').read_text())
        self.assertEqual(sections, appbuilder.SECTIONS, 'chatify/web/appbuilder.js sections drifted from appbuilder.SECTIONS')

    def test_build_page_sections_match_server(self):
        sections = js_array('const SECTIONS_ALL', (WEB / 'build.js').read_text())
        self.assertEqual(sections, appbuilder.SECTIONS, 'chatify/web/build.js sections drifted from appbuilder.SECTIONS')

    def test_import_inventory_labels_cover_every_schema_section(self):
        names = js_object_keys('const names', (WEB / 'nerdload.js').read_text())
        self.assertEqual(names, list(schema.DEFAULTS), 'chatify/web/nerdload.js labels drifted from schema.DEFAULTS')


if __name__ == '__main__':
    unittest.main()
