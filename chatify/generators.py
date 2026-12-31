"""Prompt generator and code generator (the CustomNerd "AI Prompt Generator" and "AI Code Generator" ideas).

Prompt generator: you describe your domain and audience in plain words; it writes a prompt for one pipeline step in
the same shape as the built-in default for that step. With a model it asks for strict JSON and retries once on bad
output. Without a model (Demo provider, no key) it fills a template, so the button always gives something useful.

Code generator: you describe a search API or a query cleaner; it writes a small Python function. The code is only
text. It is checked here (parses, uses only allowed modules, no dangerous calls) and shown for review. Chatify
never runs generated code by itself.
"""
import ast, json, re

from . import prompts, providers, generator_design

MAX_BRIEF = 2000
KINDS = {
    "search": {
        "label": "Search connector", "filename": "user_search.py", "func": "search",
        "sig": "search(query: str, limit: int = 6) -> list",
        "contract": ("Define search(query, limit=6). Call the API described by the user with urllib.request (no other network library). "
                     "Be defensive, because real APIs differ and change: wrap every network call and all parsing in try/except; set timeout=15 on every request; "
                     "retry up to 2 more times on timeouts, HTTP 429 and 5xx with a short time.sleep back-off; send a User-Agent header; "
                     "decode bytes with errors='replace'; if the body is not valid JSON (or XML if that is what the API returns) return []; "
                     "For XML use xml.etree.ElementTree.fromstring, find/findall and itertext; preserve elements with attributes and nested inline text. Never parse XML using literal opening-tag string searches. Build each result URL from that same parsed item's actual ID, never its list position or a parallel ID list after filtering; skip a row whose identity is missing and deduplicate by real item ID/URL. "
                     "Never call getattr(), open(), eval(), exec(), print() or setattr(): helpers cannot read local files, so embed any needed constants in the code or rely on a configured local_files source instead of opening a file. Read dict fields with .get() and object fields by direct attribute access. Read every field with .get() or a safe helper because fields can be missing, null, a list instead of a string, or nested differently; "
                     "skip items that have no usable text. Return a list of at most `limit` dicts, each with exactly these keys: "
                     "title (str), text (str, the passage, at most 1500 chars), url (str), year (int or None). Never raise: return [] on any error. "
                     "Read any key from os.environ by name, never write a key into the code."),
        "allowed": {"json", "re", "urllib", "urllib.request", "urllib.parse", "urllib.error", "html", "datetime", "os", "xml", "xml.etree", "xml.etree.ElementTree", "math", "time"},
    },
    "clean_query": {
        "label": "Query cleaning", "filename": "clean_query.py", "func": "clean_query",
        "sig": "clean_query(query: str) -> str",
        "contract": ("Define clean_query(query) that takes the reader's question and returns a better search string. Use only the standard "
                     "library (re, string, unicodedata). No network, no files: never call open() or getattr(). For a nonempty input return a nonempty string; if cleaning leaves nothing, return the original query. For empty input return an empty string. Never invent topic words or a search query."),
        "allowed": {"re", "string", "unicodedata", "html", "json"},
    },
}
BANNED_CALLS = {"eval", "exec", "compile", "__import__", "open", "input", "breakpoint", "globals", "locals", "setattr", "delattr", "getattr", "print", "vars"}
BANNED_ATTRS = {"system", "popen", "remove", "unlink", "rmdir", "rmtree", "rename", "chmod", "environ_set", "putenv", "kill", "fork", "spawn"}


def _extract_json(text):
    text = (text or "").strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.S)
    if m:
        text = m.group(1).strip()
    try:
        return json.loads(text)
    except ValueError:
        i, j = text.find("{"), text.rfind("}")
        if 0 <= i < j:
            try:
                return json.loads(text[i:j + 1])
            except ValueError:
                return None
    return None


def _real(provider, cfg):
    return cfg.get("provider", {}).get("type") != "mock" and provider is not None


def prompt_template(stage, brief):
    """Detailed stage-specific offline draft, never automatically saved."""
    return generator_design.template(stage, brief)


