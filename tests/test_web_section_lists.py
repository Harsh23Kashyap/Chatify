"""The browser section lists must satisfy the build-start section contract.

buildjobs.start accepts a posted list only when it selects every section the
background builder drafts (buildjobs.BUILT_SECTIONS), and appbuilder.sections
rejects any name outside appbuilder.SECTIONS. The settings dialog and the build
page name their sections in their own hardcoded lists, so a schema section that
reaches generation without reaching them stops every Build with AI start. The
import inventory labels the same sections in a third list.
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from chatify import appbuilder, buildjobs, schema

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
    def assert_selects_every_built_section(self, name, sections):
        missing = sorted(buildjobs.BUILT_SECTIONS - set(sections))
        self.assertEqual(missing, [], name + ' does not select every built section: ' + ', '.join(missing))
        unknown = sorted(set(sections) - set(appbuilder.SECTIONS))
        self.assertEqual(unknown, [], name + ' names sections the server rejects: ' + ', '.join(unknown))

    def test_builder_dialog_sections_select_every_built_section(self):
        self.assert_selects_every_built_section('chatify/web/appbuilder.js', js_array('const all', (WEB / 'appbuilder.js').read_text()))

    def test_build_page_sections_select_every_built_section(self):
        self.assert_selects_every_built_section('chatify/web/build.js', js_array('const SECTIONS_ALL', (WEB / 'build.js').read_text()))

    def test_import_inventory_labels_cover_every_schema_section(self):
        names = js_object_keys('const names', (WEB / 'nerdload.js').read_text())
        self.assertEqual(names, list(schema.DEFAULTS), 'chatify/web/nerdload.js labels drifted from schema.DEFAULTS')


if __name__ == '__main__':
    unittest.main()
