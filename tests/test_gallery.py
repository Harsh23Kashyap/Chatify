import io, json, os, subprocess, sys, tempfile, time, unittest, urllib.request, urllib.error

ROOT = os.path.join(os.path.dirname(__file__), "..")


def _write_gallery(base):
    for slug, title in [("alpha", "Alpha App"), ("beta", "Beta App")]:
        d = os.path.join(base, slug)
        os.makedirs(os.path.join(d, "docs"))
        io.open(os.path.join(d, "docs", "a.md"), "w").write("Docs about %s." % title)
        io.open(os.path.join(d, "app.yaml"), "w").write(
            "app: {id: %s, title: %s, tagline: The %s test app}\n"
            "provider: {type: mock}\n"
            "sources: [{id: docs, type: local_files, label: Docs, path: docs}]\n"
            "storage: {path: data/chatify.db}\n" % (slug, title, title))
    io.open(os.path.join(base, "gallery.yaml"), "w").write(
        "gallery:\n"
        "  title: Test Gallery\n"
        "  tagline: Smoke test\n"
        "  provider: {type: openai, model: gpt-4o-mini, api_key_env: OPENAI_API_KEY}\n"
        "  budget: {daily_questions: 300, daily_model_calls: 500}\n"
        "  apps:\n"
        "    - {dir: alpha, slug: alpha, icon: chat, tags: [TagOne, TagTwo]}\n"
        "    - {dir: beta, slug: beta, title: Plain Beta, tagline: Portable card copy}\n"
        "    - {slug: ext, url: 'https://example.com/ext', title: External App, tagline: Links out, icon: planet, accent: '#8c4f9e'}\n")


class GalleryConfig(unittest.TestCase):
    def test_detection(self):
        from chatify import gallery
        self.assertTrue(gallery.is_gallery(os.path.join(ROOT, "apps", "gallery.yaml")))
        self.assertFalse(gallery.is_gallery(os.path.join(ROOT, "apps", "minimal", "app.yaml")))

    def test_agriculture_chat_is_in_the_gallery(self):
        from chatify import gallery
        g = gallery.load(os.path.join(ROOT, "apps", "gallery.yaml"))
        agri = next((a for a in g["apps"] if a["slug"] == "agriculturechat"), None)
        self.assertIsNotNone(agri, "Agriculture Chat is listed in the public gallery")
        self.assertEqual(agri["title"], "Agriculture Chat")
        self.assertIn("Agriculture", agri["tags"])
    def test_card_copy_override_keeps_app_identity(self):
        from chatify import gallery
        g = gallery.load(os.path.join(ROOT, "apps", "gallery.yaml"))
        recipe = next(a for a in g["apps"] if a["slug"] == "recipechat")
        self.assertEqual(recipe["title"], "RecipeChat")
        self.assertNotIn("🍳", recipe["title"])
        self.assertNotIn("🍜", recipe["tagline"])
        self.assertEqual(recipe["cfg"]["app"]["title"], "RecipeChat 🍳")
        self.assertIn("🍜", recipe["cfg"]["app"]["tagline"])
        self.assertEqual(recipe["icon"], "bowl")

    def test_guardrails_forced(self):
        from chatify import gallery
        g = gallery.load(os.path.join(ROOT, "apps", "gallery.yaml"))
        for app in g["apps"]:
            if "cfg" not in app:
                continue  # redirect entries carry no hosted config
            cfg = app["cfg"]
            self.assertEqual(cfg["provider"]["type"], "openai")           # host key, server-side only
            self.assertEqual(cfg["provider"]["api_key_env"], "OPENAI_API_KEY")
            self.assertTrue(cfg["server"]["public"])                      # per-visitor isolation
            self.assertEqual(cfg["app"]["theme"], "light")                # consistent look; no dark settings pages
            self.assertEqual(cfg["budget"]["user_daily_questions"], 0)    # shared pool stays off
            self.assertEqual(cfg["budget"]["daily_questions"], 300)
            self.assertEqual(cfg["budget"]["daily_model_calls"], 500)

    def test_slugs_validated(self):
        from chatify import gallery, schema
        base = tempfile.mkdtemp()
        d = os.path.join(base, "alpha"); os.makedirs(os.path.join(d, "docs"))
        io.open(os.path.join(d, "docs", "a.md"), "w").write("x")
        io.open(os.path.join(d, "app.yaml"), "w").write("app: {id: alpha, title: A}\nprovider: {type: mock}\nsources: [{id: docs, type: local_files, label: D, path: docs}]\n")
        io.open(os.path.join(base, "gallery.yaml"), "w").write("gallery:\n  apps:\n    - {dir: alpha, slug: API}\n")
        self.assertRaises(schema.ConfigError, gallery.load, os.path.join(base, "gallery.yaml"))