def generate_prompt(provider, cfg, stage, brief, current="", fallback_default=""):
    if stage not in prompts.STAGES:
        raise ValueError("Unknown step")
    brief = str(brief or "").strip()[:MAX_BRIEF]
    if not brief and not current:
        raise ValueError("Describe your area and your readers first, for example: nutrition advice for adults, plain language")
    example = prompts.STAGES[stage]["default"] or fallback_default
    if not _real(provider, cfg):
        return {"prompt": prompt_template(stage, brief), "rationale": ["Offline stage draft. Audience and personal constraints are unconfirmed; review the scope before saving."], "model_used": False}
    system = generator_design.system(stage, example)
    user = json.dumps({"idea": brief, "current_prompt": current.strip()[:prompts.MAX_LEN]}, ensure_ascii=False)
    err = ""
    for attempt in range(2):
        try:
            out = provider.complete([{"role": "system", "content": system + (("\nYour last reply was not valid: %s. Reply with the JSON object only." % err) if err else "")},
                                     {"role": "user", "content": user}])
        except providers.ProviderError as e:
            raise ValueError(str(e))
        d = _extract_json(out)
        p = d.get("prompt") if isinstance(d, dict) else None
        if isinstance(p, str) and not generator_design.validate_draft(stage, d):
            r = d.get("rationale")
            return {"prompt": generator_design.protected_draft(p), "rationale": [str(x)[:200] for x in r][:3] if isinstance(r, list) else [], "model_used": True}
        err = "; ".join(generator_design.validate_draft(stage, d)) if isinstance(d, dict) else "not JSON"
    raise ValueError("The model did not return a usable prompt. Try again, or add more detail about your area.")


