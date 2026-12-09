# Module 01 — Memory Architecture

**Reads:** your memory files. **Writes:** a schema file, header stamps,
a linter and its reports, a form guard and its reports, span records
(spans.json) alongside staged drafts. **Network:** none. **Jobs:** one
weekly linter run (the weekly fidelity sample rides in it, with its
reserved slot); one daily form-guard run.
**Data classes:** personal, third-party. **Action classes:** none.

## Purpose

A personal agent's memory is a compiled wiki: raw material (conversations,
logs, documents) is distilled into pages the agent actually loads. Compilation
drifts. Pages accumulate stale claims stated in the present tense, figures
copied from other summaries, and contradictions nobody noticed. This module
is the discipline that keeps the compiled layer honest, distilled from a
schema in daily use in a working installation.

## The ideas

1. **Current state at the top; history below, never deleted.** When a fact
   changes, rewrite the live bullet and move the old claim to a History /
   Superseded section in the same edit, with what superseded it, the date,
   and the source. The present tense is a claim; keep it true.
2. **Exact figures come from source, never from a compiled page.** Amounts,
   dates, IDs, and counts are answered and acted on from the daily log or
   the live system. A compiled figure without a verify pointer is treated
   as absent. Sensitive figures (procedures §13) are never copied into
   pages or logs at all: memory records the holding's existence, its
   `(verify: ...)` pointer, and its review-by date, and the figure is
   read from the holding itself.
3. **Provenance is additive and cheap.** Pages carry a header (schema
   version, last verified, sources). Precise claims gain `(verify: ...)`
   pointers opportunistically. Guesses are tagged `[inference]` or
   `[hypothesis]` inline; untagged means fact.
4. **Lint proposes, never resolves.** A deterministic linter (plain code,
   read-only, same output every run) checks mechanical invariants: broken
   references, pages missing stamps, job names in procedures vs. the live
   scheduler, stale claims past their review-by date. Findings are
   candidates. A mind decides each one.
5. **Fidelity is sampled, not assumed.** Weekly, pick a few compiled claims
   at random and check them against their sources. Keep one known
   discrepancy as a standing test case — planted by the *user* (not the
   agent; a self-planted test is not blind) in a dedicated test page whose
   filename contains `fidelity-test`, which excludes it from the memory
   the agent loads and from the linter. The weekly sample reserves one
   slot for that page: the sampler's pool includes it even though the
   agent's loaded memory does not. The true value is recorded only in
   `memory/fidelity-test-log.md`. Never plant a false claim in a live
   page: the test exists to check the sampler, and a sampler that reads
   live pages would be trained on a lie. If the process can't catch the
   planted one, it isn't catching real ones either.
6. **Evidence is a span, not a copy.** When a machine drafts or extracts
   claims for the compiled layer — a migration pass, an ingest lane —
   each claim's evidence is stored as a span: the source entry, the
   character offsets inside it, and a hash of the entry's full text,
   recomputed on every verification. A span cannot cross an entry
   boundary, so a quote stitched from two passages is unrepresentable
   rather than merely detectable, and a later edit to the source entry
   breaks verification loudly instead of silently altering what a claim
   rests on. Add the containment check: the claim's hard tokens must
   appear inside its span. The reach is registered names (and
   multiword proper names), full dates, and numbers, compared by
   value — so a rounded restatement flags instead of passing.
   Outside it, by design: an unregistered single name, a month
   without a day, a number written as a word, a scale word riding
   on a contained number — and any added fact that is not a name,
   date, or amount at all. Those pass the checker untouched and
   stay the human-grade pass's catch. The check does not catch a
   misread sentence — the fidelity sample (idea 5) owns fairness —
   but it catches a claim quietly adding a checkable fact its
   evidence does not contain, a class a string-matching quote
   check structurally misses.
