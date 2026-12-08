# Memory Schema

<!-- Template from the Muse Setup Kit. Adapt names to your platform. -->

Version: memory schema v1.4 (2026-11-24). This stamp, the stamp in
the procedures summary, and the stamp in the long-term file's header
must always agree; the linter fails loudly if they don't.

## Layers

- **Raw sources** — conversations, daily logs (the dated raw entries
  the compiled pages below are built from), documents, system outputs.
  Immutable once written; the authority for exact figures — with one
  carve-out: for sensitive records (procedures §13), the holding file
  is the authority, and a log is not a second home for the figures
  (rule 12).
- **Compiled pages** (summaries rewritten from the raw sources) — the
  memory the agent loads: a curated long-term
  file, one page per person and per group. Compiled pages are derived and
  may be wrong; sources outrank them.

**Purpose.** This memory exists so the user never has to re-explain their
life to their own agent, and so anything the agent acts on can be traced
to where it came from. The rules below protect those two purposes —
currency (what is true now is what is live) and provenance (where each
fact came from: who said it, when, in what source; nothing is
believed without an address). Where a case falls outside the rules,
decide by the purposes, and note the case so the rules can learn it.

**Version stamps.** The schema version stamp in this file, the stamp in
the procedures summary, and the stamp in the long-term file's header
must always agree; the linter fails loudly if they don't.

## Rules

1. **Current state at top.** Live sections contain only what is true now.
   When a fact changes, rewrite its bullet in place.
2. **Supersession in the same edit.** The replaced claim moves to
   `## History` (person/group pages) or `## Superseded` (the long-term
   file) with: superseded-by, date, and source. One home per claim — never
   leave the old and new versions both stated as current.
3. **Exact numbers, dates, amounts, and IDs** are answered and acted on
   from the daily log or the live source, never from a compiled page
   alone. A compiled figure without a `(verify: ...)` pointer (a note
   on the claim saying where to check it against the original record)
   is treated as absent. Sensitive figures are stricter still — rule 12: a compiled
   page records a holding's existence and pointer, never the figure.
