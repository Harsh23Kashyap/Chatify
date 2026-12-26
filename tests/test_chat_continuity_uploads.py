"""Chat continuity + upload scope, reconciled onto main e518986.

Main already carries the My-uploads scope row, upload scope validation and
retrieval, upload list/removal, the SameSite=Lax visitor cookie and the
chat-gone recovery note. What remains here: uploads scope must still
retrieve when the request also carries an explicit configured-source list
(the composer sends both), no orphan chat/topic when a first question is
stopped or invalid, public mode never silently falling back to the shared
"local" owner, the gallery landing minting the visitor cookie, empty
topics hidden from the API, and the frontend reconciliation/reset hooks.
"""
import json, pathlib, tempfile, threading, unittest, urllib.request, urllib.error
from http.server import ThreadingHTTPServer
from chatify import schema
from chatify.pipeline import Engine
from chatify.server import make_handler
from chatify.store import Store

ROOT = pathlib.Path(__file__).resolve().parents[1]


def engine_with_docs(tmp):
    p = pathlib.Path(tmp)
    (p / 'docs').mkdir(exist_ok=True)
    (p / 'docs/a.md').write_text('# Apples\nApples have fiber.')
    cfg = schema.validate({'sources': [{'id': 'docs', 'type': 'local_files', 'path': 'docs', 'refresh_interval': 0}],
                           'retrieval': {'top_k': 4}})
    cfg['_dir'] = str(p)
    return Engine(cfg, Store(':memory:'))


class UploadScope(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.e = engine_with_docs(self.tmp.name)
        self.e.store.add_upload('a', 'chat.md', 'Zebrafish lanterns glow over the harbor at dusk.')
        self.e.store.add_upload('a', 'notes.md', 'Zebrafish are small freshwater fish from South Asia.')
        self.e.store.add_upload('b', 'chat.md', 'Zebrafish secret belonging to another visitor.')

    def test_upload_collection_scope_validates_and_retrieves_only_uploads(self):
        scope = self.e.validate_scope({'source': 'uploads'}, 'a')
        rows, _ = self.e.retrieve('zebrafish', owner='a', scope=scope)
        self.assertTrue(rows)
        self.assertTrue(all(r['source'] == 'uploads' for r in rows))
        self.assertNotIn('another visitor', ' '.join(r['text'] for r in rows))

    def test_single_upload_document_scope(self):
        scope = self.e.validate_scope({'source': 'uploads', 'document': 'chat.md'}, 'a')
        rows, _ = self.e.retrieve('zebrafish', owner='a', scope=scope)
        self.assertTrue(rows)
        self.assertTrue(all(r.get('document') == 'chat.md' for r in rows))
        self.assertIn('lanterns', ' '.join(r['text'] for r in rows))

    def test_unknown_upload_document_rejected(self):
        with self.assertRaises(ValueError):
            self.e.validate_scope({'source': 'uploads', 'document': 'missing.md'}, 'a')
        # Another visitor's upload of the same name is not this owner's scope.
        with self.assertRaises(ValueError):
            self.e.validate_scope({'source': 'uploads', 'document': 'notes.md'}, 'b')

    def test_upload_scope_retrieves_alongside_explicit_source_list(self):
        # The composer sends scope plus the selected configured sources; the
        # picked uploads scope must not be dropped because of that list.
        scope = {'source': 'uploads', 'document': 'chat.md'}
        rows, _ = self.e.retrieve('zebrafish lanterns', source_ids=['docs'], owner='a', scope=scope)
        self.assertTrue(rows)
        self.assertTrue(all(r['source'] == 'uploads' for r in rows))

    def test_explicit_uploads_source_retrieves_uploads(self):
        rows, _ = self.e.retrieve('zebrafish lanterns', source_ids=['uploads'], owner='a')
        self.assertTrue(rows)
        self.assertTrue(all(r['source'] == 'uploads' for r in rows))

    def test_configured_scope_still_excludes_uploads(self):
        rows, _ = self.e.retrieve('zebrafish lanterns', owner='a', scope={'source': 'docs'})
        self.assertFalse([r for r in rows if r['source'] == 'uploads'])

    def test_temporary_chat_does_not_read_uploads(self):
        done = list(self.e.ask_stream('a', None, 'What zebrafish lanterns glow?',
                                      temporary=True, scope={'source': 'uploads', 'document': 'chat.md'}))[-1][1]
        self.assertFalse([e for e in done['evidence'] if e['source'] == 'uploads'])
        self.assertEqual(self.e.store.chats('a'), [])

    def test_scoped_upload_question_saves_scope(self):
        scope = {'source': 'uploads', 'document': 'chat.md'}
        done = list(self.e.ask_stream('a', None, 'What glows over the harbor?', scope=scope))[-1][1]
        self.assertEqual(done['scope'], scope)
        self.assertTrue(done['chat'])
        self.assertEqual(self.e.store.get_state('a', 'scope-' + done['id']), scope)


class DeferredCreation(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.e = engine_with_docs(self.tmp.name)

    def test_stopped_first_question_creates_no_chat_or_topic(self):
        gen = self.e.ask_stream('a', None, 'What is fiber?')
        next(gen)  # first progress event, then the user stops / disconnects
        gen.close()
        self.assertEqual(self.e.store.chats('a'), [])
        self.assertEqual(self.e.store.topics('a'), [])

    def test_invalid_scope_creates_no_chat_or_topic(self):
        with self.assertRaises(ValueError):
            next(self.e.ask_stream('a', None, 'Fiber?', scope={'source': 'bad'}))
        self.assertEqual(self.e.store.chats('a'), [])
        self.assertEqual(self.e.store.topics('a'), [])

    def test_completed_first_question_creates_chat_and_topic(self):
        done = list(self.e.ask_stream('a', None, 'What is fiber?'))[-1][1]
        self.assertTrue(done['chat'] and done['topic'])
        self.assertEqual([c['id'] for c in self.e.store.chats('a')], [done['chat']])
        self.assertEqual(len(self.e.store.turns('a', done['chat'])), 1)

    def test_ask_without_chat_creates_on_save(self):
        r = self.e.ask('a', None, 'What is fiber?')
        self.assertTrue(r['chat'] and r['topic'])
        self.assertEqual(len(self.e.store.turns('a', r['chat'])), 1)

    def test_existing_chat_new_topic_deferred_until_save(self):
        chat = self.e.store.new_chat('a')
        gen = self.e.ask_stream('a', chat, 'What is fiber?', new_topic=True)
        next(gen); gen.close()
        self.assertEqual(self.e.store.topics('a'), [])


class PublicIdentityHttp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        cfg = schema.validate({'sources': [], 'server': {'public': True},
                               'storage': {'path': self.tmp.name + '/store.db'}})
        cfg['_dir'] = self.tmp.name
        self.store = Store(cfg['storage']['path']); self.engine = Engine(cfg, self.store)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), make_handler(cfg, self.engine))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.root = 'http://127.0.0.1:' + str(self.server.server_port)

    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.tmp.cleanup()

    def call(self, path, body=None, cookie=None):
        h = {'Content-Type': 'application/json'}
        if cookie: h['Cookie'] = 'cc_visitor=' + cookie
        q = urllib.request.Request(self.root + path,
                                   data=None if body is None else json.dumps(body).encode(), headers=h)
        try:
            with urllib.request.urlopen(q) as r: return r.status, r.read(), r.headers
        except urllib.error.HTTPError as r: return r.code, r.read(), r.headers

    def test_public_api_without_visitor_cookie_never_uses_local_owner(self):
        status, body, _ = self.call('/api/chats', {'title': 'Orphan'})
        self.assertNotEqual(status, 200)
        self.assertIn(b'visitor session', body)
        self.assertEqual(self.store.chats('local'), [])

    def test_public_actions_catalog_stays_readable_without_cookie(self):
        status, body, _ = self.call('/api/actions')
        self.assertEqual(status, 200)

    def test_scopes_lists_uploads_and_topics_hides_empty(self):
        cookie = 'a' * 32
        self.call('/api/uploads', {'name': 'chat.md', 'text': 'Harbor lantern notes'}, cookie)
        rows = json.loads(self.call('/api/scopes', cookie=cookie)[1])
        uploads = [r for r in rows if r['source'] == 'uploads']
        self.assertEqual(len(uploads), 1)
        # Uploads now carry an id so two files with the same name stay distinct;
        # the chooser lists each as {id, name}.
        self.assertEqual([d['name'] for d in uploads[0]['documents']], ['chat.md'])
        doc_id = uploads[0]['documents'][0]['id']
        self.assertIn('ready to search', uploads[0]['details'][doc_id])
        # Another visitor sees no uploads row.
        rows_b = json.loads(self.call('/api/scopes', cookie='b' * 32)[1])
        self.assertEqual([r for r in rows_b if r['source'] == 'uploads'], [])
        # Empty topic (stopped question leftover) is not listed.
        self.store.new_topic('visitor:' + cookie, 'What is Jupiter?')
        self.assertEqual(json.loads(self.call('/api/topics', cookie=cookie)[1]), [])


