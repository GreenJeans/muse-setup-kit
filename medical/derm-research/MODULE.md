# Field module medical/derm-research — Dermatology Research Digest

**Reads:** the learner's source list (research-sources.json, in her private research folder outside the kit repository), and public PubMed records for it: titles, abstracts, publication types, and dates, never full text.
**Writes:** in the learner's private research folder only, owner-only and never reported: a run file per fetch, a weekly digest (digest-YYYY-Www.md) with its score sidecar, the rolling seen-PMIDs ledger (seen-pmids.json, pruned at 90 days, written only after a digest is written), and the saved list (saved.json); plus one short chat message per digest.
**Network:** run time: tools/research.py calls PubMed E-utilities only (esearch and abstract-XML efetch on eutils.ncbi.nlm.nih.gov, https, no proxies from the environment), once a week and on run now, with a fixed delay under NCBI's no-key rate; an optional NCBI API key comes from the key store, never a file. validate is offline unless --check-live.
**Jobs:** one weekly routine (research-routine.template.md), created paused; run now runs the same routine.
**Data classes:** none. **Action classes:** none.

> **Educational briefing only.** Public research records for one
> learner's learning. Not medical advice. Not clinical decision
> support, and not a medical device; nothing in a digest is a
> recommendation for any patient. No patient data anywhere in this
> pillar. The full disclaimer is `templates/disclaimer.md`, at the
> top of every digest, verbatim.

## Purpose

A weekly briefing the learner reads: what is new in the sources she
follows, and what matters (R1). Her source list — journals and
PubMed queries — is hers to edit (R2). Each week covers its own 7
days; a missed week stays missed (R3). Everything the source list
returns is listed, ranked by relevance: the ranking is the filter,
nothing is hidden, only ordered (R4). Each item is a headline, one
line on why it matters, and a link to the source — a relevance
judgment, never a summary used as advice (R5). Her own agent runs
it on her install; no maintainer is in the weekly loop (R6).

This is a field-library module (library id `medical`), a sibling of
`medical/derm-rehearsal`, not part of it: Research fetches at run
time and runs a weekly job; Rehearsal does neither. It holds no
health-class data (`data_classes: [none]`): public bibliographic
records only. Research does not feed cases or cards.

## What ships, and what does not

- `tools/research.py` — the machinery: `validate`, `fetch`,
  `why-inputs`, `render`, `run`, `audit`, `save`, `routine`,
  `init`.
- `tools/battery.py` + `battery/faults.json` — the seeded-fault
  battery.
- `templates/research-sources-schema.md` — every source-list field,
  every refusal code, every private file.
- `templates/research-sources.starter.json` — a **synthetic FIXTURE**
  source list (fictional `0000-` ISSNs, fixture query terms).
  `research.py init` copies it into the learner's folder on install.
- `templates/why-it-matters-prompt.md` — the line-writer's role.
- `templates/research-routine.template.md` — the weekly routine,
  created paused.
- `templates/disclaimer.md` — shown verbatim on every digest.
- `fixtures/eutils/` — recorded synthetic E-utilities responses
  (fictional PMIDs `99000000x`) for tests and the battery.

It does **not** ship real journals or queries. The starter source
list — at most 8 entries tagged `added_by: milton-starter` — is a
clinical-judgment call the Medical room drafts after design and the
learner edits; it arrives as a reviewed change, never in this slice.

## How it works

- **Source list.** One learner-owned JSON file in her private
  research folder (default
  `$XDG_STATE_HOME/muse-derm-research/`), outside the kit
  repository: the tool refuses a folder inside it
  (`RESEARCH_STATE_IN_REPO`). Entries are `journal` (ISSN only,
  fetched as a PubMed ISSN query — one fetch path) or
  `pubmed-query`. `validate` is offline (schema + strict unknown
  keys) unless `--check-live`. It refuses embedded date filters in
  either kind, a date-only query, and a `pubmed-query` with no
  topic; a journal is ISSN-only on purpose. No credentials in the
  file.
- **Fetch.** PubMed E-utilities only: one `esearch` per enabled
  source, then `efetch` (abstract XML) in batches of 100 PMIDs.
  Every request passes an allowlist (`check_url`): esearch and
  abstract efetch on `eutils.ncbi.nlm.nih.gov`, `db=pubmed`. Full
  text, PMC, and any other host are refused (`FETCH_NOT_ALLOWED`),
  and that refusal is never swallowed. Never fetch full text, never
  work around a paywall. A fixed delay between requests keeps the
  run under NCBI's no-key rate; an API key, if the learner has one,
  comes from her key store (`NCBI_API_KEY`) and is redacted from
  every file.