4. **Provenance header** on every compiled page:
   `schema_version`, `last_verified` (date), `sources`,
   `claims_requiring_verification`. A page without a header is legacy
   and untrusted until stamped. `last_verified` is the last date the
   page's current-state claims were checked against a live source or
   the raw log — not the last edit date. `claims_requiring_verification`
   holds short labels for the claims carrying an exact number, date,
   amount, or ID — the claims rule 3 governs and the fidelity sample
   draws from. Queue hygiene: the list holds only claims whose accuracy
   has not been checked against their source. A value that was checked
   but goes stale (prices, moving figures) is not a queue entry: it
   carries its checked date in the page body with a recheck note, or a
   review-by date under rule 7. Clearing basis: a queue claim is
   cleared on one of three bases, recorded in the fidelity log with the
   date — **record** (checked against the daily log or the page's
   designated record), **live** (checked against a live source),
   **principal** (confirmed by the user). Research-tier claims
   (aggregator records, obituaries, self-reported profiles) clear on a
   record basis only when the page's text carries the same confidence
   hedge as the record ("probable", "self-reported", "per the
   2026-01-01 research"); the queue tracks fidelity to the record, and
   the hedge in the text carries the epistemic status. A claim the
   record itself leaves open stays queued.
   **Designated records:** a page or claim class may name a designated
   record — a workpaper outside the daily logs — as its source of
   truth, listed in `sources:` by path. For such pages, fidelity
   checks run against the designated record; the daily logs carrying
   only headlines for that matter is expected, not a gap. Verify
   pointers cite the record.
   **Frontmatter shapes:** person pages carry `first_name` /
   `last_name`; group pages carry `display_name`, `summary`, `rank`,
   `updated`, and an optional `aliases: [...]` — the member names and
   variants a source matcher should search the logs for. Both carry
   the four schema fields above. Tooling must not require person
   fields on group pages or group fields on person pages.
5. **Verify pointers.** Precise claims gain `(verify: <where the original
   lives>)` opportunistically — when the claim is written or next touched.
6. **Tag uncertainty inline.** `[inference]` and `[hypothesis]` mark
   claims that are not established fact. Untagged means fact. No numeric
   confidence scores, no decay functions, no auto-archiving.
7. **Time-bound claims** carry a review-by date instead of a
   score (format: `review-by: YYYY-MM-DD`, the marker in
   parentheses).
8. **One identity, several writers.** Other agents and background jobs
   produce *sources* (verbatim quotes, attributed). One identity verifies
   and writes the compiled store. Background write paths are attributed in
   version control (e.g. `[in-session]`, `[brief]`,
   `[background-unattributed]`).
9. **Hash-check before rewriting.** Before editing a compiled file in a
   session, confirm it hasn't changed since it was read; re-read if it has.
10. **Lint proposes, never auto-resolves.** Mechanical checks produce
    findings; supersession and contradiction decisions are made by a mind
    and recorded with provenance.
11. **Dates on compiled pages** use the user's home timezone.
12. **Sensitive records stay in their holdings** (procedures §13).
    Figures and details from financial, health, or third-party
    personal records are never copied into compiled pages *or* daily
    logs. What memory records is that a holding exists, where it
    lives, a `(verify: ...)` pointer to it, and its
    review-by date — the linter's review-by check reads
    compiled pages, which is what makes a local holding's review-by
    surface. Exact figures are read from the holding at need.
13. **Machine-drafted claims carry span evidence.** A claim produced by
    a drafting or extraction lane is admitted only with a span: source
    entry, character offsets within the entry, and the entry's hash,
    recomputed at verification. A quote that crosses an entry boundary
    cannot be represented and is rejected, not repaired. The claim's
    hard tokens must appear inside the span; a claim whose hard tokens
    are not contained is returned to the lane, never written. The
    check proves the evidence exists and contains the claim's hard
    tokens — its reach is registered names and capitalized multiword
    names, ISO and written full dates, and digit-written numbers
    compared by value; unregistered single names, bare months, and
    number-words sit outside it, by design. And it sees hard tokens
    only: a claim that adds a soft fact (a role, a reason, a
    relationship) passes it, and that class stays with the fidelity
    sample and the verifying mind.
    Whether the claim is a *fair reading* of the span is judged by the
    fidelity sample, not the checker. Sources without stable entries
    keep the string-match quote check as a fallback. Claims written
    before this rule convert to spans when next touched; there is no
    bulk conversion.
14. **Locators are not authorities.** Derived summaries — a nightly
    synthesis, a profile digest, any page written *about* the compiled
    layer — and search results sit on the same footing: they point at
    claims, they never settle them. A derived summary never overrides
    a stated preference or a current-state compiled claim; where they
    conflict, the compiled page and the raw layer win, and the
    conflict is logged for the linter. A search excerpt never settles
    a supersede-prone fact — a figure, a status, a version, a
    decision. On those, the compiled page or the live source decides
    before anything is acted on (rules 3 and 14 applied to retrieval).
    A log excerpt presenting an old state as current is a pointer to
    check, not an answer: the current claim often sits one result
    below a pre-change entry stating the old state in the present
    tense. The weekly fidelity sample checks one derived-summary
    claim per week against the raw layer.
15. **Form guard.** Background write paths are trusted for content,
    never for form. A deterministic guard compares the working tree
    against the last committed state and may repair verbatim from it
    only: (R1) rule-4 frontmatter fields stripped from a page whose
    committed version carries them; (R2) `## Superseded` entries
    present in the committed long-term file but missing live; (R4) a
    whole `## History` / `## Superseded` section present in the
    committed version but absent live, restored as the verbatim block
    (heading included) at the end of the live file. Everything else —
    version-stamp disagreement, a newly created page without a
    header — is report-only. A repair that cannot be written is
    recorded as blocked, with the exact payload, for the operator to
    apply. The guard never edits content wording, never resolves a
    contradiction, and never touches the raw layer. A reference
    implementation ships with this module
    (`tools/memory_form_guard.py`).
16. **Lifecycle and the raw layer.** When a page's `## History` or the
    long-term file's `## Superseded` passes roughly 2,500 words,
    entries older than 90 days move to an archive file (a
    `<page>.history.md` beside the person page; a superseded-archive
    file for the long-term file), leaving one pointer line. Manual,
    proposed by the linter, never automatic. Daily logs are
    append-only for the current day and immutable after local
    midnight; claim IDs in the raw layer are never recomputed.

## The pre-ingest inbox

Long inbound prose — a research report, a transcript, a pasted
document — should not enter memory on first reading. Copy it into a
pre-ingest inbox (a holding folder where new material waits, with its
source attached, before any of it enters memory) as the last step of
the work that produced or
received it, whenever its facts might later need citing, checking, or
warning about (long, unstructured, about people, projects, or
decisions; when genuinely unsure, drop it in). The point: no claim
enters memory without its source attached, and the first reading of a
long document is never the expensive one. An extraction lane (nightly,
or on demand) drafts quote-anchored candidates from the inbox —
span-checked under rule 13 where the tooling exists — and a mind
verifies each candidate before anything touches a compiled page.
Excluded from the inbox: structured data, same-pass time-sensitive
work, secrets, and anything another surface already owns as its
record.

## Memory-file budgets

Every memory file loaded into every turn carries a byte budget
(the standing rule is module 00's; this is its application to
memory). Weigh each file on the audit cycle and record the result
here. Over budget, the file becomes a stub-and-locator: a headline
per topic plus a pointer to a page holding the full text, read on
demand. Nothing is deleted; the full text moves with its History or
Superseded entries. Content the agent must apply unprompted
(standing commitments, preferences that gate an action) stays in
full — if that alone exceeds the budget, raise the budget by a
recorded decision, never by cutting.

| File | Budget (bytes) | Measured (bytes) | Measured on | Decision / note |
|---|---|---|---|---|
| <memory/MEMORY.md> | <n> | <n> | <YYYY-MM-DD> | <e.g. budget set after trim> |

## Summaries are not the record

A compaction summary, a session recap, or a handoff note is a
locator: it points at decisions, it never holds the only copy of
one. Decisions, commitments, and agreed figures are written to
memory or to a file in the same session they are made — not at
close-out, and not left for the summary to carry. Where a summary
and memory or a file disagree, memory and the file win (rule 14).
Survival across compaction is audited by sampling (VERIFY), counted
as lost of total per conversation, never as a bare count.

## Derived layers and their readers

A derived layer is anything computed from the compiled or raw
layers and kept (a file or index built from other memory files rather
than written directly): a search index, an embedding bank, a digest, a
synthesis. Each one is listed here with its named reader and passes
a read-side test: queries written down *before* the test runs, run
against the whole retrieval stack, each scored by which layer
actually answered. A layer that answers none of them and has no
reader you can observe reading it is retired (its producer stopped
first, then its copies) or kept under an explicit forensic-only
label with a keep decision and a review date. A layer with no row
here is unregistered, and nothing is built on it.

| Layer | Built from | Named reader | Last read-side test | Status |
|---|---|---|---|---|
| <search index> | <compiled pages + logs> | <the agent, at answer time> | <YYYY-MM-DD: k of n queries answered> | <live / forensic-only (keep decision, review date) / retired> |

No derived layers yet: keep the table with a single row —
`| none | — | — | — | no derived layers (recorded <YYYY-MM-DD>) |`
— so "none" is a recorded answer, not an empty table (run 32,
F-29-12).

## The linter (deterministic, read-only)

**Compiled pages** — the files the linter checks — are the curated
long-term file and the person/group pages. Daily logs, lint reports, and
test fixtures (the fidelity test page and log) live alongside them but
are not compiled pages and are excluded, as is anything matched by a
`.lintignore` file in the memory directory.

Minimum checks: header presence on compiled pages; figures without
pointers in live sections; jobs named in the procedures exist in
`JOBS.md` (the scheduler-of-record the wizard maintains); review-by
dates passed; version-stamp agreement across this file, the
procedures summary, and the long-term file's header. A reference implementation ships with this module
(`tools/memory_lint.py`). Every run writes a report that opens with a
run receipt — timestamp, files scanned, checks run, findings count —
and a run that produces no report is a failure, not a pass. Findings are
candidates for a mind to adjudicate, never auto-fixes. A healthy store
lints quiet: persistent findings mean the linter or the store is wrong,
and either way the discrepancy gets fixed, not tolerated.

## The span checker (deterministic, read-only)

The span checker is the tool that confirms a quoted piece of text
really appears in the source it claims.

Where a lane drafts claims (page migrations, ingest extractors), a
second deterministic checker resolves each draft claim's quote to a
span in its cited source, verifies the entry hash, and checks token
containment (rule 13). A reference implementation ships with this
module (`tools/span_evidence.py`). Like the linter, it proposes and
never writes: failures go back to the verifying mind with the reason
(not found, crosses entry, stale entry, token not contained).

## The fidelity test case

The fidelity test case is a standing check: a known error, planted on
purpose, that proves the weekly sample really catches errors.

One planted discrepancy is kept as a standing test of the weekly sample:
it lives on a dedicated test page that is excluded from the memory the
agent loads, and its true value is recorded in
`memory/fidelity-test-log.md`. It is never planted in a live page — live
sections state only what is true now (rules 1–2 admit no exceptions).
