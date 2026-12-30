import json
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from chatify import schema
from chatify.pipeline import Engine
from chatify.server import LocalHTTPServer, make_handler
from chatify.store import Store


class VariantRelationshipTests(unittest.TestCase):
    def test_regenerate_response_and_reload_preserve_explicit_parent(self):
        with tempfile.TemporaryDirectory() as folder:
            cfg = schema.validate({
                "app": {"title": "Variant fixture"},
                "provider": {"type": "mock"},
                "sources": [],
                "storage": {"path": str(Path(folder) / "chatify.db")},
            })
            store = Store(cfg["storage"]["path"])
            engine = Engine(cfg, store)
            chat = store.new_chat("local", "Quick fixture")
            topic = store.new_topic("local", "Quick fixture")
            parent = store.add_turn(chat, topic, "What is this?", "What is this?",
                                    "First answer", [], [], "standard")

            def fake_ask_stream(owner, chat_id, question, sources, style, topic_id,
                                new_topic, use_history, scope=None):
                child = store.add_turn(chat_id, topic_id, question, question,
                                       "Shorter answer", [], [], style)
                yield "done", {
                    "id": child, "chat": chat_id, "topic": topic_id,
                    "question": question, "answer": "Shorter answer",
                    "evidence": [], "ledger": [], "style": style,
                }

            engine.ask_stream = fake_ask_stream
            server = LocalHTTPServer(("127.0.0.1", 0), make_handler(cfg, engine))
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base = "http://127.0.0.1:%d" % server.server_port
            try:
                payload = json.dumps({"turn": parent, "style": "quick"}).encode()
                request = urllib.request.Request(base + "/api/regenerate", payload,
                                                 {"Content-Type": "application/json"})
                with urllib.request.urlopen(request) as response:
                    generated = json.load(response)
                self.assertEqual(generated["variant_of"], parent)

                with urllib.request.urlopen(base + "/api/turns?chat=" + chat) as response:
                    turns = json.load(response)
                self.assertEqual([turn["id"] for turn in turns], [parent, generated["id"]])
                self.assertEqual(turns[1]["variant_of"], parent)
            finally:
                server.shutdown()
                server.server_close()
                thread.join()


if __name__ == "__main__":
    unittest.main()
