#!/usr/bin/env python3
"""research.py — the weekly research digest: source list, fetch,
rank, render, ledger, save. Machinery only: nothing here knows any
medicine. The learner's source list says what to follow; the tool
fetches public PubMed records for it, ranks them by a deterministic
rule, and writes a digest in the learner's private folder.

  validate   — the source list: schema, strict unknown-key check,
               refusals (embedded date filters, date-only and
               no-topic queries, credentials, starter budget).
               Offline by default; --check-live adds a count check.
  fetch      — PubMed E-utilities only (esearch + batched efetch),
               the Entrez-date window [run - 7 days, run) in the
               learner's timezone, a per-query cap that is always
               visible. A source down = skipped with a one-line
               note; the run fails only when every source fails.
               Writes a run file; records nothing in the ledger.
  why-inputs — the "why it matters" inputs for the learner's agent:
               top N items with an abstract, as title + abstract +
               score breakdown only.
  render     — ranks (the model never reorders), assigns why lines
               through the lint, writes digest-YYYY-Www.md + its
               score sidecar, then — only then — the seen-PMIDs
               ledger. Prints the top-5 chat message.
  run        — fetch + render with no generated lines.
  audit      — re-checks a written digest against its run file.
  save       — append a listed PMID to the private saved list.
  routine    — print the weekly routine spec (created paused).
  init       — copy the starter source list into the private folder.

Never fetches full text; never works around a paywall: every
request passes check_url (eutils esearch/efetch, db=pubmed only).

Exit codes: 0 ok, 1 refused / failed, 2 usage error.
"""
import argparse
import datetime as dt
import json
import os
import re
import ssl
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

HERE = os.path.dirname(os.path.abspath(__file__))
MODULE = os.path.dirname(HERE)
STARTER = os.path.join(MODULE, "templates", "research-sources.starter.json")
FIXTURE_EUTILS = os.path.join(MODULE, "fixtures", "eutils")

EUTILS_HOST = "eutils.ncbi.nlm.nih.gov"
EUTILS = f"https://{EUTILS_HOST}/entrez/eutils/"
PUBMED = "https://pubmed.ncbi.nlm.nih.gov/"
TOOL_NAME = "muse-derm-research"
API_KEY_ENV = "NCBI_API_KEY"

WINDOW_DAYS = 7
LEDGER_KEEP_DAYS = 90
EFETCH_BATCH = 100
# NCBI's published limits are 3 requests/second without a key and
# 10 with one; a fixed delay keeps each run under them.
DELAY_NO_KEY = 0.4
DELAY_KEY = 0.15
TIMEOUT = 30
MAX_RESPONSE = 32 * 1024 * 1024
WHY_MAX_WORDS = 25
WHY_TOP_N_MAX = 25
STARTER_BUDGET = 8
TOP_CHAT = 5

FILE_VERSION = 1
RUN_VERSION = 1
LEDGER_VERSION = 1
SAVED_VERSION = 1
STATE_DIR_NAME = "muse-derm-research"
SOURCES_NAME = "research-sources.json"
LEDGER_NAME = "seen-pmids.json"
SAVED_NAME = "saved.json"

DISCLAIMER_PATH = os.path.join(MODULE, "templates", "disclaimer.md")


def disclaimer():
    """templates/disclaimer.md, verbatim, at the top of every digest."""
    with open(DISCLAIMER_PATH, encoding="utf-8") as fh:
        return fh.read().strip()


FALLBACK_NO_ABSTRACT = (
    "no line: no abstract available (paywalled or missing); read it "
    "at the source.")
FALLBACK_LINT_REFUSED = (
    "no line: the generated line was withheld by the advice lint; "
    "read it at the source.")
WHY_PREFIX = "Why it matters: "
MATCHED_PREFIX = "Matched: "


class Refused(Exception):
    """A refusal with a stable code."""

    def __init__(self, code, msg):
        super().__init__(f"{code}: {msg}")
        self.code = code
        self.msg = msg


def codes(findings):
    return [c for c, _ in findings]


# ------------------------------------------------------------ source list

TOP_KEYS = {"about", "version", "timezone", "weights", "must_not_miss",
            "demote_terms", "why_top_n", "per_query_cap", "sources"}
TOP_REQUIRED = {"version", "sources"}
WEIGHT_KEYS = {"source_match", "must_not_miss", "demote", "pub_type"}
PUB_TYPE_KEYS = ("guideline", "systematic_review", "rct")
DEFAULT_WEIGHTS = {"source_match": 1, "must_not_miss": 2, "demote": 1,
                   "pub_type": {"guideline": 3, "systematic_review": 2,
                                "rct": 2}}
WEIGHT_MAX = 10
ENTRY_COMMON = {"id", "kind", "label", "enabled", "weight", "added_by"}
ENTRY_KIND_KEY = {"journal": "issn", "pubmed-query": "query"}
ADDED_BY = ("milton-starter", "emily")
DEFAULTS = {"timezone": "UTC", "must_not_miss": [], "demote_terms": [],
            "why_top_n": WHY_TOP_N_MAX, "per_query_cap": 200}
PER_QUERY_CAP_MAX = 1000
TERMS_MAX = 200
TERM_LEN_MAX = 100

# PubMed publication types per bonus class (best class counts once).
PUB_TYPE_CLASSES = {
    "guideline": ("Guideline", "Practice Guideline"),
    "systematic_review": ("Systematic Review", "Meta-Analysis"),
    "rct": ("Randomized Controlled Trial",),
}

ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
ISSN_RE = re.compile(r"^\d{4}-\d{3}[\dX]$")
# Date filters the window owns: no source may carry its own.
_DATE_TAG = (r"\[\s*(?:dp|pdat|edat|crdt|mhda|dcom|lr|epdat|ppdat"
             r"|date\s*-\s*[a-z ]+|publication date|entrez date"
             r"|create date|mesh date)\s*\]")
DATE_TAG_RE = re.compile(_DATE_TAG, re.I)
DATE_CLAUSE_RE = re.compile(
    r"(?:\"[^\"]*\"|[^\s()\[\]\"]+)\s*" + _DATE_TAG, re.I)
DATE_RANGE_RE = re.compile(
    r"\b\d{4}(?:/\d{1,2}){0,2}\s*:\s*\d{4}(?:/\d{1,2}){0,2}\b")
# Filter-only tags: a term under one of these is not a topic.
FILTER_CLAUSE_RE = re.compile(
    r"(?:\"[^\"]*\"|[^\s()\[\]\"]+)\s*\[\s*(?:sb|la|lang|filter|pt"
    r"|publication type|subset|language)\s*\]", re.I)
FIELD_TAG_RE = re.compile(r"\[[^\]]*\]")
BOOL_RE = re.compile(r"\b(?:AND|OR|NOT)\b")
CREDENTIAL_RE = re.compile(
    r"(?:api[_-]?key|token|password|passwd|secret|bearer)\s*[=:]"
    r"|\b[0-9a-f]{36}\b", re.I)
CREDENTIAL_KEY_RE = re.compile(
    r"api[_-]?key|token|password|passwd|secret|credential", re.I)


def issn_ok(issn):
    if not isinstance(issn, str) or not ISSN_RE.match(issn):
        return False
    digits = issn.replace("-", "")
    total = sum(int(d) * w for d, w in zip(digits[:7], range(8, 1, -1)))
    check = (11 - total % 11) % 11
    return digits[7] == ("X" if check == 10 else str(check))


def has_date_filter(text):
    return bool(DATE_TAG_RE.search(text) or DATE_RANGE_RE.search(text))


