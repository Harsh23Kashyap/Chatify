"""QA slice A web thread actions (2026-12-26), static contract checks."""
import unittest
from pathlib import Path

S = (Path(__file__).resolve().parents[1] / "chatify/web/app.js").read_text()


class TempMoreActions(unittest.TestCase):
    def test_saved_turn_only_actions(self):
        self.assertIn("const savedTurn = !S.temp && !!t.id;", S)
        self.assertIn("if (canCopy && savedTurn)", S)
        self.assertIn('if (savedTurn) meta.append(el("button", { "data-more": "1", "data-group": "transform"', S)
        self.assertIn('if (savedTurn) meta.append(el("button", { "data-more": "1", "data-group": "danger"', S)
        self.assertIn('if (usable && savedTurn) for (const s of ["quick", "deep"])', S)

    def test_branch_temp_check_before_prompt(self):
        body = S.split("async function branchQuestion")[1].split("async function")[0]
        self.assertLess(body.index("S.temp"), body.index("CCDialog.prompt"))


class RegenVariant(unittest.TestCase):
    def test_variant_inserted_after_original_not_pushed(self):
        self.assertIn("S.turns.splice(at + 1, 0, r)", S)
        self.assertNotIn("S.turns.push(r); resetSources()", S)

    def test_repeat_variant_not_duplicated_and_busy_feedback(self):
        self.assertIn("!S.turns.some((x) => x.id && x.id === r.id)", S)
        self.assertIn('toast("That variant is already being written.")', S)


class UndoScopeEscape(unittest.TestCase):
    def test_undo_toast_expires(self):
        self.assertIn("timer=setTimeout(close,lifetime)", S)
        self.assertNotIn("if(!action)timer=setTimeout", S)

    def test_scope_cleared_on_switches(self):
        self.assertGreaterEqual(S.count("S.scope = null; if (S.sources) S.sources.clear();"), 3)

    def test_escape_closes_one_layer(self):
        # Sources/nav/menu handlers yield to menus above them and stop the
        # event so sibling layers do not all close on one press.
        self.assertIn("stopImmediatePropagation(); closeSources()", S)
        self.assertIn("stopImmediatePropagation();closeAccount()", S)
        self.assertIn("e.stopPropagation(); closeHistoryMenu()", S)


if __name__ == "__main__":
    unittest.main()
