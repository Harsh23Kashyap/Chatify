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
        doc = [d for d in uploads[0]["documents"] if d["name"] == "chat.md"][0]
        self.assertEqual(uploads[0]["details"][doc["id"]], "66 text characters, ready to search")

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

    def test_same_name_different_content_scopes_by_upload_id(self):
        # Two different files can share a name; scoping by name alone silently
        # searched only the newest copy and the chooser hid the other.
        first = self.e.store.add_upload("local", "notes.md", "Alpha quokka habitat notes.")
        second = self.e.store.add_upload("local", "notes.md", "Beta zebra migration notes.")
        rows = [r for r in self.call("/api/scopes") if r["source"] == "uploads"][0]
        ids = [d["id"] for d in rows["documents"] if isinstance(d, dict) and d["name"] == "notes.md"]
        self.assertEqual(set(ids), {first, second})
        scope = self.e.validate_scope({"source": "uploads", "document": "notes.md", "id": first}, "local")
        ev, _ = self.e.retrieve("quokka habitat", owner="local", scope=scope)
        self.assertTrue(any("quokka" in e["text"] for e in ev), ev)
        ev2, _ = self.e.retrieve("zebra migration", owner="local", scope=scope)
        self.assertFalse(any("zebra" in e["text"] for e in ev2), ev2)
        with self.assertRaises(ValueError):
            self.e.validate_scope({"source": "uploads", "document": "notes.md", "id": first}, "someone-else")
        with self.assertRaises(ValueError):
            self.e.validate_scope({"source": "uploads", "document": "chat.md", "id": first}, "local")

    def test_removing_an_upload_takes_it_out_of_the_chooser_and_the_evidence(self):
        uploads = [r for r in self.call("/api/scopes") if r["source"] == "uploads"][0]
        self.assertIn("chat.md", [d["name"] for d in uploads["documents"]])
        ident = [u for u in self.e.store.uploads("local") if u["name"] == "chat.md"][0]["id"]
        self.assertTrue(self.call("/api/remove-upload", {"id": ident})["ok"])
        after = [r for r in self.call("/api/scopes") if r["source"] == "uploads"]
        self.assertEqual(len(after), 1)
        self.assertNotIn("chat.md", [d["name"] for d in after[0]["documents"]])
        self.assertIn("about.md", [d["name"] for d in after[0]["documents"]])
        with self.assertRaises(urllib.error.HTTPError):
            self.call("/api/ask", {"question": "Angry Red Planet", "scope": {"source": "uploads", "document": "chat.md"}})

    def test_another_owner_cannot_remove_an_upload(self):
        ident = [u for u in self.e.store.uploads("local") if u["name"] == "chat.md"][0]["id"]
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