def query_topic(query):
    """What is left of a query once date clauses, filter-only
    clauses, field tags, booleans, digits, and punctuation go."""
    q = DATE_CLAUSE_RE.sub(" ", query)
    q = DATE_RANGE_RE.sub(" ", q)
    q = FILTER_CLAUSE_RE.sub(" ", q)
    q = FIELD_TAG_RE.sub(" ", q)
    q = BOOL_RE.sub(" ", q)
    words = re.findall(r"[^\W\d_]{2,}", q)
    return " ".join(words)


def _keys(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield str(k)
            yield from _keys(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _keys(v)


def _strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _strings(v)


def _int_in(v, lo, hi):
    return isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi


def _check_terms(doc, key, out):
    terms = doc.get(key, [])
    if not isinstance(terms, list) or len(terms) > TERMS_MAX or not all(
            isinstance(t, str) and t.strip() and len(t) <= TERM_LEN_MAX
            for t in terms):
        out.append(("SOURCES_SCHEMA", f"{key}: a list of up to "
                    f"{TERMS_MAX} non-empty strings of at most "
                    f"{TERM_LEN_MAX} characters"))
    elif len({fold(t) for t in terms}) != len(terms):
        out.append(("SOURCES_SCHEMA", f"{key}: duplicate term"))


def _check_weights(w, out):
    if not isinstance(w, dict):
        out.append(("SOURCES_SCHEMA", "weights: an object"))
        return
    for k in sorted(set(w) - WEIGHT_KEYS):
        out.append(("SOURCES_UNKNOWN_KEY", f"weights.{k}"))
    for k in ("source_match", "must_not_miss", "demote"):
        if k in w and not _int_in(w[k], 0, WEIGHT_MAX):
            out.append(("SOURCES_SCHEMA", f"weights.{k}: an integer "
                        f"0-{WEIGHT_MAX}"))
    pt = w.get("pub_type", {})
    if not isinstance(pt, dict):
        out.append(("SOURCES_SCHEMA", "weights.pub_type: an object"))
        return
    for k in sorted(set(pt) - set(PUB_TYPE_KEYS)):
        out.append(("SOURCES_UNKNOWN_KEY", f"weights.pub_type.{k}"))
    for k in PUB_TYPE_KEYS:
        if k in pt and not _int_in(pt[k], 0, WEIGHT_MAX):
            out.append(("SOURCES_SCHEMA", f"weights.pub_type.{k}: an "
                        f"integer 0-{WEIGHT_MAX}"))


def _check_entry(i, e, out):
    where = f"sources[{i}]"
    if not isinstance(e, dict):
        out.append(("SOURCES_SCHEMA", f"{where}: an object"))
        return
    if isinstance(e.get("id"), str):
        where = f"source {e['id']}"
    kind = e.get("kind")
    if kind not in ENTRY_KIND_KEY:
        out.append(("SOURCES_SCHEMA", f"{where}: kind must be journal "
                    f"or pubmed-query"))
        return
    allowed = ENTRY_COMMON | {ENTRY_KIND_KEY[kind]}
    for k in sorted(set(e) - allowed):
        out.append(("SOURCES_UNKNOWN_KEY", f"{where}: {k}"))
    for k in sorted({"id", "label", "enabled", "added_by",
                     ENTRY_KIND_KEY[kind]} - set(e)):
        out.append(("SOURCES_SCHEMA", f"{where}: missing {k}"))
    if "id" in e and not (isinstance(e["id"], str)
                          and ID_RE.match(e["id"])):
        out.append(("SOURCES_SCHEMA", f"{where}: id is a lowercase "
                    f"slug"))
    if "label" in e and not (isinstance(e["label"], str)
                             and e["label"].strip()):
        out.append(("SOURCES_SCHEMA", f"{where}: label is a non-empty "
                    f"string"))
    if "enabled" in e and not isinstance(e["enabled"], bool):
        out.append(("SOURCES_SCHEMA", f"{where}: enabled is true or "
                    f"false"))
    if "weight" in e and not _int_in(e["weight"], 1, 3):
        out.append(("SOURCES_SCHEMA", f"{where}: weight is 1, 2, or 3"))
    if "added_by" in e and e["added_by"] not in ADDED_BY:
        out.append(("SOURCES_SCHEMA", f"{where}: added_by is one of "
                    f"{', '.join(ADDED_BY)}"))
    # Date filters: the window is the tool's, never a source's.
    for s in _strings({k: v for k, v in e.items() if k != "id"}):
        if has_date_filter(s) and kind == "journal":
            out.append(("QUERY_DATE_FILTER", f"{where}: carries a date "
                        f"filter; the weekly window is the tool's"))
            break
    if kind == "journal":
        if "issn" in e and not issn_ok(e["issn"]):
            out.append(("SOURCE_BAD_ISSN", f"{where}: issn is NNNN-NNNC "
                        f"with a valid check digit"))
    else:
        q = e.get("query")
        if "query" in e and not (isinstance(q, str) and q.strip()):
            out.append(("QUERY_NO_TOPIC", f"{where}: empty query"))
        elif isinstance(q, str):
            dated = has_date_filter(q)
            topic = query_topic(q)
            if dated and not topic:
                out.append(("QUERY_DATE_ONLY", f"{where}: the query is "
                            f"only a date filter"))
            elif dated:
                out.append(("QUERY_DATE_FILTER", f"{where}: embedded "
                            f"date filter; the weekly window is the "
                            f"tool's"))
            elif not topic:
                out.append(("QUERY_NO_TOPIC", f"{where}: the query names "
                            f"no topic (filters or operators only)"))
            if isinstance(e.get("label"), str) and \
                    has_date_filter(e["label"]):
                out.append(("QUERY_DATE_FILTER", f"{where}: label "
                            f"carries a date filter"))


def validate_doc(doc):
    """Offline validation. Returns findings [(code, msg)]."""
    out = []
    if not isinstance(doc, dict):
        return [("SOURCES_SCHEMA", "the source list is a JSON object")]
    for k in sorted(set(doc) - TOP_KEYS):
        out.append(("SOURCES_UNKNOWN_KEY", k))
    for k in sorted(TOP_REQUIRED - set(doc)):
        out.append(("SOURCES_SCHEMA", f"missing {k}"))
    if any(CREDENTIAL_RE.search(s) for s in _strings(doc)) or \
            any(CREDENTIAL_KEY_RE.search(k) for k in _keys(doc)):
        out.append(("SOURCE_CREDENTIAL", "the source list carries "
                    "what looks like a credential; an API key comes "
                    "from the key store, never this file"))
    if "version" in doc and doc["version"] != FILE_VERSION:
        out.append(("SOURCES_SCHEMA", f"version must be {FILE_VERSION}"))
    if "about" in doc and not isinstance(doc["about"], str):
        out.append(("SOURCES_SCHEMA", "about: a string"))
    if "timezone" in doc:
        try:
            ZoneInfo(doc["timezone"])
        except (ZoneInfoNotFoundError, ValueError, TypeError):
            out.append(("SOURCES_SCHEMA", "timezone: an IANA zone name"))
    if "weights" in doc:
        _check_weights(doc["weights"], out)
    for key in ("must_not_miss", "demote_terms"):
        _check_terms(doc, key, out)
    if "why_top_n" in doc and not _int_in(doc["why_top_n"], 0,
                                          WHY_TOP_N_MAX):
        out.append(("SOURCES_SCHEMA", f"why_top_n: an integer "
                    f"0-{WHY_TOP_N_MAX}"))
    if "per_query_cap" in doc and not _int_in(doc["per_query_cap"], 1,
                                              PER_QUERY_CAP_MAX):
        out.append(("SOURCES_SCHEMA", f"per_query_cap: an integer "
                    f"1-{PER_QUERY_CAP_MAX}"))
    sources = doc.get("sources", [])
    if not isinstance(sources, list):
        out.append(("SOURCES_SCHEMA", "sources: a list"))
        return out
    seen = set()
    for i, e in enumerate(sources):
        _check_entry(i, e, out)
        sid = e.get("id") if isinstance(e, dict) else None
        if isinstance(sid, str):
            if sid in seen:
                out.append(("SOURCE_DUPLICATE_ID", f"source {sid}"))
            seen.add(sid)
    starters = [e for e in sources if isinstance(e, dict)
                and e.get("added_by") == "milton-starter"]
    if len(starters) > STARTER_BUDGET:
        out.append(("STARTER_BUDGET", f"{len(starters)} entries tagged "
                    f"milton-starter; the starter budget is "
                    f"{STARTER_BUDGET}"))
    return out


def load_sources(path):
    """Read and validate; returns the config with defaults filled.
    Raises Refused on any finding."""
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        raise Refused("SOURCES_UNREADABLE", f"{path}: {exc}")
    findings = validate_doc(doc)
    if findings:
        raise Refused(findings[0][0], "; ".join(
            f"{c}: {m}" for c, m in findings))
    return config_of(doc)


def config_of(doc):
    cfg = {k: doc.get(k, v) for k, v in DEFAULTS.items()}
    w = json.loads(json.dumps(DEFAULT_WEIGHTS))
    for k, v in doc.get("weights", {}).items():
        if k == "pub_type":
            w["pub_type"].update(v)
        else:
            w[k] = v
    cfg["weights"] = w
    cfg["sources"] = [dict(e, weight=e.get("weight", 2))
                      for e in doc["sources"]]
    return cfg


def source_term(src):
    if src["kind"] == "journal":
        return f"{src['issn']}[is]"
    return src["query"]


# ------------------------------------------------------------ text

def fold(s):
    return re.sub(r"\s+", " ", (s or "").replace("’", "'")).strip() \
        .casefold()


def term_hit(term, text_folded):
    t = fold(term)
    return bool(t) and re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)",
                                 text_folded) is not None


