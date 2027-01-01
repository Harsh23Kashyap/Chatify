"""The common app schema. One YAML file describes a whole chat application.

Both DietChat (PubMed evidence, accounts, saved conversations) and WirelessChat
(arXiv/IEEE evidence, source filters, pinned chats) are instances of this schema.
"""
import copy, json, os, math, re

DEFAULTS = {
    "schema_version": 1,
    "actions": {"allow": None, "writes": True},
    "agent": {"enabled": False, "max_subquestions": 3},
    "budget": {"daily_questions": 0, "user_daily_questions": 0, "daily_model_calls": 0, "spend_cap_usd": None},
    "app": {
        "id": "my-chat",
        "title": "My Chat",
        "tagline": "Ask questions. Get answers with sources.",
        "accent": "#173f35",
        "accent2": "#d7ef72",
        "footer": "",
        "examples": [],
        "language": "en",
        "theme": "auto",           # auto | light | dark
    },
    "provider": {
        "type": "mock",            # mock | ollama | openai | claude | gemini | openai_compatible
        "model": "",
        "base_url": "",            # ollama default http://localhost:11434
        "api_key_env": "",         # NAME of the env var that holds the key, never the key
        "temperature": 0.2,
        "timeout": 120,
        "max_output_tokens": 4096,   # ceiling, not a target length
        "fallback": None,          # optional second provider block used if the first is unreachable
    },
    "sources": [],                 # list of connector blocks, see docs/SCHEMA.md
    "retrieval": {"top_k": 12, "min_score": 0.0, "query_rewrite": False, "query_expansion": True, "cache_ttl": 0},
    "prompt": {
        "system": "You answer only from the numbered evidence. Cite with [n], placing each number right after the clause it supports, not at the end of the answer. "
                  "If the evidence does not cover the question, put ABSTAIN alone on the first line, then one plain sentence saying the sources do not cover it, with no citations. "
                  "Take one clear stance that matches the evidence and do not add claims the passages do not make: no years, numbers or study details that are not written in a passage, and no remarks about limits (such as small or short) unless a passage states them. "
                  "Refer to the sources as \"the sources\" or \"the studies cited\", never \"the evidence provided\" or \"the passages\". Do not call a benefit lasting or durable, and do not describe the reader's own situation, unless a passage says so. "
                  "Report each outcome as the passage measures it: fat mass is not body weight, and use \"suggested\" or \"may\" when the passage does, not \"concluded\" or \"showed\". "
                  "Do not add causal links such as \"therefore\" that no passage makes, and write \"in some settings or groups\" instead of \"for some people\" unless a passage names who. "
                  "When a passage reports a result that cuts against the main conclusion, such as another outcome where the comparison group did better, include it.",
        "style": {"quick": "Answer in 2 to 4 sentences.",
                  "standard": "Give a full, source-backed answer. Start with the direct answer, then explain the relevant findings, examples, comparisons and counterpoints supported by the sources. Use readable paragraphs and descriptive sections when useful. For broad questions with ample evidence, give several substantial paragraphs rather than a brief summary. For narrow questions or sparse evidence, stay concise. Cite each factual claim with [n]. Do not pad, repeat points or invent details to reach a length.",
                  "deep": "Give a detailed, source-backed synthesis with a direct answer, organized sections, and comparison of relevant findings across sources. Explain methods, mechanisms, examples, trade-offs, counterpoints and uncertainties only when the sources support them. Cover distinct relevant findings rather than repeating the same point. Be more thorough than standard mode when evidence permits; do not invent background, caveats or open questions to fill space. Cite each factual claim with [n]."},
        "answer_note": "",
        "verify_support": False,
        "source_preview_only": False, # explicit opt-in: retrieved passages, no synthesized answer
        "revise": False,
        "no_evidence": "I could not find evidence for that in the configured sources.",
    },
    "memory": {"enabled": True, "recent_turns": 4, "summary_every": 6, "context_chars": 60000},
    "citations": {"required": True, "ledger": True},
    "auth": {"mode": "none", "token_env": "", "signup": True},   # none | token | accounts
    "storage": {"path": "data/chatify.db"},
    "server": {"host": "127.0.0.1", "port": 8080, "public": False},
}