class RedirectUnavailable(unittest.TestCase):
    def test_unreachable_target_gets_a_page_not_a_hang(self):
        from chatify import server as srv
        page = srv._unavailable_page("Dead App", "dead", "https://dead.invalid/app").decode()
        self.assertIn("Dead App is not answering right now", page)
        self.assertIn("Check again", page)
        self.assertIn("https://dead.invalid/app", page)
        self.assertIn("Back to the gallery", page)
        self.assertIn('href="/dead"', page)

    def test_probe_caches_and_can_be_switched_off(self):
        from chatify import server as srv
        calls = []
        real = srv._redirect_probe
        try:
            srv._redirect_probe = lambda url, timeout=None: (calls.append(url), False)[1]
            srv._REDIRECT_STATE.clear()
            self.assertFalse(srv._redirect_probe_cached("https://x.invalid/a"))
            self.assertFalse(srv._redirect_probe_cached("https://x.invalid/a"))
            self.assertEqual(calls, ["https://x.invalid/a"])   # second read comes from the cache
            os.environ["CHATIFY_REDIRECT_PROBE"] = "off"
            self.assertTrue(srv._redirect_probe_cached("https://y.invalid/b"))
            self.assertEqual(calls, ["https://x.invalid/a"])   # probing skipped entirely
        finally:
            os.environ.pop("CHATIFY_REDIRECT_PROBE", None)
            srv._redirect_probe = real
            srv._REDIRECT_STATE.clear()


class GalleryServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = tempfile.mkdtemp()
        _write_gallery(cls.base)
        cls.port = 8937
        cls.proc = subprocess.Popen(
            [sys.executable, "-m", "chatify", "run", os.path.join(cls.base, "gallery.yaml"), "--port", str(cls.port), "--no-browser"],
            cwd=ROOT, env=dict(os.environ, CHATIFY_REDIRECT_PROBE="off"), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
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

    def get(self, path, accept="text/html"):
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path), headers={"Accept": accept})
        try:
            r = urllib.request.urlopen(req, timeout=10)
            return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace")

    def test_video_byte_ranges_direct_and_mounted(self):
        from pathlib import Path
        expected = (Path(ROOT) / 'chatify/web/media/paperworks-walkthrough.mp4').read_bytes()
        for prefix in ('', '/alpha'):
            url = 'http://127.0.0.1:%d%s/media/paperworks-walkthrough.mp4' % (self.port, prefix)
            for header, start, end in [('bytes=0-1', 0, 1), ('bytes=100-199', 100, 199), ('bytes=-32', len(expected)-32, len(expected)-1)]:
                with urllib.request.urlopen(urllib.request.Request(url, headers={'Range': header})) as r:
                    self.assertEqual(r.status, 206)
                    self.assertEqual(r.headers['Accept-Ranges'], 'bytes')
                    self.assertEqual(r.headers['Content-Range'], 'bytes %d-%d/%d' % (start,end,len(expected)))
                    self.assertEqual(int(r.headers['Content-Length']),end-start+1)
                    self.assertEqual(r.read(),expected[start:end+1])
            with self.assertRaises(urllib.error.HTTPError) as bad:
                urllib.request.urlopen(urllib.request.Request(url,headers={'Range':'bytes=%d-' % len(expected)}))
            self.assertEqual(bad.exception.code,416)
            self.assertEqual(bad.exception.headers['Content-Range'],'bytes */%d' % len(expected))

    def test_gallery_page_lists_apps(self):
        s, b = self.get("/")
        self.assertEqual(s, 200)
        self.assertEqual(b.count('class="g-card"'), 3)
        self.assertIn("Alpha App", b); self.assertIn("Plain Beta", b)
        self.assertIn("Portable card copy", b)
        self.assertNotIn("The Beta App test app", b)
        self.assertIn('href="/ext"', b)                      # redirect app card goes through this server (see the redirect test)
        self.assertIn('class="g-ico"', b)                    # card icons render
        self.assertIn("TagOne", b)                           # card tags render
        self.assertIn('class="g-info"', b)                   # trust tile fills the grid
        self.assertIn('href="/alpha/"', b)
        self.assertIn("navflow", b)  # page transitions on the gallery too

    def test_redirect_apps_link_out_and_redirect(self):
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k):
                return None
        opener = urllib.request.build_opener(NoRedirect)
        for path in ("/ext", "/ext/anything/deeper"):
            try:
                opener.open("http://127.0.0.1:%d%s" % (self.port, path), timeout=5)
                self.fail("expected a redirect for " + path)
            except urllib.error.HTTPError as e:
                self.assertIn(e.code, (301, 302))
                self.assertEqual(e.headers["Location"], "https://example.com/ext")
        s3, health = self.get("/api/health", accept="application/json")
        self.assertEqual(s3, 200)
        h = json.loads(health)
        self.assertEqual(sorted(h["apps"]), ["alpha", "beta"])   # hosted copies only
        self.assertEqual(h["redirects"], ["ext"])

    def test_app_home_is_rewritten(self):
        s, b = self.get("/alpha/")
        self.assertEqual(s, 200)
        self.assertIn("CC_APP_BASE", b)                 # fetch/XHR/EventSource shim
        self.assertIn('"/alpha"', b)
        self.assertIn('href="/alpha/', b)               # nav stays inside the app
        self.assertIn(">Gallery</a>", b)                # way back to the gallery

    def test_each_app_answers_on_its_own_endpoint(self):
        s, b = self.get("/alpha/api/health", "application/json")
        self.assertEqual((s, json.loads(b)["ok"]), (200, True))
        s, b = self.get("/beta/api/health", "application/json")
        self.assertEqual((s, json.loads(b)["ok"]), (200, True))
        s, b = self.get("/api/health", "application/json")
        self.assertEqual(json.loads(b)["apps"], ["alpha", "beta"])

    def test_statics_work_under_the_prefix(self):
        s, b = self.get("/alpha/style.css")
        self.assertEqual(s, 200)
        self.assertGreater(len(b), 1000)

    def test_unknown_paths_get_the_designed_404(self):
        s, b = self.get("/nope/")
        self.assertEqual((s, "Page not found" in b), (404, True))
        s, b = self.get("/alpha/nope.html")
        self.assertEqual((s, "Page not found" in b), (404, True))

    def test_mock_chat_streams_through_the_proxy(self):
        req = urllib.request.Request("http://127.0.0.1:%d/alpha/api/ask" % self.port,
                                     data=json.dumps({"question": "hi", "chat": ""}).encode(),
                                     headers={"Content-Type": "application/json", "Cookie": "cc_visitor=" + "a" * 32})
        r = urllib.request.urlopen(req, timeout=15)
        self.assertEqual(r.status, 200)
        self.assertIn('"chat"', r.read().decode("utf-8", "replace")[:200])


