"""textnorm.py — the one normalization every quote and term check uses.

Quote and term matching is whitespace-, case-, and smart-quote-
insensitive, and nothing else: NFKC, curly quotes folded to ASCII,
casefold, whitespace runs collapsed. Term matching is whole-word
(a term never matches inside a longer word).
"""
import re
import unicodedata
import urllib.parse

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


def fold(s):
    """Non-letter-run fold, for attribution, URL, and path checks:
    percent-decode, NFKC, casefold, every run of non-letters collapsed
    to one space.
    "fixture%27s-dermatosis.png" folds to "fixture s dermatosis png".
    CamelCase is not split (a known gap)."""
    s = urllib.parse.unquote(s)
    s = unicodedata.normalize("NFKC", s).casefold()
    return re.sub(r"[\W\d_]+", " ", s).strip()


def contains_folded(text, term):
    """Whole-token match of fold(term) inside fold(text). A term that
    folds to nothing (digits or punctuation only) never matches."""
    t = fold(term)
    if not t:
        return False
    return f" {t} " in f" {fold(text)} "
