"""Search a folder of .md .txt .json .csv files with BM25. No network, no embeddings needed."""
import glob, hashlib, json, math, os, re, threading, time
from .base import Evidence
from ..path_safety import canonical_local_root

TOKEN = re.compile(r"[a-z0-9]{2,}")
STOP = set("the of and to in is are for on with that this as by an be or it at from was were which can".split())
# Question and auxiliary words carry no topic. Left in the query they match almost any
# passage and can rank a page that shares no subject with the question.
STOP |= set("why what how does do did have has had when where who whom whose if then than so but not no yes there here their them they we you your i me my our its about into over under more most".split())


def tokens(s):
    return [t for t in TOKEN.findall(s.lower()) if t not in STOP]


def _check_chunk_args(size, overlap):
    if size <= 0:
        raise ValueError("chunk size must be positive")
    if overlap < 0 or overlap >= size:
        raise ValueError("chunk overlap must be at least 0 and smaller than size")


def _normalize_newlines(text):
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _lines_within(line, size):
    """A single line longer than the budget is split on spaces; shorter lines pass through."""
    if size <= 0:
        raise ValueError("chunk size must be positive")
    if len(line) <= size:
        return [line]
    out, cur = [], ""

    def flush():
        nonlocal cur
        if cur:
            out.append(cur); cur = ""

    for word in line.split(" "):
        while len(word) > size:          # a token with no spaces: a JSON blob, a base64 line
            flush()
            out.append(word[:size]); word = word[size:]
        if not word:
            continue
        if cur and len(cur) + 1 + len(word) > size:
            flush()
        cur = (cur + " " + word) if cur else word
    flush()
    return out


def _is_table_separator(line):
    stripped = line.strip()
    return bool(stripped) and "-" in stripped and all(c in "|-: \t" for c in stripped)


def _split_long(paragraph, size, overlap):
    """Split one oversized paragraph on line boundaries, keeping every line whole.

    Overlap between pieces is one or two whole lines (a second line only when
    both fit the overlap budget), never a character tail cut through a table
    row. A markdown table header and its separator row are repeated atop
    every piece after the first, so a retrieved row still says what its
    columns mean. Only a single line that had to be word-split falls back to
    a word-boundary character tail, because it has no whole line to repeat.
    """
    units = []  # (text, is_a_whole_original_line)
    for line in paragraph.split("\n"):
        if len(line) <= size:
            units.append((line, True))
        else:
            units.extend((piece, False) for piece in _lines_within(line, size))
    header = []
    if (len(units) > 2 and units[0][1] and units[1][1] and "|" in units[0][0]
            and _is_table_separator(units[1][0])
            and len(units[0][0]) + 1 + len(units[1][0]) < size):
        header = units[:2]
    out, cur, cur_len = [], [], 0

    def seed_for(next_line):
        seed = []
        body = cur[len(header):] if header and cur[:len(header)] == header else list(cur)
        if overlap and body:
            if body[-1][1]:
                seed = [body[-1]]
                if (len(body) > 1 and body[-2][1]
                        and len(body[-2][0]) + 1 + len(body[-1][0]) <= overlap):
                    seed = [body[-2], body[-1]]
            else:
                tail = "\n".join(unit[0] for unit in cur)[-overlap:]
                # No word boundary in the tail means one unspaced token;
                # repeating a cut of it would only duplicate characters.
                if " " in tail:
                    seed = [(tail.split(" ", 1)[1], False)]
        seed = header + seed
        # The repeated header and overlap must leave room for the next line;
        # drop overlap first, then the header, rather than exceed the budget.
        while seed and sum(len(u[0]) for u in seed) + len(seed) + len(next_line) > size:
            seed = seed[:-1] if len(seed) > len(header) else []
        return seed

    for text, whole in units:
        if cur and cur_len + 1 + len(text) > size:
            out.append("\n".join(unit[0] for unit in cur))
            cur = seed_for(text)
            cur_len = sum(len(unit[0]) for unit in cur) + max(0, len(cur) - 1)
        cur.append((text, whole))
        cur_len += len(text) + (1 if len(cur) > 1 else 0)
    if cur:
        out.append("\n".join(unit[0] for unit in cur))
    return out