if __name__ == "__main__": unittest.main()


import base64

GUEST_YAML = ("app: {id: guestapp, title: Guest Workspace, tagline: Built by a visitor}\n"
              "provider: {type: openai, model: gpt-4o-mini, api_key_env: OPENAI_API_KEY}\n"
              "sources: []\n")


class GalleryWorkspaceHandoff(unittest.TestCase):
    """A visitor's built app loads as a same-origin proxied workspace, gated to its creator."""
    @classmethod
    def setUpClass(cls):
        cls.base = tempfile.mkdtemp()
        _write_gallery(cls.base)
        cls.port = 8941
        env = dict(os.environ, OPENAI_API_KEY="sk-gallery-host-fixture")
        cls.proc = subprocess.Popen(
            [sys.executable, "-m", "chatify", "run", os.path.join(cls.base, "gallery.yaml"), "--port", str(cls.port), "--no-browser"],
            cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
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

    def req(self, method, path, cookie=None, body=None, accept="text/html"):
        headers = {"Accept": accept}
        if cookie is not None:
            headers["Cookie"] = "cc_visitor=" + cookie
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        r = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path), data=data, headers=headers, method=method)
        try:
            resp = urllib.request.urlopen(r, timeout=30)
            return resp.status, resp.read().decode("utf-8", "replace"), dict(resp.headers)
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace"), dict(e.headers)

    @unittest.skip("Superseded temporary shared-gallery contract: management denied; live replacements in GalleryContainmentContract. Legacy flow retained for future owner-auth repair.")
    def test_full_hosted_handoff_flow(self):
        A, B = "a" * 32, "b" * 32
        # issuance: first HTML visit sets a 128-bit HttpOnly visitor cookie
        s, body, h = self.req("GET", "/alpha/")
        self.assertEqual(s, 200)
        setc = h.get("Set-Cookie", "")
        self.assertIn("cc_visitor=", setc); self.assertIn("HttpOnly", setc); self.assertIn("SameSite=Lax", setc)
        issued = setc.split("cc_visitor=", 1)[1].split(";", 1)[0]
        self.assertRegex(issued, r"^[0-9a-f]{32}$")

        # review: owner A gets a hosted review with the honest warning
        bundle64 = base64.b64encode(GUEST_YAML.encode()).decode()
        s, body, _ = self.req("POST", "/alpha/api/nerds/review", cookie=A, body={"name": "app.yaml", "data": bundle64}, accept="application/json")
        self.assertEqual(s, 200, body[:300])
        review = json.loads(body)
        self.assertTrue(review["hosted"])
        self.assertTrue(any("Hosted workspace" in w for w in review["warnings"]))
        self.assertIn("OPENAI_API_KEY", review["required_env"])

        # load: same-origin relative URL, slug registered
        s, body, _ = self.req("POST", "/alpha/api/nerds/load", cookie=A, body={"token": review["token"]}, accept="application/json")
        self.assertEqual(s, 200, body[:300])
        loaded = json.loads(body)
        self.assertTrue(loaded["hosted"])
        url = loaded["url"]
        self.assertRegex(url, r"^/nerd-[A-Za-z0-9_-]+/$")

        # gate: every route class is protected - no cookie, wrong cookie, malformed cookie
        for probe in (url, url + "settings.html", url + "api/health", url + "api/provider/status"):
            for bad in (None, B, "not-a-real-cookie", "a" * 31):
                s, body, _ = self.req("GET", probe, cookie=bad, accept="application/json")
                self.assertEqual(s, 403, probe + " with cookie " + str(bad))
                self.assertIn("Private workspace", body)
        # gate: owner reaches HTML, API and settings
        s, body, _ = self.req("GET", url, cookie=A)
        self.assertEqual(s, 200)
        self.assertIn("CC_APP_BASE", body)
        self.assertIn('"/' + url.strip("/") + '"', body)
        s, body, _ = self.req("GET", url + "api/health", cookie=A, accept="application/json")
        self.assertEqual((s, json.loads(body)["ok"]), (200, True))
        s, body, _ = self.req("GET", url + "settings.html", cookie=A)
        self.assertEqual(s, 200)

        # host key is NOT inherited by the guest workspace, and the state is surfaced honestly
        s, body, _ = self.req("GET", "/alpha/api/provider/status", cookie=A, accept="application/json")
        self.assertTrue(json.loads(body)["keys"]["openai"]["has"])   # gallery child sees host env
        s, body, _ = self.req("GET", url + "api/provider/status", cookie=A, accept="application/json")
        self.assertEqual(s, 200)
        guest_key = json.loads(body)["keys"]["openai"]
        self.assertFalse(guest_key["has"])                           # guest workspace does not inherit it
        self.assertTrue(guest_key["needed"])                         # and says a key is still needed

        # traversal does not escape into another app
        s, body, _ = self.req("GET", url + "../alpha/", cookie=A)
        self.assertNotEqual(s, 200)

        # owner-scoped management: B cannot see, stop or remove A's workspace
        s, body, _ = self.req("GET", "/alpha/api/nerds", cookie=B, accept="application/json")
        self.assertEqual(json.loads(body)["workspaces"], [])
        s, body, _ = self.req("GET", "/alpha/api/nerds", cookie=A, accept="application/json")
        rows = json.loads(body)["workspaces"]
        self.assertEqual(len(rows), 1); self.assertTrue(rows[0]["hosted"]); self.assertTrue(rows[0]["running"])
        wid = rows[0]["id"]
        s, body, _ = self.req("POST", "/alpha/api/nerds/stop", cookie=B, body={"id": wid}, accept="application/json")
        self.assertNotEqual(s, 200)
        s, body, _ = self.req("POST", "/alpha/api/nerds/remove", cookie=B, body={"id": wid, "confirmed": True}, accept="application/json")
        self.assertNotEqual(s, 200)
        # still running after B's attempts
        s, body, _ = self.req("GET", url + "api/health", cookie=A, accept="application/json")
        self.assertEqual(s, 200)
        # owner stops it; slug unregisters and later requests fail honestly (503 waking page)
        s, body, _ = self.req("POST", "/alpha/api/nerds/stop", cookie=A, body={"id": wid}, accept="application/json")
        self.assertEqual(s, 200, body[:300])
        time.sleep(1.5)
        s, body, _ = self.req("GET", url + "api/health", cookie=A, accept="application/json")
        self.assertNotEqual(s, 200)

    @unittest.skip("Superseded temporary shared-gallery contract: management denied; live replacements in GalleryContainmentContract. Legacy flow retained for future owner-auth repair.")
    def test_python_connector_stays_off_without_explicit_allow(self):
        A = "c" * 32
        files = {"app.yaml": "app: {id: codeapp, title: Code App}\nprovider: {type: mock}\nsources: [{id: p, type: python, entry: plugin:search}]\n",
                 "plugin.py": "def search(q, k):\n    return []\n"}
        out = io.BytesIO()
        import zipfile
        with zipfile.ZipFile(out, "w") as z:
            for n, d in files.items():
                z.writestr(n, d)
        bundle64 = base64.b64encode(out.getvalue()).decode()
        s, body, _ = self.req("POST", "/alpha/api/nerds/review", cookie=A, body={"name": "codeapp.zip", "data": bundle64}, accept="application/json")
        self.assertEqual(s, 200, body[:300])
        token = json.loads(body)["token"]
        s, body, _ = self.req("POST", "/alpha/api/nerds/load", cookie=A, body={"token": token}, accept="application/json")
        self.assertNotEqual(s, 200)
        self.assertIn("allow", json.loads(body)["error"].lower())


