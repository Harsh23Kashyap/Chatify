"""Regression tests for the Configuration page navigation.

Shubhi could not find the "Sources and APIs" panel from the Configuration page:
the section was reachable only from the Answers group, so anyone looking under
Workspace (where the rest of the setup lives) never saw it.  These tests pin the
navigation map in ``chatify/web/settings.js`` so a section cannot silently drop
out of a group again.
"""

from __future__ import annotations

import pathlib
import re
import unittest

WEB = pathlib.Path(__file__).resolve().parent.parent / "chatify" / "web"
SETTINGS_JS = (WEB / "settings.js").read_text(encoding="utf-8")
PANELS_JS = (WEB / "panels.js").read_text(encoding="utf-8")

GROUP_ORDER = ["start", "config", "frontend", "manage"]
GROUP_TITLES = {
    "start": "Workspace",
    "config": "Answers",
    "frontend": "Appearance",
    "manage": "Maintenance",
}
SOURCES_LABEL = "Sources and APIs"


def _groups_literal() -> str:
    """Return the source text of the ``const groups=[...]`` array literal."""
    marker = "const groups=["
    start = SETTINGS_JS.index(marker) + len("const groups=")
    depth = 0
    for pos in range(start, len(SETTINGS_JS)):
        char = SETTINGS_JS[pos]
        if char == "[":
            depth += 1
        elif char == "]":
            depth -= 1
            if depth == 0:
                return SETTINGS_JS[start : pos + 1]
    raise AssertionError("unbalanced groups literal in settings.js")


def _group_chunks() -> dict[str, str]:
    literal = _groups_literal()
    heads = list(re.finditer(r'\["(start|config|frontend|manage)","([^"]+)",', literal))
    if not heads:
        raise AssertionError("no navigation groups found in settings.js")
    chunks: dict[str, str] = {}
    for index, head in enumerate(heads):
        end = heads[index + 1].start() if index + 1 < len(heads) else len(literal)
        chunks[head.group(1)] = literal[head.end() : end]
    return chunks


def _entries(group: str) -> list[tuple[str, str]]:
    return re.findall(r'\["([a-z0-9-]+)","([^"]+)"', _group_chunks()[group])


def _web_sources() -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in sorted(WEB.glob("*.js")))


class NavigationMapTest(unittest.TestCase):
    def test_workspace_group_offers_sources_and_apis(self):
        """Workspace must list Sources and APIs: that is where setup work starts."""
        self.assertIn(
            ("search", SOURCES_LABEL),
            _entries("start"),
            "Workspace group must offer Sources and APIs so the section is findable from setup",
        )

    def test_answers_group_keeps_sources_and_apis(self):
        """The original Answers home for the section must not be removed by the fix."""
        self.assertIn(("search", SOURCES_LABEL), _entries("config"))

    def test_sources_label_is_identical_in_both_groups(self):
        labels = {label for group in ("start", "config") for sec, label in _entries(group) if sec == "search"}
        self.assertEqual(labels, {SOURCES_LABEL})

    def test_navigation_groups_are_the_four_named_groups(self):
        chunks = _group_chunks()
        self.assertEqual(list(chunks), GROUP_ORDER)
        for key, title in GROUP_TITLES.items():
            self.assertIn(f'"{key}","{title}"', _groups_literal())

    def test_no_group_lists_the_same_section_twice(self):
        for group in GROUP_ORDER:
            sections = [sec for sec, _label in _entries(group)]
            self.assertEqual(len(sections), len(set(sections)), f"duplicate section in group {group}: {sections}")

    def test_every_navigation_target_has_a_section_panel(self):
        """A nav entry pointing at a missing panel is a dead link."""
        sources = _web_sources()
        for group in GROUP_ORDER:
            for section, _label in _entries(group):
                if section.startswith("workspace-") or group == "frontend":
                    continue  # workspace-* opens the workspace panel; Appearance ids come from SECTIONS
                self.assertIn(f"sec-{section}", sources, f"nav entry {section} has no panel")

    def test_search_section_panel_is_built_by_the_page(self):
        self.assertIn('id:"sec-search"', PANELS_JS)

    def test_opening_sources_from_simple_mode_switches_to_advanced(self):
        """The nav link must not be a dead end when the page opens in Simple mode."""
        allowed = re.search(r"document\.body\.classList\.contains\('simple'\)&&!\[([^\]]*)\]\.includes\(id\)", SETTINGS_JS)
        self.assertIsNotNone(allowed, "simple-mode section allow-list not found in showSection")
        simple_sections = re.findall(r"'([^']+)'", allowed.group(1))
        self.assertNotIn("search", simple_sections, "Sources and APIs must switch the page to Advanced mode")

    def test_mobile_section_picker_is_built_from_the_nav_links(self):
        self.assertIn('for(const link of panels.querySelectorAll(\'.nav-group[data-group="\'+group+\'"] a\'))', SETTINGS_JS)


if __name__ == "__main__":
    unittest.main()