7. **Locators are not authorities.** Derived summaries (a nightly
   synthesis, a profile digest) and search excerpts point at claims;
   they never settle them. A derived summary never overrides a
   current-state compiled claim, and a search excerpt never settles a
   supersede-prone fact — a figure, a status, a version, a decision.
   The current claim often sits one result below a pre-change entry
   stating the old state in the present tense, so a log excerpt
   presenting an old state as current is a pointer to check, not an
   answer. Where a locator and a compiled page conflict, the page
   and the raw layer win, and the conflict is logged. The weekly
   sample checks one derived-summary claim per week against the raw
   layer.
8. **The summary is not the system.** When a long conversation is
   compacted, what survives is a property of the whole system, not of
   the summary. Decisions and commitments survive because they were
   written to memory or to a file when they happened; the summary is
   a locator that points at them, never the record of them. In one
   measured installation, nothing decision-class was lost across
   every compacted conversation checked, yet the summary alone carried
   only about four in five of the items that survived — memory and
   files carried the rest. A decision that lives only in a summary is
   one compaction away from gone. Survival is audited with
   denominators (lost of total, per conversation), never with a bare
   count of what was found.
9. **Every derived layer names its reader.** A derived memory layer —
   a search index, an embedding bank, a nightly digest, anything
   computed from the compiled or raw layers — exists to be read. Each
   one names its reader (the agent, a job, a person, a surface) and
   passes a read-side test: retrieval queries written down before the
   test runs, each scored by which layer actually answered it. A layer
   that answers nothing and is read by nothing is write-only waste
   that looks like infrastructure: it is retired, or kept only under
   an explicit forensic-only label with a keep decision and a review
   date. It is never maintained out of habit.

## Forgetting cleanly

Remembering has a counterpart. A topic can leave memory entirely, at the user's direction, and a good platform already knows how: ask the agent to forget something and it should plan before it deletes. Expect that shape, and distrust any agent that starts deleting without one.

This module installs no forget machinery. If your platform has no forget flow, the agent does not improvise one with direct deletions; it tells the user and stops.

**The flow.** If the request could match more than one topic, the agent stops and asks before listing anything. A request to forget triggers a read-only planning pass first: every place the topic lives (active memory, notes, preferences, goals, scheduled work, created items, dated logs, and History or Superseded entries) and anything that could write it back — a standing watch, a recurring job, a goal that would regenerate it. The plan comes back grouped in plain categories, irreversible steps flagged (a step is irreversible when the removal is not recoverable from a backup the user controls), limits stated. Silence, a partial yes, or a yes to a different scope counts as no. On an exact approval the producers stop first, then the copies are removed, then the result is verified fresh: "forgotten" is claimed only when a new search finds nothing active in the store and no producer remains; each named remainder is reported as a remainder, with its own process. Stopping a producer means disabling it; deleting its record is a copy removal, done in the copies step. Email, calendar entries, device records, and shared items are reachable but outside a forget request's scope; each needs a separate approval, and a forget request does not cover them. There is no bulk deletion: mixed files are edited, not truncated. Dated logs and History or Superseded entries are edited the same surgical way: the topic's sentences come out, the rest stays, and each edit is flagged irreversible in the plan. Where a log needs to show that a removal happened, leave a topic-free marker ("entry removed at user's request, YYYY-MM-DD"); that marker is the one sanctioned exception to raw authority and "never deleted". If the user would rather leave the logs untouched, the plan names them as a remainder instead.

A model request is one sentence: "Forget X — show me the plan first."

**Choose the right verb.** Not every removal is forgetting.

- **Supersede** when a fact changed and the trail matters. The default (idea 1): the live bullet is rewritten, the old claim moves to History with its date and source. Nothing is forgotten; the record stays honest.
- **Park** when a topic is dormant but may recur. Close the watches, shelve the ideas, keep the records. Nothing is deleted, and the topic can wake up intact.
- **Forget** when the topic should be gone entirely: the flow above, and only that flow.

