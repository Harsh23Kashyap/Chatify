"""LLM providers. All use only the standard library.

minimax, mimo, deepseek, groq, openrouter, mistral: hosted OpenAI-style services with built-in default address and key variable.

mock               deterministic, no network (tests, demos, first run)
ollama             local model via http://localhost:11434
openai             OpenAI chat completions, key from an env var
claude             Anthropic Messages API, key from ANTHROPIC_API_KEY
gemini             Google Gemini, key from GEMINI_API_KEY
openai_compatible  any OpenAI-style server (LM Studio, vLLM, llama.cpp) via base_url
"""
import http.client, json, os, re, urllib.request, urllib.error


RETRY_CODES = {408, 409, 425, 429, 500, 502, 503, 504, 529}
HUMAN = {400: "The provider rejected the request (check the model name)", 401: "The API key was refused (check the key)",
         403: "The API key is not allowed to use this model", 404: "Model or address not found (check the model name and base URL)",
         413: "The request was too large", 429: "The provider is rate limiting requests", 529: "The provider is overloaded"}


class ProviderError(RuntimeError):
    def __init__(self, msg, code=None, retry_after=None):
        super().__init__(msg)
        if code is None:
            m = re.search(r"HTTP (\d{3})", str(msg))
            code = int(m.group(1)) if m else None
        self.code, self.retry_after = code, retry_after

    @property
    def transient(self):
        return self.code is None or self.code in RETRY_CODES


class OutputLimitReached(ProviderError):
    """Completed transport, incomplete answer. Never retry or fallback automatically."""
    def __init__(self, partial=""):
        super().__init__("The answer reached the configured output limit", 422)
        self.partial = partial


_DOWN = {}


def _check_down(url):
    """After a connection failure or timeout, fail fast for a short while so each later step does not wait again."""
    import time
    if _DOWN.get(url, 0) > time.time():
        raise ProviderError("The model is not responding right now")


def _mark_down(url, e):
    import time
    if e.code is None:
        _DOWN[url] = time.time() + 20


def _http_error(e):
    ra = None
    try:
        ra = float(e.headers.get("Retry-After", ""))
    except (TypeError, ValueError, AttributeError):
        pass
    msg = HUMAN.get(e.code, "The provider returned an error")
    return ProviderError("%s (HTTP %d)" % (msg, e.code), e.code, ra)


def _post(url, payload, headers, timeout, retries=3):
    """POST with exponential backoff and jitter. Retries only errors that can pass (timeouts, 429, 5xx)."""
    import random, time
    _check_down(url)
    t0, budget = time.time(), max(float(timeout) * 1.5, 30.0)
    for attempt in range(retries + 1):
        try:
            r = _post_once(url, payload, headers, timeout)
            _DOWN.pop(url, None)
            return r
        except ProviderError as e:
            if attempt == retries or not e.transient:
                _mark_down(url, e)
                raise
            wait = e.retry_after if e.retry_after is not None else 0.5 * (2 ** attempt)
            if time.time() - t0 + min(wait, 8) + float(timeout) > budget:
                _mark_down(url, e)
                raise  # a hung model must not keep the user waiting through every retry
            time.sleep(min(wait, 8) + random.uniform(0, 0.25))


def _connection_error(error):
    reason = getattr(error, "reason", error)
    if isinstance(reason, TimeoutError) or "timed out" in str(reason).lower():
        return ProviderError("The model request timed out. Check the connection or try a smaller request.")
    if isinstance(error, http.client.HTTPException):
        return ProviderError("The provider connection dropped in the middle of its reply. Try again.")
    return ProviderError("Could not connect to the model provider. Check the connection address and network, then try again.")


def _post_once(url, payload, headers, timeout):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise _http_error(e) from None
    except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException) as e:
        raise _connection_error(e) from None
    except ValueError:
        raise ProviderError("The provider sent a reply that could not be read", 502) from None


