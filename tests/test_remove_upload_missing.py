"""Removing an upload that is already gone must not claim it removed anything."""
import json, os, tempfile, threading, unittest, urllib.request
from http.server import ThreadingHTTPServer

from chatify import schema
from chatify.pipeline import Engine
from chatify.server import make_handler
from chatify.store import Store

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "apps", "minimal", "app.yaml")


class RemoveUploadMissing(unittest.TestCase):
    def setUp(self):
        cfg = schema.load(APP)
        tmp = tempfile.mkdtemp(prefix='cc-remove-upload-')
        self.engine = Engine(cfg, Store(os.path.join(tmp, 't.db')))
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), make_handler(cfg, self.engine))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.root = 'http://127.0.0.1:%s' % self.server.server_port

    def tearDown(self):
        self.server.shutdown(); self.server.server_close()

    def call(self, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.root + path, data=data, headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read() or b'{}')

    def test_store_delete_stays_a_silent_no_op_for_missing_and_foreign_ids(self):
        # The store deletes only the caller's own row and says nothing about the rest, so a
        # foreign or already-deleted id cannot be told apart from a real one at this layer.
        store = self.engine.store
        ident = store.add_upload('owner', 'Doc', 'text')
        store.delete_upload('owner', 'no-such-upload')
        store.delete_upload('someone-else', ident)
        self.assertEqual([u['id'] for u in store.uploads('owner')], [ident])
        store.delete_upload('owner', ident)
        self.assertEqual(store.uploads('owner'), [])

    def test_route_says_nothing_was_removed_when_the_upload_is_already_gone(self):
        status, added = self.call('/api/uploads', {'name': 'Doc', 'text': 'text to search'})
        self.assertEqual(status, 200)
        ident = added['id']
        status, body = self.call('/api/remove-upload', {'id': ident})
        self.assertEqual(status, 200)
        self.assertTrue(body['removed'], 'the owner removing their own upload removed it')
        self.assertEqual(body['uploads'], [])
        # Second time round the file is gone: the reply must say so instead of claiming a removal.
        status, body = self.call('/api/remove-upload', {'id': ident})
        self.assertEqual(status, 200)
        self.assertFalse(body['removed'], body)
        self.assertEqual(body['uploads'], [])

    def test_route_still_removes_the_callers_own_upload(self):
        ident = self.call('/api/uploads', {'name': 'Keep', 'text': 'text to search'})[1]['id']
        status, body = self.call('/api/remove-upload', {'id': ident})
        self.assertEqual(status, 200)
        self.assertTrue(body['removed'])
        self.assertEqual([u['name'] for u in body['uploads']], [])
