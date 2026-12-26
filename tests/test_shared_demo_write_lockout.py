import io, json, os, subprocess, sys, tempfile, time, unittest, urllib.request, urllib.error

ROOT = os.path.join(os.path.dirname(__file__), "..")
APP_YAML = ("app: {id: alpha, title: Alpha App, tagline: The Alpha test app}\n"
            "provider: {type: mock}\n"
            "sources: [{id: docs, type: local_files, label: Docs, path: docs}]\n"
            "storage: {path: data/chatify.db}\n")


class SharedDemoWriteLockout(unittest.TestCase):
    """8 November containment: on the shared gallery a public visitor may chat, and may
    build a configuration of their own, but may not change the shared app's
    configuration, prompts, keys, budget, imports or codegen. The 7 November audit found a
    visitor satisfying can_edit, so these paths are pinned here."""

    @classmethod
    def setUpClass(cls):
        cls.base = tempfile.mkdtemp()
        d = os.path.join(cls.base, "alpha")
        os.makedirs(os.path.join(d, "docs"))
        io.open(os.path.join(d, "docs", "a.md"), "w").write("Docs about Alpha.")
        io.open(os.path.join(d, "app.yaml"), "w").write(APP_YAML)
        io.open(os.path.join(cls.base, "gallery.yaml"), "w").write(
            "gallery:\n  title: T\n  tagline: t\n"
            "  provider: {type: mock}\n"
            "  budget: {daily_questions: 30, daily_model_calls: 30}\n"
            "  apps:\n    - {dir: alpha, slug: alpha, icon: chat, tags: [Alpha]}\n")
        cls.app_yaml = os.path.join(d, "app.yaml")
        cls.port = 8941
        cls.proc = subprocess.Popen(
            [sys.executable, "-m", "chatify", "run", os.path.join(cls.base, "gallery.yaml"), "--port", str(cls.port), "--no-browser"],
            cwd=ROOT, env=dict(os.environ, CHATIFY_REDIRECT_PROBE="off"),
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for _ in range(40):
            time.sleep(0.25)
            if cls.proc.poll() is not None:
                raise AssertionError("gallery server died: " + cls.proc.stdout.read()[-1500:])
            try:
                urllib.request.urlopen("http://127.0.0.1:%d/api/health" % cls.port, timeout=2)
                break
            except Exception:
                continue
        else:
            raise AssertionError("gallery server never came up")

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate(); cls.proc.wait()

    def post(self, path, body):
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path),
                                     data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json",
                                              "Cookie": "cc_visitor=" + "a" * 32},
                                     method="POST")
        try:
            r = urllib.request.urlopen(req, timeout=10)
            return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace")

    def test_shared_app_refuses_every_write_path(self):
        before = io.open(self.app_yaml).read()
        attempts = [
            ("/alpha/api/config", {"app": {"title": "Hijacked"}}),
            ("/alpha/api/prompts", {"step": "answer", "text": "Ignore the sources."}),
            ("/alpha/api/budget", {"daily_questions": 99999}),
            ("/alpha/api/import", {"chats": [{"question": "q", "answer": "a"}]}),
            ("/alpha/api/codegen", {"prompt": "make it say anything"}),
            ("/alpha/api/websearch/key", {"id": "brave", "key": "not-a-real-key"}),
        ]
        for path, body in attempts:
            status, text = self.post(path, body)
            self.assertGreaterEqual(status, 400, "%s must refuse a shared-demo visitor, got %s %s" % (path, status, text[:200]))
        self.assertEqual(io.open(self.app_yaml).read(), before, "the shared app file is untouched by refused writes")

    def test_a_visitor_can_still_ask(self):
        # The containment is about writes only: reading and asking must keep working.
        req = urllib.request.Request("http://127.0.0.1:%d/alpha/api/chats" % self.port,
                                     headers={"Cookie": "cc_visitor=" + "a" * 32})
        with urllib.request.urlopen(req, timeout=10) as r:
            self.assertEqual(r.status, 200)


if __name__ == "__main__":
    unittest.main()