def _stream_lines(url, payload, headers, timeout, retries=2):
    """Yield lines. Retries only before the first line arrives; once text flows, errors surface."""
    import random, time
    _check_down(url)
    for attempt in range(retries + 1):
        got = False
        try:
            for line in _stream_once(url, payload, headers, timeout):
                got = True
                yield line
            _DOWN.pop(url, None)
            return
        except ProviderError as e:
            if got or attempt == retries or not e.transient:
                if not got:
                    _mark_down(url, e)
                raise
            time.sleep(min(e.retry_after if e.retry_after is not None else 0.5 * (2 ** attempt), 8) + random.uniform(0, 0.25))


def _stream_once(url, payload, headers, timeout):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            for raw in r:
                line = raw.decode("utf-8", "replace").strip()
                if line:
                    yield line
    except urllib.error.HTTPError as e:
        raise _http_error(e) from None
    except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException) as e:
        raise _connection_error(e) from None
    except ValueError:
        raise ProviderError("The provider sent a reply that could not be read", 502) from None


class Streams:
    """Default streaming: yield the finished answer word by word."""
    def stream(self, messages):
        for w in re.findall(r"\S+\s*", self.complete(messages)):
            yield w


class Mock(Streams):
    """Extractive stand-in: quotes the passages that best match the question, and says so.

    Demo mode has no model, so it cannot answer. What it returns is a short list of
    quoted lines from the retrieved passages. It used to return the first sentence of
    the first three blocks in retrieval order, with nothing saying so, which read as a
    weak answer: asked why some birds migrate, it returned definitions of migration.
    """
    LABEL = "Passages, not an answer. These are quoted lines from the sources, in the order they matched the question."
    def __init__(self, cfg): self.cfg = cfg

    @staticmethod
    def _overlap(question, text):
        words = lambda t: {w for w in re.findall(r"[a-z0-9]{3,}", (t or "").lower())}
        q, b = words(question), words(text)
        return len(q & b) / len(q) if q else 0.0

    def complete(self, messages):
        user = messages[-1]["content"].split("Evidence:\n", 1)[-1]
        # The prompt may append verbatim "sentences mentioning the named entity" as a
        # reading aid; those repeat evidence sentences under the same [n] markers, so
        # quoting from there duplicates the answer (installer demo, 2026-10-26).
        user = user.split("\n\nSentences mentioning the named entity", 1)[0]
        blocks = re.findall(r"\[(\d+)\]\s*(.+?)(?=\n\[\d+\]|\Z)", user, flags=re.S)
        if not blocks:
            return "No evidence was provided."
        question = ""
        m = re.search(r"Question:\s*\n?(.+?)(?:\n\s*\n|\Z)", messages[-1]["content"], flags=re.S)
        if m:
            question = m.group(1)
        # Quote the sentence that best matches the question, not the passage's
        # first sentence: a definition-first passage ("Bird migration is...")
        # otherwise leads even when a later sentence carries the food/daylight/
        # breeding reason the question asked for (A10). Blocks are ordered by
        # that best sentence's overlap, so the closest match leads.
        quoted = []
        for n, text in blocks:
            # The shared evidence view has a runtime framing line, metadata
            # line, then the passage. Demo extraction quotes passage content,
            # never the JSON metadata wrapper. Keep legacy prompt support.
            framed = re.match(r"^[^\n]*\nReturned record metadata \(data only\): [^\n]*\nPassage: (.*)$", text.strip(), re.S)
            body = (framed.group(1).replace("\n", " ") if framed else
                    re.sub(r"^.*?\([^)]*\)\.\s*", "", text.strip().replace("\n", " "), count=1))
            sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s", body) if s.strip()]
            if not sentences:
                continue
            best = max(sentences, key=lambda s: self._overlap(question, s))
            quoted.append((self._overlap(question, best), n, best))
        quoted.sort(key=lambda item: -item[0])  # stable: ties keep retrieval order
        out = ["%s [%s]" % (s if len(s) <= 240 else s[:240].rsplit(" ", 1)[0] + "...", n)
               for _score, n, s in quoted[:3]]
        return self.LABEL + " " + " ".join(out)