This does not contradict "history below, never deleted." That rule governs how memory handles change on its own. Forgetting is the user's explicit instruction, carried out as a plan, never as agent housekeeping. The flow's surgical edit of dated logs and History entries is the one exception to the rule, and it runs on the same terms: in the plan, flagged, on the user's instruction.

**Honest limits.** Active memory, its derived copies, and its producers can be cleaned completely. What sits outside the agent's reach remains, named in the plan and never acted on: copies on other services, other people's copies, anything already published, and backups. A good plan names what remains instead of implying a total erasure, and each remainder has its own process. Where module 16 (Continuity & exit) is installed, the backup remainder has an exact bound: a forgotten item survives in dated backup sets for up to the rotation depth (`rotate` days, default 7), then ages out; there is no automated purge. A user who cannot wait deletes the older dated sets by hand, under a separate module 00 ticket, only after a fresh post-forget backup is verified.

**Why users ask.** Sometimes privacy. Just as often, hygiene: a dead interest left in memory keeps resurfacing in feeds, briefs, and proactive suggestions long after the user stopped caring. Forgetting takes a topic out of the agent's attention, not just out of its files.

## Standing context is a budget

The compiled layer loads into every session, so its size is a standing
cost — and, past a point, a standing risk: context spent on stale bulk
is context not spent on the work, and a store too large to hold in
view stops being reviewed at all. The growth-governor rule (a byte
budget per injected file, stub-and-locator as the default shape over
budget) is a standing rule of module 00's procedures; the
context-size review trigger is procedures §11. This module carries
the memory-file application.

**Memory-file budgets.** Every memory file loaded into every turn —
the curated long-term file, and any index or digest your platform
injects alongside it — carries a byte budget, recorded in the
schema's budget table with its last measured size and date. A good
starting budget is the file's size just after a deliberate trim:
trims without a governor regrow, and in one measured installation
the regrowth was visible within two days. The weigh-in runs on the
audit cycle; where the census (module 14) is installed, the periodic
weigh-in is its check, not this module's.

**Stub-and-locator.** A memory file over its budget becomes a stub:
a headline per topic and a pointer to a page holding the full text,
read on demand. Nothing is deleted — the full text moves, with its
History or Superseded entries, and the pointer is the stub's
`(verify: ...)`-style address. Content the agent must apply
unprompted (standing commitments, preferences that gate an action)
stays in full; if that content alone exceeds the budget, the budget
is raised by a decision recorded in the table, never met by cutting.
The budget obliges a reshaping, not a cut: the memory is itself a
control layer, and a hard ceiling would cut safety content first.

## Layout (adapt to your platform's conventions)

- A curated long-term memory file (current state + a Superseded section).
- Dated daily logs (raw material; the authority for exact figures —
  except §13-class figures, which live only in their holdings).
- One page per person and per group, with Facts and History sections.
- A `SCHEMA.md` stating the rules (template included), with the
  memory-file budget table and the derived-layer register.
- The linter under a tools folder, with its run receipts kept.
- The form guard under the same tools folder, with its reports kept —
  background write paths are trusted for content, never for form
  (schema rule 15).
- A pre-ingest inbox folder for long inbound prose awaiting
  quote-anchored extraction (schema, "The pre-ingest inbox").
- Spans recorded alongside staged drafts (a `spans.json` next to each
  checked draft), so the evidence for a compiled claim can be re-verified
  against its source at any time.

## Install

1. Copy `SCHEMA.template.md` to your memory workspace as `SCHEMA.md`.
2. **Fresh install (interview Q5a):** create the store —
   `memory/MEMORY.md` from `MEMORY.template.md`, a `memory/logs/` folder
   for dated daily logs, and `memory/people/` + `memory/groups/` folders
   with an `INDEX.md` in each (the linter
   excludes INDEX.md files by name — they are generated listings, not
   compiled pages). Create `memory/.lintignore` listing `SCHEMA.md`
   (the schema file is not a compiled page; without the ignore the
   linter flags it on a textbook install — run 32, F-29-6). Put the
   store under git (`git init` in the memory workspace, commit the
   initial store): the form guard compares the working tree against
   git HEAD, and its VERIFY check cannot run without a committed
   baseline (run 32, F-29-5). **Migrating (Q5b):** stamp existing
   compiled pages with the header (schema version, last_verified,
   sources) instead; pages without a stamp are legacy, and the
   most-loaded ones migrate first.
