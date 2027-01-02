"""Small threaded HTTP server: static UI plus a JSON API. Standard library only."""
import uuid, hmac, json, mimetypes, os, re, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from socketserver import TCPServer
from urllib.parse import urlparse, parse_qs, urlencode
import base64
from pathlib import Path
from . import websearch, schema, providers, fetch, pdfread, secrets, hardware, theme as themes, generators, prompts as promptmod, nerdload as nerdloadmod
from .pipeline import Engine
from .store import OtherSession, Store
from .accounts import Accounts
from . import exports
from .exports import bibtex, pdf_bytes, chat_markdown, answer_markdown
import time, collections, threading

WEB = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "web"))
BUILD_STARTS = {}  # ip -> [timestamps of build starts]; light abuse limit for shared hosted demos

# Baseline defense-in-depth headers on every response. The CSP keeps the app's
# inline bootstrap scripts, style attributes, Google Fonts, data:/https: app
# images (including blob: local-picture previews), blob: downloads and the same-origin
# settings preview iframe working
# while blocking foreign scripts, embeds and framing by other origins.
SECURITY_HEADERS = {
    "Content-Security-Policy": ("default-src 'self'; script-src 'self' 'unsafe-inline'; "
                                "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
                                "img-src 'self' data: https: blob:; font-src 'self' https://fonts.gstatic.com; "
                                "media-src 'self' blob:; connect-src 'self'; frame-src 'self'; "
                                "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'self'"),
    "X-Frame-Options": "SAMEORIGIN",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "microphone=(self), camera=(), geolocation=()",
}




def _publish_saved_view(cfg):
    """The saved app files as one consistent on-disk snapshot (app.yaml + theme + prompts), so publish works right after a guided save without an app restart."""
    import yaml as _yaml
    folder=(Path(cfg.get('_dir','.'))/cfg['storage']['path']).parent
    app_path=Path(cfg.get('_path') or (Path(cfg.get('_dir','.'))/'app.yaml'))
    clean=_yaml.safe_load(app_path.read_text())
    clean['_dir']=cfg.get('_dir',os.getcwd())
    if (folder/'theme.json').exists():clean['appearance']=json.loads((folder/'theme.json').read_text())
    if (folder/'prompts.json').exists():clean['pipeline_prompts']=json.loads((folder/'prompts.json').read_text())
    return clean

def _workspace_base(ws):
    """Loopback base URL for calling a launched workspace's own API."""
    base=ws['url']
    if base.startswith('/'):
        # Hosted workspaces are path-based ("/nerd-.../" behind this server); call the
        # child over its registered loopback port instead of treating the path as a URL.
        slug=base.strip('/').split('/')[0]
        reg=nerdloadmod.GALLERY_CHILDREN
        entry=reg.get(slug) if reg is not None else None
        port=(entry.get('port') if isinstance(entry,dict) else entry) if entry else None
        if not port:raise ValueError('This workspace is not reachable yet. Give it a few seconds and try again.')
        base='http://127.0.0.1:%d' % port
    return base.rstrip('/')

def workspace_check(loader,wid,owner=None):
    """Run a launched workspace's own source preflight (no model calls) over loopback.
    Only the caller's own workspaces resolve: a shared-app visitor may check the
    workspace they launched, and a workspace belonging to someone else answers
    exactly as an unknown one does, so the reply cannot confirm it exists."""
    import urllib.request,urllib.parse,urllib.error
    ws=next((w for w in loader.list(owner=owner) if w['id']==wid or w['id']==wid.rsplit('/',1)[-1] or w['url']==wid),None)
    if not ws:raise ValueError('Unknown workspace. Launch it again from the Review step.')
    if not ws['running']:raise ValueError('This workspace is not running anymore. Launch it again from the Review step.')
    base=_workspace_base(ws)
    # A spawned public workspace authorizes the visitor who launched it. The
    # parent already resolved this ID within loader.list(owner=owner), so pass
    # that same session identity over loopback for its private preflight calls.
    child_headers={}
    visitor_id=str(owner or '').removeprefix('visitor:')
    if ws['url'].startswith('/') and re.fullmatch(r'[0-9a-f]{32}',visitor_id):
        child_headers['Cookie']='cc_visitor='+visitor_id
    def call(path,payload=None,timeout=30):
        if payload is None:
            req=urllib.request.Request(base+path,headers=child_headers)
            with urllib.request.urlopen(req,timeout=timeout) as r:return json.loads(r.read())
        headers={'Content-Type':'application/json',**child_headers}
        req=urllib.request.Request(base+path,data=json.dumps(payload).encode(),headers=headers)
        try:
            with urllib.request.urlopen(req,timeout=timeout) as r:return json.loads(r.read())
        except urllib.error.HTTPError as e:
            try:detail=json.loads(e.read())
            except Exception:detail={}
            raise ValueError(detail.get('error') or ('The preview app refused the check (%s)' % e.code))
    try:
        sources=call('/api/workspace/sources').get('sources',[])
    except OSError:raise ValueError('The preview app is not answering yet. Give it a few seconds and try again.')
    if not sources:return {'ok':True,'results':[],'workspace':ws['title'],'message':'This app has no evidence sources to check.'}
    review=call('/api/workspace/preflight/review',{'sources':[s['id'] for s in sources],'model':False})
    job=call('/api/workspace/preflight/run',{'ticket':review['ticket'],'confirmed':True})
    deadline=time.time()+90;state={}
    while time.time()<deadline:
        state=call('/api/workspace/job?id='+urllib.parse.quote(str(job['id'])))
        if state.get('state') in ('done','failed'):break
        time.sleep(1)
    if state.get('state')!='done':raise ValueError(state.get('message') or 'The source check is taking longer than expected. Try again shortly.')
    results=state.get('results',[])
    return {'ok':all(r.get('ok') for r in results),'results':results,'workspace':ws['title'],'notice':'Source connections were checked with one request each; answers and model behavior were not tested.'}