# Hosted services that speak the OpenAI chat format: (default base_url, default key env var).
PRESET_PROVIDERS = {
    "minimax": ("https://api.minimax.io/v1", "MINIMAX_API_KEY"),
    "mimo": ("https://api.xiaomimimo.com/v1", "MIMO_API_KEY"),
    "deepseek": ("https://api.deepseek.com", "DEEPSEEK_API_KEY"),
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    "mistral": ("https://api.mistral.ai/v1", "MISTRAL_API_KEY"),
}
NEEDS_MODEL = {"ollama", "openai", "openai_compatible", "claude", "gemini"} | set(PRESET_PROVIDERS)
PROVIDERS = {"mock", "ollama", "openai", "openai_compatible", "claude", "gemini"} | set(PRESET_PROVIDERS)
CONNECTORS = {"local_files", "http_json", "pubmed", "arxiv", "python", "web_search", "wikipedia", "crossref", "openalex"}
SOURCE_TYPE_LABELS = {"local_files": "Your documents", "http_json": "Custom API", "pubmed": "PubMed", "arxiv": "arXiv", "python": "Python helper", "web_search": "Live web search", "wikipedia": "Wikipedia", "crossref": "Crossref", "openalex": "OpenAlex"}
AUTH_MODES = {"none", "token", "accounts"}

_UPLOAD_SENTENCE = re.compile(r"\bupload(?:s|ed|ing)?\b", re.I)


def _source_types(sources):
    """Configured connector types, in order, from source blocks or type names."""
    types = []
    for source in sources or []:
        kind = source.get("type") if isinstance(source, dict) else source
        if isinstance(kind, str) and kind and kind not in types:
            types.append(kind)
    return types


def _without_upload_sentences(text):
    """Drop sentences telling the reader to upload; keep the rest verbatim."""
    parts = re.split(r"(?<=[.!?])\s+", (text or "").strip())
    kept = [p for p in parts if p and not _UPLOAD_SENTENCE.search(p)]
    return " ".join(kept).strip(), len(kept) != len([p for p in parts if p])


def clean_answer_note(note, sources):
    """Footer for an app that searches a configured source itself must not
    claim its evidence has to be uploaded and indexed (issue #19). Upload
    copy stays when local_files is the only source (or none is configured
    yet, e.g. a document app awaiting its first upload)."""
    note = (note or "").strip()
    if not note or not [t for t in _source_types(sources) if t != "local_files"]:
        return note
    return _without_upload_sentences(note)[0]


def _no_evidence_hint(types):
    external = [t for t in types if t != "local_files"]
    hints = []
    if "arxiv" in external:
        hints.append("try different search terms, or check whether a category "
                     "filter is narrowing the arXiv search")
        external = [t for t in external if t != "arxiv"]
    if external:
        names = ", ".join(SOURCE_TYPE_LABELS.get(t, t) for t in external)
        hints.append("try rephrasing the question with different search terms "
                     "for %s" % names)
    if "local_files" in types:
        hints.append("upload a relevant document")
    if not hints:
        return ""
    # Each hint is an imperative clause; join as one "Try ..., or ..." line,
    # except a lone upload hint, which reads better standing alone.
    if hints == ["upload a relevant document"]:
        return "Upload a relevant document, or try different search terms."
    clauses = [h[4:] if h.startswith("try ") else h for h in hints]
    return "Try " + ", or ".join(clauses) + "."


def no_evidence_message(message, sources):
    """No-results reply reflecting the configured sources (issue #13).

    A custom message is kept as written, except that upload instructions
    are removed when the app searches an external source itself; the
    replacement hint then names what the reader can actually change.
    The generic default gains that hint whenever sources are configured.
    """
    message = (message or "").strip()
    types = _source_types(sources)
    if [t for t in types if t != "local_files"]:
        cleaned, stripped = _without_upload_sentences(message)
        if stripped:
            base = cleaned or DEFAULTS["prompt"]["no_evidence"]
            hint = _no_evidence_hint(types)
            return base + (" " + hint if hint else "")
    if message == DEFAULTS["prompt"]["no_evidence"] and types:
        hint = _no_evidence_hint(types)
        return message + (" " + hint if hint else "")
    return message