class FrontendHooks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = (ROOT / 'chatify/web/app.js').read_text()

    def test_open_chat_failure_reconciles_without_mutating_visible_chat(self):
        body = self.js[self.js.index('async function openChat'):self.js.index('async function openTopic')]
        self.assertIn('catch', body)
        self.assertLess(body.index('/api/turns'), body.index('S.chat = id'))

    def test_open_topic_failure_reconciles_without_mutating_visible_chat(self):
        body = self.js[self.js.index('async function openTopic'):self.js.index('async function newChat')]
        self.assertIn('catch', body)
        self.assertLess(body.index('/api/topic-turns'), body.index('S.topic = id'))

    def test_open_topic_and_send_reset_stale_sources_panel(self):
        topic = self.js[self.js.index('async function openTopic'):self.js.index('async function newChat')]
        self.assertIn('resetSources()', topic)
        send = self.js[self.js.index('async function send()'):self.js.index('// Overlay lifecycle')]
        self.assertIn('resetSources()', send)

    def test_sidebar_reconciles_visible_chat_missing_from_list(self):
        self.assertIn('history-missing', self.js)
        self.assertIn("isn't in your saved list", self.js)

    def test_upload_dialog_lists_and_removes_uploads(self):
        body = self.js[self.js.index('async function uploadDialog'):self.js.index('function contextDialog')]
        self.assertIn('/api/uploads', body)
        self.assertIn('/api/remove-upload', body)
        self.assertIn('Source scope', body)
        # Adding a web page refreshes the added-files list in place.
        self.assertIn('refreshAdded()', body.split('addLink.onclick')[1])

    def test_gallery_landing_mints_visitor_cookie_with_lax(self):
        server = (ROOT / 'chatify/server.py').read_text()
        gallery = server[server.index('def _gallery_page'):]
        self.assertIn('cc_visitor=%s; Path=/; HttpOnly; SameSite=Lax', gallery)
        self.assertNotIn('SameSite=Strict', gallery)


if __name__ == '__main__':
    unittest.main()