3. Install the reference linter (`tools/memory_lint.py` in this module —
   adapt its paths): it runs five checks — (a) every compiled page
   carries a provenance header, (b) live bullets containing figures carry
   a source or `(verify: ...)` pointer, (c) job names in the procedures
   exist in `JOBS.md`, the scheduler-of-record the wizard maintains,
   (d) time-bound claims whose review-by date has passed are
   flagged for re-verification or retirement, (e) the memory-schema
   version stamps in the schema file, the procedures summary, and the
   long-term file's header agree. It
   is read-only and writes only its report; every report opens with a
   run receipt (timestamp, the store scanned, files scanned, checks
   run, findings count). Its default paths resolve to the workspace
   it is installed into — the folder two levels above the script —
   never to your home directory: a default that silently lints a
   different store produces a valid-looking report about the wrong
   memory. Pass explicit flags to lint any other store, and check
   the receipt's named store before trusting a quiet report.
   Schedule it weekly and record the job in `JOBS.md`.
4. Create `memory/fidelity-test-log.md`; ask the user to plant one
   fidelity test case in a dedicated test page whose filename contains
   `fidelity-test` (excluded from loaded memory and from the linter): a
   harmless discrepancy between the test page and its cited source.
   Record the true value in the test log, wire the weekly sample to
   reserve one slot for the test page, and confirm the process finds
   the plant.
5. If anything machine-drafts claims for the store (a page migration, a
   pre-ingest extractor), install the span checker (`tools/span_evidence.py`
   in this module — an import-only library, no CLI; the pipeline
   calls it) in that pipeline: the drafter emits claims with quotes,
   the checker resolves each quote to a span, verifies the entry hash,
   and runs the token-containment check before a human-grade pass writes
   anything. Maintain the name registry the checker matches against —
   the compiled pages' subjects are the natural seed; an unregistered
   name is outside its reach, so the registry is part of the install,
   not an afterthought. Sources without stable entries (web pages, exports) keep a
   plain string-match check as fallback. Existing claims convert to
   spans opportunistically when next touched — never in a bulk rewrite.
6. Install the form guard (`tools/memory_form_guard.py` in this
   module) and schedule it daily, before any automated commit sweep
   over the store: it compares the working tree against the last
   committed state and restores stripped schema form verbatim —
   frontmatter fields, dropped Superseded entries, whole dropped
   History/Superseded sections — and reports everything else without
   touching it. Its default workspace is the folder two levels above
   the script, like the linter's; every report names the store it
   checked. A run that produces no report is a failure, not a pass.
7. Create the pre-ingest inbox folder. The drop rule: long inbound
   prose whose facts might later need citing, checking, or warning
   about is copied into the inbox as the last step of the work that
   produced or received it; an extraction lane drafts quote-anchored
   candidates from it, and a mind verifies each candidate before
   anything touches a compiled page. Excluded: structured data,
   same-pass time-sensitive work, secrets, and anything another
   surface already owns as its record.
8. Fill in the schema's two tables. **Budgets:** one row per memory
   file loaded every turn — budget, measured size, date. **Derived
   layers:** one row per derived layer the platform or the install
   maintains — what it is built from, its named reader, and its
   status (live, forensic-only with keep decision and review date,
   or retired). A layer with no reader you can name is entered as
   such and goes to the read-side test (VERIFY) before anything is
   built on it.

## Verify

See `VERIFY.md` in this module's folder for the checks, split into
at-install and deferred.