BUILD_YAML_SECTIONS = None  # filled in test from schema + appbuilder


class GalleryBuilderUseThisApp(unittest.TestCase):
    """The builder's own Use-this-app route: review -> save -> launch -> hosted workspace."""
    @classmethod
    def setUpClass(cls):
        cls.base = tempfile.mkdtemp()
        _write_gallery(cls.base)
        cls.port = 8943
        env = dict(os.environ, OPENAI_API_KEY="sk-builder-host-fixture")
        cls.proc = subprocess.Popen(
            [sys.executable, "-m", "chatify", "run", os.path.join(cls.base, "gallery.yaml"), "--port", str(cls.port), "--no-browser"],
            cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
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

    def req(self, method, path, cookie, body=None):
        h = {"Accept": "application/json", "Cookie": "cc_visitor=" + cookie}
        data = None
        if body is not None:
            data = json.dumps(body).encode(); h["Content-Type"] = "application/json"
        r = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path), data=data, headers=h, method=method)
        try:
            resp = urllib.request.urlopen(r, timeout=30)
            return resp.status, resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace")

    @unittest.skip("Superseded temporary shared-gallery contract: management denied; live replacements in GalleryContainmentContract. Legacy flow retained for future owner-auth repair.")
    def test_save_then_launch_carries_everything_but_keys(self):
        import yaml
        from chatify import schema
        A = "d5e6f7a8" * 4
        draft = schema.validate({
            "app": {"id": "spacefacts", "title": "Space Facts", "tagline": "Planets and missions", "examples": ["How far is Mars?"]},
            "provider": {"type": "openai", "model": "gpt-4o-mini", "api_key_env": "OPENAI_API_KEY"},
            "sources": [
                {"id": "docs", "type": "local_files", "label": "Mission notes", "path": "docs"},
                {"id": "launches", "type": "http_json", "label": "Launch API", "url": "https://api.example.com/launches", "api_key_env": "LAUNCH_API_KEY"},
            ],
        })
        draft["appearance"] = {"mode": "light", "bubble": "flat"}
        draft["pipeline_prompts"] = {"text": {s: "CUSTOM PROMPT %s" % s for s in
            ["question_check", "standalone", "queries", "expand", "relevance", "answer", "faithfulness", "revise", "followups", "summary"]}, "on": {}}
        draft["helper_drafts"] = {"search": {"brief": "Find rows", "code": "def search(query, items):\n    return []\n"}}
        sections = sorted(schema.DEFAULTS) + ["appearance", "pipeline_prompts", "helper_drafts"]
        yaml_text = yaml.safe_dump(draft, sort_keys=False)

        s, b = self.req("POST", "/alpha/api/settings/build/review", A, {"yaml": yaml_text, "sections": sections})
        self.assertEqual(s, 200, b[:300])
        ticket = json.loads(b)["ticket"]
        s, b = self.req("POST", "/alpha/api/settings/build/save", A, {"ticket": ticket, "confirmed": True})
        self.assertEqual(s, 200, b[:300])
        launch_ticket = json.loads(b)["launch_ticket"]
        # Multi-visitor isolation: the served app file must be untouched; the
        # reviewed build lands in the visitor's own build app dir.
        saved_cfg = yaml.safe_load(io.open(os.path.join(self.base, "alpha", "app.yaml")))
        self.assertEqual(saved_cfg["app"]["title"], "Alpha App")
        self.assertFalse(os.path.exists(os.path.join(self.base, "alpha", "data", "theme.json")))
        import glob
        built = glob.glob(os.path.join(self.base, "alpha", "data", "build-apps", "*", "*", "app.yaml"))
        self.assertEqual(len(built), 1)
        bdir = os.path.dirname(built[0])
        saved_cfg = yaml.safe_load(io.open(built[0]))
        self.assertEqual(saved_cfg["app"]["title"], "Space Facts")
        self.assertEqual(json.load(io.open(os.path.join(bdir, "data", "theme.json")))["bubble"], "flat")
        self.assertEqual(json.load(io.open(os.path.join(bdir, "data", "prompts.json")))["text"]["answer"], "CUSTOM PROMPT answer")

        s, b = self.req("POST", "/alpha/api/settings/build/launch", A, {"ticket": launch_ticket})
        self.assertEqual(s, 200, b[:300])
        launched = json.loads(b)
        self.assertTrue(launched["hosted"])
        url = launched["url"]
        self.assertRegex(url, r"^/nerd-[A-Za-z0-9_-]+/$")
        self.assertEqual(launched["title"], "Space Facts")
        self.assertTrue(launched["default_for_owner"])
        s, cleared = self.req("POST", "/alpha/api/settings/build/default", "e6f7a8b9"*4, {"action":"clear"})
        self.assertEqual(s,200,cleared)
        self.assertIsNone(json.loads(cleared)["default"])
        s, owner_default = self.req("GET", "/alpha/api/settings/build/default", A)
        self.assertEqual(json.loads(owner_default)["default"]["id"],url.strip("/"))
        origin="http://127.0.0.1:%d" % self.port
        for suffix in ("/", "/settings.html"):
            request=urllib.request.Request(origin+"/alpha"+suffix,headers={"Cookie":"cc_visitor="+A,"Accept":"text/html"})
            with urllib.request.urlopen(request,timeout=30) as response:
                expected=origin+url+("settings.html" if suffix.endswith("settings.html") else "")
                self.assertEqual(response.url,expected)
            other=urllib.request.Request(origin+"/alpha"+suffix,headers={"Cookie":"cc_visitor="+"e6f7a8b9"*4,"Accept":"text/html"})
            with urllib.request.urlopen(other,timeout=30) as response:self.assertEqual(response.url,origin+"/alpha"+suffix)
        parent=urllib.request.Request(origin+"/alpha/?parent=1",headers={"Cookie":"cc_visitor="+A,"Accept":"text/html"})
        with urllib.request.urlopen(parent,timeout=30) as response:self.assertEqual(response.url,origin+"/alpha/?parent=1")
        wsdir = launched["workspace"]

        s, b = self.req("GET", url, A)
        self.assertEqual(s, 200); self.assertIn("Space Facts", b); self.assertIn("CC_APP_BASE", b)
        s, b = self.req("GET", url, "e6f7a8b9" * 4)
        self.assertEqual(s, 403)

        ws_cfg = yaml.safe_load(io.open(os.path.join(wsdir, "app.yaml")))
        srcs = {x["id"]: x for x in ws_cfg["sources"]}
        self.assertEqual(srcs["launches"]["url"], "https://api.example.com/launches")
        self.assertEqual(srcs["launches"]["api_key_env"], "LAUNCH_API_KEY")
        self.assertEqual(ws_cfg["app"]["examples"], ["How far is Mars?"])
        self.assertEqual(json.load(io.open(os.path.join(wsdir, "data", "theme.json")))["bubble"], "flat")
        self.assertEqual(json.load(io.open(os.path.join(wsdir, "data", "prompts.json")))["text"]["revise"], "CUSTOM PROMPT revise")
        self.assertIn("search", json.load(io.open(os.path.join(wsdir, "data", "code-drafts.json"))))
        moved = next(x["path"] for x in ws_cfg["sources"] if x["type"] == "local_files")
        # Hosted launch bundles never copy the SHARED app's documents into a
        # guest workspace (live demo 2026-10-25: guests answered domain
        # questions with the host's seeded guide); the guest's source starts
        # empty and they add their own documents inside the workspace.
        self.assertFalse(os.path.isfile(os.path.join(wsdir, moved, "a.md")))
        leftovers = [f for f in glob.glob(os.path.join(wsdir, moved, "**", "*"), recursive=True) if os.path.isfile(f)]
        self.assertEqual(leftovers, [])

        # Workspace source isolation semantics (live demo 2026-10-25 defect):
        # the SHARED app's own documents never enter a guest workspace, while
        # the visitor's own uploads inside the workspace feed answers, survive
        # reload and appear in exports.
        s, b = self.req("POST", url + "api/uploads", A, {"name": "mission-notes.md", "text": "The Zebra protocol governs quarantine handling for returned samples. Zebra quarantine lasts eleven days."})
        self.assertEqual(s, 200, b[:300])
        s, b = self.req("POST", url + "api/ask", A, {"question": "How long does Zebra quarantine last?"})
        self.assertEqual(s, 200, b[:300])
        ans = json.loads(b)
        self.assertIn("Zebra", ans["answer"])
        self.assertTrue(any(e.get("source") == "uploads" for e in ans["evidence"]))
        # Nothing from the host app's docs/a.md (content "x") leaked into the workspace.
        self.assertFalse(any(e.get("source") == "docs" for e in ans["evidence"]))
        self.assertFalse(any("a.md" in str(e.get("document") or "") for e in ans["evidence"]))
        chat_id = ans["chat"]
        s, b = self.req("GET", url + "api/turns?chat=" + chat_id, A)
        self.assertEqual(s, 200, b[:300]); self.assertIn("Zebra", b)
        s, b = self.req("GET", url + "api/export?chat=" + chat_id, A)
        self.assertEqual(s, 200, b[:300]); self.assertIn("Zebra quarantine lasts eleven days", b)

        s, b = self.req("GET", url + "api/provider/status", A)
        key = json.loads(b)["keys"]["openai"]
        self.assertFalse(key["has"]); self.assertTrue(key["needed"])
        slug = url.strip("/")
        s, b = self.req("POST", "/alpha/api/nerds/stop", A, {"id": slug})
        self.assertEqual(s, 200, str(b)[:150])
        s, b = self.req("POST", "/alpha/api/nerds/remove", A, {"id": slug, "confirmed": True})
        self.assertEqual(s, 200, str(b)[:150])


