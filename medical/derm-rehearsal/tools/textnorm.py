"""textnorm.py — the one normalization every quote and term check uses.

Quote and term matching is whitespace-, case-, and smart-quote-
insensitive, and nothing else: NFKC, curly quotes folded to ASCII,
casefold, whitespace runs collapsed. Term matching is whole-word
(a term never matches inside a longer word).
"""
import re
import unicodedata

_QUOTES = {
    "‘": "'", "’": "'", "‚": "'", "‛": "'",
    "′": "'", "“": '"', "”": '"', "„": '"',
    "‟": '"', "″": '"',
}


def norm(s):
    s = unicodedata.normalize("NFKC", s)
    s = "".join(_QUOTES.get(ch, ch) for ch in s)
    return re.sub(r"\s+", " ", s.casefold()).strip()


def contains_term(text, term):
    t = norm(term)
    if not t:
        return False
    return re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)",
                     norm(text)) is not None


def quote_in(quote, source):
    """Verbatim check, normalized: the quote must appear in source."""
    q = norm(quote)
    return bool(q) and q in norm(source)