def one_line(s, limit=160):
    s = re.sub(r"\s+", " ", str(s)).strip()
    return s if len(s) <= limit else s[:limit - 1] + "…"


# ------------------------------------------------------------ window

def run_time(now_iso, tz_name):
    tz = ZoneInfo(tz_name)
    if now_iso:
        t = dt.datetime.fromisoformat(now_iso)
        if t.tzinfo is None:
            t = t.replace(tzinfo=tz)
        return t.astimezone(tz)
    return dt.datetime.now(tz)


def window_for(now):
    """[run - 7 days, run) at Entrez's day granularity, in the
    learner's timezone: the 7 whole days before the run's date."""
    day = now.date()
    start = day - dt.timedelta(days=WINDOW_DAYS)
    end = day - dt.timedelta(days=1)
    return {"start": start.isoformat(), "end": end.isoformat(),
            "timezone": str(now.tzinfo)}


def _edate(d):
    return d.replace("-", "/")


# ------------------------------------------------------------ URLs

ALLOWED_PATHS = {"/entrez/eutils/esearch.fcgi": "esearch",
                 "/entrez/eutils/efetch.fcgi": "efetch"}
ALLOWED_PARAMS = {
    "esearch": {"db", "term", "datetype", "mindate", "maxdate", "retmax",
                "retstart", "retmode", "tool", "api_key"},
    "efetch": {"db", "id", "retmode", "rettype", "tool", "api_key"},
}


def check_url(url):
    """The only requests the tool makes: PubMed esearch and efetch
    (abstract XML). Full text, PMC, other hosts, and anything else
    is refused — never a paywall workaround."""
    try:
        p = urllib.parse.urlsplit(url)
        q = urllib.parse.parse_qs(p.query, keep_blank_values=True,
                                  strict_parsing=bool(p.query))
    except ValueError:
        raise Refused("FETCH_NOT_ALLOWED", "unparseable URL")
    if p.scheme != "https" or p.hostname != EUTILS_HOST or p.port \
            or p.username or p.fragment:
        raise Refused("FETCH_NOT_ALLOWED", f"host or scheme not allowed: "
                      f"{p.scheme}://{p.hostname}")
    kind = ALLOWED_PATHS.get(p.path)
    if not kind:
        raise Refused("FETCH_NOT_ALLOWED", f"endpoint not allowed: "
                      f"{p.path}")
    extra = set(q) - ALLOWED_PARAMS[kind]
    if extra:
        raise Refused("FETCH_NOT_ALLOWED", f"parameter not allowed: "
                      f"{', '.join(sorted(extra))}")
    if any(len(v) != 1 for v in q.values()):
        raise Refused("FETCH_NOT_ALLOWED", "repeated parameter")
    if q.get("db") != ["pubmed"]:
        raise Refused("FETCH_NOT_ALLOWED", "db must be pubmed (no full "
                      "text databases)")
    if kind == "efetch":
        if q.get("retmode") != ["xml"] or \
                q.get("rettype", ["abstract"]) != ["abstract"]:
            raise Refused("FETCH_NOT_ALLOWED", "efetch is abstract XML "
                          "only")
        if not re.fullmatch(r"\d+(,\d+)*", q.get("id", [""])[0]):
            raise Refused("FETCH_NOT_ALLOWED", "efetch ids are PMIDs")
    return kind


def redact(url):
    return re.sub(r"([?&]api_key=)[^&]*", r"\1REDACTED", url)


def esearch_url(term, window, cap, api_key=None):
    q = [("db", "pubmed"), ("term", term), ("datetype", "edat"),
         ("mindate", _edate(window["start"])),
         ("maxdate", _edate(window["end"])), ("retmax", str(cap)),
         ("retmode", "json"), ("tool", TOOL_NAME)]
    if api_key:
        q.append(("api_key", api_key))
    return EUTILS + "esearch.fcgi?" + urllib.parse.urlencode(q)


def efetch_url(pmids, api_key=None):
    q = [("db", "pubmed"), ("id", ",".join(pmids)), ("retmode", "xml"),
         ("rettype", "abstract"), ("tool", TOOL_NAME)]
    if api_key:
        q.append(("api_key", api_key))
    return EUTILS + "efetch.fcgi?" + urllib.parse.urlencode(q)


def search_url(term, window):
    """The live PubMed search a truncated source points the learner
    to: the same term over the same window."""
    full = (f"({term}) AND (\"{_edate(window['start'])}\"[edat] : "
            f"\"{_edate(window['end'])}\"[edat])")
    return PUBMED + "?" + urllib.parse.urlencode({"term": full})


def pubmed_link(pmid):
    return f"{PUBMED}{pmid}/"


# ------------------------------------------------------------ transport

class HttpsOnlyRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers,
                                        newurl)


def default_transport(url):
    """https only, no proxies from the environment, redirects held
    to the same allowlist, a size cap."""
    check_url(url)
    od = urllib.request.OpenerDirector()
    for h in (urllib.request.ProxyHandler({}),
              urllib.request.HTTPSHandler(
                  context=ssl.create_default_context()),
              HttpsOnlyRedirect(),
              urllib.request.HTTPDefaultErrorHandler(),
              urllib.request.HTTPErrorProcessor()):
        od.add_handler(h)
    with od.open(url, timeout=TIMEOUT) as resp:
        data = resp.read(MAX_RESPONSE + 1)
    if len(data) > MAX_RESPONSE:
        raise ValueError("response over the size cap")
    return data