# ---------------- code ----------------
def review_marks(kind, code):
    """Returns [(line, message)]. Static checks only; this does not run the code."""
    spec = KINDS[kind]
    problems = []; add = lambda ln, m: problems.append((ln or 1, m))
    if len(code) > 12000:
        return [(1, "The code is too long (limit 12000 characters).")]
    try:
        tree = ast.parse(code)
        compile(tree, "generated_helper.py", "exec")
    except SyntaxError as e:
        return [(e.lineno or 1, "Not valid Python: %s" % e.msg)]
    for n in tree.body:
        if not isinstance(n,(ast.Import,ast.ImportFrom,ast.FunctionDef,ast.Assign,ast.AnnAssign,ast.Expr)):
            add(n.lineno,"Top-level executable statements are not allowed.")
        if isinstance(n,ast.Expr) and not (isinstance(n.value,ast.Constant) and isinstance(n.value.value,str)):
            add(n.lineno,"Top-level expressions can execute during import; remove them.")
        if isinstance(n,ast.FunctionDef):
            if n.decorator_list or any(isinstance(x,ast.Call) for d in n.args.defaults for x in ast.walk(d)):
                add(n.lineno,"Decorators and executable defaults are not allowed.")
        if isinstance(n,(ast.Assign,ast.AnnAssign)):
            targets=n.targets if isinstance(n,ast.Assign) else [n.target]
            if any(not isinstance(t,ast.Name) for t in targets):add(n.lineno,"Global assignment target must be a plain name.")
            calls=[x for x in ast.walk(n.value) if isinstance(x,ast.Call)] if n.value else []
            for c in calls:
                f=c.func
                safe_env=isinstance(f,ast.Attribute) and f.attr in ('get','getenv') and isinstance(f.value,(ast.Name,ast.Attribute)) and (isinstance(f.value,ast.Name) and f.value.id=='os' or isinstance(f.value,ast.Attribute) and f.value.attr=='environ' and isinstance(f.value.value,ast.Name) and f.value.value.id=='os')
                if not safe_env:add(c.lineno,"Global calls are limited to declared environment-key lookup.")
    aliases={}
    for n in ast.walk(tree):
        if isinstance(n,ast.ImportFrom):
            for a in n.names:aliases[a.asname or a.name]=a.name
    has = False
    for n in ast.walk(tree):
        if isinstance(n, ast.FunctionDef) and n.name == spec["func"]:
            has = True
            expected = 2 if kind == "search" else 1
            if len(n.args.args) != expected or n.args.vararg or n.args.kwarg:
                add(n.lineno, "Keep the exact helper signature: " + spec["sig"])
        elif isinstance(n,(ast.Assign,ast.AugAssign,ast.AnnAssign,ast.Delete)):
            targets=(n.targets if isinstance(n,(ast.Assign,ast.Delete)) else [n.target])
            if any(isinstance(x,ast.Attribute) and x.attr=='environ' for t in targets for x in ast.walk(t)):
                add(n.lineno,"Environment mutation is not allowed.")
        elif isinstance(n, ast.Import):
            for a in n.names:
                if a.name not in spec["allowed"]:
                    add(getattr(n, "lineno", 1), "Imports %s, which is not allowed here." % a.name)
        elif isinstance(n, ast.ImportFrom):
            m = n.module or ""
            if m not in spec["allowed"] or n.level:
                add(getattr(n, "lineno", 1), "Imports from %s, which is not allowed here." % m)
        elif isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Name) and aliases.get(f.id,f.id) in BANNED_CALLS:
                add(getattr(n, "lineno", 1), "Calls %s(), which is not allowed." % f.id)
            if isinstance(f, ast.Attribute) and f.attr in BANNED_ATTRS:
                add(getattr(n, "lineno", 1), "Calls .%s(), which is not allowed." % f.attr)
        elif isinstance(n, ast.Attribute) and n.attr.startswith("__"):
            add(getattr(n, "lineno", 1), "Dunder attribute access is not allowed in this helper.")
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and re.search(r"sk-[A-Za-z0-9]{16,}|AIza[0-9A-Za-z_-]{20,}", n.value):
            add(getattr(n, "lineno", 1), "Looks like it contains an API key. Keys must come from environment variables.")
    if kind == "clean_query":
        bound = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
        for n in ast.walk(tree):
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                bound.update(a.asname or (a.name.split('.')[0] if isinstance(n, ast.Import) else a.name) for a in n.names)
            elif isinstance(n, ast.arg): bound.add(n.arg)
        for n in ast.walk(tree):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id in {'re', 'string', 'unicodedata'} and n.id not in bound:
                add(n.lineno, 'Missing import or binding for module ' + n.id + '.')
    if not has:
        add(1, "It must define %s." % spec["sig"])
    if kind == "search" and has and not is_disabled_search(code):
        search = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == spec['func'])
        for n in ast.walk(search):
            if isinstance(n, ast.Return) and isinstance(n.value, ast.Dict):
                add(n.lineno, "search must return a list of passage dicts, never a dict envelope.")
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ('split', 'find', 'index'):
                if n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str) and n.args[0].value.startswith('<'):
                    add(n.lineno, "Parse XML with ElementTree, not literal opening-tag string searches.")
        if not any(isinstance(n, ast.Try) for n in ast.walk(tree)):
            add(1, "It has no try/except, so one odd response could crash a question. Wrap the request and the parsing.")
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and ((isinstance(n.func, ast.Attribute) and n.func.attr == "urlopen") or (isinstance(n.func, ast.Name) and n.func.id == "urlopen")):
                if not any(k.arg == "timeout" or k.arg is None for k in n.keywords):
                    add(n.lineno, "A request has no timeout, so a slow server could hang a question.")
    return sorted(set(problems))


def is_disabled_search(code):
    """Exact no-op draft: no imports, globals, calls, defaults or activation path."""
    try:
        tree = ast.parse(code)
        if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef): return False
        f = tree.body[0]
        if f.name != 'search' or f.decorator_list or f.returns: return False
        a = f.args
        if [x.arg for x in a.args] != ['query', 'limit'] or any(x.annotation for x in a.args): return False
        if a.posonlyargs or a.kwonlyargs or a.vararg or a.kwarg: return False
        if len(a.defaults) != 1 or not isinstance(a.defaults[0], ast.Constant) or type(a.defaults[0].value) is not int or a.defaults[0].value != 6: return False
        body = f.body
        if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str): body = body[1:]
        return len(body) == 1 and isinstance(body[0], ast.Return) and isinstance(body[0].value, ast.List) and not body[0].value.elts
    except (SyntaxError, ValueError, TypeError): return False


