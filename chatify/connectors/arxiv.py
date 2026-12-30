"""arXiv Atom API (public). block.category narrows the search, e.g. eess.SP for signal processing."""
import re, time, threading, urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from .base import Evidence

NS = {"a": "http://www.w3.org/2005/Atom"}


# One connection and at least three seconds between request starts, shared by
# all connector instances in this process, including retries and failed calls.
# Multiple processes/machines must additionally coordinate their combined rate.
_request_lock = threading.Lock()
_next_request_at = 0.0


def _request(url):
    global _next_request_at
    with _request_lock:
        delay = _next_request_at - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        _next_request_at = time.monotonic() + 3.0
        with urllib.request.urlopen(url, timeout=25) as response:
            return ET.fromstring(response.read())


# Function words carry no topic. arXiv ANDs every term, so keeping them made a
# natural question ("Which of the papers above use multi-agent frameworks?")
# require every one of those words in one paper, which returns nothing.
STOPWORDS = frozenset("""
a an the of in on at to for from by with about into over after before between
and or but not is are was were be been being am do does did done can could should
would may might must will shall have has had this that these those there here
which what how why when where who whom whose it its they them their we us our you
your i me my he she his her than then so such as if while also more most other
some any each both few many much very just only own same too
above below use uses used using show shows shown list listed return returns returned
find tell say says explain explains mean means results records latest current today
""".split())


def content_terms(query):
    """The query's topic words, in order, without function words or single characters."""
    out = []
    for term in re.findall(r'"[^"\n]+"|[\w-]+', query or ""):
        bare = term.strip('"').lower()
        if term.startswith('"'):
            out.append(term)
        elif len(bare) < 2 or bare in STOPWORDS:
            continue
        else:
            out.append(term)
    return out


class Arxiv:
    def __init__(self, block):
        self.id, self.label, self.b = block["id"], block["label"], block

    def search(self, query, k=6, recent=False):
        # arXiv does not apply the field prefix to every unquoted word.
        # all:habitat fragmentation returned unrelated smart-home papers in live
        # qualification. Require each natural-language term; leave an explicit
        # arXiv field/Boolean expression intact for advanced callers.
        if re.search(r'\b[a-z_]+:|\b(?:AND|OR|ANDNOT)\b', query):
            expression = query
        else:
            terms = content_terms(query)
            expression = " AND ".join("all:" + term for term in terms) or "all:" + query
        q = urllib.parse.quote(expression)
        if self.b.get("category"):
            q += "+AND+cat:" + urllib.parse.quote(self.b["category"])
        order = "sortBy=submittedDate&sortOrder=descending" if recent else "sortBy=relevance"
        url = "https://export.arxiv.org/api/query?search_query=%s&max_results=%d&%s" % (q, k, order)
        for attempt in range(3):
            try:
                root = _request(url)
                break
            except (TimeoutError, urllib.error.URLError) as error:
                if isinstance(error, urllib.error.HTTPError) and error.code not in (429, 500, 502, 503, 504):
                    raise
                if attempt == 2:
                    raise
                time.sleep(3 * (attempt + 1))
        entries = root.findall("a:entry", NS)
        # arXiv documents API errors as HTTP-successful Atom entries. They are
        # source failures, never scholarly evidence, even if titled "Error".
        for entry in entries:
            identity = (entry.findtext("a:id", "", NS) or "").strip()
            parsed = urllib.parse.urlsplit(identity)
            if parsed.hostname in ("arxiv.org", "export.arxiv.org") and parsed.path.rstrip("/") == "/api/errors":
                raise ValueError("arXiv returned an API error instead of paper records")
        out, seen = [], set()
        for i, e in enumerate(entries):
            link = (e.findtext("a:id", "", NS) or "").strip()
            title = " ".join((e.findtext("a:title", "", NS) or "").split())
            if not link or not title or link in seen:
                continue
            seen.add(link)
            row = Evidence(title,
                                " ".join((e.findtext("a:summary", "", NS) or "").split()), link,
                                [a.findtext("a:name", "", NS) for a in e.findall("a:author", NS)][:6],
                                (e.findtext("a:published", "", NS) or "")[:4], "arXiv", self.id, 1.0 / (i + 1),
                                "arXiv:" + link.rsplit("/", 1)[-1])
            # Atom summary is an abstract, never proof of full-paper access.
            row["content_kind"] = "abstract" if row["text"] else "title_only"
            out.append(row)
        return out