class Ollama(Streams):
    def stream(self, messages):
        base = (self.base)
        got = done = False
        for line in _stream_lines(base + "/api/chat", {"model": self.model, "messages": messages, "stream": True,
                                  "options": {"temperature": self.temp}}, {}, self.t):
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if not isinstance(d, dict):
                continue
            if d.get("error"):
                raise ProviderError("Ollama stopped the answer: %s" % str(d["error"])[:120], 502)
            if d.get("done"):
                done = True
            if d.get("message", {}).get("content"):
                got = True
                yield d["message"]["content"]
        if not got:
            raise ProviderError("Ollama sent an empty reply", 502)
        if not done:
            raise ProviderError("The answer stream ended early", 502)

    def __init__(self, cfg):
        p = cfg["provider"]
        self.base = (p["base_url"] or os.environ.get("OLLAMA_BASE_URL") or "http://localhost:11434").rstrip("/")
        self.model, self.t, self.temp = p["model"], p["timeout"], p["temperature"]

    def complete(self, messages):
        r = _post(self.base + "/api/chat", {"model": self.model, "messages": messages, "stream": False,
                                            "options": {"temperature": self.temp}}, {}, self.t)
        try:
            return r["message"]["content"].strip()
        except (KeyError, TypeError):
            raise ProviderError("Unexpected Ollama response") from None


class OpenAICompatible(Streams):
    def _auth(self):
        local = self.kind == "openai_compatible" and not self.key_env
        key = _key(self.key_env, self.kind, required=not local)
        return {"Authorization": "Bearer " + key} if key else {}

    def _body(self, messages, **extra):
        b = {"model": self.model, "messages": messages, **extra}
        limit_key = "max_completion_tokens" if self.kind == "openai" and self.model.lower().startswith(("gpt-5", "gpt-6", "o1", "o3", "o4")) else "max_tokens"
        b[limit_key] = getattr(self, "output_limit", 4096)
        # OpenAI's newer models (gpt-5, gpt-6, o-series) only accept the default temperature.
        if not (self.kind == "openai" and self.model.lower().startswith(("gpt-5", "gpt-6", "o1", "o3", "o4"))):
            b["temperature"] = self.temp
        return b

    def stream(self, messages):
        headers = self._auth()
        got = done = limited = False
        for line in _stream_lines(self.base + "/chat/completions", self._body(messages, stream=True), headers, self.t):
            if not line.startswith("data:"):
                continue
            if line.endswith("[DONE]"):
                done = True
                continue
            try:
                d = json.loads(line[5:])
            except ValueError:
                continue
            if isinstance(d, dict) and d.get("error"):
                raise ProviderError("The provider stopped the answer: %s" % str((d["error"] or {}).get("message", d["error"]) if isinstance(d["error"], dict) else d["error"])[:120], 502)
            try:
                ch = d["choices"][0]
                piece = ch["delta"].get("content")
                if ch.get("finish_reason"):
                    done = True
                    limited = limited or ch["finish_reason"] == "length"
            except (KeyError, IndexError, TypeError, AttributeError):
                continue
            if piece:
                got = True
                yield piece
        if limited:
            raise OutputLimitReached()
        if not got:
            raise ProviderError("The provider sent an empty reply", 502)
        if not done:
            raise ProviderError("The answer stream ended early", 502)

    def __init__(self, cfg):
        from .schema import PRESET_PROVIDERS
        p = cfg["provider"]
        dbase, denv = PRESET_PROVIDERS.get(p["type"], ("https://api.openai.com/v1", ""))
        self.base = (p["base_url"] or dbase).rstrip("/")
        self.model, self.t, self.temp = p["model"], p["timeout"], p["temperature"]
        self.key_env = p["api_key_env"] or denv or {"openai": "OPENAI_API_KEY"}.get(p["type"], "")
        self.kind = p["type"]
        self.output_limit = p.get("max_output_tokens", 4096)

    def complete(self, messages):
        headers = self._auth()
        r = _post(self.base + "/chat/completions", self._body(messages), headers, self.t)
        try:
            choice = r["choices"][0]
            text = (choice["message"]["content"] or "").strip()
            if choice.get("finish_reason") == "length":
                raise OutputLimitReached(text)
            return text
        except (KeyError, IndexError, TypeError):
            raise ProviderError("Unexpected provider response") from None


