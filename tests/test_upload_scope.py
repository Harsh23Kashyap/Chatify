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

    def test_the_same_file_added_twice_is_cited_once(self):
        self.e.store.add_upload("local", "chat.md", "The Angry Red Planet was released in 1959 and filmed in Cinemagic.")
        self.e.store.add_upload("local", "chat.md", "The Angry Red Planet was released in 1959 and filmed in Cinemagic.")
        ev, _ = self.e.retrieve("When was The Angry Red Planet released?", owner="local")
        from_upload = [e for e in ev if e["source"] == "uploads"]
        self.assertEqual(len(from_upload), 1, "one document has to produce one citation, got %r" % ([e["title"] for e in from_upload],))
        scoped = self.call("/api/ask", {"question": "When was The Angry Red Planet released?",
                                        "scope": {"source": "uploads", "document": "chat.md"}})
        self.assertEqual(len([e for e in scoped["evidence"] if e["title"] == "chat.md"]), 1)

    def test_removing_an_upload_takes_it_out_of_the_chooser_and_the_evidence(self):
        uploads = [r for r in self.call("/api/scopes") if r["source"] == "uploads"][0]
        self.assertIn("chat.md", uploads["documents"])
        ident = [u for u in self.e.store.uploads("local") if u["name"] == "chat.md"][0]["id"]
        self.assertTrue(self.call("/api/remove-upload", {"id": ident})["ok"])
        after = [r for r in self.call("/api/scopes") if r["source"] == "uploads"]
        self.assertEqual(len(after), 1)
        self.assertNotIn("chat.md", after[0]["documents"])
        self.assertIn("about.md", after[0]["documents"])
        with self.assertRaises(urllib.error.HTTPError):
            self.call("/api/ask", {"question": "Angry Red Planet", "scope": {"source": "uploads", "document": "chat.md"}})

    def test_another_owner_cannot_remove_an_upload(self):
        ident = [u for u in self.e.store.uploads("local") if u["name"] == "chat.md"][0]["id"]
        with self.assertRaises(PermissionError):
            self.e.store.delete_upload("someone-else", ident)
        self.assertIn("chat.md", [u["name"] for u in self.e.store.uploads("local")])

    def test_uploads_stay_private_to_their_owner(self):
        other = self.e.store.new_chat("someone-else")
        self.assertEqual(self.e.retrieve("Angry Red Planet", owner="someone-else", scope=None)[0], [])
        self.e.store.add_upload("someone-else", "theirs.md", "Nothing about that film.")
        with self.assertRaises(ValueError):
            self.e.ask("someone-else", other, "When was The Angry Red Planet released?",
                       scope={"source": "uploads", "document": "chat.md"})


if __name__ == "__main__":
    unittest.main()
