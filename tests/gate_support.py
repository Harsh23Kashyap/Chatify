"""One place to stand the no-key gate down for the unittest runner CI uses.

CI runs `python -m unittest discover -s tests -v`; pytest is not a dependency, so a
conftest.py is never loaded there. The no-key gate (A3) stops a turn before the model is
asked when the selected provider has no key. That is right for the chat, but almost every
other test builds an engine with a stub provider and never saves a key, so the gate
pre-empts the path the test is about.

A case that inherits NoKeyGate has the gate stood down for its whole run, from one place
instead of a stub in every module. A case that is about the gate itself sets
real_key_gate = True and sees the real rule.
"""
import unittest

from chatify.pipeline import Engine


class NoKeyGate(unittest.TestCase):
    real_key_gate = False

    def setUp(self):
        super().setUp()
        self._saved_missing_key = Engine.__dict__.get("missing_key")
        self._apply_key_gate()

    def tearDown(self):
        self._restore_key_gate()
        super().tearDown()

    def _apply_key_gate(self):
        if self.real_key_gate:
            self._restore_key_gate()
        else:
            Engine.missing_key = lambda self: False

    def _restore_key_gate(self):
        saved = getattr(self, "_saved_missing_key", None)
        if saved is not None:
            Engine.missing_key = saved

def gate_off(engine):
    """Return `engine` with the no-key gate satisfied.

    The one definition every test that is not about the gate goes through. Call it
    where the engine is built; do not repeat the assignment in each module, and do
    not widen the gate itself for tests that never asked about it.
    """
    engine.missing_key = lambda: False
    return engine