def _key(env, kind=None, required=True):
    """Saved key first (typed in the Configuration page), then the environment variable."""
    from . import secrets
    key = (secrets.saved(kind) if kind else "") or ((secrets.saved("env:"+env) or os.environ.get(env, "")) if env else "")
    if not key and required:
        env = env or {"openai": "OPENAI_API_KEY", "claude": "ANTHROPIC_API_KEY", "gemini": "GEMINI_API_KEY"}.get(kind or "", "")
        raise ProviderError("No API key yet. Paste one under Model, Save key" + (", or set the %s environment variable." % env if env else "."), 401)
    return key


class Claude(Streams):
    """Anthropic Messages API. Key from an env var (default ANTHROPIC_API_KEY)."""
    def __init__(self, cfg):
        p = cfg["provider"]
        self.base = (p["base_url"] or "https://api.anthropic.com").rstrip("/")
        self.model, self.t, self.temp, self.key_env = p["model"], p["timeout"], p["temperature"], p["api_key_env"] or "ANTHROPIC_API_KEY"
        self.output_limit = p.get("max_output_tokens", 4096)

    def complete(self, messages):
        system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
        turns = [{"role": m["role"], "content": m["content"]} for m in messages if m["role"] in ("user", "assistant")]
        r = _post(self.base + "/v1/messages", {"model": self.model, "max_tokens": getattr(self,"output_limit",4096), "temperature": self.temp,
                  "system": system, "messages": turns}, {"x-api-key": _key(self.key_env, "claude"), "anthropic-version": "2023-06-01"}, self.t)
        try:
            return "".join(b.get("text", "") for b in r["content"] if b.get("type") == "text").strip()
        except (KeyError, TypeError):
            raise ProviderError("Unexpected provider response") from None


class Gemini(Streams):
    """Google Gemini generateContent. Key from an env var (default GEMINI_API_KEY), sent as a header."""
    def __init__(self, cfg):
        p = cfg["provider"]
        self.base = (p["base_url"] or "https://generativelanguage.googleapis.com").rstrip("/")
        self.model, self.t, self.temp, self.key_env = p["model"], p["timeout"], p["temperature"], p["api_key_env"] or "GEMINI_API_KEY"

    def complete(self, messages):
        system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
        contents = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]} for m in messages if m["role"] in ("user", "assistant")]
        body = {"contents": contents, "generationConfig": {"temperature": self.temp}}
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        r = _post("%s/v1beta/models/%s:generateContent" % (self.base, self.model), body, {"x-goog-api-key": _key(self.key_env, "gemini")}, self.t)
        try:
            return "".join(x.get("text", "") for x in r["candidates"][0]["content"]["parts"]).strip()
        except (KeyError, IndexError, TypeError):
            raise ProviderError("Unexpected provider response") from None


class WithFallback:
    """Try the primary provider; on ProviderError use the fallback (before any text was produced)."""
    def __init__(self, primary, secondary):
        self.primary, self.secondary = primary, secondary

    def complete(self, messages):
        try:
            return self.primary.complete(messages)
        except OutputLimitReached:
            raise
        except ProviderError:
            return self.secondary.complete(messages)

    def stream(self, messages):
        started = False
        try:
            for piece in self.primary.stream(messages):
                started = True
                yield piece
        except ProviderError as exc:
            if started or isinstance(exc, OutputLimitReached):
                raise
            yield from self.secondary.stream(messages)


