import json, os, tempfile, threading, unittest, urllib.request
from http.server import ThreadingHTTPServer
from chatify import schema
from chatify.pipeline import Engine
from chatify.store import Store
from chatify.server import make_handler

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "apps", "minimal", "app.yaml")


def engine():
    cfg = schema.load(APP)
    tmp = tempfile.mkdtemp(prefix="cc-upload-scope-")
    return Engine(cfg, Store(os.path.join(tmp, "t.db"))), cfg


class UploadScope(unittest.TestCase):
    """An uploaded document has to be visible in the chooser and scoped like any source."""

    def setUp(self):
        self.e, self.cfg = engine()
        self.e.store.add_upload("local", "chat.md", "The Angry Red Planet was released in 1959 and filmed in Cinemagic.")
        self.e.store.add_upload("local", "about.md", "This site explains how answers are cited and how scope works.")
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.cfg, self.e))
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown(); self.srv.server_close()

    def call(self, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request("http://127.0.0.1:%s" % self.srv.server_port + path, data=data,
                                     headers={"Content-Type": "application/json"})
        return json.loads(urllib.request.urlopen(req).read())

    def test_scopes_lists_the_uploaded_document(self):
        rows = self.call("/api/scopes")
        uploads = [r for r in rows if r["source"] == "uploads"]
        self.assertEqual(len(uploads), 1, "the uploads source has to appear in the chooser: %r" % (rows,))
        self.assertIn("chat.md", uploads[0]["documents"])
        self.assertEqual(uploads[0]["details"]["chat.md"], "66 text characters, ready to search")

    def test_scope_limits_evidence_to_the_chosen_upload(self):
        r = self.call("/api/ask", {"question": "When was The Angry Red Planet released?",
                                   "scope": {"source": "uploads", "document": "chat.md"}})
        self.assertTrue(r["evidence"], "scoping to an uploaded document must still return its text")
        self.assertEqual({e["title"] for e in r["evidence"]}, {"chat.md"})

    def test_scoped_upload_answer_survives_reload(self):
        r = self.call("/api/ask", {"question": "When was The Angry Red Planet released?",
                                   "scope": {"source": "uploads", "document": "chat.md"}})
        turns = self.call("/api/turns?chat=" + r["chat"])
        self.assertEqual(turns[0]["scope"], {"source": "uploads", "document": "chat.md"})
        self.assertEqual({e["title"] for e in turns[0]["evidence"]}, {"chat.md"})

    def test_missing_upload_is_refused(self):
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.call("/api/ask", {"question": "anything", "scope": {"source": "uploads", "document": "gone.md"}})
        self.assertEqual(caught.exception.code, 400)

    def test_uploads_stay_private_to_their_owner(self):
        other = self.e.store.new_chat("someone-else")
        self.assertEqual(self.e.retrieve("Angry Red Planet", owner="someone-else", scope=None)[0], [])
        self.e.store.add_upload("someone-else", "theirs.md", "Nothing about that film.")
        with self.assertRaises(ValueError):
            self.e.ask("someone-else", other, "When was The Angry Red Planet released?",
                       scope={"source": "uploads", "document": "chat.md"})


if __name__ == "__main__":
    unittest.main()