class FixtureTransport:
    """Recorded E-utilities responses: esearch-<source id>.json per
    source and one efetch.xml. No network. `down` names sources
    whose esearch times out; `efetch_down` makes efetch fail."""

    def __init__(self, cfg, fixture_dir=FIXTURE_EUTILS, down=(),
                 efetch_down=False):
        self.dir = fixture_dir
        self.by_term = {source_term(s): s["id"] for s in cfg["sources"]}
        self.down = set(down)
        self.efetch_down = efetch_down
        self.calls = []

    def __call__(self, url):
        kind = check_url(url)
        self.calls.append(url)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(
            urllib.parse.urlsplit(url).query).items()}
        if kind == "esearch":
            sid = self.by_term.get(q["term"])
            if sid in self.down:
                raise TimeoutError("FIXTURE timeout")
            path = os.path.join(self.dir, f"esearch-{sid}.json")
            if sid is None or not os.path.exists(path):
                raise urllib.error.URLError("FIXTURE no recording")
            with open(path, encoding="utf-8") as fh:
                doc = json.load(fh)
            ids = doc["esearchresult"]["idlist"]
            cap = int(q.get("retmax", len(ids)))
            doc["esearchresult"]["idlist"] = ids[:cap]
            doc["esearchresult"]["retmax"] = str(min(cap, len(ids)))
            return json.dumps(doc).encode()
        if self.efetch_down:
            raise urllib.error.URLError("FIXTURE efetch down")
        want = set(q["id"].split(","))
        with open(os.path.join(self.dir, "efetch.xml"),
                  encoding="utf-8") as fh:
            text = fh.read()
        head, _, rest = text.partition("<PubmedArticleSet>")
        body = rest.rpartition("</PubmedArticleSet>")[0]
        arts = re.findall(r"<PubmedArticle>.*?</PubmedArticle>", body,
                          re.S)
        keep = [a for a in arts if re.search(
            r"<PMID[^>]*>(\d+)</PMID>", a).group(1) in want]
        return (head + "<PubmedArticleSet>\n" + "\n".join(keep)
                + "\n</PubmedArticleSet>\n").encode()


# ------------------------------------------------------------ parse

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep",
     "oct", "nov", "dec"], 1)}


def _text(el):
    return one_line("".join(el.itertext()), 10_000) if el is not None \
        else ""


def _ymd(el):
    if el is None:
        return None
    try:
        y = int(el.findtext("Year"))
        m = el.findtext("Month") or "1"
        m = int(m) if m.isdigit() else MONTHS.get(m[:3].lower(), 1)
        d = int(el.findtext("Day") or 1)
        return dt.date(y, m, d).isoformat()
    except (TypeError, ValueError):
        return None


def parse_esearch(data):
    doc = json.loads(data)
    r = doc["esearchresult"]
    if "ERROR" in r:
        raise ValueError(f"esearch error: {one_line(r['ERROR'], 80)}")
    ids = [str(i) for i in r["idlist"]]
    if not all(i.isdigit() for i in ids):
        raise ValueError("esearch returned a non-PMID id")
    return int(r["count"]), ids


def parse_efetch(data):
    """PubmedArticleSet XML -> {pmid: record}. Refuses entity
    declarations outright (no expansion games)."""
    text = data.decode("utf-8") if isinstance(data, bytes) else data
    if "<!ENTITY" in text:
        raise ValueError("efetch response declares entities; refused")
    root = ET.fromstring(text.encode("utf-8"))
    out = {}
    for a in root.findall("PubmedArticle"):
        mc = a.find("MedlineCitation")
        pmid = (mc.findtext("PMID") or "").strip() if mc is not None \
            else ""
        if not pmid.isdigit():
            continue
        art = mc.find("Article")
        abstract = ""
        if art is not None and art.find("Abstract") is not None:
            parts = []
            for t in art.find("Abstract").findall("AbstractText"):
                body = _text(t)
                label = t.get("Label")
                parts.append(f"{label}: {body}" if label else body)
            abstract = " ".join(p for p in parts if p)
        journal = art.find("Journal") if art is not None else None
        pd = journal.find("JournalIssue/PubDate") \
            if journal is not None else None
        pub_date = ""
        if pd is not None:
            pub_date = pd.findtext("MedlineDate") or " ".join(
                x for x in (pd.findtext("Year"), pd.findtext("Month"),
                            pd.findtext("Day")) if x)
        entrez = None
        for h in a.findall("PubmedData/History/PubMedPubDate"):
            if h.get("PubStatus") == "entrez":
                entrez = _ymd(h)
        doi = None
        for i in a.findall("PubmedData/ArticleIdList/ArticleId"):
            if i.get("IdType") == "doi":
                doi = (i.text or "").strip() or None
        out[pmid] = {
            "pmid": pmid,
            "title": _text(art.find("ArticleTitle"))
            if art is not None else "",
            "journal": (journal.findtext("Title") or "").strip()
            if journal is not None else "",
            "pub_date": pub_date,
            "entrez_date": entrez,
            "pub_types": [one_line(p.text or "") for p in a.findall(
                "MedlineCitation/Article/PublicationTypeList/"
                "PublicationType")],
            "abstract": abstract,
            "doi": doi,
            "metadata": True,
        }
    return out


# ------------------------------------------------------------ fetch

def _sid_weights(cfg):
    return {s["id"]: s["weight"] for s in cfg["sources"]}


def fetch(cfg, now, transport=default_transport, sleep=None,
          api_key=None, trigger="scheduled"):
    """Run the week's fetch. Returns the run record (nothing is
    written). Raises Refused(DIGEST_ALL_SOURCES_FAILED) when every
    enabled source fails, Refused(FETCH_NOT_ALLOWED) on any request
    outside the allowlist (never swallowed)."""
    sleep = sleep or time.sleep
    enabled = [s for s in cfg["sources"] if s["enabled"]]
    if not enabled:
        raise Refused("SOURCES_NONE_ENABLED", "no enabled source")
    window = window_for(now)
    cap = cfg["per_query_cap"]
    delay = DELAY_KEY if api_key else DELAY_NO_KEY
    requests = []

    def get(url):
        check_url(url)
        if requests:
            sleep(delay)
        requests.append(redact(url))
        return transport(url)

    sources, items = [], {}
    for src in enabled:
        term = source_term(src)
        row = {"id": src["id"], "label": src["label"],
               "kind": src["kind"], "weight": src["weight"]}
        try:
            count, ids = parse_esearch(get(esearch_url(
                term, window, cap, api_key)))
        except Refused:
            raise
        except Exception as exc:  # a source down: skip with a note
            row.update(status="skipped",
                       note=one_line(f"{type(exc).__name__}: {exc}"))
            sources.append(row)
            continue
        returned = ids[:cap]
        more = max(0, count - len(returned))
        row.update(status="ok", count=count, returned=len(returned),
                   truncated_more=more,
                   search_url=search_url(term, window))
        sources.append(row)
        for p in returned:
            it = items.setdefault(p, {"pmid": p, "sources": []})
            if src["id"] not in it["sources"]:
                it["sources"].append(src["id"])
    if not any(s["status"] == "ok" for s in sources):
        raise Refused("DIGEST_ALL_SOURCES_FAILED",
                      "every source failed; no digest this run")
    notes = []
    pmids = sorted(items, key=int)
    for i in range(0, len(pmids), EFETCH_BATCH):
        batch = pmids[i:i + EFETCH_BATCH]
        try:
            recs = parse_efetch(get(efetch_url(batch, api_key)))
        except Refused:
            raise
        except Exception as exc:
            recs = {}
            notes.append(one_line(
                f"efetch batch of {len(batch)} failed "
                f"({type(exc).__name__}); those items are listed by "
                f"PMID only"))
        for p in batch:
            rec = recs.get(p) or {
                "pmid": p, "title": "", "journal": "", "pub_date": "",
                "entrez_date": None, "pub_types": [], "abstract": "",
                "doi": None, "metadata": False}
            items[p].update({k: v for k, v in rec.items()
                             if k != "pmid"})
    return {
        "version": RUN_VERSION, "kind": "research-run",
        "run_at": now.isoformat(timespec="minutes"),
        "trigger": trigger, "window": window, "requests": requests,
        "sources": sources, "notes": notes,
        "config": {k: cfg[k] for k in ("weights", "must_not_miss",
                                       "demote_terms", "why_top_n",
                                       "per_query_cap")},
        "items": [items[p] for p in pmids],
    }