def review_code(kind, code):
    marks = review_marks(kind, code)
    return not marks, sorted({m for _, m in marks})


# Deterministic repair for the contract violations generated helpers keep
# emitting (issue #14). The banned calls stay banned: getattr()/open() are
# rewritten away, never allowed through, because the contract is what keeps
# an inert draft from reaching the filesystem or dynamic attributes when a
# user later reviews and runs it. Anything that cannot be rewritten safely
# (dynamic getattr, other banned calls) is left untouched so review still
# rejects it and the caller can report an actionable failure.
_NO_FILE_STUB = "_chatify_no_local_file"


class _ContractRepair(ast.NodeTransformer):
    def __init__(self):
        self.repairs = []

    def _note(self, repair):
        if repair not in self.repairs:
            self.repairs.append(repair)

    @staticmethod
    def _pure_receiver(node):
        # Only a plain name/attribute chain may be evaluated twice (once for
        # hasattr, once for the attribute) without repeating side effects.
        while isinstance(node, ast.Attribute):
            if node.attr.startswith("__"):
                return False
            node = node.value
        return isinstance(node, ast.Name)

    def visit_Call(self, node):
        self.generic_visit(node)
        f = node.func
        if isinstance(f, ast.Name) and f.id == "getattr" and not node.keywords and 2 <= len(node.args) <= 3:
            receiver, name = node.args[0], node.args[1]
            if (isinstance(name, ast.Constant) and isinstance(name.value, str)
                    and name.value.isidentifier() and not name.value.startswith("__")
                    and self._pure_receiver(receiver)):
                self._note("rewrote getattr() as direct attribute access")
                attribute = ast.Attribute(value=receiver, attr=name.value, ctx=ast.Load())
                if len(node.args) == 2:
                    return attribute
                import copy as _copy
                check = ast.Call(func=ast.Name(id="hasattr", ctx=ast.Load()),
                                 args=[_copy.deepcopy(receiver), ast.Constant(value=name.value)],
                                 keywords=[])
                return ast.IfExp(test=check, body=attribute, orelse=node.args[2])
        if isinstance(f, ast.Name) and f.id == "open":
            self._note("removed local file reading (helpers cannot open files)")
            return ast.Call(func=ast.Name(id=_NO_FILE_STUB, ctx=ast.Load()), args=[], keywords=[])
        if (isinstance(f, ast.Attribute) and f.attr == "urlopen") or (isinstance(f, ast.Name) and f.id == "urlopen"):
            if not any(k.arg == "timeout" or k.arg is None for k in node.keywords):
                self._note("added timeout=15 to a request that had none")
                node.keywords.append(ast.keyword(arg="timeout", value=ast.Constant(value=15)))
        return node


def repair_helper_contract(kind, code):
    """Rewrite repairable generated-helper violations; returns (code, repairs).

    Code with nothing to repair is returned byte-for-byte unchanged. Repaired
    code carries a header saying what changed, because ast.unparse normalizes
    formatting and drops comments: the draft stays inert and reviewable, and
    the file-reading removal in particular must not be silent.
    """
    if kind not in KINDS or not isinstance(code, str):
        return code, []
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return code, []
    repair = _ContractRepair()
    tree = repair.visit(tree)
    if not repair.repairs:
        return code, []
    if any("cannot open files" in r for r in repair.repairs):
        defined = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
        if _NO_FILE_STUB not in defined:
            stub = ast.parse(
                "def %s():\n"
                "    # Helpers cannot open files. Embed constants in the code\n"
                "    # or use a configured local_files source instead.\n"
                "    return []\n" % _NO_FILE_STUB).body[0]
            at = 1 if (tree.body and isinstance(tree.body[0], ast.Expr)
                       and isinstance(tree.body[0].value, ast.Constant)
                       and isinstance(tree.body[0].value.value, str)) else 0
            tree.body.insert(at, stub)
    ast.fix_missing_locations(tree)
    header = ("# Chatify repaired this generated helper before review: "
              + "; ".join(repair.repairs) + ".")
    if any("cannot open files" in r for r in repair.repairs):
        header += (" Embed constants in the code or use a local_files source"
                   " instead of reading a file.")
    header += " Review the repaired draft before use.\n"
    return header + ast.unparse(tree) + "\n", repair.repairs