class ConfigError(ValueError):
    pass


def _merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def _load_env(directory):
    """Load KEY=VALUE lines from a .env next to the app file. Existing environment wins."""
    f = os.path.join(directory, ".env")
    if os.path.isfile(f):
        with open(f, encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


def load(path):
    """Load and validate an app file (YAML or JSON). Returns the merged config dict."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        raise ConfigError("Cannot read %s (%s). Check the path, or create an app with: chatify init my-app" % (path, e.strerror or e))
    try:
        if path.endswith(".json"):
            raw = json.loads(text)
        else:
            import yaml
            raw = yaml.safe_load(text) or {}
    except Exception as e:
        raise ConfigError("%s is not valid %s. %s" % (path, "JSON" if path.endswith(".json") else "YAML", str(e).replace("\n", " ")[:300]))
    if not isinstance(raw, dict):
        raise ConfigError("%s must contain a mapping at the top level (app:, provider:, sources:)." % path)
    _load_env(os.path.dirname(os.path.abspath(path)))
    cfg = validate(raw)
    cfg["_dir"] = os.path.dirname(os.path.abspath(path))
    return cfg


def validate(raw):
    if not isinstance(raw, dict):
        raise ConfigError("Config must be a mapping")
    if type(raw.get("schema_version", 1)) is not int or raw.get("schema_version", 1) != 1:
        raise ConfigError("schema_version must be 1; newer schemas are not supported by this release")
    actions=raw.get('actions',{})
    if not isinstance(actions,dict) or set(actions)-{'allow','writes'}:raise ConfigError('actions needs allow and writes options')
    from .actions import REGISTRY
    if actions.get('allow') is not None and (not isinstance(actions['allow'],list) or any(x not in REGISTRY for x in actions['allow'])):raise ConfigError('actions.allow needs registered tool IDs')
    if not isinstance(actions.get('writes',True),bool):raise ConfigError('actions.writes must be true or false')
    agent=raw.get('agent',{})
    if not isinstance(agent,dict) or set(agent)-{'enabled','max_subquestions'}:raise ConfigError('agent needs enabled and max_subquestions options')
    if not isinstance(agent.get('enabled',False),bool):raise ConfigError('agent.enabled must be true or false')
    if 'max_subquestions' in agent and (type(agent['max_subquestions']) is not int or not 1<=agent['max_subquestions']<=5):raise ConfigError('agent.max_subquestions must be a whole number from 1 to 5')
    extensions={'appearance','pipeline_prompts','helper_drafts','api_suggestions'}
    extra={k:raw[k] for k in extensions if k in raw}
    if extra:
        from .appbuilder import validate_extras
        extra=validate_extras(copy.deepcopy(extra))
    raw={k:v for k,v in raw.items() if k not in extensions}
    unknown = set(raw) - set(DEFAULTS)
    if unknown:
        raise ConfigError("Unknown top-level keys: " + ", ".join(sorted(unknown)))
    cfg = _merge(DEFAULTS, raw)
    from .budget import clean as budget_clean
    try: cfg["budget"] = budget_clean(cfg["budget"])
    except ValueError as e: raise ConfigError(str(e)) from None
    # Shared numeric gate: YAML, ZIP imports, API edits and generated drafts use this.
    bounds={'provider.temperature':('Temperature',0,2,False),'provider.timeout':('Provider timeout (seconds)',1,600,False),'provider.max_output_tokens':('Answer output limit',256,32768,True),'retrieval.top_k':('Sources per answer',1,50,True),'retrieval.min_score':('Minimum relevance score',0,1,False),'retrieval.cache_ttl':('Cache TTL (seconds)',0,86400,True),'memory.recent_turns':('Recent turns remembered',1,20,True),'memory.summary_every':('Summarise every (turns)',1,50,True),'memory.context_chars':('Memory context size (characters)',8000,2000000,True),'server.port':('Server port',1,65535,True)}
    for field,(label,low,high,integer) in bounds.items():
        area,key=field.split('.');value=cfg[area][key]
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not low<=value<=high or integer and type(value)!=int:
            raise ConfigError(label+' must be between '+str(low)+' and '+str(high)+(' (whole number)' if integer else ''))
    p = cfg["provider"]
    # Null and blank both mean the provider default at runtime. Keep one
    # canonical text representation for generated drafts and saved review.
    if p.get("base_url") is None: p["base_url"] = ""
    if p["type"] not in PROVIDERS:
        raise ConfigError("provider.type must be one of " + ", ".join(sorted(PROVIDERS)))
    if p["type"] in NEEDS_MODEL and not p["model"]:
        raise ConfigError("provider.model is required for provider " + p["type"])
    if p["type"] in ("openai", "openai_compatible") and not p["api_key_env"]:
        if p["type"] == "openai":
            p["api_key_env"] = "OPENAI_API_KEY"
    fb = p.get("fallback")
    if fb is not None:
        if not isinstance(fb, dict) or fb.get("type") not in PROVIDERS or "api_key" in fb:
            raise ConfigError("provider.fallback needs a valid type and no api_key")
        if fb["type"] in NEEDS_MODEL and not fb.get("model"):
            raise ConfigError("provider.fallback.model is required")
        for name,lo,hi in (("temperature",0,2),("timeout",1,600),("max_output_tokens",256,32768)):
            if name in fb and (type(fb[name]) not in (int,float) or not math.isfinite(fb[name]) or not lo<=fb[name]<=hi):raise ConfigError("Fallback "+name.replace("_"," ")+" is out of range")
        if "max_output_tokens" in fb and type(fb["max_output_tokens"]) is not int:
            raise ConfigError("Fallback answer output limit must be a whole number")
    if "api_key" in p:
        raise ConfigError("Do not put keys in the app file. Use provider.api_key_env with an env var name.")
    if not isinstance(cfg["sources"], list):
        raise ConfigError("sources must be a list")
    seen = set()
    for i, s in enumerate(cfg["sources"]):
        if not isinstance(s, dict) or s.get("type") not in CONNECTORS:
            raise ConfigError("sources[%d].type must be one of %s" % (i, ", ".join(sorted(CONNECTORS))))
        if s['type']=='python' and s.get('execution','inprocess') not in ('inprocess','bounded'):
            raise ConfigError('Python execution must be inprocess or bounded')
        if s["type"] == "http_json":
            # A Custom API source without a real endpoint saves silently and
            # answers nothing (issue #20). Require the exact URL up front;
            # {query} and {k} placeholders are substituted at search time.
            from urllib.parse import urlsplit
            url = s.get("url")
            parts = urlsplit(url) if isinstance(url, str) else None
            if (not isinstance(url, str) or url.strip() != url or any(c.isspace() for c in url)
                    or parts.scheme not in ("http", "https") or not parts.hostname
                    or parts.username or parts.password):
                raise ConfigError("sources[%d].url needs the exact http(s) endpoint URL for this Custom API source, "
                                  "for example https://api.example.com/search?q={query}" % i)
            header_env = s.get("header_env") or {}
            if not isinstance(header_env, dict) or any(
                    not isinstance(h, str) or not re.fullmatch(r"[A-Za-z0-9-]+", h)
                    or not isinstance(e, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", e)
                    for h, e in header_env.items()):
                raise ConfigError("sources[%d].header_env needs header names mapped to environment variable names, never raw keys" % i)
            if "results_path" in s and not isinstance(s["results_path"], str):
                raise ConfigError("sources[%d].results_path must be a dotted JSON path" % i)
            if "fields" in s and (not isinstance(s["fields"], dict)
                                  or any(not isinstance(v, str) for v in s["fields"].values())):
                raise ConfigError("sources[%d].fields needs field names mapped to dotted JSON paths" % i)
        if s["type"] == "local_files":
            for key in ("semantic_model", "rerank_model"):
                value = s.get(key, "")
                if not isinstance(value, str) or (value and not os.path.isabs(value)):
                    raise ConfigError("sources[%d].%s must be an absolute local model directory" % (i, key))
            if not isinstance(s.get("ocr", False), bool):
                raise ConfigError("sources[%d].ocr must be true or false" % i)
            value = s.get("refresh_interval", 30)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 86400:
                raise ConfigError("sources[%d].refresh_interval must be 0-86400 seconds" % i)
        for field,lo,hi,integer in (("timeout",1,600,False),("max_chars",1,2000000,True),("max_docs",1,100000,True),("max_bytes",1,64000000,True),("refresh_interval",0,86400,False)):
            if field in s:
                v=s[field]
                if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi or integer and type(v)!=int:raise ConfigError("sources[%d].%s is out of range"%(i,field))
        if "read_users" in s:
            if cfg["auth"]["mode"] != "accounts" or not isinstance(s["read_users"],list) or any(not isinstance(u,str) or not u for u in s["read_users"]):
                raise ConfigError("sources[%d].read_users needs account user IDs and accounts auth" % i)
        if "document_users" in s:
            if cfg["auth"]["mode"] != "accounts" or s["type"] != "local_files" or not isinstance(s["document_users"],dict):
                raise ConfigError("sources[%d].document_users needs local files and accounts auth" % i)
            for doc,users in s["document_users"].items():
                if not isinstance(doc,str) or not doc or not isinstance(users,list) or any(not isinstance(u,str) or not u for u in users):
                    raise ConfigError("sources[%d].document_users needs document names mapped to user ID lists" % i)
        s.setdefault("id", "%s%d" % (s["type"], i))
        # A draft that omits a label gets the readable source name, not the raw id.
        s.setdefault("label", SOURCE_TYPE_LABELS.get(s["type"], s["id"]))
        if type(s.get("weight",1.0)) not in (int,float) or not math.isfinite(s.get("weight",1.0)) or not 0<s.get("weight",1.0)<=1000:
            raise ConfigError("sources[%d].weight must be a positive number" % i)
        if s["id"] in seen:
            raise ConfigError("Duplicate source id " + s["id"])
        seen.add(s["id"])
    if cfg["app"]["theme"] not in ("auto", "light", "dark"):
        raise ConfigError("app.theme must be auto, light or dark")
    if cfg["auth"]["mode"] not in AUTH_MODES:
        raise ConfigError("auth.mode must be none, token or accounts")
    if cfg["retrieval"]["top_k"] < 1 or cfg["retrieval"]["top_k"] > 50:
        raise ConfigError("retrieval.top_k must be 1-50")
    if type(cfg["prompt"].get("source_preview_only")) is not bool:
        raise ConfigError("prompt.source_preview_only must be true or false")
    if type(cfg["prompt"].get("verify_support")) is not bool:
        raise ConfigError("prompt.verify_support must be true or false")
    memory = cfg["memory"]
    if not isinstance(memory, dict) or not isinstance(memory.get("enabled"), bool):
        raise ConfigError("memory.enabled must be true or false")
    for key, low, high in (("recent_turns", 1, 20), ("summary_every", 1, 50), ("context_chars", 8000, 2000000)):
        value = memory.get(key)
        if type(value) is not int or not low <= value <= high:
            raise ConfigError("memory.%s must be %s-%s" % (key, low, high))
    cfg.update(extra)
    if "api_suggestions" in extra:
        # Recompute against the sources actually saved, on every save path.
        from .apipicks import annotate_source_status
        annotate_source_status(cfg)
    return cfg


def public_view(cfg):
    """The part of the config the browser may see. Never includes env names, paths or keys."""
    return {"app": cfg["app"],
            "sources": [{"id": s["id"], "label": s["label"], "type": s["type"]} for s in cfg["sources"]],
            "styles": list(cfg["prompt"]["style"]),
            "memory": cfg["memory"]["enabled"],
            "auth": cfg["auth"]["mode"],
            "provider": {"type": cfg["provider"]["type"], "model": cfg["provider"]["model"]}}
