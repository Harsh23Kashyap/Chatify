"""Search a folder of .md .txt .json .csv files with BM25. No network, no embeddings needed."""
import glob, hashlib, json, math, os, re, threading, time
from .base import Evidence

TOKEN = re.compile(r"[a-z0-9]{2,}")
STOP = set("the of and to in is are for on with that this as by an be or it at from was were which can".split())


_REFERENCE = r"\b(fig(?:ure)?|tab(?:le)?)\.?[ \t]*(\d+(?:\.\d+)*)(?![\w]|\.\d)"
_REFERENCE_RE = re.compile(_REFERENCE, re.IGNORECASE)
_CAPTION_RE = re.compile(r"^[ \t]*" + _REFERENCE, re.IGNORECASE | re.MULTILINE)


def _reference_tokens(text, pattern=_REFERENCE_RE):
    return {
        f"@{'figure' if kind.lower().startswith('fig') else 'table'}:{number}"
        for kind, number in pattern.findall(text)
    }


def caption_reference_tokens(title, text):
    return _reference_tokens(title + "\n" + text, _CAPTION_RE)


def direct_caption_reference(question):
    """Recognize a bare caption lookup, not a substantive question about a figure."""
    match = _REFERENCE_RE.search(question or "")
    if not match:
        return set()
    prefix = question[:match.start()].strip().lower()
    suffix = question[match.end():].strip().rstrip("?!").strip().lower()
    if suffix.endswith("."):
        suffix = suffix[:-1].strip()
    if (prefix == "what does" and suffix in {"show", "depict", "illustrate", "say"}
            or prefix in {"what is in", "what is shown in", "explain", "summarize", "describe", "show me"} and not suffix):
        return _reference_tokens(match.group(0))
    return set()


def tokens(s):
    return [t for t in TOKEN.findall(s.lower()) if t not in STOP] + sorted(_reference_tokens(s))



def chunks(text, size=900):
    paras, cur, out = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()], "", []
    for p in paras:
        if cur and len(cur) + len(p) > size:
            out.append(cur); cur = p
        else:
            cur = (cur + "\n\n" + p).strip()
    if cur:
        out.append(cur)
    return out



_MONTHS = {m: i + 1 for i, m in enumerate(
    "january february march april may june july august september october november december".split())}


def _norm_date(value):
    """Normalize an explicit date string to YYYY[-MM[-DD]]; '' when not a date."""
    v = value.strip().strip('"').strip("'")
    m = re.match(r"(\d{4})(?:-(\d{1,2})(?:-(\d{1,2}))?)?\b", v)
    if m:
        out = m.group(1)
        if m.group(2):
            mo = int(m.group(2))
            if not 1 <= mo <= 12:
                return ""
            out += "-%02d" % mo
            if m.group(3):
                dy = int(m.group(3))
                if not 1 <= dy <= 31:
                    return ""
                out += "-%02d" % dy
        return out
    m = re.match(r"([A-Za-z]+)\s+(\d{4})\b", v)
    if m and m.group(1).lower() in _MONTHS:
        return "%s-%02d" % (m.group(2), _MONTHS[m.group(1).lower()])
    return ""


def document_date(raw):
    """A document-level date ONLY from explicit metadata: a frontmatter
    date:/updated: field or a leading Date:/Updated: header line, with its
    provenance. Years merely mentioned in body text never count - an old
    document may mention a newer study, a background year, or several years.
    Returns (date, provenance), ('', '') when no explicit metadata exists."""
    text = raw.lstrip()
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            for line in text[3:end].splitlines():
                m = re.match(r"\s*(date|updated)\s*:\s*(.+?)\s*$", line, re.I)
                if m:
                    d = _norm_date(m.group(2))
                    if d:
                        return d, "frontmatter " + m.group(1).lower()
    seen = 0
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        seen += 1
        if seen > 5:
            break
        m = re.match(r"(?:date|updated)\s*:\s*(.+?)\s*$", s, re.I)
        if m:
            d = _norm_date(m.group(1))
            if d:
                return d, "header"
    return "", ""