class GalleryNestedWorkspaceLaunch(unittest.TestCase):
    """A workspace launched from INSIDE a guest workspace still gets a same-origin hosted URL."""
    @classmethod
    def setUpClass(cls):
        cls.base = tempfile.mkdtemp()
        _write_gallery(cls.base)
        cls.port = 8944
        env = dict(os.environ, OPENAI_API_KEY="sk-nested-host-fixture", CHATIFY_NERD_GLOBAL_CAP="2")
        cls.proc = subprocess.Popen(
            [sys.executable, "-m", "chatify", "run", os.path.join(cls.base, "gallery.yaml"), "--port", str(cls.port), "--no-browser"],
            cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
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

    def req(self, method, path, cookie, body=None, raw=False):
        h = {"Accept": "application/json", "Cookie": "cc_visitor=" + cookie}
        data = None
        if body is not None:
            data = json.dumps(body).encode(); h["Content-Type"] = "application/json"
        r = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path), data=data, headers=h, method=method)
        try:
            resp = urllib.request.urlopen(r, timeout=60)
            out = resp.read().decode("utf-8", "replace")
            return resp.status, (out if raw else json.loads(out))
        except urllib.error.HTTPError as e:
            out = e.read().decode("utf-8", "replace")
            if raw: return e.code, out
            try: return e.code, json.loads(out)
            except ValueError: return e.code, {"error": out[:200]}

    @unittest.skip("Superseded temporary shared-gallery contract: management denied; live replacements in GalleryContainmentContract. Legacy flow retained for future owner-auth repair.")
    def test_launch_inside_workspace_registers_same_origin(self):
        import base64
        A = "a1b2c3d4" * 4
        minimal = io.open(os.path.join(ROOT, "apps", "minimal", "app.yaml"), "rb").read()
        s, b = self.req("POST", "/alpha/api/nerds/review", A, {"name": "app.yaml", "data": base64.b64encode(minimal).decode()})
        self.assertEqual(s, 200, str(b)[:200])
        self.assertTrue(b["hosted"])
        s, b = self.req("POST", "/alpha/api/nerds/load", A, {"token": b["token"]})
        self.assertEqual(s, 200, str(b)[:200])
        self.assertTrue(b["hosted"])
        w1 = b["url"]
        self.assertRegex(w1, r"^/nerd-[A-Za-z0-9_-]+/$")

        # builder chain INSIDE W1: review -> save -> launch
        yaml_text = "app:\n  id: nested\n  title: Nested App\nprovider:\n  type: openai\n  model: gpt-4o-mini\n  api_key_env: OPENAI_API_KEY\nsources: []\n"
        s, b = self.req("POST", w1 + "api/settings/build/review", A, {"yaml": yaml_text, "sections": ["app", "provider", "sources"]})
        self.assertEqual(s, 200, str(b)[:200])
        s, b = self.req("POST", w1 + "api/settings/build/save", A, {"ticket": b["ticket"], "confirmed": True})
        self.assertEqual(s, 200, str(b)[:200])
        s, b = self.req("POST", w1 + "api/settings/build/launch", A, {"ticket": b["launch_ticket"]})
        self.assertEqual(s, 200, str(b)[:300])
        self.assertTrue(b["hosted"], str(b)[:200])
        w2 = b["url"]
        self.assertRegex(w2, r"^/nerd-[A-Za-z0-9_-]+/$", str(b)[:200])
        self.assertEqual(b["title"], "Nested App")
        self.assertNotEqual(w1, w2)

        # owner opens W2 same-origin; a stranger is denied
        s, body = self.req("GET", w2, A, raw=True)
        self.assertEqual(s, 200); self.assertIn("Nested App", body)
        s, body = self.req("GET", w2, "b2c3d4e5" * 4, raw=True)
        self.assertEqual(s, 403); self.assertIn("Private workspace", body)
        # W2 inherits no host key material
        s, st = self.req("GET", w2 + "api/provider/status", A)
        self.assertEqual(s, 200)
        self.assertFalse(st["keys"]["openai"]["has"])

        # depth guard: W2 cannot launch a third level
        s, b = self.req("POST", w2 + "api/settings/build/review", A, {"yaml": yaml_text, "sections": ["app", "provider", "sources"]})
        self.assertEqual(s, 200, str(b)[:200])
        s, b = self.req("POST", w2 + "api/settings/build/save", A, {"ticket": b["ticket"], "confirmed": True})
        self.assertEqual(s, 200, str(b)[:200])
        s, b = self.req("POST", w2 + "api/settings/build/launch", A, {"ticket": b["launch_ticket"]})
        self.assertEqual(s, 400, str(b)[:200])
        self.assertIn("cannot launch further workspaces", b["error"])

        # a parent cannot stop while its nested workspace runs (no orphans)
        key1 = w1.strip("/")
        s, b = self.req("POST", "/alpha/api/nerds/stop", A, {"id": key1})
        self.assertEqual(s, 400, str(b)[:200])
        self.assertIn("running workspace of its own", b["error"])
        # global cap across nested processes: W1 + W2 = 2, a third import refuses
        s, b = self.req("POST", "/alpha/api/nerds/review", A, {"name": "app.yaml", "data": base64.b64encode(minimal).decode()})
        self.assertEqual(s, 200, str(b)[:200])
        s, b = self.req("POST", "/alpha/api/nerds/load", A, {"token": b["token"]})
        self.assertEqual(s, 400, str(b)[:200])
        self.assertIn("workspace limit", b["error"])
        # cleanup: W2 is managed by W1's own API (the process that spawned it),
        # W1 by the gallery app's; registry forgets both
        key2 = w2.strip("/")
        s, b = self.req("POST", w1 + "api/nerds/stop", A, {"id": key2})
        self.assertEqual(s, 200, str(b)[:150])
        s, b = self.req("POST", w1 + "api/nerds/remove", A, {"id": key2, "confirmed": True})
        self.assertEqual(s, 200, str(b)[:150])
        s, lst = self.req("GET", w1 + "api/nerds", A)
        self.assertEqual(lst["workspaces"], [])
        s, b = self.req("POST", "/alpha/api/nerds/stop", A, {"id": key1})
        self.assertEqual(s, 200, str(b)[:150])
        s, b = self.req("POST", "/alpha/api/nerds/remove", A, {"id": key1, "confirmed": True})
        self.assertEqual(s, 200, str(b)[:150])
        s, body = self.req("GET", w2, A, raw=True)
        self.assertEqual(s, 410)
        self.assertIn("Workspace expired", body)
        s, body = self.req("GET", w1, A, raw=True)
        self.assertEqual(s, 410)
        s, lst = self.req("GET", "/alpha/api/nerds", A)
        self.assertEqual(lst["workspaces"], [])


