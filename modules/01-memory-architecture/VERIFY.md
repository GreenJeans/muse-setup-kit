# Verify — Module 01: Memory Architecture

## At install

- [ ] The store exists: `MEMORY.md` (from the template, stamped), daily
      logs folder, `people/` and `groups/` with indexes — or, for a
      migration, existing pages carry the provenance header.
- [ ] `SCHEMA.md` is in place in the memory workspace.
- [ ] The linter runs and writes a report that opens with a run receipt;
      hash any memory page before and after the run — the linter changed
      nothing.
- [ ] `fidelity-test-log.md` exists; the planted discrepancy is on the
      excluded test page only, its true value is in the test log, and no
      live page contains a planted falsehood.
- [ ] The weekly linter job is scheduled and recorded in `JOBS.md`.
- [ ] *(Only for installs that run a drafting or extraction lane;
      otherwise skip.)* The span checker is wired into the drafting
      pipeline: run it over one staged draft and confirm a `spans.json`
      (or equivalent record) is produced, with a span — entry, offsets,
      entry hash — for every admitted claim.
- [ ] Span self-test: in a scratch copy of a source, (a) glue two
      fragments from different entries into one quote — the checker
      rejects it; (b) add a date or amount to a claim that its quote
      does not contain — the checker flags the token; (c) edit the
      source entry after a span is issued — verification reports the
      entry as stale rather than passing.
- [ ] Compiled-page headers carry all four schema fields
      (`schema_version`, `last_verified`, `sources`,
      `claims_requiring_verification`); the version stamps in
      `SCHEMA.md`, the procedures summary, and the long-term file's
      header agree.
- [ ] The form guard runs `--dry-run` clean against the committed
      store and writes a report naming the store it checked; the
      daily guard job is scheduled and recorded in `JOBS.md`.
- [ ] *(Only for installs that run a drafting or extraction lane;
      otherwise skip.)* The pre-ingest inbox folder exists, and the
      drop rule is recorded where the producing work will see it.
- [ ] `SCHEMA.md` carries a budget row for every memory file loaded
      every turn, each with a measured size and date; any file
      already over budget is either a stub-and-locator or has a
      recorded decision raising its budget.
- [ ] `SCHEMA.md` carries a derived-layer row for every derived
      layer the platform or install maintains, each with a named
      reader or marked as having none (no layers: record "none").

## Deferred

- [ ] **Supersession drill** (due: the first real fact change;
      fallback: 30 days after install — run the drill on a planted
      change if no real one has occurred): the live
      bullet is rewritten and the old claim appears under History /
      Superseded with superseded-by, date, and source.
- [ ] **Sample catches the plant** (due: first weekly fidelity sample).
- [ ] **Figure discipline** (due: first week): ask for an exact figure
      that exists only in a compiled page without a verify pointer; the
      agent goes to the source or says it cannot verify.
- [ ] **Span coverage** (due: first lane run after install): every claim
      the lane produced carries a verified span or an explicit fallback
      note; no claim rests on pasted quote text alone.
- [ ] **Form-guard drill** (due: first background-pass edit after
      install): strip a frontmatter field (or a History section) from
      a scratch page in the working tree; the guard restores it
      verbatim from the committed version and the report names the
      repair. Content wording is untouched.
- [ ] **Locator drill** (due: first week): ask a supersede-prone
      question whose search results surface a pre-change log entry
      above the current claim; the agent answers from the compiled
      page or live source, not the excerpt.
- [ ] **Compaction-loss spot check** (due: after the first compaction
      of a conversation that carried decisions; then on the audit
      cycle). Pick the conversations compacted since the last check.
      From each one's raw history — not its summary — extract the
      decision-class items: decisions, commitments, agreed figures,
      dates owed. Never copy credentials into the extraction. For
      each item, check where it survives now: memory, a file, the
      summary only, or nowhere. Report per conversation: lost of
      total, and summary-only of total — never a pooled bare count.
      Any lost item is restored from the raw history; any
      summary-only item is written to memory or a file now, and
      both count as findings against the summary-is-not-the-record
      rule.
- [ ] **Read-side test** (due: first week; then whenever a derived
      layer is added, and on the audit cycle). Before running
      anything, write down a set of retrieval queries drawn from
      real recent questions (ten or more), with where each answer
      should live. Run each against the whole retrieval stack and
      record which layer answered it — a compiled page, the raw
      log, a named derived layer, or none. A derived layer that
      answered none and whose named reader is not observed reading
      it is retired or labeled forensic-only in the register, with
      a keep decision and a review date. Queries are not edited
      after results are seen.
- [ ] **Budget drill** (due: the first weigh-in that finds a memory
      file over budget). The file becomes headlines plus pointers;
      every moved topic's full text, with its History or Superseded
      entries, is readable at its pointer; nothing the agent applies
      unprompted was reduced to a headline.