- **Window.** Entrez date in `[run − 7 days, run)`, in her timezone,
  at Entrez's day granularity: the 7 whole days before the run's
  date. Printed in the digest header. Never "since last run".
- **Failures.** A source down or timed out is skipped with a
  one-line note in the header; the digest fails only when every
  source fails (`DIGEST_ALL_SOURCES_FAILED`: no digest, no ledger
  change). An efetch batch that fails leaves its items listed by
  PMID with a note — listed, not hidden.
- **Cap.** Each source takes at most `per_query_cap` PMIDs per run.
  A capped source gets a `truncated: N more` line with the live
  PubMed search URL for the same term and window.
- **Dedup.** One key, the PMID, across sources and across runs.
  The rolling `seen-pmids.json` ledger (pruned at 90 days) is the
  single mechanism, checked on every render and written only after
  the digest is written: a failed or aborted run records nothing.
  The header counts items skipped as already listed.
- **Ranking.** A deterministic rule score, computed by the tool:
  source weight (the best matching source's 1–3) + points per
  matching source + a publication-type bonus (guideline, systematic
  review, RCT, from PubMed's types; best class once) + points per
  must-not-miss term hit − points per `demote_terms` hit. Demoted
  items stay listed. Weights live in the source list, so the
  learner re-weights without a rebuild. Ties: Entrez date, newest
  first, then PMID, highest first. Each item's breakdown is in the
  digest's `.scores.json` sidecar. The model never reorders.
- **Why it matters.** Written by her agent at render time from
  `why-inputs` only — title + abstract + score breakdown, the top
  `why_top_n` (default 25) items that have an abstract. Each line
  is linted (`lint_why`): at most 25 words, no link, no directive or
  prescriptive phrasing (`should`, `treat with`, `prescribe`,
  `start … therapy`, `switch … patients`, `give <dose>`,
  `use X for`, and kin); descriptive nouns pass. Two distinct
  fallbacks: no abstract (paywalled or missing) and lint-refused.
  Rank 26+ (past `why_top_n`) and any item without a line get the
  deterministic `Matched: <sources>, <pub type>, <tags>` line.
  Lines are placed by PMID; the model's order is ignored and an
  out-of-order reply is flagged (`WHY_REORDERED`).
- **Digest.** `digest-YYYY-Www.md` in her folder: header (run,
  window, sources OK / skipped with notes, truncation lines, item
  count, already-listed count, disclaimer), then the full ranked
  list. Plus one chat message: top 5 and the digest path. A run in
  a week already digested is labelled in its header, writes
  `digest-YYYY-Www-manual-N.md`, and skips every PMID an earlier
  digest listed.
- **Save, no dismiss.** `save PMID [--note]` appends `{pmid, title,
  url, saved_date, note?}` to her private `saved.json`. There is no
  dismiss in v1: nothing hidden fits R4.
- **Audit.** `audit RUN DIGEST --ledger-before LEDGER` re-checks a
  written digest against its run: every failed source shown as
  skipped, every cap shown, no PMID repeated, the rule-score order,
  every generated line within scope and clean, every request on the
  allowlist, no key in the run file.

## Weekly routine

A kit routine (`templates/research-routine.template.md`), created
**paused** like the other kit routines: enabling it is the
learner's act. Weekly at her day and time, plus "run now" on the
same routine (`--trigger manual`). Away = pause; on resume each run
covers only its own trailing 7 days — no bulk catch-up.
`research.py routine --day DAY --time HH:MM --tz ZONE` prints the
spec.

## Install

Not installable yet. Before any install session, all of these must
be true:

1. This slice merged; the Medical room's starter source list
   drafted and reviewed (≤8 entries, `added_by: milton-starter`).
2. An install rehearsal on a non-learner agent, including a live
   `validate --check-live` and one real weekly run.

When those hold, install follows the wizard as for any field
module, with module 06 vetting recorded first: copy the package
verbatim, run the battery (`tools/battery.py`) and the module tests,
`research.py init`, create the routine paused, and walk
`VERIFY.md`.

## Verify

See `VERIFY.md`.
