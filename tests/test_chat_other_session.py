import unittest,threading,json,urllib.request,urllib.error,tempfile
from http.server import ThreadingHTTPServer
from chatify import schema
from chatify.pipeline import Engine
from chatify.store import Store
from chatify.server import make_handler


class ChatOtherSessionTests(unittest.TestCase):
    """A chat that exists under another visitor id is not the same thing as a
    chat that never existed. The 2026-12-19 demo review hit the first case and
    was told "Chat not found", which reads as work that was never done."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg = schema.validate({'auth': {'mode': 'none'}, 'server': {'public': True}, 'sources': []})
        self.cfg['_dir'] = self.tmp.name
        self.store = Store(':memory:')
        self.engine = Engine(self.cfg, self.store)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), make_handler(self.cfg, self.engine))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = 'http://127.0.0.1:' + str(self.server.server_port)

    def tearDown(self):
        self.server.shutdown(); self.server.server_close()
        try: self.engine.nerd_loader.close()
        except Exception: pass
        self.tmp.cleanup()

    def call(self, path, data=None, visitor=None):
        req = urllib.request.Request(self.base + path,
                                     data=None if data is None else json.dumps(data).encode(),
                                     headers={'Content-Type': 'application/json'})
        if visitor:
            req.add_header('Cookie', 'cc_visitor=' + visitor)
        return json.loads(urllib.request.urlopen(req).read())

    def test_other_session_chat_says_so_instead_of_not_found(self):
        a, b = 'a' * 32, 'b' * 32
        chat = self.call('/api/chats', {}, visitor=a)['id']
        self.assertEqual(self.call('/api/turns?chat=' + chat, visitor=a), [])
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.call('/api/turns?chat=' + chat, visitor=b)
        self.assertEqual(e.exception.code, 403)
        body = json.loads(e.exception.read())
        self.assertEqual(body.get('code'), 'other-session')
        self.assertIn('another browser session', body['error'])
        self.assertNotIn('Chat not found', body['error'])

    def test_unknown_chat_stays_not_found(self):
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.call('/api/turns?chat=no-such-chat', visitor='c' * 32)
        self.assertEqual(e.exception.code, 404)
        self.assertEqual(json.loads(e.exception.read())['error'], 'Chat not found')