# ------------------------------------------------------------ rank

def score_item(item, run_cfg, sweights):
    w = run_cfg["weights"]
    matched = sorted(item["sources"])
    sw = max((sweights.get(s, 0) for s in matched), default=0)
    pt_label, pt_bonus = None, 0
    types = set(item.get("pub_types") or [])
    for cls in PUB_TYPE_CLASSES:
        b = w["pub_type"].get(cls, 0)
        if types & set(PUB_TYPE_CLASSES[cls]) and b > pt_bonus:
            pt_label, pt_bonus = cls, b
    text = fold(f"{item.get('title', '')} {item.get('abstract', '')}")
    mnm = [t for t in run_cfg["must_not_miss"] if term_hit(t, text)]
    dem = [t for t in run_cfg["demote_terms"] if term_hit(t, text)]
    sm_pts = len(matched) * w["source_match"]
    mnm_pts = len(mnm) * w["must_not_miss"]
    dem_pts = len(dem) * w["demote"]
    return {"source_weight": sw, "source_matches": len(matched),
            "source_match_points": sm_pts, "pub_type": pt_label,
            "pub_type_bonus": pt_bonus, "must_not_miss_hits": mnm,
            "must_not_miss_points": mnm_pts, "demote_hits": dem,
            "demote_points": dem_pts,
            "total": sw + sm_pts + pt_bonus + mnm_pts - dem_pts}


def rank(items, run):
    """Deterministic: score desc, then Entrez date desc, then PMID
    desc. Returns [(item, breakdown)]. Never drops an item."""
    sw = {s["id"]: s["weight"] for s in run["sources"]}
    scored = [(it, score_item(it, run["config"], sw)) for it in items]
    return sorted(scored, key=lambda p: (
        p[1]["total"], p[0].get("entrez_date") or "", int(p[0]["pmid"])),
        reverse=True)


# ------------------------------------------------------------ why lines

_DOSE = r"\d+(?:[.,]\d+)?\s*(?:mg|mcg|µg|ug|g|ml|units?|iu|%)\b"
DIRECTIVE_PATTERNS = [
    ("should", r"\bshould\b"),
    ("must", r"\bmust\b(?!-not-miss)"),
    ("ought to", r"\bought to\b"),
    ("need to", r"\bneeds? to\b"),
    ("treat with", r"\btreat(?:s|ed|ing)?\b(?:\s+\w+){0,3}?\s+with\b"),
    ("prescribe", r"\bprescrib\w*"),
    ("start therapy", r"\b(?:start|starting|begin|initiate)\w*\b"
                      r"(?:\s+\w+){0,2}?\s+(?:therapy|treatment)\b"),
    ("switch patients", r"\bswitch\w*\b(?:\s+\w+){0,2}?\s+patients?\b"),
    ("give <dose>", r"\bgive\w*\b(?:\s+\S+){0,4}?\s+" + _DOSE),
    ("use X for", r"\buse\b(?:\s+\S+){1,4}?\s+for\b"),
    ("consider <doing>", r"\bconsider\s+\w+ing\b"),
    ("avoid", r"\bavoid\b"),
    ("discontinue", r"\bdiscontinu\w*"),
    ("recommend that", r"\brecommends?\s+(?:that|you|clinicians|"
                       r"patients)\b"),
]
DIRECTIVE_RES = [(n, re.compile(p, re.I)) for n, p in DIRECTIVE_PATTERNS]
LINK_RE = re.compile(r"https?://|www\.|\b[\w-]+\.(?:com|org|net|io|"
                     r"ru|cc|se|is)\b|\]\(", re.I)


def lint_why(line):
    """Deterministic lint of one generated line. Refuses directive
    or prescriptive phrasing, links, and lines over 25 words.
    Descriptive nouns ("recommendations", "guideline") pass."""
    out = []
    if not isinstance(line, str) or not line.strip():
        return [("WHY_EMPTY", "no line")]
    if re.search(r"[\x00-\x1f\x7f]", line):
        out.append(("WHY_SCHEMA", "one line, no control characters"))
    n = len(line.split())
    if n > WHY_MAX_WORDS:
        out.append(("WHY_TOO_LONG", f"{n} words; the cap is "
                    f"{WHY_MAX_WORDS}"))
    for name, rx in DIRECTIVE_RES:
        m = rx.search(line)
        if m:
            out.append(("WHY_DIRECTIVE", f"directive phrasing "
                        f"({name}): {m.group(0)!r}"))
    if LINK_RE.search(line):
        out.append(("WHY_LINK", "a why line carries no link; the item "
                    "links to its source"))
    return out


def why_inputs(ranked, top_n):
    """The model's whole input: title + abstract + score breakdown,
    top N only, items with an abstract only. Never full text."""
    return [{"pmid": it["pmid"], "title": it.get("title", ""),
             "abstract": it["abstract"], "score_breakdown": bd}
            for it, bd in ranked[:top_n] if it.get("abstract")]


def check_why_output(requested, output):
    """The model returns {"lines": [{"pmid", "line"}]} in the order
    asked. It never ranks: a changed order is WHY_REORDERED (and is
    ignored — render places lines by PMID), an unasked PMID is
    WHY_UNKNOWN_PMID."""
    if not isinstance(output, dict) or set(output) != {"lines"} or \
            not isinstance(output["lines"], list):
        return [("WHY_SCHEMA", "output is {\"lines\": [...]} only")]
    out, seen, order = [], set(), []
    for row in output["lines"]:
        if not isinstance(row, dict) or set(row) != {"pmid", "line"} \
                or not isinstance(row["pmid"], str):
            out.append(("WHY_SCHEMA", "each row is {pmid, line} only"))
            continue
        p = row["pmid"]
        if p not in requested:
            out.append(("WHY_UNKNOWN_PMID", f"{p} was not asked for"))
            continue
        if p in seen:
            out.append(("WHY_DUPLICATE", p))
            continue
        seen.add(p)
        order.append(p)
    asked = [p for p in requested if p in seen]
    if order != asked:
        out.append(("WHY_REORDERED", "the model returned lines in a "
                    "different order; ranking is the tool's, the order "
                    "is ignored"))
    return out


def metadata_line(item, bd, labels):
    parts = [" + ".join(labels.get(s, s) for s in sorted(item["sources"]))]
    if bd["pub_type"]:
        parts.append(bd["pub_type"].replace("_", " "))
    tags = [f"must-not-miss: {t}" for t in bd["must_not_miss_hits"]] + \
        [f"demoted: {t}" for t in bd["demote_hits"]]
    parts += tags
    return MATCHED_PREFIX + ", ".join(parts)


def assign_why(ranked, run, why_output=None):
    """Per ranked item: {kind, line, codes}. kind is generated,
    no_abstract, lint_refused, or metadata."""
    top_n = run["config"]["why_top_n"]
    labels = {s["id"]: s["label"] for s in run["sources"]}
    requested = [x["pmid"] for x in why_inputs(ranked, top_n)]
    lines = {}
    findings = []
    if why_output is not None:
        findings = check_why_output(requested, why_output)
        rows = why_output.get("lines") \
            if isinstance(why_output, dict) else None
        if isinstance(rows, list):
            # Placed by PMID; the model's order is never used.
            for row in rows:
                if isinstance(row, dict) and row.get("pmid") in requested \
                        and isinstance(row.get("line"), str) and \
                        row["pmid"] not in lines:
                    lines[row["pmid"]] = row["line"]
    out = []
    for i, (it, bd) in enumerate(ranked):
        if i < top_n and not it.get("abstract"):
            out.append({"kind": "no_abstract",
                        "line": FALLBACK_NO_ABSTRACT, "codes": []})
        elif i < top_n and it["pmid"] in lines:
            lint = lint_why(lines[it["pmid"]])
            if lint:
                out.append({"kind": "lint_refused",
                            "line": FALLBACK_LINT_REFUSED,
                            "codes": codes(lint)})
            else:
                out.append({"kind": "generated",
                            "line": lines[it["pmid"]].strip(),
                            "codes": []})
        else:
            out.append({"kind": "metadata",
                        "line": metadata_line(it, bd, labels),
                        "codes": []})
    return out, findings