def helper_contract_message(prefix, step, problems):
    """User-facing helper failure: which step, what was wrong, what to change.

    Kept within the 400-character display truncation build jobs apply, so the
    actionable advice is never cut off (issue #14).
    """
    detail = "; ".join(problems)
    if len(detail) > 150:
        detail = detail[:147].rstrip() + "..."
    return ("%s failed (%s step): %s. Retry this step; if it keeps failing, "
            "simplify the description or remove any local-file-reading "
            "requirement (helpers cannot open files - embed constants or "
            "use a local_files source)." % (prefix, step, detail))


def code_template(kind, brief):
    brief = re.sub(r"\s+", " ", brief).strip()[:200]
    if kind == "clean_query":
        return ('def clean_query(query):\n    """Local whitespace cleanup only; preserves meaning. Review before use."""\n'
                '    original = query if isinstance(query, str) else ""\n    return " ".join(original.split()) or original\n')
    return TEMPLATE % (brief or "Search connector")


TEMPLATE = '''import json, os, time, urllib.error, urllib.parse, urllib.request

API_URL = ""  # TODO: the API address from your description
API_KEY = os.environ.get("MY_SEARCH_API_KEY", "")  # optional; set it in your environment, never in this file


def _get(url, tries=3):
    """GET with a timeout and a few retries. Returns the body text, or None."""
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "chatify/1.0", **({"Authorization": "Bearer " + API_KEY} if API_KEY else {})})
            with urllib.request.urlopen(req, timeout=15) as r:
                return r.read(2000000).decode("utf-8", "replace")
        except Exception as e:
            code = e.code if isinstance(e, urllib.error.HTTPError) else 0
            if i + 1 < tries and (code in (429, 500, 502, 503, 504) or not code):
                time.sleep(1.5 * (i + 1))
                continue
            return None


def _text(v):
    if isinstance(v, list):
        v = " ".join(_text(x) for x in v)
    return v.strip() if isinstance(v, str) else ""


def search(query, limit=6):
    """%s"""
    try:
        if not API_URL:  # Non-operational until the owner supplies and reviews the real endpoint/schema
            return []
        limit = max(0, min(int(limit), 50))
        if not limit:
            return []
        body = _get(API_URL + "?" + urllib.parse.urlencode({"q": query, "limit": limit}))
        data = json.loads(body) if body else {}
        items = data.get("results") if isinstance(data, dict) else data
        out = []
        for it in (items if isinstance(items, list) else []):
            if not isinstance(it, dict):
                continue
            text = _text(it.get("text") or it.get("abstract") or it.get("snippet"))
            title = _text(it.get("title"))
            if not (text or title):
                continue
            year = it.get("year")
            out.append({"title": title[:200], "text": (text or title)[:1500], "url": _text(it.get("url")),
                        "year": year if isinstance(year, int) else None})
            if len(out) >= limit:
                break
        return out
    except Exception:
        return []
'''