def make_handler(cfg, engine):
    from . import permissions
    store = engine.store
    from .actions import Actions
    actions=Actions(cfg,store)
    from .nerdload import NerdLoader
    loader = NerdLoader(cfg.get("_dir", os.getcwd()))
    engine.nerd_loader = loader
    from .ollama_setup import OllamaSetup
    ollama_setup = OllamaSetup()
    token_env = cfg["auth"]["token_env"]
    hits = collections.defaultdict(list)
    from .budget import Budget, BudgetError
    budget = Budget(cfg, os.path.dirname(os.path.abspath(store.path)) if store.path != ":memory:" else None)
    cfg["budget"] = dict(budget.value)
    engine.provider = budget.wrap(engine.provider)
    themestore = themes.ThemeStore(os.path.dirname(os.path.abspath(store.path)) if store.path != ":memory:" else "/tmp", cfg["app"],cfg.get("appearance"))

    def effective_app():
        # The rendered chat honors theme wording overrides (txt_title/txt_tagline) over
        # cfg.app; exports and api/config must show the same wording the page shows.
        view = dict(cfg["app"])
        view["title"] = themestore.value.get("txt_title") or view.get("title", "")
        view["tagline"] = themestore.value.get("txt_tagline") or view.get("tagline", "")
        if cfg.get("_shared_gallery_builtin"):
            view["footer"] = "Public chat is available. Shared configuration and app building are read-only. Run your own copy to build an app."
        return view
    from . import editstate
    from .buildjobs import BuildJobs
    from .builddrafts import BuildDrafts
    draft_store=BuildDrafts(os.path.dirname(os.path.abspath(store.path)) if store.path != ':memory:' else '/tmp')
    build_jobs=BuildJobs(draft_store, spend_dir=os.path.dirname(os.path.abspath(store.path)) if store.path != ':memory:' else None)
    state_folder = os.path.dirname(os.path.abspath(store.path)) if store.path != ":memory:" else "/tmp"
    acc = Accounts(store, bool(cfg["auth"].get("signup", True))) if cfg["auth"]["mode"] == "accounts" else None

    def turn_scopes(owner, rows):
        rows=[permissions.view(cfg,owner,row) for row in rows]
        for row in rows:
            if not row.get("id"): continue
            # Each saved extra is independent: a missing scope must not hide
            # the related questions, and the other way round.
            try: row["response_kind"]=store.get_state(owner,"reply-kind-" + row["id"])
            except ValueError: pass
            try:
                saved=store.get_state(owner, "scope-" + row["id"])
                if permissions.allowed(cfg,owner,saved["source"],saved.get("document")): row["scope"]=saved
            except (ValueError, KeyError, TypeError): pass
            try:
                fu=store.get_state(owner, "followups-" + row["id"])
                if isinstance(fu, list): row["followups"]=[x for x in fu if isinstance(x, str)][:3]
            except ValueError: pass
            try: row["variant_of"]=store.get_state(owner, "variant-of-" + row["id"])
            except ValueError: pass
        # A Shorter/Deeper variant is saved as the newest turn, but it reads
        # under the answer it rewrites. Put it back there on every load.
        by_id={row.get("id"): row for row in rows}
        ordered=[]
        for row in rows:
            variant=row.get("variant_of")
            if variant in by_id and variant != row.get("id"):
                continue
            ordered.append(row)
            ordered.extend(v for v in rows if v.get("variant_of") == row.get("id") and v is not row)
        return ordered

    def safe_export(owner):
        rows=store.export_all(owner)
        for chat in rows: chat['turns']=turn_scopes(owner,chat.get('turns',[]))
        return rows

    def settings_view():
        p, r = cfg["provider"], cfg["retrieval"]
        return {"provider": p["type"], "model": p["model"], "base_url": p["base_url"], "temperature": p["temperature"],
                "max_output_tokens":p.get("max_output_tokens",4096), "top_k": r["top_k"], "query_rewrite": bool(r.get("query_rewrite"))}

    def can_edit(h):
        if cfg.get("_shared_gallery_builtin"):
            return False  # A loopback proxy is not the owner of shared configuration.
        if cfg["auth"]["mode"] == "token":
            return True
        if acc:  # the first account created is the admin
            u = acc.user_for(h._cookie())
            first = store.q("SELECT id FROM users ORDER BY created LIMIT 1", one=True)
            return bool(u and first and first["id"] == u["id"])
        owner = os.environ.get("CHATIFY_OWNER", "")
        if owner and cfg.get("server", {}).get("public"):
            # A hosted guest workspace knows the visitor that launched it. The
            # proxy's loopback peer is not that visitor, so it never authorizes
            # an edit on its own.
            try:
                return h._owner() == owner
            except PermissionError:
                return False
        return h.client_address[0] in ("127.0.0.1", "::1")

    def can_build(h):
        """May this caller create a configuration of their own?

        On the shared demo a visitor session may draft, build, save and launch
        its own app. It still may not edit the shared app's configuration, keys,
        prompts or theme: those endpoints keep asking can_edit.
        """
        if can_edit(h):
            return True
        if cfg.get("_shared_gallery_builtin"):
            return bool(re.fullmatch(r"[0-9a-f]{32}", h._cookie_named("cc_visitor") or ""))
        return False

    def visitor_folder(h):
        """Per-visitor state folder. Shared demos never write one visitor's
        helper drafts where another visitor, or the shared app, can read them."""
        if not cfg.get("_shared_gallery_builtin"):
            return state_folder
        owner = h._owner()
        key = re.sub(r"[^0-9a-f]", "", owner.split(":", 1)[-1])[:32] or "anonymous"
        folder = os.path.join(state_folder, "visitors", key)
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError:
            return state_folder
        return folder

    def apply_settings(v):
        import copy
        new = copy.deepcopy(cfg)
        if "provider" in v: new["provider"]["type"] = str(v["provider"])
        if "model" in v: new["provider"]["model"] = str(v["model"])[:120]
        if "base_url" in v: new["provider"]["base_url"] = str(v["base_url"])[:300]
        if "temperature" in v: new["provider"]["temperature"] = v["temperature"]
        if "max_output_tokens" in v: new["provider"]["max_output_tokens"] = v["max_output_tokens"]
        if "top_k" in v: new["retrieval"]["top_k"] = v["top_k"]
        if "query_rewrite" in v: new["retrieval"]["query_rewrite"] = bool(v["query_rewrite"])
        from .portable import _check_values,ExportError
        try:_check_values(new['provider'])
        except ExportError:raise ValueError('Do not put credentials in the model address. Use a saved private key instead') from None
        try:
            schema.validate({k: v for k, v in new.items() if not k.startswith("_")})
        except schema.ConfigError as e:
            raise ValueError(str(e)) from None
        if cfg.get("_path"):
            persisted=schema.load(cfg["_path"])
            persisted["provider"],persisted["retrieval"]=new["provider"],new["retrieval"]
            editstate.save_config(cfg,editstate.view(persisted),editstate.revision(cfg))
        cfg["provider"], cfg["retrieval"] = new["provider"], new["retrieval"]
        engine.provider = budget.wrap(providers.make(cfg))
        engine._cache.clear()

    from .management import Management, model_review
    management = Management(cfg,engine,settings_view,apply_settings,safe_export)

    class H(BaseHTTPRequestHandler):
        server_version = "Chatify"

        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype="application/json", extra=None):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Request-Id", uuid.uuid4().hex[:12])
            self.send_header("Cache-Control", "no-store" if ctype == "application/json" else "no-cache")
            for k, v in SECURITY_HEADERS.items():
                self.send_header(k, v)
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def _cookie_named(self, name):
            for part in self.headers.get("Cookie", "").split(";"):
                k, _, v = part.strip().partition("=")
                if k == name:
                    return v
            return ""

        def _cookie(self):
            return self._cookie_named("cc_session")

        def _set_cookie(self, token, max_age=30 * 86400):
            return {"Set-Cookie": "cc_session=%s; Path=/; HttpOnly; SameSite=Strict; Max-Age=%d" % (token, max_age)}

        def _owner(self):
            if cfg["auth"]["mode"] == "none":
                # Inside a spawned hosted workspace the dispatcher's visitor cookie
                # is the real identity: nested launches and workspace management
                # must stay scoped to the browser that owns the workspace.
                if cfg.get("server", {}).get("public") or os.environ.get("CHATIFY_GALLERY_REGISTER"):
                    visitor = self._cookie_named("cc_visitor")
                    if re.fullmatch(r"[0-9a-f]{32}", visitor or ""):
                        return "visitor:" + visitor
                    if cfg.get("server", {}).get("public") and (self.command or "GET").upper() not in ("GET", "HEAD"):
                        # Never fall back to the shared "local" owner on a
                        # public app: chats/uploads created under it vanish
                        # ("Chat not found", empty sidebar) as soon as the
                        # visitor cookie arrives, and every cookie-less
                        # caller would share one history. The chat page
                        # mints the cookie; ask for that first. Reads stay
                        # open: the page that mints the cookie is itself a
                        # GET, and a cookie-less read that 404s takes every
                        # workspace route with it.
                        raise PermissionError("Open the chat page first to start a private visitor session.")
                return "local"
            if acc:
                u = acc.user_for(self._cookie())
                if not u:
                    raise PermissionError("Sign in required")
                return u["id"]
            want = os.environ.get(token_env, "")
            got = self.headers.get("Authorization", "").removeprefix("Bearer ").strip()
            if not want or not hmac.compare_digest(want, got):
                raise PermissionError("Sign in required")
            return "token"

        def _body(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n > 11_500_000:
                raise OverflowError("Request too large")
            d = json.loads(self.rfile.read(n) or b"{}")
            if d is None:
                return {}
            if not isinstance(d, dict):
                raise ValueError("The request must be a JSON object")
            return d

        def _route(self, method):
            u = urlparse(self.path)
            path, qs = u.path, {k: v[0] for k, v in parse_qs(u.query).items()}
            if cfg.get("_shared_gallery_builtin"):
                from . import shared_access
                path = "/" + os.path.normpath(path).lstrip("/")
                if path == "/settings.html" and method == "GET":
                    if qs.get("from") == "guided" and re.fullmatch(r"[0-9a-f]{32}", qs.get("draft", "")):
                        return self._static("/guided-draft.html")
                    return self._static("/shared-settings.html")
                if path == "/shared-settings.html":
                    return self._send(403, {"error": "Shared gallery configuration is read-only."})
                if path.startswith("/api/"):
                    if not shared_access.allowed(path, method):
                        return self._send(403, {"error": "Shared gallery configuration is read-only. Public chat remains available."})
                    if shared_access.needs_visitor(path) and not re.fullmatch(r"[0-9a-f]{32}", self._cookie_named("cc_visitor") or ""):
                        return self._send(403, {"error": "Open the chat page first to start a private visitor session."})
                    if path == "/api/guide-seen":
                        return self._send(200, {})  # Never read or write the shared guide file.
            if path == "/favicon.ico":
                logo = themestore.value.get("logo", "")
                if logo:
                    try:
                        data = base64.b64decode(logo.split(",",1)[1], validate=True)
                        if data.startswith(b"\x89PNG\r\n\x1a\n"):
                            return self._send(200, data, "image/png")
                    except (ValueError, IndexError):
                        pass
                return self._send(204, b"", "image/x-icon")
            if LOCKED and (path in LOCKED_PAGES or path.startswith(LOCKED_API)):
                return self._error_page(404) if method == "GET" and not path.startswith("/api/") else self._send(404, {"error": "Not found"})
            if method == "GET" and not path.startswith("/api/"):
                if qs.get("parent") != "1" and path in ("/", "/index.html", "/settings.html"):
                    from . import workspace_default
                    try:
                        route_owner=self._owner()
                        target = workspace_default.destination(store, loader, route_owner, path) if workspace_default.routing_owner(route_owner,cfg.get("server",{}).get("public")) else ""
                    except PermissionError: target = ""
                    if target:
                        return self._send(302, b"", "text/html", {"Location": target, "X-CC-Workspace-Default": "1"})
                return self._static(path)
            if path == "/api/guide-seen":
                self._owner()
                guide_path = os.path.join(state_folder, "guide-seen.json")
                try:
                    with open(guide_path) as f: seen = json.load(f)
                    if not isinstance(seen, dict): seen = {}
                except (OSError, ValueError): seen = {}
                if method == "POST":
                    key = self._body().get("key")
                    if key not in ("cc_tour", "cc_cfg_tour_v1"): raise ValueError("Unknown guide")
                    seen[key] = True
                    os.makedirs(state_folder, exist_ok=True)
                    with open(guide_path, "w") as f: json.dump(seen, f)
                return self._send(200, seen)
            if path == "/api/health":
                from . import rerank as rerankmod
                if qs.get("deep") and can_edit(self):
                    maxrss_mb = None
                    try:
                        import resource
                        maxrss_mb = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
                    except Exception:
                        pass
                    return self._send(200, {"ok": True, "app": cfg["app"].get("title") or cfg["app"].get("name", ""), "provider": cfg["provider"]["type"],
                                            "sources": [x.get("id") or x.get("name") or x.get("type") for x in cfg.get("sources", [])],
                                            "db": store.ping(), "version": "0.1", "degraded": store.degraded, "maxrss_mb": maxrss_mb,
                                            "rerank": {"enabled": bool(cfg.get("retrieval", {}).get("rerank", True)),
                                                       "available": rerankmod.available()}})
                return self._send(200, {"ok": True, "degraded": store.degraded} if store.degraded else {"ok": True})
            if path == "/api/theme" and method == "GET":
                return self._send(200, {"theme": themestore.value, "meta": themes.meta(), "can_edit": can_edit(self)})
            if path == "/api/configuration-state":
                self._owner()
                if not can_edit(self):raise PermissionError('Only the app owner can view or edit configuration')
                if method == "POST":
                    b=self._body()
                    rev=editstate.save_config(cfg,b.get('config'),str(b.get('revision','')))
                    return self._send(200,{'revision':rev,'restart_required':True,'message':'App file saved. Restart this workspace to apply all fields. No new code or network calls ran.'})
                saved_config=editstate.saved_view(cfg)
                return self._send(200,{'config':saved_config,'runtime_config':editstate.view(cfg),'restart_required':saved_config!=editstate.view(cfg),'defaults':schema.DEFAULTS,'revision':editstate.revision(cfg),'helpers':editstate.helper_state(saved_config,state_folder),'connector_keys':{k:websearch.has_key(k) for k in websearch.PROVIDERS}})
            if path == "/api/codegen/draft" and method == "POST":
                self._owner()
                if not can_build(self):raise PermissionError('Only the app owner can save helper drafts')
                b=self._body()
                return self._send(200,editstate.save_draft(visitor_folder(self),str(b.get('kind','')),b.get('brief'),b.get('code')))
            if path == "/api/config":
                view=schema.public_view(cfg)
                view['app']=effective_app()
                view['configuration_readonly']=bool(cfg.get('_shared_gallery_builtin'))
                view['can_build']=can_build(self)
                view['generated_workspace']=os.environ.get('CHATIFY_GENERATED_WORKSPACE')=='1' and can_edit(self)
                # A passages-only app answers with records and never calls a model; the
                # composer says "Search records" instead of promising an answer.
                view['preview_only']=bool(cfg['prompt'].get('source_preview_only'))
                _p=cfg['provider']
                if not cfg.get('_shared_gallery_builtin'):
                    view['provider']['key_present']= _p['type'] in ('mock','ollama') or (_p['type']=='openai_compatible' and not _p.get('api_key_env')) or bool(providers._key(_p.get('api_key_env',''),_p['type'],required=False))
                principal=acc.user_for(self._cookie()) if acc else None
                view['sources']=[s for s in view['sources'] if permissions.allowed(cfg,principal['id'] if principal else None,s['id'])]
                return self._send(200, view)
            if acc and path.startswith("/api/account/"):
                b = self._body() if method == "POST" else {}
                ck = self._cookie()
                if path == "/api/account/me":
                    return self._send(200, {"user": acc.user_for(ck), "signup": acc.allow_signup})
                if path == "/api/account/signup" and method == "POST":
                    acc.signup(b.get("email"), b.get("name"), b.get("password"))
                    uid, tok = acc.login(b.get("email"), b.get("password"))
                    return self._send(200, {"user": acc.user_for(tok)}, extra=self._set_cookie(tok))
                if path == "/api/account/login" and method == "POST":
                    uid, tok = acc.login(b.get("email"), b.get("password"))
                    return self._send(200, {"user": acc.user_for(tok)}, extra=self._set_cookie(tok))
                if path == "/api/account/logout" and method == "POST":
                    acc.logout(ck)
                    return self._send(200, {"ok": True}, extra=self._set_cookie("", 0))
                u = acc.user_for(ck)
                if not u:
                    raise PermissionError("Sign in required")
                if path == "/api/account/password" and method == "POST":
                    acc.change_password(u["id"], b.get("old"), b.get("new"), ck)
                    return self._send(200, {"ok": True})
                if path == "/api/account/delete" and method == "POST":
                    acc.delete_account(u["id"], b.get("password"))
                    return self._send(200, {"ok": True}, extra=self._set_cookie("", 0))
                return self._send(404, {"error": "Not found"})
            if path == "/api/actions" and method == "GET": return self._send(200,actions.catalog())
            o = self._owner()
            b = self._body() if method == "POST" else {}
            if path.startswith('/api/workspace/'):
                if not can_edit(self): raise PermissionError('Only the app owner can manage this workspace')
                return self._send(200,management.handle(o,path,method,b,qs))
            if path in ('/api/nerds','/api/nerds/stop','/api/nerds/remove'):
                if not can_build(self) or self.client_address[0] not in ('127.0.0.1','::1'): raise PermissionError('Only the local app owner can manage imported Nerds')
                if path=='/api/nerds' and method=='GET': return self._send(200,{'workspaces':loader.list(owner=o)})
                if method=='POST' and path.endswith('/stop'): return self._send(200,loader.stop(str(b.get('id','')),owner=o))
                if method=='POST' and path.endswith('/remove'): return self._send(200,loader.remove(str(b.get('id','')),b.get('confirmed'),owner=o))
                raise ValueError('Unknown workspace action')
            if path == "/api/actions/prepare" and method == "POST": return self._send(200,actions.prepare(o,b.get('tool'),b.get('args')))
            if path == "/api/actions/execute" and method == "POST": return self._send(200,actions.execute(o,b.get('ticket')))
            if path == "/api/scopes" and method == "GET":
                rows = []
                for sid, conn in engine.connectors.items():
                    if not permissions.allowed(cfg,o,sid): continue
                    docs = []
                    if hasattr(conn, "docs"):
                        try: conn.refresh()
                        except OSError: pass
                        docs = sorted({d.get("document") for d in conn.docs if d.get("document") and permissions.allowed(cfg,o,sid,d.get("document"))}) if not getattr(conn, "last_error", "") else []
                    rows.append({"source": sid, "label": conn.label, "documents": docs})
                uploads = store.uploads(o) if o else []
                if uploads and permissions.allowed(cfg, o, "uploads"):
                    # Uploaded text is searched as its own source, so it has to appear in
                    # the chooser or a visitor cannot scope to the document they added.
                    # Documents carry their upload id: two files can share a
                    # name, and the chooser must offer each exact copy.
                    details = {}
                    documents = []
                    for u in uploads:
                        details[u["id"]] = "%s text characters, ready to search" % format(len(u["text"]), ",")
                        documents.append({"id": u["id"], "name": u["name"]})
                    rows.append({"source": "uploads", "label": "My uploads",
                                 "documents": documents, "details": details})
                return self._send(200, rows)
            if path == "/api/suggestions" and method == "POST":
                from .suggestions import starters, recent
                result = starters(engine,o)
                return self._send(200, dict(result, recent=[] if b.get("temporary") else recent(store, o)))
            if LOCKED and path == "/api/theme" and method == "POST":
                return self._send(404, {"error": "Not found"})
            if path == "/api/theme" and method == "POST":
                if not can_edit(self):
                    return self._send(403, {"error": "The look can only be changed from this computer or by the admin"})
                return self._send(200, {"theme": themestore.reset() if b.get("reset") else themestore.save(b.get("theme"))})
            if path == "/api/budget" and method in ("GET", "POST"):
                if not can_edit(self): raise PermissionError("Only the app owner can change the budget.")
                if method == "POST":
                    budget.save(b.get("budget", {})); cfg["budget"] = dict(budget.value)
                return self._send(200, budget.view())
            if path == "/api/docs-freshness" and method in ("GET", "POST"):
                if not can_edit(self):
                    raise PermissionError("Only the app owner can check document freshness.")
                rows = []
                for conn in engine.connectors.values():
                    if hasattr(conn, "refresh") and hasattr(conn, "status"):
                        try:
                            if conn.refresh(force=method == "POST"): engine._cache.clear()
                        except OSError:
                            engine._cache.clear()
                        rows.append(conn.status())
                return self._send(200, {"sources": rows, "mode": "Checks on questions and owner refresh; no background polling"})
            if path == "/api/app-export-check" and method == "GET":
                if not can_edit(self): raise PermissionError("Only the app owner can export configuration")
                if editstate.saved_view(cfg)!=editstate.view(cfg):raise ValueError("Saved app-file changes are waiting for restart. Restart this workspace before exporting so the ZIP cannot contain stale settings.")
                from .portable import bundle
                from .readiness import check
                import io, zipfile
                data, manifest = bundle(cfg, themestore.value, engine.prompts._load())
                with zipfile.ZipFile(io.BytesIO(data)) as archive:
                    files = {n:archive.read(n) for n in archive.namelist() if not n.endswith("/")}
                readiness=check(cfg,files)
                return self._send(200, {"readiness":readiness,"warnings":manifest["warnings"],"excluded":["API keys and credentials","Accounts and chat history","Personal uploads","Installed local models"],"files":list(manifest["files"])})
            if path == "/api/app-export" and method in ("GET","POST"):
                if not can_edit(self):
                    raise PermissionError("Only the app owner can export configuration.")
                if editstate.saved_view(cfg)!=editstate.view(cfg):raise ValueError("Saved app-file changes are waiting for restart. Restart this workspace before exporting so the ZIP cannot contain stale settings.")
                from .portable import bundle
                if method=="POST" and (b.get("include_keys") is not True or b.get("confirmed_sensitive_export") is not True):raise ValueError("Confirm sensitive key export explicitly")
                data, _ = bundle(cfg, themestore.value, engine.prompts._load(),include_keys=method=="POST")
                return self._send(200, data, "application/zip", {"Content-Disposition": 'attachment; filename="chatify-app.zip"'})
            if path in ("/api/nerds/review", "/api/nerds/load", "/api/nerds/recover") and method == "POST":
                o = self._owner()
                if not can_edit(self) or self.client_address[0] not in ("127.0.0.1", "::1"): raise PermissionError("Only the local app owner on this computer can load Nerds")
                if path.endswith("review"):
                    reviewed=loader.review(str(b.get("name", "")),str(b.get("data", "")))
                    from . import buildrecovery
                    try:
                        with loader.lock:item=loader.pending.get(reviewed['token'])
                        if not item:raise ValueError('Import review expired; review the ZIP again before recovering.')
                        recovery=buildrecovery.prepare(*item)
                        reviewed['recovery_ticket']=management.reviews.put(o,'build-recovery',recovery)
                    except ValueError as error:reviewed['recovery_unavailable']=str(error)
                    return self._send(200,reviewed)
                if path.endswith("recover"):
                    recovery=management.reviews.take(o,'build-recovery',str(b.get('ticket','')),b.get('confirmed'))
                    record=draft_store.put(o,recovery['yaml'],recovery['title'],sections=recovery['sections'],review_note=recovery['review_note'])
                    return self._send(200,{'id':record['id'],'notice':'New recovered draft kept for this visitor, not a resumed AI job. Nothing applied, launched or sent to a model. Hosted copies can disappear; keep the original ZIP outside this demo.'})
                return self._send(200, loader.load(str(b.get("token", "")), b.get("allow_code") is True, owner=o))
            if path == "/api/settings" and method == "GET":
                # A hosted guest workspace answers only its own visitor: the
                # proxy's loopback peer is not proof of ownership.
                if not can_build(self):
                    return self._send(403, {"error": "This configuration belongs to another visitor"})
                return self._send(200, {"settings": settings_view(), "can_edit": can_edit(self), "can_build": can_build(self), "providers": sorted(schema.PROVIDERS)})
            if path == "/api/settings" and method == "POST":
                if not can_edit(self):
                    return self._send(403, {"error": "Settings can only be changed from this computer or with the access token"})
                with management.lock:
                    if management.active:raise ValueError('Wait for the workspace test to finish before changing settings')
                    management.history.record(o,settings_view());apply_settings(b.get("settings") or {})
                return self._send(200, {"settings": settings_view()})
            if path == "/api/source-credentials":
                if not can_edit(self):
                    return self._send(403, {"error": "Source keys can only be changed from this computer or by the admin"})
                from . import source_credentials
                if method == "GET":
                    return self._send(200, {"credentials": source_credentials.status(cfg)})
                if method == "POST":
                    with management.lock:
                        if management.active:raise ValueError("Wait for the workspace test to finish before changing keys")
                        result = source_credentials.update(cfg, b)
                        engine._cache.clear()
                    return self._send(200, {"credentials": result,"diagnostics":management.status(o)})
                return self._send(405, {"error": "Method not allowed"})
            if path.startswith("/api/provider/"):
                # Building needs to see and test the host's configured model, but
                # a visitor session can never write a key: that stays with the
                # app owner (can_edit), and the host key never leaves the server.
                writable = path == "/api/provider/key"
                if not (can_edit(self) if writable else can_build(self)):
                    return self._send(403, {"error": "Provider settings can only be changed from this computer or by the admin"})
                if path == "/api/provider/status":
                    if cfg.get("_shared_gallery_builtin"):
                        only = cfg["provider"]["type"]
                        return self._send(200, {"keys": {only: providers.has_key(only)}, "demo": True})
                    return self._send(200, {"keys": {k: providers.has_key(k) for k in sorted(schema.PROVIDERS)}})
                kind = str(b.get("provider") or qs.get("provider") or "")
                if kind not in schema.PROVIDERS:
                    return self._send(400, {"error": "Unknown provider"})
                base = str(b.get("base_url") or "")[:300]
                if path == "/api/provider/key" and method == "POST":
                    if b.get("clear"):
                        secrets.STORE.delete(kind)
                    else:
                        secrets.STORE.set(kind, b.get("key"))
                    engine.provider = budget.wrap(providers.make(cfg)); engine._cache.clear()
                    return self._send(200, {"key": providers.has_key(kind),"diagnostics":management.status(o)})
                if path == "/api/provider/models" and method == "POST":
                    from .modelcatalog import suggestions
                    examples = suggestions(kind)
                    try:
                        return self._send(200, {"models": providers.list_models(cfg, kind, base), "suggestions": examples})
                    except providers.ProviderError as e:
                        return self._send(200, {"models": [], "note": str(e), "suggestions": examples})
                if path == "/api/provider/test" and method == "POST":
                    ok, msg = providers.test_connection(cfg, kind, str(b.get("model") or "")[:120], base)
                    from .management import diagnosis
                    return self._send(200, {'ok':ok,'message':msg} if ok else {'ok':False,**diagnosis(msg)})
            if path.startswith('/api/settings/build/') and method in ('POST','GET'):
                if not can_build(self):raise PermissionError('Only the app owner or a visitor session can build configuration')
                from . import appbuilder,buildjobs as buildjobs_mod
                if path.endswith('/default'):
                    from . import workspace_default
                    if not workspace_default.routing_owner(o,cfg.get('server',{}).get('public')):raise PermissionError('A private visitor or account is required')
                    if method=='POST':
                        if b.get('action')!='clear':raise ValueError('Choose clear to return to the parent app')
                        store.save_state(o,workspace_default.STATE,{})
                    row=workspace_default.current(store,loader,o)
                    return self._send(200,{'default':row,'notice':'Default applies to this app while its workspace is running. Clearing it does not stop the workspace or delete data.'})
                if path.endswith('/drafts') and method=='GET':return self._send(200,{'drafts':draft_store.list(o),'hosted':nerdloadmod._hosted()})
                if path.endswith('/draft') and method=='GET':return self._send(200,draft_store.get(o,qs.get('id','')))
                if path.endswith('/draft') and method=='POST':return self._send(200,draft_store.put(o,b.get('yaml'),b.get('title',''),b.get('id'),b.get('sections')))
                if path.endswith('/active') and method=='GET':return self._send(200,build_jobs.active(o))
                if path.endswith('/job') and method=='GET':return self._send(200,build_jobs.view(o,qs.get('id','')))
                if path.endswith('/cancel'):return self._send(200,build_jobs.cancel(o,str(b.get('id',''))))
                if path.endswith('/retry'):return self._send(200,build_jobs.retry(o,str(b.get('id',''))))
                if path.endswith('/review-saved-provider') and method=='POST':return self._send(200,build_jobs.review_saved_provider(o,str(b.get('id',''))))
                if path.endswith('/talk') or path.endswith('/deploy') or path.endswith('/start') or path.endswith('/refine'):
                    selected=b.get('selection') or {};kind=selected.get('provider');model=selected.get('model');base=selected.get('base_url','')
                    if kind not in schema.PROVIDERS or not isinstance(model,str) or not model.strip() or len(model)>120 or not isinstance(base,str) or len(base)>300:raise ValueError('Choose a valid provider and model')
                    cheap=buildjobs_mod.CHEAP_MODEL.get(kind)
                    if cheap and cheap!=model and not b.get('explicit_selection') and not path.endswith('/refine'):
                        try:
                            if cheap in providers.list_models(cfg,kind,base):model=cheap
                        except Exception:pass
                    build_cfg=providers._block(cfg,kind,model,base)
                    setup_provider=providers.make(build_cfg)
                    setup_provider.output_limit=16000
                    model_provider=budget.wrap(setup_provider)
                    if path.endswith('/start'):
                        ip=((self.headers.get('X-Forwarded-For') or '').split(',')[0].strip()) or self.client_address[0]
                        now=time.time()
                        recent=[t for t in BUILD_STARTS.get(ip,[]) if now-t<3600]
                        if ip not in ('127.0.0.1','::1') and len(recent)>=5:raise ValueError('Too many builds from this network. Wait a little, then try again.')
                        recent.append(now);BUILD_STARTS[ip]=recent
                        # Generation may run on the cheaper build model, but the built
                        # app must inherit the host's configured provider block
                        # (live evidence 2026-10-25: a child app was saved with the
                        # build-time substitution instead of the configured model).
                        runtime_cfg=providers._block(cfg,kind,selected.get('model'),base) if b.get('explicit_selection') else cfg
                        return self._send(200,build_jobs.start(o,model_provider,runtime_cfg,b))
                    if path.endswith('/refine'):return self._send(200,appbuilder.refine_idea(model_provider,build_cfg,b))
                    if path.endswith('/deploy'):return self._send(200,appbuilder.deployment(model_provider,b))
                    return self._send(200,appbuilder.talk(model_provider,build_cfg,b))
                if path.endswith('/parse'):
                    import yaml
                    clean,declared=appbuilder.validate_declared(b.get('yaml'))
                    return self._send(200,{'config':{k:clean[k] for k in declared}})
                if path.endswith('/review'):
                    plan=appbuilder.review(cfg,b.get('yaml'),b.get('sections'))
                    if b.get('draft_id'):plan['review_note']=draft_store.get(o,b['draft_id']).get('review_note','')
                    if plan.get('review_note') and len(plan['review_note'].encode('utf-8'))>65536:raise ValueError('Review history exceeds 64 KB')
                    plan['hosted']=nerdloadmod._hosted()
                    if plan['hosted']:plan['notice']='Save keeps your own copy of this app build - the shared demo app is not changed. Use this app can start a separate workspace after save. No source, code or new model runs now. Review source paths, URLs, access, storage and server settings before saving.'
                    return self._send(200,{**plan,'ticket':management.reviews.put(o,'app-build',plan)})
                if path.endswith('/download'):
                    import io,zipfile,yaml
                    clean=appbuilder.validate(b.get('yaml'))
                    # Resolve only this owner's retained record. Browser-supplied notes
                    # are not provenance, and history is not a readiness verdict.
                    history=''
                    if b.get('draft_id'):
                        history=draft_store.get(o,b['draft_id']).get('review_note','')
                        if not isinstance(history,str) or len(history.encode('utf-8'))>65536:raise ValueError('Review history exceeds 64 KB')
                    payload=yaml.safe_dump(clean,sort_keys=False).encode();buf=io.BytesIO()
                    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
                        extra={k:clean.pop(k) for k in appbuilder.EXTRAS if k in clean};payload=yaml.safe_dump(clean,sort_keys=False).encode()
                        z.writestr('app.yaml',yaml.safe_dump({**clean,**extra},sort_keys=False).encode())
                        for key,name in [('appearance','theme.json'),('pipeline_prompts','prompts.json'),('helper_drafts','code-drafts.json')]:
                            if key in extra:z.writestr('data/'+name,json.dumps(extra[key]))
                        if extra.get('api_suggestions'):z.writestr('API-SUGGESTIONS.json',json.dumps(extra['api_suggestions'],indent=2))
                        if history:z.writestr('REVIEW-HISTORY.txt',history.encode('utf-8'))
                        z.writestr('README.md','Generated app draft. Review app.yaml before loading. Keys and documents are not included. Import using Chatify Load and share Nerds. Helper drafts, if present, are inert code for review. No code is installed or run by downloading or importing this draft. Review them before any execution. Review-history companions, when present, are unverified historical text, not current validation. YAML-only copies omit that history. Keep this ZIP outside the demo: hosted drafts and workspaces can disappear on restart, redeploy or spin-down. A download does not make hosted storage durable.\n')
                    return self._send(200,buf.getvalue(),'application/zip',{'Content-Disposition':'attachment; filename=chatify-draft.zip'})
                if path.endswith('/take-home') and method=='POST':
                    from .portable import generated_bundle
                    if 'id' in b:
                        folder=loader.generated(str(b['id']),o)
                    elif os.environ.get('CHATIFY_GENERATED_WORKSPACE')=='1' and can_edit(self):
                        folder=Path(cfg['_dir'])
                    else:
                        raise ValueError('Choose a generated workspace')
                    payload=generated_bundle(folder,o)
                    return self._send(200,payload,'application/zip',{'Content-Disposition':'attachment; filename=chatify-app.zip'})
                if path.endswith('/restart') and method=='POST':
                    return self._send(200,loader.restart_generated(str(b.get('id','')),o))
                if path.endswith('/launch'):
                    try:launch=management.reviews.take(o,'app-launch',str(b.get('ticket','')),True)
                    except ValueError as e:return self._send(400,{'error':str(e)+' Validate and save the draft once more, then choose Use this app.','retry':'resave'})
                    try:
                        with management.lock:
                            if management.active:raise ValueError('Wait for the workspace test to finish')
                            if nerdloadmod._hosted():
                                import hashlib as _hl
                                _appfile=(Path(cfg.get('_dir','.'))/launch['config']['storage']['path']).parent.parent/'app.yaml'
                                if not _appfile.is_file() or _appfile.is_symlink() or _hl.sha256(_appfile.read_bytes()).hexdigest()!=launch['revision']:raise ValueError('Saved configuration changed. Review and save again before using it')
                            elif launch['revision'] != editstate.revision(cfg):raise ValueError('Saved configuration changed. Review and save again before using it')
                            clean=launch['config']
                            folder=(Path(cfg.get('_dir','.'))/clean['storage']['path']).parent
                            for key,name in [('appearance','theme.json'),('pipeline_prompts','prompts.json'),('helper_drafts','code-drafts.json'),('review_note','review-history.txt')]:
                                path=folder/name
                                expected=launch['state'][name]
                                if path.is_symlink() or (path.read_text() if path.exists() else None)!=expected:raise ValueError('Saved setup changed. Review and save again before using it')
                            from .portable import bundle
                            clean['_dir']=cfg.get('_dir',os.getcwd())
                            options=dict(theme_value=clean.get('appearance'),prompt_value=clean.get('pipeline_prompts'),
                                         review_history=({'REVIEW-HISTORY.txt':launch['review_note'].encode('utf-8')} if launch.get('review_note') else None))
                            payload,_=bundle(clean,include_keys=not nerdloadmod._hosted(),include_docs=not nerdloadmod._hosted(),**options)
                            reviewed=loader.review('built-app.zip',base64.b64encode(payload).decode())
                            draft=payload
                            if reviewed['imported_key_count']:
                                if nerdloadmod._hosted():raise ValueError('Hosted workspace drafts cannot contain keys')
                                draft,_=bundle(clean,include_keys=False,**options)
                            launched=loader.load(reviewed['token'],owner=o,launch_draft=draft)
                            launched['setup_url']=launched['url'].rstrip('/')+'/settings.html?setup=1#sec-model'
                            launched['setup_required']=True
                            launched['readiness']=reviewed['readiness']
                            from . import workspace_default
                            if workspace_default.routing_owner(o,cfg.get("server",{}).get("public")):
                                workspace_default.choose(store,loader,o,Path(launched['workspace']).name)
                                launched['default_for_owner']=True
                            return self._send(200,launched)
                    except Exception as e:
                        import traceback;traceback.print_exc()
                        return self._send(400,{'error':str(e),'retry_ticket':management.reviews.put(o,'app-launch',launch)})
                if path.endswith('/save'):
                    plan=management.reviews.take(o,'app-build',str(b.get('ticket','')),b.get('confirmed'))
                    hosted=nerdloadmod._hosted()
                    with management.lock:
                        if management.active:raise ValueError('Wait for the workspace test to finish')
                        try:rev=appbuilder.hosted_save_plan(cfg,o,str(b.get('ticket','')),plan) if hosted else appbuilder.save_plan(cfg,plan)
                        except appbuilder.SaveRollbackError as e:return self._send(400,{'error':str(e),'saved_state_uncertain':True})
                    folder=(Path(cfg.get('_dir','.'))/plan['config']['storage']['path']).parent
                    snapshots={name:(folder/name).read_text() if (folder/name).exists() else None for name in ('theme.json','prompts.json','code-drafts.json','review-history.txt')}
                    launch_ticket=management.reviews.put(o,'app-launch',{'config':plan['config'],'revision':rev,'state':snapshots,'review_note':plan.get('review_note','')})
                    if not hosted:
                        try:
                            from . import versions as versions_mod
                            versions_mod.record(cfg,'Saved: '+str(plan['config']['app'].get('title') or 'app build'))
                        except Exception:pass
                    return self._send(200,{'revision':rev,'launch_ticket':launch_ticket,'restart_required':False,'message':('Your reviewed app is saved as your own build. Choose Use this app to start it as a separate workspace - the shared demo app stays unchanged. No helper code installed or executed.' if hosted else 'Reviewed configuration saved. Choose Use this app to start a separate workspace. Current chat stays unchanged. No helper code installed or executed.')})
                if path.endswith('/workspace-check'):
                    return self._send(200,workspace_check(loader,str(b.get('workspace','')),owner=o))
                raise ValueError('Unknown builder action')
            if path == '/api/settings/versions' and method == 'GET':
                if not can_edit(self):raise PermissionError('Only the app owner can manage versions')
                from . import versions as versions_mod
                out=versions_mod.list_versions(cfg)
                out['pending_restart']=editstate.saved_view(cfg)!=editstate.view(cfg)
                return self._send(200,out)
            if path == '/api/settings/versions/diff' and method == 'GET':
                if not can_edit(self):raise PermissionError('Only the app owner can manage versions')
                from . import versions as versions_mod
                return self._send(200,versions_mod.diff(cfg,qs.get('id','')))
            if path == '/api/settings/versions/restore' and method == 'POST':
                if not can_edit(self):raise PermissionError('Only the app owner can manage versions')
                if b.get('confirmed') is not True:raise ValueError('Confirm the restore')
                from . import versions as versions_mod
                with management.lock:
                    if management.active:raise ValueError('Wait for the workspace test to finish')
                    result=versions_mod.restore(cfg,str(b.get('id','')))
                import yaml as _yaml
                app_path=Path(cfg.get('_path') or (Path(cfg.get('_dir','.'))/'app.yaml'))
                clean=_yaml.safe_load(app_path.read_text())
                clean['_dir']=cfg.get('_dir',os.getcwd())
                folder=(Path(clean['_dir'])/clean['storage']['path']).parent
                theme_value=json.loads((folder/'theme.json').read_text()) if (folder/'theme.json').exists() else None
                prompt_value=json.loads((folder/'prompts.json').read_text()) if (folder/'prompts.json').exists() else None
                from .portable import bundle
                payload,_=bundle(clean,theme_value=theme_value,prompt_value=prompt_value,include_keys=not nerdloadmod._hosted(),include_docs=not nerdloadmod._hosted())
                reviewed=loader.review('restored-version.zip',base64.b64encode(payload).decode())
                launched=loader.load(reviewed['token'],owner=o)
                return self._send(200,{**result,'workspace':launched,'restart_required':True,'message':'Restored version is running as a separate preview workspace. Restart this app to make the restored version its own configuration.'})
            if path in ('/api/settings/publish/check','/api/settings/publish/package') and method in ('GET','POST'):
                if not can_edit(self):raise PermissionError('Only the app owner can export a publishing package')
                from . import publish as publish_mod
                saved=_publish_saved_view(cfg)
                if path.endswith('/check'):
                    return self._send(200,publish_mod.check(saved))
                data,info=publish_mod.package(saved)
                return self._send(200,data,'application/zip',{'Content-Disposition':'attachment; filename="chatify-deploy-package.zip"'})
            if path == "/api/settings/guide" and method == "POST":
                if not can_edit(self):
                    return self._send(403, {"error": "Only the app owner can use settings help"})
                from . import settingsguide
                selected=b.get("selection")
                guide_cfg=cfg;guide_provider=engine.provider
                if selected is not None:
                    if not isinstance(selected,dict):raise ValueError("Invalid selected model")
                    kind=selected.get("provider");model=selected.get("model");base=selected.get("base_url", "")
                    if kind not in schema.PROVIDERS or not isinstance(model,str) or not model.strip() or len(model)>120 or not isinstance(base,str) or len(base)>300:raise ValueError("Choose a valid provider and model")
                    guide_cfg=providers._block(cfg,kind,model,base)
                    guide_provider=budget.wrap(providers.make(guide_cfg))
                return self._send(200, settingsguide.guide(guide_provider, guide_cfg, b.get("question"), b.get("consent")))
            if path == "/api/hardware":
                if not can_edit(self):
                    return self._send(403, {"error": "Only the admin can see this computer's details"})
                return self._send(200, hardware.report(str(qs.get("base_url") or "http://localhost:11434")))
            if path.startswith("/api/prompts") or path.startswith("/api/codegen") or path.startswith("/api/websearch") or path.startswith("/api/catalog"):
                visitor_codegen = path.startswith("/api/codegen") and path != "/api/codegen/infer"
                if not (can_build(self) if visitor_codegen else can_edit(self)):
                    return self._send(403, {"error": "Only the admin can change prompts or generate code"})
                try:
                    if path == "/api/prompts" and method == "GET":
                        saved=editstate.saved_view(cfg)
                        visible_prompts=promptmod.PromptStore(state_folder,saved.get("pipeline_prompts"))
                        return self._send(200, {"stages": visible_prompts.view(saved["prompt"]["system"], saved["prompt"].get("revise",False)), "real_model": cfg["provider"]["type"] != "mock"})
                    if path == "/api/prompts/save" and method == "POST":
                        saved=editstate.saved_view(cfg)
                        engine.prompts=promptmod.PromptStore(state_folder,saved.get("pipeline_prompts"))
                        engine.prompts.save(str(b.get("key") or ""), b.get("text"), b.get("on")); engine._cache.clear()
                        try:
                            from . import versions as versions_mod
                            versions_mod.record(cfg,'Answer step updated: '+str(b.get("key") or ""))
                        except Exception:pass
                        return self._send(200, {"stages": engine.prompts.view(cfg["prompt"]["system"], cfg["prompt"].get("revise",False))})
                    if path == "/api/prompts/reset" and method == "POST":
                        saved=editstate.saved_view(cfg)
                        engine.prompts=promptmod.PromptStore(state_folder,saved.get("pipeline_prompts"))
                        engine.prompts.reset(str(b.get("key") or "")); engine._cache.clear()
                        try:
                            from . import versions as versions_mod
                            versions_mod.record(cfg,'Answer step reset: '+str(b.get("key") or ""))
                        except Exception:pass
                        return self._send(200, {"stages": engine.prompts.view(cfg["prompt"]["system"], cfg["prompt"].get("revise",False))})
                    if path == "/api/prompts/test" and method == "POST":
                        if cfg["provider"]["type"] == "mock":
                            return self._send(200, {"ok": False, "error": "Demo mode has no model to run a prompt. Connect a model on the Model tab, then try again."})
                        text = str(b.get("text") or "")[:6000]; q = str(b.get("question") or "")[:1000]; ps = str(b.get("passages") or "")[:6000]
                        if not text.strip() or not q.strip():
                            return self._send(400, {"error": "Add a prompt and a sample question first"})
                        try:
                            out = engine.provider.complete([{"role": "system", "content": text}, {"role": "user", "content": q + (("\n\nPassages:\n" + ps) if ps.strip() else "")}])
                        except providers.ProviderError as e:
                            return self._send(200, {"ok": False, "error": str(e)})
                        return self._send(200, {"ok": True, "output": (out or "")[:4000]})
                    if path == "/api/prompts/generate" and method == "POST":
                        return self._send(200, generators.generate_prompt(engine.provider, cfg, str(b.get("key") or ""), b.get("brief"), str(b.get("current") or ""), cfg["prompt"]["system"]))
                    if path == "/api/websearch/source" and method == "POST":
                        on = bool(b.get("on")); raw = b.get("providers")
                        pids = [str(x) for x in (raw if isinstance(raw, list) else [b.get("provider")] if b.get("provider") else [])][:6]
                        if on:
                            pids = [x for x in dict.fromkeys(pids) if x in websearch.PROVIDERS]
                            if not pids:
                                return self._send(400, {"error": "Save a key for a provider below first, then tick it"})
                            # Selected services without keys are paused by the connector.
                        engine.set_web(on, pids)
                        try:
                            wf = os.path.join(os.path.dirname(os.path.abspath(store.path)), "websource.json")
                            with open(wf, "w") as f:
                                json.dump({"on": on, "providers": pids}, f)
                        except OSError:
                            pass
                        return self._send(200, engine.web_state())
                    if path == "/api/catalog" and method == "POST":
                        types = engine.set_catalog([str(x) for x in (b.get("types") if isinstance(b.get("types"), list) else [])][:10])
                        try:
                            with open(os.path.join(os.path.dirname(os.path.abspath(store.path)), "catalog.json"), "w") as f:
                                json.dump({"types": types}, f)
                        except OSError:
                            pass
                        return self._send(200, {"types": types})
                    if path == "/api/websearch/status":
                        return self._send(200, {"catalog": engine.catalog_state(), "catalog_keys": {"openalex": bool(secrets.saved("catalog:openalex") or os.environ.get("OPENALEX_API_KEY"))}, "source": engine.web_state(), "providers": [{"id": k, "label": v["label"], "has_key": websearch.has_key(k)} for k, v in websearch.PROVIDERS.items()]})
                    if path == "/api/catalog/test" and method == "POST":
                        pid = str(b.get("id") or "")
                        if pid not in ("openalex", "pubmed", "arxiv", "crossref", "wikipedia"):
                            return self._send(400, {"error": "Unknown reference source"})
                        try:
                            from .connectors import make_connector as make_source
                            connector = make_source({"id": pid, "label": pid, "type": pid}, cfg.get("_dir", "."))
                            items = connector.search(str(b.get("query") or "habitat loss")[:300], 3)
                            return self._send(200, {"ok": bool(items), "items": [{"title": row.get("title", ""), "url": row.get("url", "")} for row in items], "error": "" if items else "No results returned. Connection not verified."})
                        except Exception as error:
                            return self._send(200, {"ok": False, "items": [], "error": str(error)[:300]})
                    if path == "/api/catalog/key" and method == "POST":
                        if b.get("id") != "openalex":
                            return self._send(400, {"error": "Unknown library"})
                        if b.get("clear"):
                            secrets.STORE.delete("catalog:openalex")
                        else:
                            secrets.STORE.set("catalog:openalex", b.get("key"))
                        engine._cache.clear()
                        return self._send(200, {"has_key": bool(secrets.saved("catalog:openalex") or os.environ.get("OPENALEX_API_KEY")),"diagnostics":management.status(o)})
                    if path == "/api/websearch/key" and method == "POST":
                        pid = str(b.get("id") or "")
                        if pid not in websearch.PROVIDERS:
                            return self._send(400, {"error": "Unknown search provider"})
                        if b.get("clear"):
                            secrets.STORE.delete("search:" + pid)
                        else:
                            secrets.STORE.set("search:" + pid, b.get("key"))
                        engine._cache.clear()
                        return self._send(200, {"has_key": websearch.has_key(pid),"diagnostics":management.status(o)})
                    if path == "/api/websearch/test" and method == "POST":
                        pid = str(b.get("id") or "")
                        try:
                            items, raw = websearch.search(pid, str(b.get("query") or "test")[:300], 3, with_raw=True, key_override=b.get("key") if "key" in b else None)
                            return self._send(200, {"ok": True, "items": [{"title": i["title"], "text": i["text"][:200], "url": i["url"]} for i in items], "raw": raw})
                        except websearch.SearchError as e:
                            return self._send(200, {"ok": False, "error": str(e), "items": []})
                    if path == "/api/codegen/infer" and method == "POST":
                        pid = generators.infer_search(b.get("brief"), b.get("key"))
                        if not pid:
                            return self._send(200, {"recognized": False, "message": "Name the API or paste its docs URL. A key alone does not identify an unknown service safely."})
                        provider = websearch.PROVIDERS[pid]
                        if b.get("save_key") and b.get("key"):
                            secrets.STORE.set("search:" + pid, b.get("key"))
                        return self._send(200, {"recognized": True, "id": pid, "name": provider["label"], "endpoint": provider["url"], "has_key": websearch.has_key(pid)})
                    if path == "/api/codegen" and method == "POST":
                        if b.get("known_provider"):
                            pid = str(b["known_provider"])
                            code = generators.known_search_template(pid)
                            ok, problems = generators.review_code("search", code)
                            return self._send(200, {"code": code, "ok": ok, "problems": problems, "model_used": False, "known_provider": pid, "filename": "user_search.py"})
                        research = ""
                        if b.get("research") and engine.provider is not None:
                            pid = str(b.get("research_with") or "")
                            if pid in websearch.PROVIDERS and websearch.has_key(pid):
                                try:
                                    found = websearch.search(pid, "API documentation request parameters response format " + str(b.get("brief") or "")[:200], 4)
                                    research = "\n\n".join("%s (%s)\n%s" % (i["title"], i["url"], i["text"][:900]) for i in found)
                                except websearch.SearchError:
                                    research = ""
                        return self._send(200, dict(generators.generate_code(engine.provider, cfg, str(b.get("kind") or ""), b.get("brief"), b.get("sample"), research), researched=bool(research)))
                    if path == "/api/codegen/test" and method == "POST":
                        return self._send(200, generators.test_code(str(b.get("kind") or ""), str(b.get("code") or ""), b.get("query")))
                    if path == "/api/codegen/sample" and method == "POST":
                        return self._send(200, generators.fetch_sample(b.get("url"), b.get("query")))
                    if path == "/api/codegen/review" and method == "POST":
                        kind = str(b.get("kind") or "")
                        if kind not in generators.KINDS:
                            return self._send(400, {"error": "Unknown code type"})
                        marks = generators.review_marks(kind, str(b.get("code") or ""))
                        return self._send(200, {"ok": not marks, "problems": sorted({m for _, m in marks}), "marks": [{"line": l, "message": m} for l, m in marks]})
                except ValueError as e:
                    return self._send(400, {"error": str(e)})
            if path.startswith("/api/ollama/setup"):
                if not can_edit(self) or self.client_address[0] not in ("127.0.0.1", "::1"):
                    raise PermissionError("Only the local app owner can set up Ollama")
                # A hostile web page must not cause local software installation.
                origin = self.headers.get("Origin")
                host = self.headers.get("Host", "")
                parsed = urlparse("http://" + host)
                if parsed.hostname not in ("localhost", "127.0.0.1", "::1"):
                    raise PermissionError("Open Chatify through its local address for setup")
                if origin and urlparse(origin).netloc != host:
                    raise PermissionError("Local setup requires the same origin")
                if method == "POST" and "application/json" not in self.headers.get("Content-Type", ""):
                    raise PermissionError("Local setup requires a JSON request")
                if path == "/api/ollama/setup" and method == "GET": return self._send(200, ollama_setup.status())
                if path == "/api/ollama/setup/prepare" and method == "POST": return self._send(200, ollama_setup.prepare(b.get("action")))
                if path == "/api/ollama/setup/execute" and method == "POST": return self._send(200, ollama_setup.execute(str(b.get("ticket") or ""), b.get("confirmed")))
                if path == "/api/ollama/setup/cancel" and method == "POST": return self._send(200, ollama_setup.cancel(str(b.get("id", ""))))
                if path == "/api/ollama/setup/status" and method == "GET": return self._send(200, ollama_setup.job(qs.get("id", "")))
                return self._send(404, {"error": "Not found"})
            if path == '/api/ollama/pull/review' and method == 'POST':
                if not can_edit(self): raise PermissionError('Only the app owner can download models')
                plan=model_review(cfg,b)
                plan['ticket']=management.reviews.put(o,'model',plan)
                return self._send(200,plan)
            if path == '/api/ollama/pull/execute' and method == 'POST':
                if not can_edit(self): raise PermissionError('Only the app owner can download models')
                plan=management.reviews.take(o,'model',str(b.get('ticket','')),b.get('confirmed'))
                model_review(cfg,plan)
                return self._send(200,{'id':hardware.start_pull(plan['base_url'],plan['model'])})
            if path == "/api/ollama/pull/cancel" and method == "POST":
                if not can_edit(self):
                    return self._send(403, {"error": "Only the admin can cancel downloads"})
                st = hardware.cancel_pull(str(b.get("id") or ""))
                return self._send(200, st) if st else self._send(404, {"error": "Unknown download"})
            if path == "/api/ollama/pull":
                if not can_edit(self):
                    return self._send(403, {"error": "Only the admin can download models"})
                if method == "POST":
                    try:
                        return self._send(200, {"id": hardware.start_pull(str(b.get("base_url") or ""), str(b.get("model") or ""))})
                    except ValueError as e:
                        return self._send(400, {"error": str(e)})
                st = hardware.pull_status(qs.get("id", ""))
                return self._send(200, st) if st else self._send(404, {"error": "Unknown download"})
            if path == "/api/states" and method == "GET":
                names=[n for n in store.states(o) if not n.startswith(("scope-","action-","note-","history-","workspace-"))]
                matches=[n for n in names if store.get_state(o,n)=={"settings":settings_view(),"theme":themestore.value}]
                return self._send(200, {"states": names, "current": matches[0] if len(matches)==1 else ""})
            if path == "/api/states/save" and method == "POST":
                if not can_edit(self):return self._send(403,{"error":"Only the admin can save appearance states"})
                return self._send(200, {"name": store.save_state(o, b.get("name"), {"settings":settings_view(), "theme":themestore.value})})
            if path == "/api/states/load" and method == "POST":
                if not can_edit(self):
                    return self._send(403, {"error": "Settings can only be changed from this computer or with the access token"})
                with management.lock:
                    if management.active:raise ValueError('Wait for the workspace test to finish before changing settings')
                    state=store.get_state(o, str(b.get("name", "")))
                    if not isinstance(state,dict):raise ValueError("Saved state must be an object")
                    settings=state.get("settings",state)
                    if not isinstance(settings,dict):raise ValueError("Saved settings must be an object")
                    if "theme" in state and not isinstance(state["theme"],dict):raise ValueError("Saved theme must be an object")
                    restored_theme=themes.clean(state["theme"]) if "theme" in state else None
                    management.history.record(o,settings_view());apply_settings(settings)
                    if restored_theme is not None:themestore.save(restored_theme)
                return self._send(200, {"settings": settings_view(), "theme":themestore.value})
            if path == "/api/states/delete" and method == "POST":
                store.delete_state(o, str(b.get("name", ""))); return self._send(200, {"ok": True})
            if path == "/api/chats" and method == "GET":
                return self._send(200, store.chats(o, qs.get("q", "")))
            if path == "/api/chats" and method == "POST":
                return self._send(200, {"id": store.new_chat(o, b.get("title") or "New chat")})
            if path == "/api/turns":
                return self._send(200, turn_scopes(o, store.turns(o, qs.get("chat", ""))))
            if path == "/api/export-all":
                return self._send(200, json.dumps(safe_export(o), indent=1).encode(), "application/json",
                                  {"Content-Disposition": 'attachment; filename="chatify-export.json"'})
            if path == "/api/profile":
                if method == "POST":
                    if "fields" in b:
                        fields = store.set_profile_fields(o, b["fields"])
                        return self._send(200, {"fields": fields, "text": store.profile_context(o)})
                    return self._send(200, {"text": store.set_profile(o, str(b.get("text", "")))})
                return self._send(200, {"text": store.profile_context(o), "fields": store.get_profile_fields(o)})
            if path == "/api/similar":
                return self._send(200, engine.similar(o, qs.get("q", "")))
            if path == "/api/rate" and method == "POST":
                return self._send(200, {"rating": store.rate(o, str(b.get("turn", "")), int(b.get("rating", 0)))})
            if path == "/api/ratings":
                return self._send(200, store.ratings(o, qs.get("chat", "")))
            if path == "/api/stats":
                return self._send(200, store.stats(o))
            if path == "/api/import" and method == "POST":
                # 8 Nov containment: import is off on the shared demo. A visitor may ask
                # questions and build their own app, but may not write chats into the
                # shared app's store (7 Nov audit found this path open).
                if not can_edit(self):
                    raise PermissionError("Only the app owner can import chats into this app.")
                n = store.import_chats(o, b.get("chats", []))
                return self._send(200, {"imported": n})
            if path == "/api/export":
                ch = store.chat(o, qs.get("chat", ""))
                return self._send(200, chat_markdown(ch["title"], turn_scopes(o,store.turns(o, ch["id"])), cfg["sources"]).encode(), "text/markdown; charset=utf-8",
                                  {"Content-Disposition": 'attachment; filename="chat.md"'})
            if path in ("/api/ask", "/api/ask-stream", "/api/regenerate"):
                # A passages-only app never calls a paid model, so the shared-gallery spend
                # cap does not apply to it. Blocking it made a records app look broken: every
                # send returned a permanent gate before the free preview code could run.
                if cfg.get("_shared_gallery_builtin") and budget.value["spend_cap_usd"] is not None and cfg["provider"]["type"] != "mock" and not cfg["prompt"].get("source_preview_only"):
                    return self._send(429, {"error": "Paid answers are disabled for this public preview until a verified spending limit is in place."})
                budget.take("question", o)
                now = time.time(); hits[o] = [t for t in hits[o] if now - t < 60]
                if len(hits[o]) >= 30:
                    return self._send(429, {"error": "Too many questions, wait a moment"})
                hits[o].append(now)
            if path == "/api/ask-stream":
                if not str(b.get("question") or "").strip():
                    raise ValueError("Question must be 1-2000 characters")
                temp = bool(b.get("temporary"))
                chat = None if temp else (b.get("chat") or None)  # created on save, not on send
                def client_gone():
                    # The request body is fully read, so a readable socket
                    # with no bytes is the client having hung up (Stop).
                    try:
                        import select as _select
                        ready, _, _ = _select.select([self.connection], [], [], 0)
                        return bool(ready) and self.connection.recv(1, 2) == b""  # MSG_PEEK
                    except (BlockingIOError, InterruptedError):
                        return False
                    except OSError:
                        return True
                gen = engine.ask_stream(o, chat, b.get("question"), b.get("sources"), b.get("style", "standard"),
                                        b.get("topic"), bool(b.get("new_topic")), not b.get("fresh"),
                                        temporary=temp, temp_history=b.get("history"), use_profile=bool(b.get("use_profile")), scope=b.get("scope"),
                                        force_preview=bool(b.get("preview_only")), cancelled=client_gone)
                first = next(gen)  # validation errors surface as a normal 400 before streaming starts
                self.send_response(200)
                self.send_header("Content-Type", "application/x-ndjson")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                for k, v in SECURITY_HEADERS.items():
                    self.send_header(k, v)
                self.end_headers()
                def emit(kind, data):
                    self.wfile.write((json.dumps({"type": kind, "data": data}) + "\n").encode()); self.wfile.flush()
                try:
                    emit(*first)
                    try:
                        for kind, data in gen:
                            emit(kind, data)
                    except providers.ProviderError as e:
                        emit("error", str(e))
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    self.close_connection = True
                finally:
                    gen.close()
                return
            if path in ("/api/ask",):
                pass
            if path == "/api/ask":
                r = engine.ask(o, b.get("chat") or None, b.get("question"), b.get("sources"),
                               b.get("style", "standard"), b.get("topic"), bool(b.get("new_topic")), not b.get("fresh"), scope=b.get("scope"),
                               force_preview=bool(b.get("preview_only")))
                return self._send(200, r)
            if path == "/api/regenerate":
                t = permissions.view(cfg,o,store.turn(o, b.get("turn", "")))
                try: saved_scope = store.get_state(o, "scope-" + t["id"])
                except ValueError: saved_scope = None
                style = b.get("style", "standard")
                # One variant per (turn, style): a second request while the first is being
                # written waits for it, and a repeat inside the window gets the same answer
                # instead of a second copy of the turn (live review: Deeper with no visible
                # feedback produced a duplicate question and answer minutes later).
                r = _regenerate_once((o, t["id"], style), lambda: next(
                    data for kind, data in engine.ask_stream(o, t["chat"], t["question"], None, style, t["topic"], False, False, scope=saved_scope) if kind == "done"))
                # Remember which answer this variant rewrites so loads can
                # place it under that answer, not at the thread end.
                try: store.save_state(o, "variant-of-" + r["id"], t["id"])
                except Exception: pass
                response = dict(r)
                response["variant_of"] = t["id"]
                return self._send(200, response)
            if path == "/api/branch" and method == "POST":
                target=store.turn(o,str(b.get("turn") or ""))
                if any(permissions.view(cfg,o,t)['answer'] != t['answer'] for t in store.turns(o,target['chat'])):
                    raise PermissionError("This chat contains answers no longer available. Start a new chat.")
                return self._send(200, store.branch(o, str(b.get("turn") or ""), b.get("question")))
            if path == "/api/rename":
                store.rename_chat(o, b.get("chat"), b.get("title")); return self._send(200, {"ok": True})
            if path == "/api/pin":
                store.pin(o, b.get("chat"), b.get("pinned")); return self._send(200, {"ok": True})
            if path == "/api/delete":
                store.delete_chat(o, b.get("chat")); return self._send(200, {"ok": True})
            if path == "/api/restore":
                store.restore_chat(o, b.get("chat")); return self._send(200, {"ok": True})
            if path == "/api/delete-turn":
                store.delete_turn(o, b.get("turn")); return self._send(200, {"ok": True})
            if path == "/api/restore-turn":
                store.restore_turn(o, b.get("turn")); return self._send(200, {"ok": True})
            if path == "/api/uploads" and method == "GET":
                return self._send(200, [{"id": u["id"], "name": u["name"], "chars": len(u["text"])} for u in store.uploads(o)])
            if path == "/api/uploads" and method == "POST":
                name, text = str(b.get("name", "")).strip(), str(b.get("text", ""))
                if not name or not text.strip() or len(text) > 150_000:
                    raise ValueError("Upload needs a name and text up to 150,000 characters")
                engine._cache.clear(); return self._send(200, {"id": store.add_upload(o, name, text)})
            if path == "/api/remove-upload" and method == "POST":
                upload = str(b.get("id", "")).strip()
                if not upload: raise ValueError("Choose an added source to remove")
                # Deleting stays scoped to the caller's own uploads and stays silent about
                # anything else, so a foreign id cannot be probed. The reply says whether a
                # row actually went: without it the dialog said "Removed" for a file that was
                # already gone in another tab.
                removed = any(u["id"] == upload for u in store.uploads(o))
                engine._cache.clear(); store.delete_upload(o, upload)
                return self._send(200, {"ok": True, "removed": removed, "uploads": [{"id": u["id"], "name": u["name"], "chars": len(u["text"])} for u in store.uploads(o)]})
            if path == "/api/upload-file" and method == "POST":
                from . import fileread
                name = str(b.get("name", "document")).strip()[:120] or "document"
                text = fileread.extract(name, base64.b64decode(str(b.get("data", "")), validate=True))
                engine._cache.clear(); return self._send(200, {"id": store.add_upload(o, name, text), "name": name, "chars": len(text)})
            if path == "/api/upload-pdf" and method == "POST":
                name = str(b.get("name", "document.pdf")).strip()[:120] or "document.pdf"
                text = pdfread.extract(base64.b64decode(str(b.get("data", "")), validate=True))
                return self._send(200, {"id": store.add_upload(o, name, text), "name": name, "chars": len(text)})
            if path == "/api/load-url" and method == "POST":
                name, text, source_url = fetch.load(str(b.get("url", "")).strip(), with_origin=True)
                engine._cache.clear(); return self._send(200, {"id": store.add_upload(o, name, text, source_url=source_url), "name": name, "chars": len(text)})
            if path == "/api/delete-upload":
                store.delete_upload(o, b.get("upload")); engine._cache.clear(); return self._send(200, {"ok": True})
            if path == "/api/topics":
                # A topic with no saved turn is a leftover of a stopped first question,
                # and listing it opens an empty conversation. The exception is a topic
                # whose only chat was just deleted: it stays listed inside the undo
                # window so the deletion is visible and reversible, then drops out.
                return self._send(200, [dict(t,summary="") if permissions.restricted(cfg) else t for t in store.topics(o) if t.get("turns") or t.get("recoverable")])
            if path == "/api/topic-turns":
                return self._send(200, turn_scopes(o, store.topic_turns(o, qs.get("topic", ""))))
            if path == "/api/rename-topic":
                store.rename_topic(o, b.get("topic"), b.get("title")); return self._send(200, {"ok": True})
            if path == "/api/bibtex":
                t = permissions.view(cfg,o,store.turn(o, qs.get("turn", "")))
                return self._send(200, bibtex(t["evidence"]).encode(), "text/plain; charset=utf-8",
                                  {"Content-Disposition": 'attachment; filename="references.bib"'})
            if path == "/api/answer-markdown":
                t=permissions.view(cfg,o,store.turn(o,qs.get('turn','')))
                return self._send(200,answer_markdown(effective_app(),t,cfg["sources"]).encode(),'text/markdown; charset=utf-8',{'Content-Disposition':'attachment; filename="answer.md"'})
            if path == "/api/pdf":
                t = permissions.view(cfg,o,store.turn(o, qs.get("turn", "")))
                # Without the documents extra there is nothing to render and no amount of
                # retrying helps, so say what to install and offer the Markdown export. A
                # bare 500 "Server error" told the reader nothing. The exception type from
                # pdf_bytes stays RuntimeError: a wheel that cannot export a PDF is an
                # environment failure, and callers (tests/test_answer_export.py) rely on it.
                if exports.FPDF is None:
                    raise ValueError(exports.PDF_MISSING_EXTRA)
                return self._send(200, pdf_bytes(effective_app()["title"], t,themestore.value.get("light",{}).get("brand",cfg["app"]["accent"]),effective_app()["tagline"],cfg["sources"]), "application/pdf",
                                  {"Content-Disposition": 'attachment; filename="%s.pdf"' % (re.sub(r"[^A-Za-z0-9]+","-",t.get("question","answer")).strip("-")[:60] or "answer")})
            return self._send(404, {"error": "Not found"})

        def _error_page(self, code):
            """Branded HTML error page for browsers; JSON for everything else."""
            if "text/html" not in (self.headers.get("Accept") or ""):
                return self._send(code, {"error": ERR_PAGES.get(code, ERR_PAGES[500])[0]})
            self._send(code, error_page_html(code).encode(), "text/html; charset=utf-8")

        def _static(self, path):
            name = "index.html" if path in ("/", "") else path.lstrip("/")
            if name in ("gallery.html", "error.html"):
                # Template-only files: rendered by the gallery/error handlers, never served raw.
                self.send_response(301)
                self.send_header("Location", "/" if path.lstrip("/") == name else path[: -len(name)] or "/")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                return
            full = os.path.normpath(os.path.join(WEB, name))
            if not full.startswith(WEB + os.sep) or not os.path.isfile(full):
                from .story_media import missing_story_url
                stream_url = missing_story_url(name, WEB, self.headers.get("Host", ""))
                if stream_url:
                    return self._send(302, b"", "text/plain", extra={"Location": stream_url, "Cache-Control": "no-cache"})
                return self._error_page(404)
            ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
            # Media probes and seeking (including Safari) require real byte ranges.
            if ctype.startswith(("video/", "audio/")):
                size = os.path.getsize(full)
                requested = self.headers.get("Range", "")
                start, end, status = 0, size - 1, 200
                if requested:
                    match = re.fullmatch(r"bytes=(\d*)-(\d*)", requested.strip())
                    if match and any(match.groups()):
                        left, right = match.groups()
                        if left:
                            start = int(left)
                            end = min(int(right), size - 1) if right else size - 1
                        else:
                            start = max(0, size - int(right))
                        if start >= size or end < start or (not left and int(right) == 0):
                            return self._send(416, b"", ctype, extra={"Content-Range": "bytes */%d" % size, "Accept-Ranges": "bytes"})
                        status = 206
                extra = {"Accept-Ranges": "bytes"}
                if status == 206:
                    extra["Content-Range"] = "bytes %d-%d/%d" % (start, end, size)
                with open(full, "rb") as handle:
                    handle.seek(start)
                    return self._send(status, handle.read(end - start + 1), ctype, extra=extra)
            with open(full, "rb") as handle:
                data = handle.read()
            if name == "index.html":
                a = cfg["app"]
                data = data.decode().replace("{{APP_ID}}", _esc(a["id"])).replace("{{THEME_JSON}}", json.dumps(themestore.value).replace("<", "\\u003c")).replace("{{TITLE}}", _esc(a["title"])).replace("{{ACCENT}}", _esc(a["accent"])).replace("{{ACCENT2}}", _esc(a.get("accent2", "#d7ef72"))).replace("{{THEME}}", _esc(a["theme"])).encode()
            if name == "index.html" and LOCKED:
                data = re.sub(rb'<a[^>]*href="/settings.html"[^>]*>Configuration</a>', b"", data)
                data = re.sub(rb'<a[^>]*href="/build.html"[^>]*>Build</a>', b"", data)
            extra = None
            # SameSite=Lax, not Strict: this cookie is the visitor's identity, and
            # Strict is withheld on a top-level navigation that starts on another
            # site (a link in an email, a dashboard, a chat), so the next page load
            # arrives cookieless and mints a new visitor, orphaning that browser's
            # chats. Lax still keeps the cookie off cross-site subrequests and
            # cross-site POSTs, which is where the CSRF risk actually lives.
            if ctype.startswith("text/html") and cfg["auth"]["mode"] == "none" and cfg.get("server", {}).get("public") and not re.fullmatch(r"[0-9a-f]{32}", self._cookie_named("cc_visitor") or ""):
                extra = {"Set-Cookie": "cc_visitor=%s; Path=/; HttpOnly; SameSite=Lax; Max-Age=%d" % (uuid.uuid4().hex, 365 * 86400)}
            self._send(200, data, ctype + ("; charset=utf-8" if ctype.startswith("text") or "javascript" in ctype else ""), extra=extra)

        def _guard(self, method):
            try:
                self._guard_connected(method)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                self.close_connection = True

        def _guard_connected(self, method):
            try:
                self._route(method)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                self.close_connection = True
            except OtherSession as e:
                if "text/html" in (self.headers.get("Accept") or ""):
                    return self._error_page(403)
                self._send(403, {"error": str(e), "code": "other-session"})
            except PermissionError as e:
                code = 401 if "Sign in" in str(e) else 404
                if "text/html" in (self.headers.get("Accept") or ""):
                    return self._error_page(code)
                self._send(code, {"error": str(e)})
            except OverflowError:
                self._send(413, {"error": "That file is too large. The limit is 8 MB for a PDF."})
            except (ValueError, KeyError, json.JSONDecodeError) as e:
                self._send(400, {"error": str(e) or "Bad request"})
            except (TypeError, AttributeError):
                self._send(400, {"error": "That request had the wrong shape. Check the values and try again."})
            except BudgetError as e:
                self._send(429, {"error": str(e)})
            except providers.ProviderError as e:
                self._send(502, {"error": str(e)})
            except Exception:
                self._send(500, {"error": "Server error"})

        def do_GET(self): self._guard("GET")
        def do_HEAD(self): self._guard("GET")  # GET headers, no body (see _send)
        def do_POST(self): self._guard("POST")
    return H




def error_page_html(code, key=None):
    title, msg, art = ERR_PAGES.get(key or code, ERR_PAGES[500])
    page = open(os.path.join(WEB, "error.html"), encoding="utf-8").read()
    for k, v in (("{{CODE}}", str(code)), ("{{TITLE}}", title), ("{{MSG}}", msg), ("{{ART}}", art)):
        page = page.replace(k, v)
    return page


# The base shim runs before every other script on apps served under an endpoint prefix.
# It rewrites absolute same-site requests (fetch, XHR, EventSource, sendBeacon) so the
# shared frontend works unchanged under /<slug>/.
BASE_SHIM = """<script>window.CC_APP_BASE=%s;(function(){var b=window.CC_APP_BASE;if(!b)return;var fix=function(u){return (typeof u==="string"&&u.charAt(0)==="/"&&u.indexOf(b+"/")!==0&&u!==b)?b+u:u};
var of=window.fetch;if(of)window.fetch=function(u,o){return of.call(this,fix(typeof u==="string"?u:u),o)};
var oo=XMLHttpRequest.prototype.open;XMLHttpRequest.prototype.open=function(m,u){var a=[].slice.call(arguments);a[1]=fix(u);return oo.apply(this,a)};
var OE=window.EventSource;if(OE){var W=function(u,c){return new OE(fix(u),c)};W.prototype=OE.prototype;window.EventSource=W}
var sb=navigator.sendBeacon?navigator.sendBeacon.bind(navigator):null;if(sb)navigator.sendBeacon=function(u,d){return sb(fix(u),d)};})();</script>"""


def _rewrite_app_html(data, base):
    """Point a page's absolute links and asset URLs at its /<slug>/ endpoint and add the base shim."""
    text = data.decode("utf-8")
    text = text.replace('href="/', 'href="' + base + '/').replace('src="/', 'src="' + base + '/').replace('action="/', 'action="' + base + '/')
    nav = '<nav class="common-nav"'
    i = text.find(nav)
    if i >= 0:
        j = text.find(">", i)
        if j > i:
            text = text[:j + 1] + '<a href="/">Gallery</a>' + text[j + 1:]
    shim = BASE_SHIM % (json.dumps(base),)
    for anchor in ("<script", "<link", "<title"):
        i = text.find(anchor)
        if i > 0:
            return (text[:i] + shim + text[i:]).encode("utf-8")
    return (shim + text).encode("utf-8")


REDIRECT_PROBE_TIMEOUT = 5.0
REDIRECT_PROBE_TTL = 30.0
_REDIRECT_STATE = {}  # url -> (checked_at, reachable)


def _redirect_probe(url, timeout=REDIRECT_PROBE_TIMEOUT):
    """True when the external app answers at all, even with an HTTP error."""
    import urllib.error
    import urllib.request
    try:
        request = urllib.request.Request(url, method="GET", headers={"User-Agent": "ChatifyGallery/1"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return True
    except urllib.error.HTTPError:
        return True
    except Exception:
        return False


def _redirect_probe_cached(url, timeout=REDIRECT_PROBE_TIMEOUT, ttl=REDIRECT_PROBE_TTL):
    if os.environ.get("CHATIFY_REDIRECT_PROBE", "").lower() in ("off", "0", "false"):
        return True  # tests and offline runs keep the plain redirect
    now = time.monotonic()
    hit = _REDIRECT_STATE.get(url)
    if hit and now - hit[0] < ttl:
        return hit[1]
    ok = _redirect_probe(url, timeout=timeout)
    _REDIRECT_STATE[url] = (now, ok)
    return ok


def _unavailable_page(title, slug, url):
    """Shown instead of a redirect when the external app does not answer."""
    safe_title = (title or slug).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    safe_url = url.replace('"', "%22")
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<title>" + safe_title + " is unavailable - Chatify</title>"
            "<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#f6f2e8;color:#342e2b;"
            "font:16px/1.6 system-ui,sans-serif;padding:24px}"
            "main{max-width:34rem}h1{font:600 30px/1.2 Georgia,serif;margin:0 0 12px}"
            "p{margin:0 0 12px;color:#5a4f48}a{color:#8a3a1f}"
            "nav{display:flex;flex-wrap:wrap;gap:16px;margin-top:20px}"
            "a.go{display:inline-block;padding:10px 18px;border-radius:10px;background:#173f35;color:#fff;text-decoration:none}"
            "small{display:block;margin-top:18px;color:#7a6c63}</style></head><body><main>"
            "<h1>" + safe_title + " is not answering right now</h1>"
            "<p>We checked just now and the app behind this link did not respond within a few seconds. "
            "It may be starting up, or it may be down. This gallery entry itself has not changed.</p>"
            "<p>The other apps in the gallery are unaffected.</p>"
            "<nav><a class=\"go\" href=\"/" + slug + "\">Check again</a>"
            "<a href=\"" + safe_url + "\">Open it directly</a>"
            "<a href=\"/\">Back to the gallery</a></nav>"
            "<small>Checked less than a minute ago.</small>"
            "</main></body></html>").encode("utf-8")


def serve_gallery(path, host=None, port=None):
    """Host several apps on one server: / is the gallery, /<slug>/ is each app.

    Every member app runs on its own internal loopback server; the dispatcher proxies
    by first path segment, rewriting HTML so the shared frontend works under the prefix.
    """
    import http.client, threading
    from . import gallery as gallerymod
    from . import nerdload as nerdloadmod
    g = gallerymod.load(path)
    children = {}
    # Loaded Nerds register here (slug -> {"port", "owner"}) so the dispatcher
    # proxies them at same-origin /<slug>/ and gates them to their creator.
    nerdloadmod.GALLERY_CHILDREN = children
    nerdloadmod.GALLERY_REGISTER = {"url": "http://127.0.0.1:%d/__cc_nerds" % (port or 8080), "token": os.urandom(16).hex()}
    redirects = {}
    cards = []
    for app in g["apps"]:
        if app.get("url"):
            redirects[app["slug"]] = app["url"]
            cards.append({"slug": app["slug"], "url": app["url"], "open": "/" + app["slug"], "title": app["title"], "tagline": app.get("tagline", ""), "accent": app.get("accent") or "#173f35", "icon": app.get("icon") or "spark", "tags": app.get("tags") or [], "featured": bool(app.get("featured"))})
            continue
        cfg = app["cfg"]
        cfg["_shared_gallery_builtin"] = True
        store = Store(os.path.join(cfg["_dir"], cfg["storage"]["path"]) if not os.path.isabs(cfg["storage"]["path"]) else cfg["storage"]["path"])
        engine = Engine(cfg, store)
        engine.prompts = promptmod.PromptStore(os.path.dirname(os.path.abspath(store.path)) if store.path != ":memory:" else "", cfg.get("pipeline_prompts"))
        srv = LocalHTTPServer(("127.0.0.1", 0), make_handler(cfg, engine))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        children[app["slug"]] = srv.server_port
        a = cfg["app"]
        cards.append({"slug": app["slug"], "title": app.get("title") or a["title"], "tagline": app.get("tagline") if app.get("tagline") is not None else a.get("tagline", ""), "accent": app.get("accent") or a.get("accent", "#173f35"), "icon": app.get("icon") or "spark", "tags": app.get("tags") or [], "featured": bool(app.get("featured"))})
    secrets.STORE = secrets.SecretStore("/tmp")
    host = host or "127.0.0.1"
    port = port or 8080

    class GalleryDispatch(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype="application/json", extra=None):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store" if ctype == "application/json" else "no-cache")
            for k, v in SECURITY_HEADERS.items():
                self.send_header(k, v)
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def _gallery_page(self):
            page = open(os.path.join(WEB, "gallery.html"), encoding="utf-8").read()
            featured = next((c for c in cards if c.get("featured")), None)
            others = [c for c in cards if c is not featured]
            cards_html = "".join(
                '<div class="g-card-wrap"><a class="g-card" href="%s" aria-label="Open %s" style="--card-accent:%s"><span class="g-top"><span class="g-ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">%s</svg></span><span class="g-arrow" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14m-6-6 6 6-6 6"/></svg></span></span><span class="g-name">%s</span><span class="g-tag">%s</span><span class="g-tags">%s</span><span class="g-open">Open %s \u2192</span></a>%s</div>'
                % (_esc(c.get("open") or c.get("url") or ("/" + c["slug"] + "/")), _esc(c["title"]), _esc(c["accent"]), gallerymod.ICONS.get(c["icon"]) or gallerymod.ICONS["spark"], _esc(c["title"]), _esc(c["tagline"]), "".join("<i>%s</i>" % _esc(t) for t in c["tags"]), _esc(c["title"]),
                   "" if c.get("url") else '<a class="g-starter" href="%s" aria-label="%s">Use as a starting point</a>' % (
                       _esc("/" + c["slug"] + "/build.html?" + urlencode({"inspiration": c["title"], "purpose": c["tagline"]})),
                       _esc("Use " + c["title"] + " as a starting point")))
                for c in others)
            featured_html = ""
            if featured:
                f_title = featured.get("title") or featured["cfg"]["app"]["title"]
                f_tagline = featured.get("tagline") or featured["cfg"]["app"].get("tagline") or ""
                f_cta = featured.get("open") or featured.get("url") or ("/" + featured["slug"] + "/")
                f_sub = ""
                f_label = "Build with AI" if featured.get("url") else "Open public chat"
                f_eyebrow = "Build your own" if featured.get("url") else "Public demo"
                f_note = "One YAML file plus your sources - every app below was built this way." if featured.get("url") else "Try this shared app. Its own configuration is read-only - build your own app to change sources, prompts or design."
                featured_html = ('<section class="g-feature"><div class="g-f-copy"><span class="g-f-eyebrow">%s</span><span class="g-f-name">%s</span><span class="g-f-tag">%s</span><span class="g-f-note">%s</span></div><div class="g-f-actions"><a class="g-f-cta" href="%s">%s</a>%s</div></section>'
                    % (_esc(f_eyebrow), _esc(f_title), _esc(f_tagline), _esc(f_note), _esc(f_cta), _esc(f_label), f_sub))
            page = page.replace("{{FEATURED}}", featured_html).replace("{{CARDS}}", cards_html).replace("{{TITLE}}", _esc(g["title"])).replace("{{TAGLINE}}", _esc(g["tagline"])).replace("{{COUNT}}", str(len(others)))
            # Mint the visitor identity here, on the landing page, so opening
            # several apps/tabs at once cannot mint competing identities
            # whose last Set-Cookie orphans chats created under an earlier one.
            # SameSite=Lax, matching the app page: Strict is withheld on a
            # top-level navigation that starts on another site.
            cookie = ""
            for part in self.headers.get("Cookie", "").split(";"):
                k, _, v = part.strip().partition("=")
                if k == "cc_visitor":
                    cookie = v
            extra = None
            if not re.fullmatch(r"[0-9a-f]{32}", cookie or ""):
                extra = {"Set-Cookie": "cc_visitor=%s; Path=/; HttpOnly; SameSite=Lax; Max-Age=%d" % (uuid.uuid4().hex, 365 * 86400)}
            self._send(200, page.encode(), "text/html; charset=utf-8", extra=extra)

        def _proxy(self, slug):
            base = "/" + slug
            rest = self.path[len(base):] or "/"
            entry = children[slug]
            if isinstance(entry, dict):
                want = entry.get("owner") or ""
                if want.startswith("visitor:"):
                    cookie = ""
                    for part in self.headers.get("Cookie", "").split(";"):
                        k, _, v = part.strip().partition("=")
                        if k == "cc_visitor":
                            cookie = v
                    if not re.fullmatch(r"[0-9a-f]{32}", cookie or "") or "visitor:" + cookie != want:
                        return self._send(403, error_page_html(403, key="workspace").encode(), "text/html; charset=utf-8")
                port = entry["port"]
            else:
                port = entry
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else None
            headers = {}
            for k, v in self.headers.items():
                lk = k.lower()
                if lk in ("host", "connection", "content-length", "accept-encoding", "keep-alive", "transfer-encoding"):
                    continue
                headers[k] = v
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=120)
            try:
                conn.request(self.command, rest, body=body, headers=headers)
                resp = conn.getresponse()
            except OSError:
                conn.close()
                return self._send(503, error_page_html(503).encode(), "text/html; charset=utf-8")
            ctype = resp.getheader("Content-Type") or ""
            passthrough = {k: v for k, v in resp.getheaders() if k.lower() in ("set-cookie", "cache-control", "content-disposition", "accept-ranges", "content-range")}
            if self.command == "GET" and ctype.startswith("text/html"):
                data = resp.read()
                conn.close()
                loc = resp.getheader("Location")
                if loc and loc.startswith("/"):
                    passthrough["Location"] = loc if resp.getheader("X-CC-Workspace-Default")=="1" else base + loc
                return self._send(resp.status, _rewrite_app_html(data, base), ctype, passthrough)
            # Preserve media framing through mounted routes; keep chat streams streaming.
            if ctype.startswith(("video/", "audio/")) and resp.getheader("Content-Length"):
                passthrough["Content-Length"] = resp.getheader("Content-Length")
            # stream everything else so chat answers still arrive token by token
            self.send_response(resp.status)
            self.send_header("Content-Type", ctype or "application/octet-stream")
            for k, v in SECURITY_HEADERS.items():
                self.send_header(k, v)
            for k, v in passthrough.items():
                self.send_header(k, v)
            loc = resp.getheader("Location")
            if loc and loc.startswith("/"):
                self.send_header("Location", loc if resp.getheader("X-CC-Workspace-Default")=="1" else base + loc)
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            try:
                while True:
                    chunk = resp.read1(65536)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                conn.close()

        def _dispatch(self):
            raw = urlparse(self.path).path
            if raw == "/__cc_nerds" and self.command == "POST":
                # Loopback is the real TCP peer, never a header: Render's proxy and
                # any outside client fail this check even with spoofed forwarding
                # headers. The token is per-parent (HMAC of the master secret with
                # the parent slug), so a workspace registers descendants only under
                # itself; the owner is inherited server-side from the parent entry.
                import hmac as _hmac
                if self.client_address[0] not in ("127.0.0.1", "::1"):
                    return self._send(403, {"error": "Not allowed"})
                try:
                    body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                except (ValueError, OSError):
                    return self._send(400, {"error": "Bad request"})
                parent = str(body.get("parent") or "")
                pentry = children.get(parent)
                want = _hmac.new(nerdloadmod.GALLERY_REGISTER["token"].encode(), parent.encode(), "sha256").hexdigest()
                if not isinstance(pentry, dict) or not _hmac.compare_digest(str(self.headers.get("X-CC-Token") or ""), want):
                    return self._send(403, {"error": "Not allowed"})
                slug = str(body.get("slug") or "")
                if not re.fullmatch(r"nerd-[A-Za-z0-9_-]{4,40}", slug):
                    return self._send(400, {"error": "Bad workspace slug"})
                if body.get("unregister"):
                    target = children.get(slug)
                    if isinstance(target, dict) and target.get("parent") == parent:
                        children.pop(slug, None)
                    return self._send(200, {"ok": True})
                if slug in children:
                    return self._send(409, {"error": "Workspace slug already registered"})
                depth = int(pentry.get("depth") or 1) + 1
                if depth > 2:
                    return self._send(400, {"error": "Workspaces on this demo server cannot launch further workspaces of their own. Make your changes in the main demo app and use it there."})
                try:
                    cport = int(body.get("port"))
                except (TypeError, ValueError):
                    return self._send(400, {"error": "Bad port"})
                if not 1024 <= cport <= 65535:
                    return self._send(400, {"error": "Bad port"})
                cap = nerdloadmod._global_cap()
                if sum(1 for v in children.values() if isinstance(v, dict)) >= cap:
                    return self._send(400, {"error": "This demo server is at its workspace limit (%d). Stop a running workspace before loading more." % cap})
                children[slug] = {"port": cport, "owner": pentry.get("owner") or "", "parent": parent, "depth": depth}
                return self._send(200, {"ok": True})
            seg = raw.lstrip("/").split("/", 1)[0].lower() if raw != "/" else ""
            if seg and seg in children:
                return self._proxy(seg)
            if re.fullmatch(r'nerd-[a-z0-9_-]{4,40}',seg) and seg not in redirects:
                return self._send(410,error_page_html(410).encode(),"text/html; charset=utf-8",extra={"Cache-Control":"no-store"})
            if seg and seg in redirects:
                target = redirects[seg]
                if _redirect_probe_cached(target):
                    return self._send(302, b"", "text/plain", extra={"Location": target})
                card = next((c for c in cards if c["slug"] == seg), {})
                return self._send(503, _unavailable_page(card.get("title"), seg, target), "text/html; charset=utf-8",
                                  extra={"Retry-After": "60", "Cache-Control": "no-store"})
            if raw in ("/", "/gallery.html", "/index.html"):
                return self._gallery_page()
            if raw == "/api/health":
                return self._send(200, {"ok": True, "gallery": True, "apps": sorted(children), "redirects": sorted(redirects)})
            if raw == "/api/apps":
                return self._send(200, {"apps": cards})
            name = raw.lstrip("/")
            full = os.path.normpath(os.path.join(WEB, name))
            from .story_media import missing_story_url
            stream_url = missing_story_url(name, WEB, self.headers.get("Host", ""))
            if stream_url:
                return self._send(302, b"", "text/plain", extra={"Location": stream_url, "Cache-Control": "no-cache"})
            if name and full.startswith(WEB + os.sep) and os.path.isfile(full) and not name.endswith(".html"):
                ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
                # Media probes and seeking (including Safari) require real byte ranges.
                if ctype.startswith(("video/", "audio/")):
                    size = os.path.getsize(full)
                    requested = self.headers.get("Range", "")
                    start, end, status = 0, size - 1, 200
                    if requested:
                        match = re.fullmatch(r"bytes=(\d*)-(\d*)", requested.strip())
                        if match and any(match.groups()):
                            left, right = match.groups()
                            if left:
                                start = int(left)
                                end = min(int(right), size - 1) if right else size - 1
                            else:
                                start = max(0, size - int(right))
                            if start >= size or end < start or (not left and int(right) == 0):
                                return self._send(416, b"", ctype, extra={"Content-Range": "bytes */%d" % size, "Accept-Ranges": "bytes"})
                            status = 206
                    extra = {"Accept-Ranges": "bytes"}
                    if status == 206:
                        extra["Content-Range"] = "bytes %d-%d/%d" % (start, end, size)
                    with open(full, "rb") as handle:
                        handle.seek(start)
                        return self._send(status, handle.read(end - start + 1), ctype, extra=extra)
                with open(full, "rb") as handle:
                    return self._send(200, handle.read(), ctype + ("; charset=utf-8" if ctype.startswith("text") or "javascript" in ctype else ""))
            if "text/html" in (self.headers.get("Accept") or ""):
                return self._send(404, error_page_html(404).encode(), "text/html; charset=utf-8")
            return self._send(404, {"error": "Not found"})

        do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = _dispatch

    srv = LocalHTTPServer((host, port), GalleryDispatch)
    print("Gallery running at http://%s:%d  (%d apps: %s)" % (host, port, len(children), ", ".join(sorted(children))))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


_DOC = '<path d="M42 24h46l20 20v82H42z"/><path d="M88 24v22h20"/><path d="M54 62h40M54 76h40M54 90h26" opacity=".55"/>'
REGENERATE_WINDOW = 60.0
_REGENERATE = {}
_REGENERATE_LOCK = threading.Lock()


def _regenerate_once(key, build):
    """Return the variant for key, building it at most once per window.

    A request that arrives while the same variant is being written waits for that
    write and returns its result. A repeat inside REGENERATE_WINDOW returns the
    stored result. Different keys are independent.
    """
    with _REGENERATE_LOCK:
        entry = _REGENERATE.get(key)
        if entry is not None and not entry["done"].is_set():
            mine = False
        elif entry is not None and entry.get("error") is None and time.time() - entry["at"] < REGENERATE_WINDOW:
            return entry["result"]
        else:
            entry = {"done": threading.Event(), "result": None, "error": None, "at": time.time()}
            _REGENERATE[key] = entry
            mine = True
    if not mine:
        entry["done"].wait(timeout=180)
        if entry["result"] is None:
            raise ValueError(entry.get("error") or "That variant is still being written. Try again in a moment.")
        return entry["result"]
    try:
        entry["result"] = build()
        entry["at"] = time.time()
        return entry["result"]
    except Exception as exc:
        # A failed variant is not a cached result: the next click retries
        # instead of returning None for the rest of the window.
        entry["error"] = str(exc) or "That variant could not be written. Try again."
        with _REGENERATE_LOCK:
            if _REGENERATE.get(key) is entry:
                del _REGENERATE[key]
        raise
    finally:
        entry["done"].set()


ERR_PAGES = {
    410: ("Workspace expired", "This workspace stopped or the server restarted. Go back to the original builder to restart from the saved draft, if it is still available.", '<path d="M75 26a49 49 0 1 1-44 28M20 29l10 26 26-10M75 47v30l19 12"/>'),
    401: ("Sign in needed", "This app asks visitors to sign in first. Sign in, then try again.", '<rect x="52" y="68" width="46" height="38" rx="8"/><path d="M62 68V56a13 13 0 0 1 26 0v12"/><circle cx="75" cy="86" r="4.5"/>'),
    403: ("Not allowed here", "You are signed in, but this page or action is not available to your account.", '<path d="M75 28l36 13v27c0 25-16 42-36 51-20-9-36-26-36-51V41z"/><path d="M60 60l30 32"/>'),
    404: ("Page not found", "That page does not exist. It may have moved, or the link has a typo in it.", _DOC + '<circle cx="96" cy="100" r="18" fill="var(--bg)"/><path d="m109 113 16 16"/>'),
    413: ("That file is too big", "The upload is larger than the limit. PDFs can be up to 8 MB and pasted text up to 150,000 characters.", _DOC + '<path d="M75 138v-30m-12 12 12-12 12 12" stroke-width="4"/>'),
    429: ("Slow down a little", "Too many requests in a short time. Wait a moment, then try again.", '<circle cx="75" cy="78" r="42"/><path d="M75 54v24l16 10"/>'),
    500: ("Something went wrong", "The server hit an unexpected problem. Nothing was lost. Try again in a moment.", _DOC + '<path d="M75 58v26M75 98v2" stroke-width="5"/>'),
    "workspace": ("Private workspace", "This workspace belongs to the browser session that started it. Open it from that same browser. If its cookies were cleared, the workspace can no longer tell it is you - start a new workspace from the gallery.", '<path d="M75 28l36 13v27c0 25-16 42-36 51-20-9-36-26-36-51V41z"/><path d="M60 60l30 32"/>'),
    503: ("Waking up", "The app is busy or restarting. Give it a few seconds, then try again.", '<path d="M55 30h40M55 120h40"/><path d="M60 30c0 32 30 34 30 45s-30 13-30 45M90 30c0 32-30 34-30 45s30 13 30 45"/>'),
}


# Config lock: CHATIFY_CONFIG=off serves the chat only. No settings page, no config or key endpoints.
LOCKED = (os.environ.get("CHATIFY_CONFIG") or os.environ.get("CUSTOMCHAT_CONFIG", "")).strip().lower() in ("off", "0", "false", "locked", "disabled")
LOCKED_PAGES = {"/settings.html", "/appbuilder.js", "/settings.js", "/settings.css", "/panels.js", "/pipeline.js", "/codeeditor.js", "/codeeditor.LICENSE.txt", "/workspace.js", "/splitters.js", "/sourcekeys.js"}
LOCKED_API = ("/api/source-credentials","/api/budget", "/api/docs-freshness", "/api/app-export", "/api/app-export-check", "/api/settings", "/api/provider", "/api/hardware", "/api/prompts", "/api/codegen", "/api/websearch", "/api/catalog", "/api/ollama", "/api/states", "/api/nerds", "/api/workspace")


def _esc(s):
    return re.sub(r"[<>\"'&]", lambda m: "&#%d;" % ord(m.group()), str(s))


class LocalHTTPServer(ThreadingHTTPServer):
    def server_bind(self):
        # HTTPServer's reverse-DNS lookup is unused here and can stall on macOS.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def serve(path, host=None, port=None):
    from . import gallery
    if gallery.is_gallery(path):
        return serve_gallery(path, host, port)
    cfg = schema.load(path)
    cfg["_path"] = os.path.abspath(path)
    store = Store(os.path.join(cfg["_dir"], cfg["storage"]["path"]) if not os.path.isabs(cfg["storage"]["path"]) else cfg["storage"]["path"])
    secrets.STORE = secrets.SecretStore(os.path.dirname(os.path.abspath(store.path)) if store.path != ":memory:" else "/tmp")
    engine = Engine(cfg, store)
    try:
        wf = os.path.join(os.path.dirname(os.path.abspath(store.path)), "websource.json")
        if store.path != ":memory:" and os.path.exists(wf):
            ws = json.load(open(wf))
            pl = [x for x in (ws.get("providers") or [ws.get("provider")]) if x in websearch.PROVIDERS]
            engine.set_web(bool(ws.get("on")), pl)
    except (OSError, ValueError):
        pass
    try:
        cf = os.path.join(os.path.dirname(os.path.abspath(store.path)), "catalog.json")
        if store.path != ":memory:" and os.path.exists(cf):
            engine.set_catalog(json.load(open(cf)).get("types"))
    except (OSError, ValueError, AttributeError):
        pass
    engine.prompts = promptmod.PromptStore(os.path.dirname(os.path.abspath(store.path)) if store.path != ":memory:" else "",cfg.get("pipeline_prompts"))
    host, port = host or cfg["server"]["host"], port or cfg["server"]["port"]
    srv = LocalHTTPServer((host, port), make_handler(cfg, engine))
    print("%s running at http://%s:%d  (provider: %s)" % (cfg["app"]["title"], host, port, cfg["provider"]["type"]))
    import signal, threading
    if threading.current_thread() is threading.main_thread():
        signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        engine.nerd_loader.close()
        srv.server_close()