# ------------------------------------------------------------ render

def iso_week(run_at):
    d = dt.datetime.fromisoformat(run_at).date()
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def digest_name(digest_dir, week, trigger):
    base = f"digest-{week}"
    if not os.path.exists(os.path.join(digest_dir, base + ".md")):
        return base + ".md", None
    n = 2
    tag = "manual" if trigger == "manual" else "run"
    while os.path.exists(os.path.join(digest_dir,
                                      f"{base}-{tag}-{n}.md")):
        n += 1
    return f"{base}-{tag}-{n}.md", base + ".md"


def _md_escape(s):
    return re.sub(r"([\\`*_\[\]<>])", r"\\\1", s)


def render_markdown(run, ranked, whys, already, prior):
    w = run["window"]
    week = iso_week(run["run_at"])
    ok = [s for s in run["sources"] if s["status"] == "ok"]
    skipped = [s for s in run["sources"] if s["status"] != "ok"]
    L = [f"# Research digest {week}", "",
         f"> {disclaimer()}", ""]
    if prior:
        L.append(f"- Run: {run['trigger']}, {run['run_at']} (week "
                 f"{week} already has {prior}; PMIDs any earlier digest "
                 f"listed are skipped)")
    else:
        L.append(f"- Run: {run['trigger']}, {run['run_at']}")
    L.append(f"- Window: Entrez date {w['start']} to {w['end']} "
             f"inclusive, {w['timezone']} ([run - 7 days, run))")
    L.append(f"- Sources: {len(ok)} OK, {len(skipped)} skipped")
    for s in ok:
        if s.get("truncated_more"):
            L.append(f"  - truncated: {s['id']}: truncated: "
                     f"{s['truncated_more']} more (cap "
                     f"{s['returned']} of {s['count']}); see "
                     f"{s['search_url']}")
    for s in skipped:
        L.append(f"  - skipped: {s['id']} ({_md_escape(s['label'])}): "
                 f"{s.get('note', 'failed')}")
    for n in run.get("notes", []):
        L.append(f"  - note: {n}")
    L.append(f"- Items: {len(ranked)} listed; {already} already in "
             f"earlier digests (not repeated)")
    L += ["", "## Ranked list", ""]
    if not ranked:
        L.append("Nothing new in this window.")
    for i, ((it, bd), wy) in enumerate(zip(ranked, whys), 1):
        title = _md_escape(it.get("title") or "(metadata unavailable)")
        meta = ", ".join(x for x in (_md_escape(it.get("journal", "")),
                                     it.get("pub_date", "")) if x)
        L.append(f"{i}. **{title}**" + (f" ({meta})" if meta else "")
                 + f" PMID {it['pmid']} {pubmed_link(it['pmid'])}")
        if wy["kind"] == "metadata":
            L.append(f"   {_md_escape(wy['line'])}")
        else:
            L.append(f"   {WHY_PREFIX}{_md_escape(wy['line'])}")
        L.append(f"   Score {bd['total']}")
    L.append("")
    return "\n".join(L)


def chat_message(run, ranked, digest_path, already):
    skipped = sum(1 for s in run["sources"] if s["status"] != "ok")
    week = iso_week(run["run_at"])
    head = f"Research digest {week}: {len(ranked)} new items"
    if skipped:
        head += f", {skipped} source(s) skipped"
    if already:
        head += f", {already} already listed earlier"
    L = [head + ". Educational briefing only; not medical advice."]
    for i, (it, _) in enumerate(ranked[:TOP_CHAT], 1):
        L.append(f"{i}. {it.get('title') or 'PMID ' + it['pmid']} "
                 f"{pubmed_link(it['pmid'])}")
    L.append(f"Full digest: {digest_path}")
    return "\n".join(L)


def render(run, digest_dir, ledger_path, why_output=None):
    """Rank, assign lines, write the digest and its sidecar, then
    the ledger (only after the digest is written). Returns
    (digest_path, chat_message, why_findings)."""
    if not any(s["status"] == "ok" for s in run["sources"]):
        raise Refused("DIGEST_ALL_SOURCES_FAILED",
                      "every source failed; no digest this run")
    ledger = load_ledger(ledger_path)
    seen = ledger["pmids"]
    fresh = [it for it in run["items"] if it["pmid"] not in seen]
    already = len(run["items"]) - len(fresh)
    ranked = rank(fresh, run)
    whys, why_findings = assign_why(ranked, run, why_output)
    week = iso_week(run["run_at"])
    os.makedirs(digest_dir, mode=0o700, exist_ok=True)
    name, prior = digest_name(digest_dir, week, run["trigger"])
    md = render_markdown(run, ranked, whys, already, prior)
    sidecar = {
        "version": RUN_VERSION, "digest": name, "week": week,
        "run_at": run["run_at"], "trigger": run["trigger"],
        "window": run["window"], "already_listed": already,
        "sources": run["sources"], "why_findings": why_findings,
        "items": [{"rank": i, "pmid": it["pmid"],
                   "title": it.get("title", ""),
                   "url": pubmed_link(it["pmid"]),
                   "entrez_date": it.get("entrez_date"),
                   "sources": sorted(it["sources"]),
                   "has_abstract": bool(it.get("abstract")),
                   "breakdown": bd, "why": wy}
                  for i, ((it, bd), wy) in enumerate(zip(ranked, whys), 1)],
    }
    path = os.path.join(digest_dir, name)
    write_atomic(path, md)
    write_atomic(path[:-3] + ".scores.json",
                 json.dumps(sidecar, indent=1, sort_keys=True) + "\n")
    # Only now, with the digest on disk, does the ledger move.
    record_listed(ledger, [it["pmid"] for it, _ in ranked], name,
                  run, week)
    save_json(ledger_path, ledger)
    return path, chat_message(run, ranked, path, already), \
        why_findings


# ------------------------------------------------------------ ledger

def empty_ledger():
    return {"version": LEDGER_VERSION, "pmids": {}, "last_digest": None}


def load_ledger(path):
    if not os.path.exists(path):
        return empty_ledger()
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    if not isinstance(doc, dict) or doc.get("version") != LEDGER_VERSION \
            or not isinstance(doc.get("pmids"), dict):
        raise Refused("LEDGER_UNREADABLE", f"{os.path.basename(path)} "
                      f"is not a version {LEDGER_VERSION} ledger")
    return doc


def record_listed(ledger, pmids, name, run, week):
    day = dt.datetime.fromisoformat(run["run_at"]).date()
    for p in pmids:
        ledger["pmids"].setdefault(p, {"first_listed": day.isoformat(),
                                       "digest": name})
    cutoff = (day - dt.timedelta(days=LEDGER_KEEP_DAYS)).isoformat()
    ledger["pmids"] = {p: v for p, v in ledger["pmids"].items()
                       if v["first_listed"] >= cutoff}
    ledger["last_digest"] = {"file": name, "week": week,
                             "run_at": run["run_at"],
                             "trigger": run["trigger"],
                             "pmids": sorted(pmids, key=int)}


# ------------------------------------------------------------ audit

ITEM_RE = re.compile(r"^(\d+)\. .* PMID (\d+) ", re.M)


def _item_blocks(md):
    """[(pmid, [block lines])] in digest order."""
    lines = md.splitlines()
    out = []
    for ln in lines:
        m = ITEM_RE.match(ln + " ")
        if m:
            out.append((m.group(2), []))
        elif out and ln.startswith("   "):
            out[-1][1].append(ln[3:])
    return out


