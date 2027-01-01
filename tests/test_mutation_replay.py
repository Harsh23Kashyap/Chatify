import json
import shutil
import subprocess
import threading
import unittest
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from chatify.replay import ReplayCache
from chatify.server import make_handler
from tests.test_core import engine


class SendButton(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node required for client test")
    def test_double_click_neither_resends_nor_stops(self):
        js = (Path(__file__).parents[1] / "chatify/web/app.js").read_text()
        handler = js[js.index("function sendClick("):js.index("const FAILED_QUESTION_KEY")]
        subprocess.run(["node", "-e", handler + """
            const assert = require("assert");
            const S = {busy: false};
            let sends = 0, stops = 0;
            function send() { sends++; S.busy = true; }
            const aborter = {abort() { stops++; }};
            sendClick({detail: 1});
            sendClick({detail: 2});
            assert.deepStrictEqual([sends, stops], [1, 0]);
            sendClick({detail: 1});
            assert.strictEqual(stops, 1);
        """], check=True)


class MutationReplay(unittest.TestCase):
    def setUp(self):
        self.engine, cfg = engine()
        self.store = self.engine.store
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(cfg, self.engine))
        threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.url = f"http://127.0.0.1:{server.server_port}/api/"

    def post(self, route, **body):
        with urllib.request.urlopen(self.url + route, json.dumps(body).encode(), timeout=10) as r:
            if route == "ask-stream":
                self.assertEqual(r.headers.get_content_type(), "application/x-ndjson")
                return [json.loads(line) for line in r]
            return json.load(r)

    def ask(self):
        return self.post("ask-stream", request_id="ask", question="What is Chatify?")

    def test_stream_concurrent_and_late_retries(self):
        with patch.object(self.engine, "ask_stream", wraps=self.engine.ask_stream) as run:
            with ThreadPoolExecutor(4) as pool:
                results = list(pool.map(lambda _: self.ask(), range(4)))
            self.assertEqual(results, [self.ask()] * 4)
            run.assert_called_once()
        last = results[0][-1]
        self.assertEqual(last["type"], "done")
        self.assertEqual(len(self.store.turns("local", last["data"]["chat"])), 1)
        with self.assertRaises(urllib.error.HTTPError) as err:
            self.post("ask-stream", request_id="ask", question="Something different?")
        self.assertEqual(err.exception.code, 400)

    def test_regenerate_and_branch(self):
        turn = self.ask()[-1]["data"]
        for route, params in [("regenerate", {"style": "deep"}), ("branch", {"question": "Edited?"})]:
            with self.subTest(route=route):
                body = dict(request_id="same", turn=turn["id"], **params)
                result = self.post(route, **body)
                with patch.object(self.store, "turn", side_effect=AssertionError("re-executed")):
                    self.assertEqual(result, self.post(route, **body))
        self.assertEqual(len(self.store.turns("local", turn["chat"])), 2)
        self.assertNotEqual(result["chat"], self.post("branch", **dict(body, request_id="new"))["chat"])

    def test_old_delete_and_restore_cannot_undo_a_later_action(self):
        turn = self.ask()[-1]["data"]
        args = dict(turn=turn["id"], request_id="same")
        deleted = self.post("delete-turn", **args)
        restored = self.post("restore-turn", **args)
        self.assertEqual(deleted, self.post("delete-turn", **args))
        self.assertEqual(len(self.store.turns("local", turn["chat"])), 1)
        self.post("delete-turn", turn=turn["id"], request_id="new")
        self.assertEqual(restored, self.post("restore-turn", **args))
        self.assertEqual(self.store.turns("local", turn["chat"]), [])

    def test_invalid_request_does_not_reserve_id(self):
        with self.assertRaises(urllib.error.HTTPError):
            self.post("ask-stream", request_id="ask", question="")
        self.assertEqual(self.ask()[-1]["type"], "done")

    def test_owner_and_expiry(self):
        cache = ReplayCache()
        key = ("alice", "/api/branch", "id")
        with patch("chatify.replay.time.monotonic", return_value=0):
            self.assertTrue(cache.reserve(key, {})[1])
            cache.finish(key, (200, b"{}", "application/json"))
            self.assertFalse(cache.reserve(key, {})[1])
            self.assertTrue(cache.reserve(("bob", *key[1:]), {})[1])
        with patch("chatify.replay.time.monotonic", return_value=121):
            self.assertTrue(cache.reserve(key, {})[1])

    def test_one_visitor_cannot_exhaust_other_visitors_capacity(self):
        cache = ReplayCache()
        for n in range(128):
            key = ("alice", "/api/branch", str(n))
            cache.reserve(key, {})
            cache.finish(key, (200, b"{}", "application/json"))
        with self.assertRaisesRegex(ValueError, "Too many recent"):
            cache.reserve(("alice", "/api/branch", "next"), {})
        self.assertTrue(cache.reserve(("bob", "/api/branch", "first"), {})[1])
        cache.finish(("bob", "/api/branch", "first"), (200, bytes(4 * 1024 * 1024), "application/json"))
        with self.assertRaisesRegex(ValueError, "Too many recent"):
            cache.reserve(("bob", "/api/branch", "next"), {})
        self.assertTrue(cache.reserve(("new-visitor", "/api/branch", "first"), {})[1])