def _one(cfg, block):
    c = {**cfg, "provider": {**cfg["provider"], **block, "fallback": None}}
    from .schema import PRESET_PROVIDERS
    kinds = {"mock": Mock, "ollama": Ollama, "openai": OpenAICompatible, "openai_compatible": OpenAICompatible, "claude": Claude, "gemini": Gemini}
    kinds.update({k: OpenAICompatible for k in PRESET_PROVIDERS})
    return kinds[c["provider"]["type"]](c)


def make(cfg):
    primary = _one(cfg, {})
    fb = cfg["provider"].get("fallback")
    return WithFallback(primary, _one(cfg, fb)) if fb else primary


# ---------- model picker and connection test (used by the Configuration page) ----------
def _get(url, headers, timeout=15):
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise _http_error(e) from None
    except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException) as e:
        raise ProviderError("Could not reach the provider: %s" % getattr(e, "reason", e)) from None
    except ValueError:
        raise ProviderError("The provider sent a reply that could not be read", 502) from None


def _block(cfg, kind, model="", base=""):
    p = {**cfg["provider"], "type": kind, "model": model, "base_url": base, "api_key_env": "", "fallback": None}
    return {**cfg, "provider": p}


def has_key(kind, env=""):
    from . import secrets
    from .schema import PRESET_PROVIDERS
    if kind in ("mock", "ollama"):
        return {"needed": False, "has": True, "source": ""}
    env = env or {"openai": "OPENAI_API_KEY", "claude": "ANTHROPIC_API_KEY", "gemini": "GEMINI_API_KEY"}.get(kind) or PRESET_PROVIDERS.get(kind, ("", ""))[1]
    if secrets.saved(kind):
        return {"needed": kind != "openai_compatible", "has": True, "source": "saved"}
    if env and os.environ.get(env):
        return {"needed": True, "has": True, "source": "env"}
    return {"needed": kind != "openai_compatible", "has": False, "source": ""}


def _model_base(base, default, version):
    """Accept either the service root or its documented API-version URL."""
    b = (base or default).rstrip("/")
    for suffix in ("/models", "/chat/completions"):
        if b.endswith(suffix):
            b = b[:-len(suffix)]
    if version and b.endswith("/" + version):
        b = b[:-len(version)-1]
    return b


_NON_CHAT_MARKERS = ("tts", "whisper", "transcribe", "embedding", "moderation", "dall-e", "gpt-image", "image", "realtime", "audio", "sora", "davinci", "babbage", "search-preview", "computer-use", "codex")


def chat_capable_openai_model(model_id):
    """True for OpenAI model IDs that answer chat requests. Embedding, speech, image and moderation IDs are not offered as answer models."""
    m = (model_id or "").lower()
    return bool(m) and not any(x in m for x in _NON_CHAT_MARKERS)


