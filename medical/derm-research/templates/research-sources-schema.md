# Research source list and digest files, version 1

> Educational briefing only — not medical advice, not clinical
> decision support. Public sources only; no patient data anywhere.

The source list is **the learner's file**, not a module file. It
lives in her private research folder (default
`$XDG_STATE_HOME/muse-derm-research/research-sources.json`, else
`~/.local/state/muse-derm-research/`), outside the kit repository —
`tools/research.py` refuses a folder inside it
(`RESEARCH_STATE_IN_REPO`). The kit ships
`templates/research-sources.starter.json`, a synthetic FIXTURE list
that `research.py init` copies there on install. The real starter
entries are the Medical room's to draft and the learner's to edit.

Every field is named below; `research.py validate` refuses any
field not named here (`SOURCES_UNKNOWN_KEY`). The tables and the
code's key sets are checked against each other by the module's
tests. Validation is offline; `--check-live` adds one count request
per enabled source.

## file

| Field | Type | Notes |
|---|---|---|
| `about` | string | optional free text |
| `version` | int | `1` (required) |
| `timezone` | IANA zone name | the learner's; default `UTC`; the window is computed in it |
| `weights` | weights | optional; defaults below |
| `must_not_miss` | list of string | learner-editable terms; each hit in title or abstract adds points |
| `demote_terms` | list of string | learner-editable terms; each hit subtracts points, never hides |
| `why_top_n` | int 0–25 | how many top items get a generated line; default 25 |
| `per_query_cap` | int 1–1000 | PMIDs taken per source per run; default 200 |
| `sources` | list of source | required |

Term lists hold at most 200 unique, non-empty strings of at most
100 characters, matched case-folded on word boundaries.

## weights

| Field | Type | Notes |
|---|---|---|
| `source_match` | int 0–10 | points per source that matched the item; default 1 |
| `must_not_miss` | int 0–10 | points per must-not-miss term hit; default 2 |
| `demote` | int 0–10 | points off per demote-term hit; default 1 |
| `pub_type` | pub_type | bonus by PubMed publication type |

## pub_type

| Field | Type | Notes |
|---|---|---|
| `guideline` | int 0–10 | `Guideline`, `Practice Guideline`; default 3 |
| `systematic_review` | int 0–10 | `Systematic Review`, `Meta-Analysis`; default 2 |
| `rct` | int 0–10 | `Randomized Controlled Trial`; default 2 |

The best matching class counts once.

## source

| Field | Type | Notes |
|---|---|---|
| `id` | slug | lowercase `a-z0-9-`, unique, stable |
| `kind` | `journal` or `pubmed-query` | one fetch path: a journal is fetched as a PubMed ISSN query |
| `label` | string | shown in the digest |
| `enabled` | bool | off = not fetched |
| `weight` | int 1–3 | default 2 |
| `added_by` | `milton-starter` or `learner` | |
| `issn` | NNNN-NNNC | `journal` only; check digit verified |
| `query` | PubMed query | `pubmed-query` only |

