"""Reference search sources: key-free Wikipedia/Crossref and keyed OpenAlex.

Shapes were checked against live responses on 5 Oct 2026. Each connector is tolerant of missing fields and
raises on network errors, which the pipeline reports as a source error without blocking other sources.
Crossref asks polite users to send a contact address; set `mailto` on the source block to do that.
OpenAlex keys come from the private store or OPENALEX_API_KEY. No key pauses searches.
"""
import html, json, os, re, time, urllib.parse, urllib.request, urllib.error
from .base import Evidence

UA = "chatify/1.0 (+https://github.com/Harsh23Kashyap/chatify)"


def _get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read(3000000).decode("utf-8", "replace"))
        except urllib.error.HTTPError as error:
            if attempt == 2 or error.code not in (429, 500, 502, 503, 504):
                raise
            time.sleep(attempt + 1)


def _clean(t):
    """Strip markup and decode entities.

    Crossref returns JATS abstracts with escaped entities, often double-encoded ("&amp;gt;" for ">"), so a single
    unescape leaves "&gt;" in the excerpt the reader sees. Decode, strip, then decode and strip again so tags
    revealed by the first decode are removed too.
    """
    s = html.unescape(str(t or ""))
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"<[^>]+>", " ", s)
    return " ".join(s.split())


class Wikipedia:
    def __init__(self, block):
        self.id, self.label, self.b = block["id"], block["label"], block
        self.lang = re.sub(r"[^a-z\-]", "", str(block.get("lang", "en")).lower()) or "en"

    def search(self, query, k=6, recent=False):
        # A disambiguation page lists every sense of a word (planet, singer,
        # company); as evidence it lets an answer cite the wrong sense. Drop
        # those pages unless the question asks about meanings, and fetch
        # headroom so dropping them does not shrink the evidence below k.
        # Service relevance order is otherwise preserved (see ranking tests).
        meanings = bool(re.search(r"\b(disambiguat\w*|meanings?|mean|refer to|different senses?)\b", query or "", re.I))
        q = urllib.parse.urlencode({"action": "query", "generator": "search", "gsrsearch": query, "gsrlimit": min(50, max(k, k * 2)), "prop": "extracts",
                                    "exintro": 1, "explaintext": 1, "exlimit": "max", "format": "json", "formatversion": 2, "redirects": 1})
        data = _get("https://%s.wikipedia.org/w/api.php?%s" % (self.lang, q))
        pages = (data.get("query") or {}).get("pages") or []
        pages = sorted((p for p in pages if isinstance(p, dict)), key=lambda p: p.get("index", 99))
        out = []
        for n, p in enumerate(pages):
            text = _clean(p.get("extract"))
            title = _clean(p.get("title"))
            if not (text and title):
                continue
            if not meanings and (title.lower().endswith("(disambiguation)")
                                 or re.search(r"\bmay (also )?refer to\b", text[:300], re.I)):
                continue
            url = "https://%s.wikipedia.org/wiki/%s" % (self.lang, urllib.parse.quote(title.replace(" ", "_")))
            out.append(Evidence(title, text[:1500], url, [], "", "Wikipedia", self.id, 1.0 / (len(out) + 1), "wiki:" + str(p.get("pageid", title))))
            if len(out) >= k:
                break
        return out


class Crossref:
    def __init__(self, block):
        self.id, self.label, self.b = block["id"], block["label"], block

    def search(self, query, k=6, recent=False):
        args = {"query": query, "rows": k, "select": "DOI,title,abstract,URL,issued,container-title,author"}
        if recent:
            args["sort"], args["order"] = "published", "desc"
        if self.b.get("mailto"):
            args["mailto"] = str(self.b["mailto"])[:200]
        data = _get("https://api.crossref.org/works?" + urllib.parse.urlencode(args))
        items = (data.get("message") or {}).get("items") or []
        out = []
        for n, it in enumerate(items):
            if not isinstance(it, dict):
                continue
            title = _clean((it.get("title") or [""])[0] if isinstance(it.get("title"), list) else it.get("title"))
            text = _clean(it.get("abstract"))
            if not title:
                continue
            year = ""
            try:
                year = str(it["issued"]["date-parts"][0][0] or "")
            except (KeyError, IndexError, TypeError):
                pass
            venue = _clean((it.get("container-title") or [""])[0] if isinstance(it.get("container-title"), list) else "")
            author_rows = it.get("author")
            authors = []
            for author in author_rows if isinstance(author_rows, list) else []:
                if not isinstance(author, dict):
                    continue
                name = " ".join(part.strip() for part in (author.get("given"), author.get("family"))
                                if isinstance(part, str) and part.strip())
                if name:
                    authors.append(name)
                if len(authors) == 6:
                    break
            row = Evidence(title, (text or title)[:1500], it.get("URL") or "", authors, year, venue or "Crossref", self.id, 1.0 / (n + 1), "doi:" + str(it.get("DOI", title[:40])))
            row["content_kind"] = "abstract" if text else "title_only"
            out.append(row)
        return out


def _abstract(inv):
    if not isinstance(inv, dict):
        return ""
    words = {}
    for w, pos in inv.items():
        for p in pos if isinstance(pos, list) else []:
            if isinstance(p, int):
                words[p] = w
    return " ".join(words[i] for i in sorted(words))


class SetupRequired(Exception):
    """A source that cannot answer until the app owner finishes a named setup step."""


class OpenAlex:
    def __init__(self, block):
        self.id, self.label, self.b = block["id"], block["label"], block

    def search(self, query, k=6, recent=False):
        args = {"search": re.sub(r"[?*]", " ", query).strip(), "per-page": k, "select": "id,title,publication_year,abstract_inverted_index,doi,authorships,primary_location"}
        if recent:
            args["sort"] = "publication_date:desc"
        from .. import secrets
        key = secrets.saved("catalog:openalex") or os.environ.get("OPENALEX_API_KEY", "")
        if not key:
            raise SetupRequired("OpenAlex needs a free API key before it can search here. The app owner can add one in Settings under Source keys.")
        args["api_key"] = key
        data = _get("https://api.openalex.org/works?" + urllib.parse.urlencode(args))
        out = []
        for n, it in enumerate(data.get("results") or []):
            if not isinstance(it, dict) or not it.get("title"):
                continue
            title = _clean(it["title"])
            text = _abstract(it.get("abstract_inverted_index"))
            authors = [((a.get("author") or {}).get("display_name") or "") for a in (it.get("authorships") or []) if isinstance(a, dict)][:6]
            src = (((it.get("primary_location") or {}).get("source")) or {}).get("display_name") or "OpenAlex"
            row = Evidence(title, (text or title)[:1500], it.get("doi") or it.get("id") or "", [a for a in authors if a], it.get("publication_year") or "", src, self.id, 1.0 / (n + 1), "openalex:" + str(it.get("id", title[:40])))
            if not text:
                row["content_kind"] = "title_only"
            out.append(row)
        return out