_PROVENANCE = re.compile(
    r"^(Source: https?://[^\n]+\nFetched: [^\n]+\nScope: [^\n]+)\n")


def chunks(text, size=900, overlap=120):
    """Chunks of at most `size` characters. Paragraphs are grouped while they fit; a paragraph
    larger than the budget is split on its own lines, because a table or a long section with no
    blank line used to become a single chunk that was cut before the model could see its rows.

    A leading Source/Fetched/Scope provenance block is repeated atop every
    piece, within the budget, so no retrievable passage loses where it came
    from or what it does not cover. CRLF input is normalized so no chunk
    carries a trailing carriage return."""
    _check_chunk_args(size, overlap)
    text = _normalize_newlines(text)
    header = _PROVENANCE.match(text.strip())
    if header and len(text.strip()) > size:
        prefix = header.group(1) + "\n"
        if len(prefix) < size:
            rest = text.strip()[header.end():]
            inner = size - len(prefix)
            return [prefix + piece for piece in
                    chunks(rest, size=inner, overlap=min(overlap, inner - 1))]
    paras, cur, out = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()], "", []
    for p in paras:
        for piece in ([p] if len(p) <= size else _split_long(p, size, overlap)):
            if cur and len(cur) + len(piece) + 2 > size:
                out.append(cur); cur = piece
            else:
                cur = (cur + "\n\n" + piece).strip() if cur else piece
    if cur:
        out.append(cur)
    return out


def _markdown_section_chunks(text, size=900):
    """Keep the leading source, fetch date and scope with split excerpt passages."""
    _check_chunk_args(size, 0)
    return chunks(_normalize_newlines(text).strip(), size=size)


def _heading_tokens(text):
    """The article title a passage opens with, as a token set."""
    m = _ARTICLE.match(text or "")
    return set(tokens(" ".join(m.group(2).split()))) if m else set()


_ARTICLE = re.compile(r"(?m)^[ \t]*([A-Z]?\d+(?:\.\d+)+)[ \t]+([A-Z][^\n]{2,90})$")


def _article_chunks(text, size=900):
    """Split a regulation at its article boundaries, so a title stays with its text.

    A fixed-size split cuts C3.10.10 in half and leaves the definitional sentence in a
    passage that no longer says what it defines, so a question about the thing the
    article names cannot reach it (29 Dec review, Formula One front and rear wings). The
    article number and title are repeated on every passage of that article.
    """
    _check_chunk_args(size, 0)
    text = _normalize_newlines(text)
    marks = list(_ARTICLE.finditer(text))
    if len(marks) < 3:
        return _markdown_section_chunks(text, size=size)
    out = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        head = "%s %s" % (m.group(1), " ".join(m.group(2).split()))
        body = text[m.end():end].strip()
        if not body:
            out.append(head)
            continue
        out += [head + "\n" + c for c in chunks(body, size=size)]
    # The document preamble rides with the first article rather than becoming its own
    # short passage: a 200-character header that repeats the document title outscores
    # real articles on length alone.
    lead = text[:marks[0].start()].strip()
    if lead and out:
        out[0] = lead + "\n" + out[0]
    elif lead:
        out = chunks(lead, size=size)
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
    m = re.match(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})\b", v)
    if m and m.group(2).lower()[:3] in {k[:3]: v2 for k, v2 in _MONTHS.items()}:
        mo = {k[:3]: v2 for k, v2 in _MONTHS.items()}[m.group(2).lower()[:3]]
        dy = int(m.group(1))
        return "%s-%02d-%02d" % (m.group(3), mo, dy) if 1 <= dy <= 31 else ""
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
        m = re.match(r"facts current as of\s+(.+?)(?:\s*\(|\.|$)", s, re.I)
        if m:
            d = _norm_date(m.group(1))
            if d:
                return d, "facts current as of"
    return "", ""