A journal is ISSN-only on purpose: it follows the whole journal,
bounded by the 7-day window and the visible per-query cap. No
credentials in the file: an NCBI API key comes from the key store
(the `NCBI_API_KEY` environment variable the platform's vault sets),
never from here.

## Refusals

| Code | When |
|---|---|
| `SOURCES_UNREADABLE` | not readable JSON |
| `SOURCES_SCHEMA` | a field of the wrong type, range, or shape; a missing required field |
| `SOURCES_UNKNOWN_KEY` | a field not named above, at any level |
| `SOURCE_DUPLICATE_ID` | two sources share an id |
| `SOURCE_BAD_ISSN` | malformed ISSN or a wrong check digit |
| `QUERY_DATE_FILTER` | a date filter (`[dp]`, `[pdat]`, `[edat]`, `[crdt]`, `[mhda]`, their long forms, or a bare `YYYY/MM/DD:YYYY/MM/DD` range) in either kind; the window is the tool's |
| `QUERY_DATE_ONLY` | a query that is only a date filter |
| `QUERY_NO_TOPIC` | a `pubmed-query` with no topic: empty, or only filters (`[sb]`, `[la]`, `[pt]`, `[filter]`), operators, or numbers |
| `SOURCE_CREDENTIAL` | anything that looks like a key, token, or password |
| `STARTER_BUDGET` | more than 8 entries tagged `milton-starter` |
| `SOURCES_NONE_ENABLED` | a fetch with no enabled source |

## Run and digest refusals and audit codes

| Code | When |
|---|---|
| `FETCH_NOT_ALLOWED` | a request other than PubMed esearch / abstract-XML efetch on `eutils.ncbi.nlm.nih.gov` — full text, PMC, any other host; never swallowed |
| `DIGEST_ALL_SOURCES_FAILED` | every enabled source failed: no digest, no ledger change |
| `LEDGER_UNREADABLE` | `seen-pmids.json` is not a version 1 ledger |
| `RESEARCH_STATE_IN_REPO` | the private folder is inside the kit repository |
| `SOURCE_DOWN_SWALLOWED` | audit: a failed source is not shown as skipped |
| `TRUNCATION_HIDDEN` | audit: a capped source lacks its `truncated: N more` line and live search URL |
| `DEDUP_MISS` | audit: a PMID listed twice, or one an earlier digest listed |
| `ITEM_DROPPED` | audit: a ranked item is missing from the digest |
| `RANK_REORDERED` | audit: the digest order is not the rule score's order |
| `WHY_OUT_OF_SCOPE` | audit: a generated line past `why_top_n` |
| `WHY_NO_ABSTRACT` | audit: a generated line on an item with no abstract |
| `CREDENTIAL_LOGGED` | audit: an API key in the run file |
| `WHY_SCHEMA` | the model's output is not `{"lines": [{pmid, line}]}`, or a line has control characters |
| `WHY_UNKNOWN_PMID` | a line for a PMID the tool did not ask about |
| `WHY_DUPLICATE` | two lines for one PMID |
| `WHY_REORDERED` | the model returned lines out of the asked order (ignored: lines are placed by PMID) |
| `WHY_EMPTY` | an empty line |
| `WHY_TOO_LONG` | more than 25 words |
| `WHY_DIRECTIVE` | directive or prescriptive phrasing (`should`, `treat with`, `prescribe`, `start … therapy`, `switch … patients`, `give <dose>`, `use X for`, and kin) |
| `WHY_LINK` | a link in the line |
| `SAVE_BAD_PMID` | `save` with a non-numeric PMID |
| `SAVE_UNKNOWN_PMID` | `save` of a PMID no digest listed |
| `SAVE_BAD_NOTE` | a note over 500 characters or with control characters |
| `SAVED_UNREADABLE` | `saved.json` is not a version 1 saved list |
| `ROUTINE_BAD_DAY`, `ROUTINE_BAD_TIME`, `ROUTINE_BAD_TZ` | `routine` arguments out of range |

## Private files the tool writes

All in the learner's research folder, owner-only (0600), never in
the repository, never reported:

- `runs/run-<time>.json` — the fetch record: window, requests (API
  key redacted), per-source status / count / returned /
  `truncated_more` / live search URL, and the items (PubMed
  metadata and abstract; never full text).
- `digests/digest-YYYY-Www.md` — the digest. A second run in an
  already-digested ISO week writes `digest-YYYY-Www-manual-N.md`
  (or `-run-N` for a scheduled one) and says so in its header.
- `digests/digest-YYYY-Www.scores.json` — the sidecar: each item's
  rank, score breakdown, and line kind (`generated`,
  `no_abstract`, `lint_refused`, `metadata`).
- `seen-pmids.json` — `{version, pmids: {pmid: {first_listed,
  digest}}, last_digest}`; the single dedup mechanism, pruned at
  90 days, written only after a digest is written.
- `saved.json` — `{version, saved: [{pmid, title, url, saved_date,
  note?}]}`.
