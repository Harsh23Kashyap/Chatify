"""Everyday wording to source wording, for retrieval recall only.

A reader asks about "moons"; the passage that answers it says "natural
satellites". Keyword retrieval cannot bridge that on its own, so the answering
passage never reaches the evidence and the app withholds an answer it has
(live report 2026-12-21, SpaceChat "What are Mars's moons called?").

The map is deliberately tiny and hand-written: no model, no embeddings, and no
guessing beyond pairs whose meaning is the same in a factual source. It only
adds search queries; it never rewrites the question, the answer, or the
evidence, and it cannot make an unsupported answer appear - the support check
still decides.
"""

# (reader's word, source's word). Applied in both directions.
PAIRS = (
    ("moon", "satellite"),
    ("iss", "international space station"),
    ("heart attack", "myocardial infarction"),
    ("high blood pressure", "hypertension"),
)

MAX_VARIANTS = 3


def variants(query):
    """Queries with one everyday/source pair swapped, for extra searches.

    Returns [] when the query uses none of the pairs, so ordinary questions
    search exactly as they did before.
    """
    text = query or ""
    low = text.lower()
    out = []
    for a, b in PAIRS:
        for reader, source in ((a, b), (b, a)):
            if not reader or reader not in low:
                continue
            variant = _replace_word(text, reader, source)
            if variant and variant.lower() != low and variant not in out:
                out.append(variant)
    return out[:MAX_VARIANTS]


def _replace_word(text, old, new):
    """Replace whole words only, matching the reader's number and capitalisation."""
    import re
    pattern = re.compile(r"(?<![A-Za-z])" + re.escape(old) + r"(s|es)?(?![A-Za-z])", re.I)

    def keep_shape(match):
        plural = bool(match.group(1))
        word = new
        if plural and not word.endswith("s"):
            word += "s"
        elif not plural and word.endswith("s"):
            word = word[:-1]
        return word.capitalize() if match.group(0)[:1].isupper() else word

    return pattern.sub(keep_shape, text, count=1)


def terms(query):
    """The source-side words for pairs the query uses, for relevance judging.

    Same narrow map as variants(): it widens the vocabulary the relevance gate
    recognises, without adding any claim to the evidence.
    """
    low = (query or "").lower()
    out = []
    for a, b in PAIRS:
        for reader, source in ((a, b), (b, a)):
            if reader and reader in low:
                words = source.split()
                out.extend(words)
    return sorted(set(out))
