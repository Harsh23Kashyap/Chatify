"""Without the documents extra, PDF export has to explain the fix, not fail as a server error."""
import json, os, tempfile, threading, unittest, urllib.error, urllib.request
from http.server import ThreadingHTTPServer
from unittest.mock import patch

from chatify import exports, schema
from chatify.pipeline import Engine
from chatify.server import make_handler
from chatify.store import Store

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "apps", "minimal", "app.yaml")


class PdfMissingExtra(unittest.TestCase):
    def test_missing_extra_raises_runtime_error_naming_the_real_package(self):
        # pdf_bytes keeps raising RuntimeError: a wheel without the documents extra cannot
        # render a PDF, and that is an environment failure, not a bad request. The message
        # names chatify-app (the real package; chatify on PyPI is a different project) and
        # points at the Markdown export that still works.
        turn = {'question': 'q', 'answer': 'a', 'evidence': []}
        with patch.object(exports, 'FPDF', None):
            with self.assertRaises(RuntimeError) as cm:
                exports.pdf_bytes('Chat', turn)
        self.assertIn("chatify-app[documents]", str(cm.exception))
        self.assertIn("Markdown", str(cm.exception))

    def test_pdf_route_explains_the_missing_extra_instead_of_a_500(self):
        cfg = schema.load(APP)
        tmp = tempfile.mkdtemp(prefix='cc-pdf-extra-')
        engine = Engine(cfg, Store(os.path.join(tmp, 't.db')))
        server = ThreadingHTTPServer(('127.0.0.1', 0), make_handler(cfg, engine))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            root = 'http://127.0.0.1:%s' % server.server_port

            def call(path, body=None):
                data = None if body is None else json.dumps(body).encode()
                req = urllib.request.Request(root + path, data=data, headers={'Content-Type': 'application/json'})
                try:
                    with urllib.request.urlopen(req) as r:
                        return r.status, json.loads(r.read() or b'{}')
                except urllib.error.HTTPError as e:
                    return e.code, json.loads(e.read() or b'{}')

            chat = call('/api/chats', {'title': 'PDF extra'})[1]['id']
            turn = engine.store.add_turn(chat, None, 'What is in the documents?', 'What is in the documents?', 'An answer.', [], [], 'standard')
            with patch.object(exports, 'FPDF', None):
                status, body = call('/api/pdf?turn=' + turn)
            self.assertEqual(status, 400, body)
            self.assertIn('chatify-app[documents]', body['error'])
        finally:
            server.shutdown(); server.server_close()