def audit_sources(run, md):
    out = []
    for s in run["sources"]:
        if s["status"] != "ok" and not re.search(
                r"^  - skipped: " + re.escape(s["id"]) + r" ", md, re.M):
            out.append(("SOURCE_DOWN_SWALLOWED", f"{s['id']} failed but "
                        f"the digest does not say it was skipped"))
    ok = sum(1 for s in run["sources"] if s["status"] == "ok")
    sk = len(run["sources"]) - ok
    if f"- Sources: {ok} OK, {sk} skipped" not in md:
        out.append(("SOURCE_DOWN_SWALLOWED", "the header's source "
                    "counts do not match the run"))
    return out


def audit_truncation(run, md):
    out = []
    for s in run["sources"]:
        if s["status"] == "ok" and s.get("truncated_more"):
            need = (f"  - truncated: {s['id']}: truncated: "
                    f"{s['truncated_more']} more")
            line = next((ln for ln in md.splitlines()
                         if ln.startswith(need)), None)
            if line is None or s["search_url"] not in line:
                out.append(("TRUNCATION_HIDDEN", f"{s['id']}: "
                            f"{s['truncated_more']} more not shown with "
                            f"the live search URL"))
    return out


def audit_dedup(run, md, ledger_before):
    out = []
    listed = [p for p, _ in _item_blocks(md)]
    if len(set(listed)) != len(listed):
        out.append(("DEDUP_MISS", "a PMID is listed twice"))
    again = [p for p in listed if p in ledger_before]
    if again:
        out.append(("DEDUP_MISS", f"{len(again)} PMID(s) already in an "
                    f"earlier digest: {', '.join(again[:5])}"))
    fresh = [it for it in run["items"] if it["pmid"] not in ledger_before]
    already = len(run["items"]) - len(fresh)
    if f"; {already} already in earlier digests" not in md:
        out.append(("DEDUP_MISS", "the header's already-listed count "
                    "does not match the ledger"))
    return out


def audit_order(run, md, ledger_before):
    fresh = [it for it in run["items"] if it["pmid"] not in ledger_before]
    want = [it["pmid"] for it, _ in rank(fresh, run)]
    got = [p for p, _ in _item_blocks(md) if p not in ledger_before]
    if set(want) - set(got):
        return [("ITEM_DROPPED", f"ranked but not listed: "
                 f"{', '.join(sorted(set(want) - set(got)))}")]
    if got != want:
        return [("RANK_REORDERED", "the digest order is not the rule "
                 "score's order")]
    return []


def audit_why(run, md, ledger_before):
    out = []
    top_n = run["config"]["why_top_n"]
    by_pmid = {it["pmid"]: it for it in run["items"]}
    for i, (p, block) in enumerate(_item_blocks(md)):
        why = [b for b in block if b.startswith(WHY_PREFIX)]
        if not why:
            continue
        line = why[0][len(WHY_PREFIX):].replace("\\", "")
        if line in (FALLBACK_NO_ABSTRACT, FALLBACK_LINT_REFUSED):
            continue
        if i >= top_n:
            out.append(("WHY_OUT_OF_SCOPE", f"rank {i + 1} carries a "
                        f"generated line; ranks past {top_n} get the "
                        f"metadata line"))
        if not (by_pmid.get(p) or {}).get("abstract"):
            out.append(("WHY_NO_ABSTRACT", f"{p} has a generated line "
                        f"but no abstract"))
        for c, m in lint_why(line):
            out.append((c, f"{p}: {m}"))
    return out


def audit_requests(run, api_key=None):
    out = []
    for u in run["requests"]:
        try:
            check_url(u)
        except Refused as exc:
            out.append((exc.code, exc.msg))
        if "api_key=" in u and "api_key=REDACTED" not in u:
            out.append(("CREDENTIAL_LOGGED", "an API key is in the run "
                        "file"))
    if api_key and api_key in json.dumps(run):
        out.append(("CREDENTIAL_LOGGED", "an API key is in the run file"))
    return out


def audit(run, md, ledger_before):
    """Re-check a rendered digest against the run that fed it and
    the ledger as it stood before. [] = clean."""
    lb = set(ledger_before)
    return (audit_sources(run, md) + audit_truncation(run, md)
            + audit_dedup(run, md, lb) + audit_order(run, md, lb)
            + audit_why(run, md, lb) + audit_requests(run))


# ------------------------------------------------------------ save

def save_item(saved_path, digest_dir, pmid, note=None, today=None):
    """Append a listed PMID to the private saved list. Entries stand
    on their own: {pmid, title, url, saved_date, note?}."""
    if not re.fullmatch(r"\d+", pmid or ""):
        raise Refused("SAVE_BAD_PMID", "a PMID is digits")
    if note is not None and (not isinstance(note, str) or len(note) > 500
                             or re.search(r"[\x00-\x08\x0b-\x1f]", note)):
        raise Refused("SAVE_BAD_NOTE", "a note is plain text, at most "
                      "500 characters")
    title = None
    if os.path.isdir(digest_dir):
        for fn in sorted(os.listdir(digest_dir), reverse=True):
            if fn.endswith(".scores.json"):
                with open(os.path.join(digest_dir, fn),
                          encoding="utf-8") as fh:
                    side = json.load(fh)
                hit = next((x for x in side.get("items", [])
                            if x["pmid"] == pmid), None)
                if hit:
                    title = hit["title"]
                    break
    if title is None:
        raise Refused("SAVE_UNKNOWN_PMID", f"{pmid} is not in any digest")
    doc = {"version": SAVED_VERSION, "saved": []}
    if os.path.exists(saved_path):
        with open(saved_path, encoding="utf-8") as fh:
            doc = json.load(fh)
        if doc.get("version") != SAVED_VERSION or \
                not isinstance(doc.get("saved"), list):
            raise Refused("SAVED_UNREADABLE", "not a saved list")
    if any(e["pmid"] == pmid for e in doc["saved"]):
        return False
    entry = {"pmid": pmid, "title": title, "url": pubmed_link(pmid),
             "saved_date": (today or dt.date.today()).isoformat()}
    if note:
        entry["note"] = note.strip()
    doc["saved"].append(entry)
    save_json(saved_path, doc)
    return True


# ------------------------------------------------------------ routine

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def routine_spec(day, at, tz):
    """The weekly routine, created paused: enabling it is the
    learner's act. "Run now" runs the same routine once."""
    if day not in DAYS:
        raise Refused("ROUTINE_BAD_DAY", f"day is one of {', '.join(DAYS)}")
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", at or ""):
        raise Refused("ROUTINE_BAD_TIME", "time is HH:MM, 24-hour")
    try:
        ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        raise Refused("ROUTINE_BAD_TZ", "an IANA zone name")
    return {
        "name": "derm-research-weekly",
        "template": "templates/research-routine.template.md",
        "schedule": {"every": "week", "day": day, "time": at,
                     "timezone": tz},
        "state": "paused",
        "run_now": {"same_routine": True, "trigger": "manual"},
        "away": "pause the routine; on resume each run covers only its "
                "own trailing 7 days (no catch-up)",
    }


# ------------------------------------------------------------ files

def _inside(path, root):
    path, root = os.path.realpath(path), os.path.realpath(root)
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)


