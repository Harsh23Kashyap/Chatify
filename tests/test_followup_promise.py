import unittest, tempfile, os
from chatify import schema
from chatify.pipeline import Engine
from chatify.store import Store

APP = os.path.join(os.path.dirname(os.path.abspath('tests')), 'apps', 'minimal', 'app.yaml')


class SuggestionPromise(unittest.TestCase):
    """A suggestion the app offers must find evidence in the scope it is offered in."""

    def setUp(self):
        self.cfg = schema.load(APP)
        self.tmp = tempfile.mkdtemp(prefix='cc-gate-')
        self.e = Engine(self.cfg, Store(os.path.join(self.tmp, 't.db')))

    def evidence(self, title, text):
        return [{'n': 1, 'id': 'x', 'title': title, 'text': text, 'year': '2026', 'url': ''}]

    def test_a_template_suggestion_without_evidence_is_not_offered(self):
        ev = self.evidence('Zebra protocol', 'Unrelated passage about zebras.')
        out = self.e.followups('What is Chatify?', 'Chatify answers from your documents [1].', ev,
                               owner='local', scope=None)
        self.assertFalse([q for q in out if 'Zebra protocol' in q],
                         'a suggestion about a title the corpus cannot answer must not be offered: %r' % (out,))

    def test_a_suggestion_with_evidence_is_offered(self):
        # Model-written suggestions the corpus can answer are still offered;
        # template fill from passage titles was removed in the 2026-12-20
        # demo review (heading-shaped/off-topic questions), so a mock turn
        # offers none even when the title itself is answerable.
        ev = self.evidence('Conversation memory', 'Every question is rewritten into a standalone question using the earlier turns.')
        self.assertEqual(self.e.followups('What is Chatify?', 'Chatify turns one YAML file into an app [1].', ev,
                                          owner='local', scope=None), [])
        self.e.cfg['provider']['type'] = 'ollama'
        class P:
            def complete(self, messages):
                return 'How does conversation memory rewrite earlier turns?'
        self.e.provider = P()
        out = self.e.followups('What is Chatify?', 'Chatify turns one YAML file into an app [1].', ev,
                               owner='local', scope=None)
        self.assertEqual(out, ['How does conversation memory rewrite earlier turns?'])

    def test_the_gate_respects_the_scope(self):
        self.e.store.add_upload('local', 'notes.md', 'The Angry Red Planet was released in 1959.')
        ev = self.evidence('What is Chatify', 'Chatify turns one YAML file into a chat application.')
        out = self.e.followups('What is Chatify?', 'Chatify turns one YAML file into an app [1].', ev,
                               owner='local', scope={'source': 'uploads', 'document': 'notes.md'})
        for q in out:
            found, _ = self.e.retrieve(q, owner='local', scope={'source': 'uploads', 'document': 'notes.md'}, _expandable=False)
            self.assertTrue(found, 'every offered suggestion must be answerable inside the scope: %r' % (q,))


if __name__ == '__main__':
    unittest.main()