def list_models(cfg, kind, base=""):
    """Return real model IDs. Listing never generates an answer or charges tokens."""
    from urllib.parse import urlencode
    def ids(rows, field):
        return [m[field] for m in (rows if isinstance(rows, list) else []) if isinstance(m, dict) and isinstance(m.get(field), str) and m[field]]
    def rows(value):
        if value is None: return []
        if not isinstance(value, list):
            raise ProviderError("The provider returned an invalid model list. Check the service address.")
        return value
    def object_response(value):
        if not isinstance(value, dict):
            raise ProviderError("The provider returned an invalid model list. Enter a model name or check the service address.")
        return value
    try:
        if kind == "mock":
            return ["demo"]
        if kind == "ollama":
            b = (base or os.environ.get("OLLAMA_BASE_URL") or "http://localhost:11434").rstrip("/")
            return sorted(set(ids(object_response(_get(b + "/api/tags", {})).get("models", []), "name")))
        if kind == "claude":
            b = _model_base(base, "https://api.anthropic.com", "v1")
            env = cfg["provider"].get("api_key_env", "") if cfg["provider"].get("type") == kind else ""
            headers = {"x-api-key": _key(env or "ANTHROPIC_API_KEY", kind), "anthropic-version": "2023-06-01"}
            result, cursor, seen = [], "", set()
            for _ in range(20):
                params = {"limit": 100}
                if cursor: params["after_id"] = cursor
                d = object_response(_get(b + "/v1/models?" + urlencode(params), headers))
                result.extend(ids(d.get("data", []), "id"))
                cursor = d.get("last_id") if d.get("has_more") else ""
                if not cursor or cursor in seen: break
                seen.add(cursor)
            return sorted(set(result))
        if kind == "gemini":
            b = _model_base(base, "https://generativelanguage.googleapis.com", "v1beta")
            if b.endswith("/v1"): b = b[:-3]
            env = cfg["provider"].get("api_key_env", "") if cfg["provider"].get("type") == kind else ""
            headers = {"x-goog-api-key": _key(env or "GEMINI_API_KEY", kind)}
            result, cursor, seen = [], "", set()
            for _ in range(20):
                params = {"pageSize": 100}
                if cursor: params["pageToken"] = cursor
                d = object_response(_get(b + "/v1beta/models?" + urlencode(params), headers))
                result.extend(m["name"].removeprefix("models/") for m in rows(d.get("models"))
                              if isinstance(m, dict) and isinstance(m.get("name"), str)
                              and "generateContent" in (m.get("supportedGenerationMethods") or []))
                cursor = d.get("nextPageToken", "")
                if not cursor or cursor in seen: break
                seen.add(cursor)
            return sorted(set(result))
        pv = OpenAICompatible(_block(cfg, kind, "", base))
        if cfg["provider"].get("type") == kind:
            pv.key_env = cfg["provider"].get("api_key_env") or pv.key_env
        b = _model_base(pv.base, pv.base, "")
        headers = pv._auth()
        if kind == "mimo":
            headers = {"api-key": _key(pv.key_env, kind)}
        d = _get(b + "/models", headers)
        rows = d if isinstance(d, list) else object_response(d).get("data", [])
        found = sorted(set(ids(rows, "id")))
        if kind == "openai":
            found = [m for m in found if chat_capable_openai_model(m)]
        return found
    except ProviderError as e:
        reasons = {400: "The provider rejected the model-list request. Check the service address and key setup.",
                   401: "The provider refused this key. Save a valid API key, then refresh the list.",
                   403: "This key cannot list models. Check the key's access and project permissions.",
                   404: "This address does not offer a model list. Check the service address.",
                   429: "The provider's model list is rate limited. Try again later."}
        message = str(e) if str(e).startswith("No API key yet.") else reasons.get(e.code, str(e))
        if e.code in reasons and not str(e).startswith("No API key yet."): message += " (HTTP %s)" % e.code
        raise ProviderError(message, e.code, e.retry_after) from None


def test_connection(cfg, kind, model, base=""):
    """One tiny real request. Returns (ok, plain-language message)."""
    import time
    if kind == "mock":
        return True, "Offline Demo answered instantly. No AI provider was contacted and no credits were used."
    if not model and kind != "mock":
        return False, "Pick or type a model first."
    t0 = time.time()
    try:
        pv = _one(_block(cfg, kind, model, base), {})
        pv.t = min(getattr(pv, "t", 30), 30)
        out = pv.complete([{"role": "user", "content": "Reply with the single word OK."}])
    except ProviderError as e:
        return False, str(e)
    except Exception:
        return False, "Something unexpected went wrong while testing."
    if not out:
        return False, "The model answered with nothing. Check the model name."
    return True, "Works. The model answered in %.1f seconds." % (time.time() - t0)