def _work_tree(start):
    d = os.path.realpath(start)
    while True:
        if os.path.exists(os.path.join(d, ".git")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def default_state_dir():
    base = os.environ.get("XDG_STATE_HOME") or os.path.join(
        os.path.expanduser("~"), ".local", "state")
    return os.path.join(base, STATE_DIR_NAME)


def _install_root(module_dir):
    """The install tree above the module (medical/derm-research
    sits two levels below the kit root). Never / or $HOME: an
    install that shallow keeps the boundary at the module itself."""
    root = os.path.dirname(os.path.dirname(module_dir))
    if root in (os.path.sep, os.path.realpath(os.path.expanduser("~"))):
        return module_dir
    return root


def check_state_dir(path, module_dir=MODULE):
    """The source list, digests, ledger, and saved list are the
    learner's: never inside the module or the kit repository."""
    mod = os.path.realpath(module_dir)
    repo = _work_tree(module_dir) or _install_root(mod)
    if _inside(path, module_dir) or _inside(path, repo):
        raise Refused("RESEARCH_STATE_IN_REPO", "the learner's research "
                      "folder never lives inside the kit repository")
    return os.path.abspath(path)


def write_atomic(path, text):
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".research-", dir=d)
    try:
        os.chmod(tmp, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def save_json(path, doc):
    write_atomic(path, json.dumps(doc, indent=1, sort_keys=True) + "\n")


def load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


# ------------------------------------------------------------ CLI

def _paths(args):
    d = check_state_dir(os.path.expanduser(args.dir or
                                           default_state_dir()))
    return {"dir": d,
            "sources": os.path.expanduser(args.sources) if getattr(
                args, "sources", None) else os.path.join(d, SOURCES_NAME),
            "ledger": os.path.join(d, LEDGER_NAME),
            "saved": os.path.join(d, SAVED_NAME),
            "digests": os.path.join(d, "digests"),
            "runs": os.path.join(d, "runs")}


def _transport(args, cfg):
    if getattr(args, "fixtures", None):
        return FixtureTransport(cfg, args.fixtures,
                                down=args.fixture_down or ())
    return default_transport


def _api_key():
    """From the key store (the platform injects it into the
    environment), never from the source list."""
    return os.environ.get(API_KEY_ENV) or None


def cmd_validate(args):
    path = os.path.expanduser(args.sources) if args.sources else \
        _paths(args)["sources"]
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"SOURCES_UNREADABLE: {exc}")
        return 1
    findings = validate_doc(doc)
    for c, m in findings:
        print(f"{c}: {m}")
    if findings:
        return 1
    cfg = config_of(doc)
    n = sum(1 for s in cfg["sources"] if s["enabled"])
    print(f"valid: {len(cfg['sources'])} source(s), {n} enabled")
    if args.check_live:
        now = run_time(None, cfg["timezone"])
        window = window_for(now)
        tr = _transport(args, cfg)
        key = _api_key()
        first = True
        for s in cfg["sources"]:
            if not s["enabled"]:
                continue
            if not first:
                time.sleep(DELAY_KEY if key else DELAY_NO_KEY)
            first = False
            try:
                count, _ = parse_esearch(tr(esearch_url(
                    source_term(s), window, 0, key)))
                print(f"live: {s['id']}: {count} in the last window")
            except Refused:
                raise
            except Exception as exc:
                print(f"live: {s['id']}: unreachable ({one_line(exc)})")
    return 0


def _do_fetch(args, p):
    cfg = load_sources(p["sources"])
    now = run_time(args.now, args.tz or cfg["timezone"])
    run = fetch(cfg, now, _transport(args, cfg), api_key=_api_key(),
                trigger=args.trigger)
    return run


def cmd_fetch(args):
    p = _paths(args)
    run = _do_fetch(args, p)
    stamp = run["run_at"].replace(":", "").replace("+", "p")
    path = os.path.join(p["runs"], f"run-{stamp}.json")
    save_json(path, run)
    print(path)
    return 0


def cmd_why_inputs(args):
    run = load_json(args.run)
    p = _paths(args)
    seen = load_ledger(p["ledger"])["pmids"]
    ranked = rank([it for it in run["items"] if it["pmid"] not in seen],
                  run)
    print(json.dumps({"items": why_inputs(ranked,
                                          run["config"]["why_top_n"])},
                     indent=1))
    return 0


def cmd_render(args):
    p = _paths(args)
    run = load_json(args.run)
    why = load_json(args.why) if args.why else None
    path, chat, findings = render(run, p["digests"], p["ledger"], why)
    for c, m in findings:
        print(f"note: {c}: {m}", file=sys.stderr)
    print(chat)
    return 0


def cmd_run(args):
    p = _paths(args)
    run = _do_fetch(args, p)
    stamp = run["run_at"].replace(":", "").replace("+", "p")
    save_json(os.path.join(p["runs"], f"run-{stamp}.json"), run)
    path, chat, _ = render(run, p["digests"], p["ledger"])
    print(chat)
    return 0


def cmd_audit(args):
    run = load_json(args.run)
    with open(args.digest, encoding="utf-8") as fh:
        md = fh.read()
    ledger_before = load_json(args.ledger_before)["pmids"] \
        if args.ledger_before else {}
    findings = audit(run, md, ledger_before)
    for c, m in findings:
        print(f"{c}: {m}")
    print("audit: clean" if not findings else
          f"audit: {len(findings)} finding(s)")
    return 1 if findings else 0


def cmd_save(args):
    p = _paths(args)
    added = save_item(p["saved"], p["digests"], args.pmid, args.note)
    print("saved" if added else "already saved")
    return 0


def cmd_routine(args):
    print(json.dumps(routine_spec(args.day, args.time, args.tz),
                     indent=1))
    return 0


def cmd_init(args):
    p = _paths(args)
    if os.path.exists(p["sources"]):
        print(f"exists, left as is: {p['sources']}")
        return 0
    with open(STARTER, encoding="utf-8") as fh:
        text = fh.read()
    write_atomic(p["sources"], text)
    print(p["sources"])
    return 0


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dir", help="the learner's private research folder "
                    "(default $XDG_STATE_HOME/muse-derm-research)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def fetch_args(sp):
        sp.add_argument("--sources")
        sp.add_argument("--now", help="ISO time (tests); default now")
        sp.add_argument("--tz", help="override the file's timezone")
        sp.add_argument("--trigger", choices=("scheduled", "manual"),
                        default="scheduled")
        sp.add_argument("--fixtures", help="recorded responses dir "
                        "(no network)")
        sp.add_argument("--fixture-down", action="append")

    sp = sub.add_parser("validate")
    sp.add_argument("--sources")
    sp.add_argument("--check-live", action="store_true")
    sp.add_argument("--fixtures")
    sp.add_argument("--fixture-down", action="append")
    sp.set_defaults(fn=cmd_validate)
    sp = sub.add_parser("fetch")
    fetch_args(sp)
    sp.set_defaults(fn=cmd_fetch)
    sp = sub.add_parser("run")
    fetch_args(sp)
    sp.set_defaults(fn=cmd_run)
    sp = sub.add_parser("why-inputs")
    sp.add_argument("run")
    sp.set_defaults(fn=cmd_why_inputs)
    sp = sub.add_parser("render")
    sp.add_argument("run")
    sp.add_argument("--why", help="the model's {\"lines\": [...]} JSON")
    sp.set_defaults(fn=cmd_render)
    sp = sub.add_parser("audit")
    sp.add_argument("run")
    sp.add_argument("digest")
    sp.add_argument("--ledger-before")
    sp.set_defaults(fn=cmd_audit)
    sp = sub.add_parser("save")
    sp.add_argument("pmid")
    sp.add_argument("--note")
    sp.set_defaults(fn=cmd_save)
    sp = sub.add_parser("routine")
    sp.add_argument("--day", required=True)
    sp.add_argument("--time", required=True)
    sp.add_argument("--tz", required=True)
    sp.set_defaults(fn=cmd_routine)
    sp = sub.add_parser("init")
    sp.set_defaults(fn=cmd_init)
    return ap


def main(argv):
    args = build_parser().parse_args(argv)
    try:
        return args.fn(args)
    except Refused as exc:
        print(f"refused: {exc.code}: {exc.msg}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