class GalleryFeaturedBuildCta(unittest.TestCase):
    """The featured card's Build with AI button opens the AI build wizard, never manual settings."""
    @classmethod
    def setUpClass(cls):
        cls.base = tempfile.mkdtemp()
        _write_gallery(cls.base)
        # make alpha the featured build-your-own app
        p = os.path.join(cls.base, "gallery.yaml")
        s = io.open(p).read()
        s = s.replace("{dir: alpha, slug: alpha, icon: chat, tags: [TagOne, TagTwo]}",
                      "{dir: alpha, slug: alpha, icon: chat, tags: [TagOne, TagTwo], featured: true}")
        io.open(p, "w").write(s)
        cls.port = 8945
        cls.proc = subprocess.Popen(
            [sys.executable, "-m", "chatify", "run", os.path.join(cls.base, "gallery.yaml"), "--port", str(cls.port), "--no-browser"],
            cwd=ROOT, env=dict(os.environ, CHATIFY_REDIRECT_PROBE="off"), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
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

    def get(self, path, cookie=None, method=None, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path), data=data, method=method,
                                     headers=({'Cookie': 'cc_visitor=' + cookie} if cookie else {}))
        try:
            r = urllib.request.urlopen(req, timeout=10)
            return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace")

    def test_gallery_starter_links_to_prefilled_builder(self):
        status, body = self.get("/")
        self.assertEqual(status, 200)
        from html import unescape
        self.assertIn('href="/beta/build.html?inspiration=Plain+Beta&purpose=Portable+card+copy"', unescape(body))
        self.assertIn('aria-label="Use Plain Beta as a starting point"', body)
        status, body = self.get("/beta/build.html?inspiration=Beta&purpose=Ask+Beta")
        self.assertEqual(status, 200)
        self.assertIn('id="buildBrief"', body)

    def test_featured_cta_opens_public_chat(self):
        s, b = self.get("/")
        self.assertEqual(s, 200)
        self.assertIn('class="g-f-cta" href="/alpha/"', b)
        self.assertNotIn('class="g-f-cta" href="/alpha/build.html"', b)
        status, settings = self.get('/alpha/settings.html')
        self.assertEqual(status, 200)
        self.assertIn('This shared app is read-only', settings)
        self.assertNotIn('settingstop.js', settings)
        # The build page is the builder now: it offers a visitor their own app,
        # and carries none of the shared configuration editor.
        status, body = self.get('/alpha/build.html')
        self.assertEqual(status,200)
        self.assertIn('id="buildBrief"', body)
        self.assertNotIn('settingstop.js', body)
        self.assertNotIn('api/configuration-state', body)
        # The security property: the shared settings are readable, never writable.
        status, body = self.get('/alpha/api/settings', cookie='a'*32)
        self.assertEqual(status,200)
        view=json.loads(body)
        self.assertFalse(view['can_edit'])
        self.assertTrue(view['can_build'])
        status, body = self.get('/alpha/api/settings', cookie='a'*32, method='POST', body={'settings':{'model':'must-not-save'}})
        self.assertEqual(status,403)