def document_attribution(raw):
    """Where the document says it came from, in its own words: a leading
    "Source: ..." line (publisher, article, URL, licence) and a "Fetched ..."
    line for when the copy was taken. Returns (attribution, url, retrieved);
    empty strings when the document carries no such header."""
    attribution = url = retrieved = ""
    seen = 0
    for line in raw.lstrip().splitlines():
        s = line.strip()
        if not s:
            continue
        seen += 1
        if seen > 8 or s.startswith("#"):
            if seen > 8:
                break
            continue
        m = re.match(r"source\s*:\s*(.+?)\s*$", s, re.I)
        if m and not attribution:
            attribution = m.group(1).strip().rstrip(".")
            u = re.search(r"https?://[^\s)>,]+", attribution)
            if u:
                url = u.group(0).rstrip(".,;")
            continue
        m = re.match(r"fetched\s*:?\s*(.+?)\s*$", s, re.I)
        if m and not retrieved:
            raw_date = m.group(1).strip().rstrip(".")
            retrieved = raw_date if re.match(r"\d{1,2}\s+[A-Za-z]+\s+\d{4}$", raw_date) else (_norm_date(raw_date) or raw_date)
    return attribution, url, retrieved


class LocalFiles:
    def __init__(self, block, base_dir="."):
        self.id, self.label = block["id"], block["label"]
        root = block.get("path", "docs")
        root = root if os.path.isabs(root) else os.path.join(base_dir, root)
        self.root = str(canonical_local_root(root))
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
        attribution, attribution_url, retrieved = document_attribution(raw)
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
            passages = (_article_chunks(body) if len(_ARTICLE.findall(body)) >= 3
                        else (_markdown_section_chunks(body) if path.endswith(".md") else chunks(body)))
            for c in passages:
                self.docs.append({"title": sec_title, "text": c, "tok": tokens(sec_title + " " + c),
                                  "id": "%s#%s%d" % (os.path.relpath(path, root), ("page-%d-" % page) if page else "", n), "document": os.path.relpath(path, root), "version": digest, "section": sec_title, "page": page, "ocr": ocr,
                                  "date": doc_date, "date_src": doc_date_src,
                                  "attribution": attribution, "attribution_url": attribution_url, "retrieved": retrieved})
                n += 1

    def section_titles(self, limit=400):
        """Headings this corpus names its own sections with.

        A question speaks the vocabulary of the asker ("front and rear wings
        contribute to downforce"), a regulation speaks its own ("Front Wing Adjuster
        System", "ARTICLE C11: BRAKE SYSTEM"). Searching with a title the document
        gave itself reaches the passage when the question's words do not.
        """
        out, seen = [], set()
        for d in self.docs:
            for m in re.finditer(r"\b(?:C\d+\.\d+|ARTICLE\s+[A-Z]?\d+)\s+([A-Z][^\n]{3,80})", d.get("text") or ""):
                title = " ".join(m.group(1).split())[:90]
                title = re.sub(r"\s+(and|or|the|of|to|for|in|on|with|a|an|by|is|are|must|may|shall)\b.*$", "", title).strip(" .;:,-")
                if title and title not in seen:
                    seen.add(title); out.append(title)
                    if len(out) >= limit:
                        return out
        return out

    def search(self, query, k=6, documents=None, recent=False):
        if hasattr(self, "_lock"):
            with self._lock:
                self.refresh()
                return self._search(query, k, documents)
        return self._search(query, k, documents)

    @staticmethod
    def _variants(term):
        """Word forms one query term may legitimately match: plural, past, participle.

        Without this a question asking what something looks like misses a passage that
        says how it looks, and a shorter passage that repeats the bare noun wins instead.
        """
        out = {term}
        for suffix in ("s", "es", "ed", "ing", "d"):
            out.add(term + suffix)
        if term.endswith("s") and len(term) > 3:
            out.add(term[:-1])
        # A question says "adjustable wings" while the regulation titles the article
        # "Front Wing Adjuster System". Without a shared stem the definition cannot be
        # reached from the question's own words (29 Dec review, front and rear wings).
        for suffix in ("able", "ible", "ers", "er", "ments", "ment", "tions", "tion", "sions", "sion", "ings", "ing", "ed", "es", "s"):
            if term.endswith(suffix) and len(term) - len(suffix) >= 4:
                stem = term[:-len(suffix)]
                out.add(stem)
                # The same stem wears other endings: "adjustable" and "adjuster" are one
                # idea, and the regulation titles the article with the second.
                for end in ("er", "ers", "ment", "ments", "able", "ing", "ed", "ion", "ions", "s"):
                    out.add(stem + end)
        return out

    def _search(self, query, k, documents=None):
        q = tokens(query)
        qsets = [self._variants(t) for t in q]
        # Only a rare term identifies the thing an article is named after. "Formula One"
        # appears in half this corpus, so a heading sharing those words is not a match
        # for a question about pit stops.
        query_idf = [max((self.idf.get(t, 0) for t in forms), default=0) for forms in qsets]
        strong_idf = 0.5 * max(query_idf) if query_idf else 0.0
        scored = []
        for d in self.docs:
            if documents is not None and d.get("document") not in documents: continue
            tf = {}
            for t in d["tok"]:
                tf[t] = tf.get(t, 0) + 1
            s = 0.0
            for forms in qsets:
                matched = [t for t in tf if t in forms]
                if not matched:
                    continue
                weight = sum(tf[t] for t in matched)
                idf = max(self.idf.get(t, 0) for t in matched)
                s += idf * weight * 2.2 / (weight + 1.2 * (0.25 + 0.75 * len(d["tok"]) / (self.avg or 1)))
            # A passage that opens with an article named after the thing the question
            # asks about is the definition, and it outranks prose that merely repeats the
            # question's own words. Live 29 Dec review: the FIA technical rules were
            # reported as giving no detail about adjustable front wings, while C3.10.10
            # and C3.11.6 define both systems.
            head = _heading_tokens(d["text"])
            overlap = 0
            if head:
                for forms, weight in zip(qsets, query_idf):
                    if weight >= strong_idf and any(t in head for t in forms):
                        overlap += 1
            if s > 0 or overlap >= 2:
                scored.append((s, d, overlap))
        if getattr(self, "semantic_model", "") and self.docs:
            if not self._semantic:
                self._semantic = self._model(self.semantic_model, False)
            if self._vector_revision != self.revision:
                self._vectors = self._semantic.encode([d["title"] + " " + d["text"] for d in self.docs], normalize_embeddings=True)
                self._vector_revision = self.revision
            vector = self._semantic.encode([query], normalize_embeddings=True)[0]
            semantic = sorted([(sum(float(a) * float(b) for a, b in zip(v, vector)), d) for v, d in zip(self._vectors, self.docs) if documents is None or d.get("document") in documents], key=lambda x: -x[0])
            keyword = sorted(scored, key=lambda x: (-x[2], -x[0]))
            # Reciprocal rank fusion: do not compare unlike lexical/vector scales.
            merged = {}
            for ranking in (keyword, semantic):
                for rank, item in enumerate(ranking):
                    doc = item[1]
                    row = merged.setdefault(doc["id"], [0, doc]); row[0] += 1 / (60 + rank + 1)
            scored = [(row[0], row[1], 0) for row in merged.values()]
        scored.sort(key=lambda x: (-x[2], -x[0]))
        if documents is not None: scored = [row for row in scored if row[1].get("document") in documents]
        if getattr(self, "rerank_model", "") and scored:
            if not self._reranker: self._reranker = self._model(self.rerank_model, True)
            candidate = scored[:min(30, max(k * 3, k))]
            predictions = self._reranker.predict([(query, row[1]["text"]) for row in candidate])
            ranked = sorted([(float(value), row[1]) for value, row in zip(predictions, candidate)], key=lambda x: -x[0])
            scored = [(1.0 / (rank + 1), d, 0) for rank, (_, d) in enumerate(ranked)]
        return [{**Evidence(d["title"], d["text"], d.get("attribution_url", ""), [], d.get("date", ""), "", self.id, s, d["id"],
                            attribution=d.get("attribution", ""), retrieved=d.get("retrieved", "")), "date_src": d.get("date_src", ""),
                 **({"document": d["document"], "version": d["version"], "section": d["section"], "page": d["page"], "ocr": d["ocr"]} if "version" in d else {})} for s, d, _ov in scored[:k]]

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