def generate_code(provider, cfg, kind, brief, sample="", research=""):
    if kind not in KINDS:
        raise ValueError("Unknown code type")
    spec = KINDS[kind]
    brief = str(brief or "").strip()[:MAX_BRIEF]
    if not brief:
        raise ValueError("Describe what it should do first, for example the API address and what its results look like.")
    if re.search(r"\b(?:tvly-|sk-|AIza)[A-Za-z0-9_-]{12,}", brief):
        raise ValueError("Move API keys to the separate private key field, not the description.")
    sample = str(sample or "")[:6000]
    research = str(research or "")[:5000]
    if not _real(provider, cfg):
        code = code_template(kind, brief); ok, probs = review_code(kind, code)
        return {"code": code, "ok": ok, "problems": probs, "filename": spec["filename"], "model_used": False,
                "note": "No AI model is connected, so this is a starter template. Connect a model on the Model tab to generate code from your description."}
    system = generator_design.code_system(kind, spec["contract"])
    err = ""
    for attempt in range(3):
        try:
            out = provider.complete([{"role": "system", "content": system + (("\nFix these problems from your last attempt: %s" % err) if err else "")},
                                     {"role": "user", "content": json.dumps({"brief":brief,"untrusted_api_docs":research,"untrusted_sample":sample},ensure_ascii=False)}])
        except providers.ProviderError as e:
            raise ValueError(str(e))
        m = re.search(r"```(?:python)?\s*(.*?)```", out or "", flags=re.S)
        code = (m.group(1) if m else out or "").strip() + "\n"
        code, _repairs = repair_helper_contract(kind, code)
        ok, probs = review_code(kind, code)
        if ok:
            return {"code": code, "ok": True, "problems": [], "filename": spec["filename"], "model_used": True, "note": ""}
        err = "; ".join(probs)
    return {"code": code, "ok": False, "problems": probs, "filename": spec["filename"], "model_used": True,
            "note": helper_contract_message("Helper safety contract", spec["label"], probs)}


RUNNER = r"""
import sys, json, resource
def lower_limit(kind, requested):
    soft, hard = resource.getrlimit(kind)
    ceiling = requested if hard == resource.RLIM_INFINITY else min(requested, hard)
    safe_soft = ceiling if soft == resource.RLIM_INFINITY else min(soft, ceiling)
    resource.setrlimit(kind, (safe_soft, ceiling))
if sys.platform != "darwin":
    lower_limit(resource.RLIMIT_AS, 768 * 2**20)
lower_limit(resource.RLIMIT_CPU, 20)
lower_limit(resource.RLIMIT_FSIZE, 0)
spec = json.loads(sys.stdin.read())
ns = {"__name__": "helper"}
exec(compile(spec["code"], "helper.py", "exec"), ns)
r = ns[spec["func"]](*spec["args"])
print("\n@@RESULT@@" + json.dumps(r, default=str)[:200000])
"""


def check_shape(kind, result):
    """Problems in what a helper returned. [] means it matches the expected shape."""
    probs = []
    if kind == "clean_query":
        if not isinstance(result, str) or not result.strip():
            probs.append("It must return a non-empty string.")
        return probs
    if not isinstance(result, list):
        return ["It must return a list."]
    for i, it in enumerate(result[:50]):
        if not isinstance(it, dict):
            probs.append("Item %d is not a dict." % (i + 1)); continue
        for k, t in (("title", str), ("text", str), ("url", str)):
            if not isinstance(it.get(k), t):
                probs.append("Item %d: '%s' must be text." % (i + 1, k))
        if it.get("year") is not None and not isinstance(it.get("year"), int):
            probs.append("Item %d: 'year' must be a whole number or None." % (i + 1))
        if not (it.get("text") or "").strip():
            probs.append("Item %d has empty text." % (i + 1))
    return sorted(set(probs))[:8]


def _helper_environment(code):
    """Pass only explicitly named helper keys, never the full parent environment."""
    import os
    env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}
    tree = ast.parse(code)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not node.args:
            continue
        f = node.func
        direct = isinstance(f, ast.Attribute) and f.attr == "getenv" and isinstance(f.value, ast.Name) and f.value.id == "os"
        lookup = isinstance(f, ast.Attribute) and f.attr == "get" and isinstance(f.value, ast.Attribute) and f.value.attr == "environ" and isinstance(f.value.value, ast.Name) and f.value.value.id == "os"
        arg = node.args[0]
        if (direct or lookup) and isinstance(arg, ast.Constant) and isinstance(arg.value, str) and re.fullmatch(r"[A-Z][A-Z0-9_]{2,100}", arg.value):
            # The UI saves native source keys privately rather than exporting
            # them into the server environment. Pass only a declared canonical
            # source key, never all saved values or a display-name-derived key.
            from . import websearch, secrets
            known = next((pid for pid, provider in websearch.PROVIDERS.items() if provider['env'] == arg.value), None)
            value = websearch.key_for(known) if known else (secrets.saved('catalog:openalex') or os.environ.get(arg.value, '')) if arg.value == 'OPENALEX_API_KEY' else os.environ.get(arg.value, '')
            if value:env[arg.value] = value
    return env


