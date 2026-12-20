"""A withheld answer used to leave no trace of why it was withheld.

Reported live (20 Dec): "Why does Mars look red?" was withheld as
`invalid_answer` while the retrieved passage did contain the iron-oxide
sentence, so the evidence was sufficient and the withhold was a verification
failure. Nothing was recorded, so the failing check could not be named after the
fact. These tests pin the diagnostic record: flags for every withhold, and the
candidate text only for the operator's own app, never for a shared-gallery
visitor.
"""
import tempfile
import unittest

from chatify import schema
from chatify.pipeline import Engine
from chatify.store import Store

LEDGER = [
    {'claim': 'Mars looks red because of iron(III) oxide dust', 'supported': True, 'cites': [1], 'bad_numbers': []},
    {'claim': 'Mars is about 6,779 km across', 'supported': False, 'cites': [1], 'bad_numbers': ['6,779']},
]
CANDIDATE = 'Mars looks red because its surface is coated in iron oxide dust [1]. Its mean diameter is 6,779 km [1].'
NOTE = 'Note: an unsupported answer was withheld because its repair could not be verified against the sources.'
DIAG = {"reason": "recheck_rejected", "flags": LEDGER, "candidate": CANDIDATE,
        "checked": "Note: the sources may not fully support this: unsupported precision in 6,779 km"}


def make_engine(shared):
    tmp = tempfile.TemporaryDirectory()
    cfg = schema.validate({'sources': [], 'storage': {'path': tmp.name + '/store.db'}})
    cfg['_dir'] = tmp.name
    if shared:
        cfg['_shared_gallery_builtin'] = True
    return Engine(cfg, Store(tmp.name + '/store.db')), tmp


class WithholdRetention(unittest.TestCase):
    def test_operator_app_keeps_flags_and_candidate(self):
        engine, tmp = make_engine(shared=False)
        with tmp:
            engine._record_withhold('owner-a', 'Why does Mars look red?', 'Why does Mars look red?',
                                    DIAG, 'standard')
            keys = [r['name'] for r in engine.store.q("SELECT name FROM states WHERE owner=?", ('owner-a',))]
            keys = [k for k in keys if str(k).startswith('withhold-')]
            self.assertEqual(len(keys), 1, keys)
            rec = engine.store.get_state('owner-a', keys[0])
            self.assertEqual(len(rec['flags']), 2)
            self.assertFalse(rec['flags'][1]['supported'])
            self.assertEqual(rec['flags'][1]['bad_numbers'], ['6,779'])
            self.assertIn('iron oxide', rec['candidate'])
            self.assertEqual(rec['reason'], 'recheck_rejected')
            self.assertIn('unsupported precision', rec['checked'])

    def test_shared_gallery_keeps_flags_but_not_candidate(self):
        engine, tmp = make_engine(shared=True)
        with tmp:
            engine._record_withhold('visitor-1', 'Why does Mars look red?', 'Why does Mars look red?',
                                    DIAG, 'standard')
            keys = [r['name'] for r in engine.store.q("SELECT name FROM states WHERE owner=?", ('visitor-1',))]
            keys = [k for k in keys if str(k).startswith('withhold-')]
            self.assertEqual(len(keys), 1, keys)
            rec = engine.store.get_state('visitor-1', keys[0])
            self.assertEqual(len(rec['flags']), 2)
            self.assertEqual(rec['candidate'], '')
            self.assertEqual(rec['checked'], '')
            self.assertEqual(rec['reason'], 'recheck_rejected')
            self.assertEqual(rec['question'], 'Why does Mars look red?')

    def test_record_is_owner_scoped_and_cannot_break_a_request(self):
        engine, tmp = make_engine(shared=False)
        with tmp:
            engine._record_withhold('owner-a', 'q', 'q', DIAG, 'standard')
            mine = [r['name'] for r in engine.store.q("SELECT name FROM states WHERE owner=?", ('owner-a',))
                    if str(r['name']).startswith('withhold-')]
            theirs = [r['name'] for r in engine.store.q("SELECT name FROM states WHERE owner=?", ('owner-b',))
                      if str(r['name']).startswith('withhold-')]
            self.assertEqual(len(mine), 1)
            self.assertEqual(theirs, [])
            # A broken store must never turn a withhold into a crash.
            class Boom:
                def save_state(self, *a, **k):
                    raise RuntimeError('store down')
            engine.store = Boom()
            engine._record_withhold('owner-a', 'q', 'q', DIAG, 'standard')


if __name__ == '__main__':
    unittest.main(verbosity=2)