class LocalFiles:
    def __init__(self, block, base_dir="."):
        self.id, self.label = block["id"], block["label"]
        root = block.get("path", "docs")
        root = root if os.path.isabs(root) else os.path.join(base_dir, root)
        self.root = os.path.abspath(root)
        self.semantic_model = block.get("semantic_model", "")
        self.rerank_model = block.get("rerank_model", "")
        self._semantic = self._reranker = None
        self._vectors = None; self._vector_revision = None
        self.ocr = bool(block.get("ocr", False))
        self.refresh_interval = float(block.get("refresh_interval", 30))
        self._lock = threading.RLock()
        self._snapshot = None
        self.checked_at = self.indexed_at = 0
        self.last_error = ""
        self.last_check = {}
        self.revision = ""
        self.docs = []; self.idf = {}; self.avg = 0
        try: self.refresh(force=True)
        except OSError: pass  # Keep the app available; failed folders are excluded until recovery.

    def _scan(self):
        if os.path.realpath(self.root) != self.root:
            raise OSError("Local document folder must not use symlinks")
        if not os.path.isdir(self.root):
            raise OSError("Local document folder is missing or unavailable")
        rows = []
        for p in sorted(glob.glob(os.path.join(self.root, "**", "*"), recursive=True)):
            if not p.lower().endswith((".md", ".txt", ".json", ".csv", ".pdf")): continue
            if os.path.islink(p) or os.path.realpath(p) != os.path.abspath(p):
                raise OSError("Local documents must not use symlinks")
            if os.path.isfile(p):
                with open(p, "rb") as f: data = f.read()
                rows.append((os.path.relpath(p, self.root), data, hashlib.sha256(data).hexdigest()))
        return rows

    def refresh(self, force=False):
        """Swap a complete content-hashed index only after a successful scan."""
        with self._lock:
            if not force and not self.last_error and time.time() - self.checked_at < self.refresh_interval:
                return False
            self.checked_at = time.time()
            try:
                rows = self._scan()
                old = dict(self._snapshot or ())
                current = {name:digest for name,_,digest in rows}
                old_chunks = len(self.docs)
                previous_passages = {(d["id"],d["text"]) for d in self.docs}
                added = len(current.keys()-old.keys()); removed = len(old.keys()-current.keys())
                changed = sum(old[name] != current[name] for name in old.keys() & current.keys())
                signature = tuple((name, digest) for name, _, digest in rows)
                if signature == self._snapshot:
                    self.last_check = {"state":"unchanged","documents_scanned":len(rows),"added":0,"removed":0,"changed":0,"passages_before":old_chunks,"passages_after":old_chunks,"passages_added":0,"passages_removed":0}
                    self.last_error = ""
                    return False
                nxt = LocalFiles.__new__(LocalFiles)
                nxt.docs = []
                skipped = []
                for name, data, digest in rows:
                    try:
                        if name.lower().endswith(".pdf"):
                            from ..pdfread import pages
                            for page in pages(data, ocr=self.ocr):
                                nxt._add(os.path.join(self.root, name), self.root, page["text"].encode(), digest, page["page"], page["ocr"])
                        else:
                            nxt._add(os.path.join(self.root, name), self.root, data, digest)
                    except (OSError, ValueError) as exc:
                        skipped.append("%s (%s)" % (name, exc))
                if skipped and not nxt.docs:
                    raise ValueError("No readable documents: " + "; ".join(skipped)[:300])
                n = len(nxt.docs) or 1
                df = {}
                for d in nxt.docs:
                    for t in set(d["tok"]): df[t] = df.get(t, 0) + 1
                idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}
                avg = sum(len(d["tok"]) for d in nxt.docs) / n
                self.docs, self.idf, self.avg = nxt.docs, idf, avg
                self._snapshot = signature
                self.revision = hashlib.sha256(json.dumps(signature).encode()).hexdigest()
                self.indexed_at = time.time(); self.last_error = ""
                self.last_check = {"state":"updated","documents_scanned":len(rows),"added":added,"removed":removed,"changed":changed,"passages_before":old_chunks,"passages_after":len(self.docs),"passages_added":len({(d["id"],d["text"]) for d in self.docs}-previous_passages),"passages_removed":len(previous_passages-{(d["id"],d["text"]) for d in self.docs}),"skipped_files":skipped}
                return True
            except (OSError, ValueError) as exc:
                self.last_check = {"state":"failed"}
                self.last_error = "Local folder check failed: "+str(exc)+". Check that the folder exists, files are readable and PDF dependencies are installed. No old passages will be used until it recovers."
                raise OSError("Local source could not be indexed: %s" % exc) from None

    def status(self):
        with self._lock:
            return {"id": self.id, "label": self.label, "documents": len(self._snapshot or ()),
                    "chunks": len(self.docs), "revision": self.revision,
                    "checked_at": self.checked_at, "indexed_at": self.indexed_at,
                    "refresh_interval": self.refresh_interval, "error": self.last_error, "last_check":dict(self.last_check)}

    def _add(self, path, root, data=None, digest="", page=None, ocr=False):
        if data is None:
            with open(path, "rb") as f: data = f.read()
        raw = data.decode("utf-8", errors="replace")
        digest = digest or hashlib.sha256(data).hexdigest()
        doc_date, doc_date_src = document_date(raw)
        title = os.path.splitext(os.path.relpath(path, root))[0]
        m = re.match(r"\s*#\s+(.+)", raw)
        if m:
            title = m.group(1).strip()
        if path.endswith(".json"):
            try:
                raw = json.dumps(json.loads(raw), indent=1)
            except ValueError:
                pass
        sections = re.split(r"(?m)^(?=#{1,3}\s)", raw) if raw.lstrip().startswith("#") or "\n#" in raw else [raw]
        n = 0
        for sec in sections:
            if not sec.strip():
                continue
            h = re.match(r"\s*#{1,3}\s+(.+)", sec)
            sec_title = h.group(1).strip() if h else title
            body = re.sub(r"^\s*#{1,3}\s+.*\n?", "", sec, count=1) if h else sec
            for c in chunks(body):
                self.docs.append({"title": sec_title, "text": c, "tok": tokens(sec_title + " " + c),
                                  "caption_refs": caption_reference_tokens(sec_title, c),
                                  "id": "%s#%s%d" % (os.path.relpath(path, root), ("page-%d-" % page) if page else "", n), "document": os.path.relpath(path, root), "version": digest, "section": sec_title, "page": page, "ocr": ocr,
                                  "date": doc_date, "date_src": doc_date_src})
                n += 1

    def search(self, query, k=6, documents=None, recent=False):
        if hasattr(self, "_lock"):
            with self._lock:
                self.refresh()
                return self._search(query, k, documents)
        return self._search(query, k, documents)

    def _search(self, query, k, documents=None):
        q = tokens(query)
        references = _reference_tokens(query)
        # A matching caption should outrank prose that only mentions the figure.
        caption_bonus = 2.2 * (1 + sum(self.idf.get(t, 0) for t in q)) if references else 0.0
        scored = []
        for d in self.docs:
            if documents is not None and d.get("document") not in documents: continue
            tf = {}
            for t in d["tok"]:
                tf[t] = tf.get(t, 0) + 1
            s = 0.0
            for t in q:
                if t in tf:
                    s += self.idf.get(t, 0) * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * len(d["tok"]) / (self.avg or 1)))
            if references and references.intersection(d.get("caption_refs", ())):
                s += caption_bonus
            if s > 0:
                scored.append((s, d))
        if getattr(self, "semantic_model", "") and self.docs:
            if not self._semantic:
                self._semantic = self._model(self.semantic_model, False)
            if self._vector_revision != self.revision:
                self._vectors = self._semantic.encode([d["title"] + " " + d["text"] for d in self.docs], normalize_embeddings=True)
                self._vector_revision = self.revision
            vector = self._semantic.encode([query], normalize_embeddings=True)[0]
            semantic = sorted([(sum(float(a) * float(b) for a, b in zip(v, vector)), d) for v, d in zip(self._vectors, self.docs) if documents is None or d.get("document") in documents], key=lambda x: -x[0])
            keyword = sorted(scored, key=lambda x: -x[0])
            # Reciprocal rank fusion: do not compare unlike lexical/vector scales.
            merged = {}
            for ranking in (keyword, semantic):
                for rank, (_, doc) in enumerate(ranking):
                    row = merged.setdefault(doc["id"], [0, doc]); row[0] += 1 / (60 + rank + 1)
            scored = [tuple(v) for v in merged.values()]
        scored.sort(key=lambda x: -x[0])
        if documents is not None: scored = [(score, d) for score, d in scored if d.get("document") in documents]
        if getattr(self, "rerank_model", "") and scored:
            if not self._reranker: self._reranker = self._model(self.rerank_model, True)
            candidate = scored[:min(30, max(k * 3, k))]
            predictions = self._reranker.predict([(query, d["text"]) for _, d in candidate])
            ranked = sorted([(float(value), d) for value, (_, d) in zip(predictions, candidate)], key=lambda x: -x[0])
            scored = [(1.0 / (rank + 1), d) for rank, (_, d) in enumerate(ranked)]
        return [{**Evidence(d["title"], d["text"], "", [], d.get("date", ""), "", self.id, s, d["id"]),
                 **({"document": d["document"], "version": d["version"], "section": d["section"], "page": d["page"], "ocr": d["ocr"]} if "version" in d else {})} for s, d in scored[:k]]

    @staticmethod
    def _model(path, rerank):
        if not os.path.isabs(path) or not os.path.isdir(path):
            raise ValueError("Optional retrieval models must be existing absolute local directories")
        try:
            from sentence_transformers import SentenceTransformer, CrossEncoder
        except ImportError:
            raise ValueError("Optional semantic retrieval needs chatify[semantic]") from None
        # Explicit local paths and local_files_only prevent network model downloads.
        cls = CrossEncoder if rerank else SentenceTransformer
        return cls(path, local_files_only=True, trust_remote_code=False)