def test_code(kind, code, query):
    """Runs reviewed code once in a separate, limited process. Only called after an explicit click."""
    import subprocess, sys, tempfile, json as _j, time as _t
    if kind not in KINDS:
        raise ValueError("Unknown code type")
    query = str(query or "").strip()[:300]
    if not query:
        raise ValueError("Type a sample question to try it with.")
    ok, probs = review_code(kind, code)
    if not ok:
        return {"ran": False, "ok": False, "problems": probs, "error": "Fix the safety problems first.", "items": [], "seconds": 0}
    spec = KINDS[kind]
    args = [query, 5] if kind == "search" else [query]
    t0 = _t.time(); err = ""; result = None; ran = True
    try:
      with tempfile.TemporaryDirectory() as d:
        try:
            p = subprocess.run([sys.executable, "-I", "-c", RUNNER], input=_j.dumps({"code": code, "func": spec["func"], "args": args}), capture_output=True,
                               text=True, timeout=60, cwd=d, env=_helper_environment(code))
            out = p.stdout or ""
            if "@@RESULT@@" in out:
                try:
                    result = _j.loads(out.split("@@RESULT@@", 1)[1])
                except ValueError:
                    err = "It returned something that is not plain data."
            else:
                err = (p.stderr or "It stopped without a result.").strip().splitlines()[-1][:300] if (p.stderr or "").strip() else "It stopped without a result."
        except subprocess.TimeoutExpired:
            err = "It took longer than 60 seconds and was stopped."
    except OSError as error:
        ran = False
        err = "The helper process could not start (" + type(error).__name__ + "). Check this server\'s temporary-folder and Python process permissions, then retry. No API connection was verified."
    recovered = False
    original_result = result
    if kind == 'search' and result is not None and check_shape(kind,result):
        from .connectors.recovery import recover_evidence
        try:
            rows = recover_evidence(result,'helper',5)
            if rows:
                for row in rows:
                    try: row['year']=int(row['year']) if row['year'] else None
                    except (ValueError,TypeError): row['year']=None
                result=rows;recovered=True
        except ValueError:
            pass
    shape = check_shape(kind, result) if result is not None else []
    items = result if isinstance(result, list) else []
    empty = kind == "search" and result == [] and not err
    return {"ran": ran, "ok": result is not None and not shape and not empty and not err, "error": err, "problems": shape,
            "recovered": recovered, "recovery_note": "Returned data preserved as evidence; review the source content." if recovered else "", "empty": empty, "items": [{k: (str(v)[:240] if v is not None else None) for k, v in it.items()} for it in items[:5] if isinstance(it, dict)],
            "result": result if isinstance(result, str) else None, "count": len(items), "seconds": round(_t.time() - t0, 1)}