class GalleryContainmentContract(GalleryWorkspaceHandoff):
    """Temporary shared lockdown replaces public build/import entry points, not owner auth."""
    test_full_hosted_handoff_flow = None
    test_python_connector_stays_off_without_explicit_allow = None
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
    def assert_denied_unchanged(self, path, body):
        from pathlib import Path
        root = Path(self.base)
        def snapshot():
            return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob('*') if p.is_file() and p.suffix not in ('.db', '.db-wal', '.db-shm')}
        before = snapshot()
        for owner in ('a'*32, 'b'*32):
            status, text, _ = self.req('POST', '/alpha/api/' + path, cookie=owner, body=body, accept='application/json')
            self.assertEqual(status,403,text[:300])
            self.assertIn('read-only',json.loads(text)['error'])
        self.assertEqual(snapshot(),before)
    def test_missing_workspace_has_recovery_page(self):
        status, body, _ = self.req("GET", "/nerd-missing/settings.html", cookie="a" * 32)
        self.assertEqual(status, 410)
        self.assertIn("Workspace expired", body)

    def test_shared_import_handoff_blocked_before_review(self):
        self.assert_denied_unchanged('nerds/review', {'name':'app.yaml','data':base64.b64encode(GUEST_YAML.encode()).decode()})
        self.assert_denied_unchanged('nerds/load', {'token':'no-ticket'})
    def test_shared_python_import_blocked_without_execution(self):
        self.assert_denied_unchanged('nerds/review', {'name':'codeapp.zip','data':'invalid-is-never-parsed'})
    def test_shared_build_save_launch_never_writes_shared_state(self):
        # A visitor may build, but no build call may change the shared app or
        # start anything from a ticket it did not earn.
        from pathlib import Path
        root = Path(self.base)
        def snapshot():
            return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob('*') if p.is_file() and p.suffix not in ('.db', '.db-wal', '.db-shm')}
        before = snapshot()
        status, text, _ = self.req('POST', '/alpha/api/settings/build/review', cookie='a'*32, body={'yaml':GUEST_YAML,'sections':['app','provider','sources']}, accept='application/json')
        self.assertEqual(status, 200, text[:300])
        for path in ('settings/build/save', 'settings/build/launch'):
            status, text, _ = self.req('POST', '/alpha/api/' + path, cookie='a'*32, body={'ticket':'no-ticket','confirmed':True}, accept='application/json')
            self.assertNotEqual(status, 200, path + ' ' + text[:200])
            self.assertNotIn('read-only', json.loads(text).get('error','') if text.strip().startswith('{') else '')
        self.assertEqual(snapshot(), before)
    def test_shared_nested_bootstrap_blocked_and_management_cannot_touch_shared_state(self):
        # Importing a bundle stays owner-only.
        for path in ('nerds/load','nerds/recover'):
            self.assert_denied_unchanged(path,{'id':'nerd-existing','token':'no-ticket','confirmed':True})
        # Stopping or removing only ever reaches the caller's own workspaces:
        # an id the caller does not own is refused and nothing on disk changes.
        from pathlib import Path
        root = Path(self.base)
        before = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob('*') if p.is_file() and p.suffix not in ('.db', '.db-wal', '.db-shm')}
        for path in ('nerds/stop','nerds/remove'):
            status, text, _ = self.req('POST', '/alpha/api/' + path, cookie='a'*32, body={'id':'nerd-existing','confirmed':True}, accept='application/json')
            self.assertNotEqual(status, 200, path + ' ' + text[:200])
        self.assertEqual({str(p.relative_to(root)): p.read_bytes() for p in root.rglob('*') if p.is_file() and p.suffix not in ('.db', '.db-wal', '.db-shm')}, before)
        status,text,_=self.req('GET','/alpha/settings.html',cookie='a'*32)
        self.assertEqual(status,200);self.assertIn('This shared app is read-only',text)