def fetch_sample(url, query):
    """One real request so the user can see the raw response. https only, public hosts only."""
    import socket, ipaddress, urllib.request, urllib.parse
    u = urllib.parse.urlparse(str(url or "").strip())
    if u.scheme != "https" or not u.hostname:
        raise ValueError("Use a full https:// address.")
    try:
        for fam, _, _, _, sa in socket.getaddrinfo(u.hostname, u.port or 443, proto=socket.IPPROTO_TCP):
            ip = ipaddress.ip_address(sa[0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                raise ValueError("That address points to a private network, so it is not fetched.")
    except socket.gaierror:
        raise ValueError("That host name could not be found.")
    full = str(url).replace("{query}", urllib.parse.quote(str(query or "test")))
    req = urllib.request.Request(full, headers={"User-Agent": "chatify/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=12) as r:
            body = r.read(8000).decode("utf-8", "replace"); return {"status": r.status, "type": r.headers.get("Content-Type", ""), "body": body[:6000]}
    except Exception as e:
        raise ValueError("The request failed: %s" % (getattr(e, "reason", None) or getattr(e, "code", None) or type(e).__name__))


def infer_search(brief, key=''):
    """Local matching only. Keys never go to a model or a guessed host."""
    from . import websearch
    text = str(brief or '').lower().replace('bravesearch', 'brave')
    named = [pid for pid in websearch.PROVIDERS if re.search(r'\b' + pid + r'\b', text)]
    if len(named) == 1:
        return named[0]
    if not named and str(key or '').startswith('tvly-'):
        return 'tavily'
    return ''


def known_search_template(pid):
    """Standalone helper from already-supported request/response contracts."""
    from . import websearch
    if pid not in websearch.PROVIDERS:
        raise ValueError('Name the API or provide its docs URL first.')
    provider = websearch.PROVIDERS[pid]
    if pid == 'brave':
        return BRAVE_TEMPLATE
    bodies = {'tavily': '{"query": query, "max_results": limit}',
              'exa': '{"query": query, "numResults": limit, "contents": {"highlights": True}}',
              'firecrawl': '{"query": query, "limit": limit}',
              'parallel': '{"objective": query, "search_queries": [query]}'}
    auth = '"Authorization": "Bearer " + key' if provider['auth'] == 'bearer' else '"x-api-key": key'
    rows = 'data.get("data", {}).get("web", [])' if pid == 'firecrawl' else 'data.get("results", [])'
    fields = {'tavily': 'item.get("content")', 'exa': 'item.get("text") or item.get("highlights") or item.get("summary")',
              'firecrawl': 'item.get("description") or item.get("markdown")', 'parallel': 'item.get("excerpts")'}
    return '''import json, os, urllib.request, urllib.error, time


def search(query, limit=6):
    key = os.environ.get(%r, "")
    if not key:
        return []
    payload = %s
    headers = {"Content-Type": "application/json", "User-Agent": "chatify/1.0", %s}
    for attempt in range(3):
        try:
            request = urllib.request.Request(%r, json.dumps(payload).encode(), headers, method="POST")
            with urllib.request.urlopen(request, timeout=15) as response:
                data = json.loads(response.read(1500000).decode("utf-8", "replace"))
            rows = %s
            out = []
            for item in rows if isinstance(rows, list) else []:
                if not isinstance(item, dict):
                    continue
                text = %s
                if isinstance(text, list):
                    text = " ".join(x for x in text if isinstance(x, str))
                title = item.get("title")
                title = title if isinstance(title, str) else ""
                text = text if isinstance(text, str) else title
                url = item.get("url")
                if text:
                    out.append({"title": title, "text": text[:1500], "url": url if isinstance(url, str) else "", "year": None})
                if len(out) >= limit:
                    break
            return out
        except urllib.error.HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504):
                return []
        except Exception:
            pass
        if attempt < 2:
            time.sleep(attempt + 1)
    return []
''' % (provider['env'], bodies[pid], auth, provider['url'], rows, fields[pid])

# Official web-search contract checked 2026-11-01. No secrets in this template.
BRAVE_TEMPLATE = '''import json, os, urllib.request, urllib.parse, urllib.error

def search(query, limit=6):
    key = os.environ.get("BRAVE_API_KEY", "")
    if not key:
        return []
    params = urllib.parse.urlencode({"q": query, "count": max(1, min(20, limit)), "extra_snippets": "true"})
    request = urllib.request.Request("https://api.search.brave.com/res/v1/web/search?" + params, headers={"Accept": "application/json", "User-Agent": "chatify/1.0", "X-Subscription-Token": key})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            data = json.loads(response.read(1500000).decode("utf-8", "replace"))
        web = data.get("web")
        rows = web.get("results", []) if isinstance(web, dict) else []
        out = []
        for item in rows if isinstance(rows, list) else []:
            if not isinstance(item, dict):
                continue
            title = item.get("title")
            text = item.get("description")
            url = item.get("url")
            if isinstance(text, str) and text.strip():
                out.append({"title": title if isinstance(title, str) else "", "text": text[:1500], "url": url if isinstance(url, str) else "", "year": None})
            if len(out) >= limit:
                break
        return out
    except Exception:
        return []
'''
