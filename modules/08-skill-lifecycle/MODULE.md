# Module 08 — Skill Lifecycle

**Reads:** session transcripts, your custom skills and the third-party
skills you install, the decision queue, scheduled-job records.
**Writes:** staged proposals (never live skills directly), a
skill-usage ledger, decision-queue items, an archive folder for retired
skills, a pointer line in the agent's main instruction file (added at
the Lite install), and, at Full, a capture-count log (one line per
sweep run), a labeled-prompt routing suite, and a routing eval-results
log (one line per scorer run, kept beside that run's results file).
**Network:** none. **Jobs:** none at the
Lite tier; at Full, one nightly session-review sweep and one weekly
curator run.
**Data classes:** personal, third-party. **Action classes:** none.

## Purpose

An agent that can write its own skills will, over time, write too many,
let the good ones rot, and — if its writes land unreviewed — quietly
rewrite its own instructions. This module is the lifecycle that keeps
self-modification useful and safe: a review rubric that captures lessons
while a session is fresh, a staged-diff approval path the user clears
like any other decision, and a deterministic curator that retires what
is no longer used without ever deleting it.

The patterns are adapted from **Hermes Agent** (Nous Research, MIT) —
its background skill reviewer and its curator. One deliberate
divergence: Hermes ships its write-approval gates **off** by default
and biases its reviewer to "be active — a pass that does nothing is a
missed opportunity." This module inverts both. **Gates on, and "nothing
to save" is a neutral outcome.** A reviewer pressured to produce will
produce noise; a gate left off turns that noise into live instructions.

## Tiers

This module installs at one of two tiers. **Lite is the default**;
Full is an upgrade, offered under the conditions below.

- **Lite** — Pattern 1's in-session and explicit triggers only, plus
  Pattern 2's staged-diff approval, Pattern 4's intake as a
  discipline, and Pattern 5's hand-checked description hygiene, with
  its labeled prompts kept inside each `proposal.md`. No tools, no scheduled jobs, no
  usage ledger, no shadow week: staging happens in sessions the user
  is present for, so the rollout gate the shadow week provides for
  the sweep is unnecessary. Staging expiry (14 days) still applies;
  with no runner, the agent checks staged ages whenever it files or
  applies a proposal and expires what is overdue, logging it.
  Everything Lite needs is discipline plus a staging folder.
- **Full** — everything in this module: the nightly sweep backstop,
  Pattern 3's curator with its ledger and its two reference tools,
  Pattern 5's labeled-prompt suite with its frozen holdout, scorer,
  and linter, the shadow-week rollout, and the 30-day review. Offer
  Full when the user has **5 or more installed skills** (custom and
  third-party counted together), when Lite proposals are
  being missed between sessions (the user says so, or corrections
  visibly recur), when scheduled jobs show recurring judgment that
  nothing captures (the feed rule, Pattern 1), or when the user
  asks. Below that scale the sweep
  and curator cost more attention than the skills they watch.

Upgrading Lite → Full is Install steps F1–F5 below; nothing Lite
built is redone.

Reading this module at Lite: Patterns 1, 2, 4, and 5 are yours.
Pattern 3, Pattern 5's suite subsection, the Rollout section, and the
curator's brief-reporting line under Pattern 3 are Full-only and are
labeled as such where they start — a Lite installer can skip them on
a first read.

## Pattern 1 — The session review (capture)

The highest-value skill signals are single-session: a correction, a
frustration, a fix that was just verified. A cross-session batch loop
sees them only if they recur. This pattern reviews one session at a
time, close to the event, and **stages** what it finds. It never writes
a live skill.

### Triggers (in order of value)

1. **In-session, at the moment of signal (primary).** When the user
   corrects the agent, or a non-trivial fix is verified, the agent runs
   the rubric below before closing the task and stages a proposal in
   the same session if it fires. No machinery — a discipline plus a
   staging folder.
2. **Nightly sweep (backstop; Full tier only).** A scheduled job scans the day's
   sessions one by one (never pooled — pooling is the platform-level
   loop's job, below), runs the same rubric, and stages anything the
   in-session pass missed. It also reads the scheduled-work channel
   (the feed rule, below). Silent unless it stages something or
   fails; a failed run is flagged like any other job's.
3. **Explicit.** The user asks for a session to be reviewed; the agent
   runs the pass on the spot.

Not adopted from the source system: a nudge to self-write after any
long task. Task size is not a signal; corrections, verified fixes, and
recurrence (the feed rule, below) are.

### The scheduled-work channel (feed rule)

A capture pipeline fed only by chat misses the judgment that lives in
scheduled work. A job that runs unattended makes the same decisions
run after run, and nobody is in the session to correct it, so no
in-session trigger ever fires. Measured once, the gap was total: the
chat channel yielded candidates at a steady rate, while every
recurring scheduled-job shape in the same window yielded none.

**The rule.** Recurring scheduled-job judgment enters the capture
sweep as candidates. A *recurring shape* is a scheduled job whose run
records show **the same steps on 3 or more runs within 30 days**:
the same ordered decisions over the same kind of input, differing
only in the data. *Judgment* means steps the agent decided rather
than steps a script or the job definition already fixes; a run that
only executed a script has nothing to capture.

- **Source.** The job run records the platform keeps (run history,
  run logs, transcripts of scheduled sessions), read over a trailing
  30-day window. Recurrence is counted from those records, never
  from memory of what a job "usually does".
- **What it becomes.** A recurring shape is a rubric signal like the
  others, and everything else in this pattern applies unchanged:
  verified only (count only runs that succeeded and whose output was
  not later corrected), the preference order (first, patch the skill
  the job runs, matched the way the curator matches jobs to skills
  under Pattern 3; then an umbrella; a new skill last), the caps
  (shared across all sources), one open proposal per skill, and the
  self-exclusion list.
- **Jobs are not skills.** The proposal changes a skill. It never
  edits a job definition, a schedule, or `JOBS.md`; a job change
  stays a user-approved change in its own right.
- **No nightly re-proposal.** A shape whose proposal was rejected or
  expired is not staged again unless its steps change, or the user
  asks for it.
- **Evidence.** Run references take the place of quotes: the job's
  name, the dates of the matching runs (at least 3), and the repeated
  steps written out once. The proposal template has the line for it.

At Lite there is no sweep. The feed runs only under the explicit
trigger: the user asks for recurring jobs to be reviewed, and the
agent applies the same rule on the spot. Recurring shapes that go
uncaptured are a reason to offer Full (Tiers, above).

### Denominator discipline (Full tier)

Starvation means a channel yields nothing while its candidates exist.
A test for it needs a denominator, and sessions are too coarse: one
long session and ten short ones count the same, and a scheduled run
is not a session at all. So each sweep run records, **per channel**
(chat, scheduled work), how much it actually reviewed, not only how
many sessions it opened:

- **Candidate turns reviewed:** the turns judged against the rubric
  (chat: user turns and the replies they drew; scheduled work: the
  runs read).
- **Signals found**, **proposals staged**, and **signals dropped at
  cap** (the cap logs signals instead of staging them; those count
  here, or a cap that drops most candidates reads as a quiet
  channel).

One line per sweep run goes to `capture-counts.md` in the module home
(`<date> | chat: <turns> turns, <signals> signals, <staged> staged,
<dropped> dropped at cap | scheduled: <runs> runs, <shapes> recurring
shapes, <staged> staged, <dropped> dropped at cap`). A run that
reviewed nothing still writes its line, with zeros. Without these
lines the starvation check in the 30-day review (Rollout, below) has
nothing to divide by.

### The reviewer

- A forked subagent where the platform supports one, or the agent
  itself acting under this rubric for the in-session trigger.
- **Write-only to staging.** Its only writable path is the staging
  folder. It cannot edit live skills, memory, jobs, or this rubric,
  and it cannot message the user — its output returns to the main
  agent, who files the queue item.
- Input: the session transcript (corrections are never summarized
  away), the list of skills loaded or read in that session, and the
  custom-skill index (names and descriptions only).

### The rubric

Signals — any one warrants a proposal:

- The user corrected style, tone, format, or verbosity. Frustration
  phrasing ("stop doing X", "you always do Y", "too polished") is a
  **first-class skill signal**, not only a memory signal. Route it to
  the governing skill's body: memory holds who the user is and current
  state; skills hold how to do this class of task for this user.
- The user corrected workflow, approach, or sequence.
- A non-trivial technique, fix, workaround, or tool-usage pattern
  emerged **and was verified working** in the session.
- A skill loaded this session was wrong, missing a step, or outdated.

Preference order — earliest that fits:

1. Patch the skill that was in play this session.
2. Patch an existing class-level umbrella skill.
3. Add a support file under an umbrella (`references/`, `templates/`,
   or `scripts/`) plus a one-line pointer in its `SKILL.md`.
4. Create a new skill — only if no class covers it, and the name is
   class-level. Never a session artifact: no dates, error strings,
   codenames, issue or PR numbers, no "fix-X / debug-Y" names.

Hard rules:

- **Read-before-write, mechanical.** A proposal against an existing
  skill must include a fresh read of that skill taken during the
  review, with its sha256 recorded in `base.json`. A proposal without
  a matching base hash is invalid and is not staged.
- **Verified fixes only.** Capture the fix, never the failure. Dead
  ends, environment-dependent breakage, transient errors that later
  resolved, and unresolved attempts are not captured. If a session
  ended without a working method, the only valid proposal is one for
  an independently verified alternative; otherwise, nothing to save.
- **"Nothing to save" is a neutral outcome.** The deliberate inversion
  of the source system's be-active bias. A reviewer that stages
  nothing has done its job.
- **Caps.** At most 2 proposals per session and at most 5
  staged-and-undecided proposals total, across all sources. At cap,
  the reviewer logs the signals and stages nothing — queue fatigue is
  a failure mode, not a backlog.
- **Self-exclusion.** The reviewer may not propose changes to this
  rubric, the operating procedures, the agent's main instructions,
  SCOPE files, or the curator. Procedure changes stay user-approved
  document edits in their own workstreams.
- **Sensitive records are never quoted as evidence.** A proposal
  never quotes a §13-class record (financial, health, third-party
  personal — procedures §13) into `proposal.md` or a queue item.
  A correction *about* a sensitive matter is recorded by topic,
  with a pointer to the session — the verbatim-quoting rule is for
  corrections, not for records.
- **Memory routing unchanged.** Facts about the user and current
  state still go to memory under its schema (module 01). This pass is
  skills-only; it does not become a second memory writer.

### Dedupe with a platform-level learning loop

If the platform runs its own background skill-review loop, it stays
unchanged — this module complements it rather than replacing it.
Staging is the single funnel. There is at most **one open proposal
per skill**: before staging, check the staging folder and the decision
queue for an open item on the same skill. A hit on an *unfiled*
proposal means append evidence (date, session, quote) to it. A hit on
a *filed* item — or a new lesson for a skill that already has one —
means restage: build a fresh proposal that supersedes the old diff
(with the added evidence or lesson folded in), void the old item, and
note the supersession on it. A filed proposal is never edited in
place; that is what makes approval bind to bytes (Pattern 2). If the
platform loop writes a skill directly for a lesson that also has a
staged proposal, mark the proposal superseded by that write and close
it — noted where the user will see it, never silently dropped.

## Pattern 2 — Staged-diff approval (the gate)

No new UI. A staged skill write **is** a decision-queue item (module
00) with a fixed extra structure, plus a staging folder holding the
full diff. The queue stays the single surface the user clears by
number.

### Staging area

One folder per proposal under this module's workstream folder. The
reviewer stages under `staged/draft-<skill-name>-<date>/` — it cannot
know the queue number yet, and pretending otherwise corrupts the
naming. The main agent renames the folder to
`staged/<queue-number>-<skill-name>/` when it files the queue item.
Contents:

- `proposal.md` — the signal; verbatim evidence (the user's correction
  quoted, with chat and date, or the verified fix and how it was
  verified); the preference-order justification; a routing note for
  anything sent to memory instead. Template:
  `templates/staged-proposal.template.md`.
- `diff.patch` — a unified diff against the live skill (patch or
  support file), or the complete proposed `SKILL.md` plus a file list
  (create).
- `base.json` — target path(s); the sha256 of each live file at review
  time (the read-before-write attestation); `diff_sha256`, the sha256
  of `diff.patch` itself; reviewer identity (in-session / nightly
  sweep / platform loop); session reference.

Staging expires undecided after **14 days**: expiry auto-rejects the
proposal (logged), it never applies it. Expiry has a runner at the
Full tier: the nightly sweep checks `staged/` on every run, and the
weekly curator run backstops it (`tools/stage_check.py` is the
mechanical helper). At Lite there is no runner; the agent checks
staged ages whenever it files or applies a proposal, as the Tiers
section states.
An expired item moves to `staged/expired/` and its queue item is
marked expired, freeing its cap slot.

### Queue items

Two item types, defined in the queue's header when this module
installs: `[type: skill-write]` for proposals from Pattern 1 (both
tiers), and `[type: skill-curator]` for Pattern 3 (Full tier only —
a Lite install defines only the first). Formats:
`templates/skill-queue-items.template.md`. The rules that make them
work:

- **Silence is never consent** — restated on every skill item. Its
  only default is *stay staged*, then expire.
- **Approval is the ticket.** "N: approve" authorizes exactly one
  application: exact action = the diff whose sha256 is printed on the
  item (and stored as `diff_sha256` in `base.json`), exact target =
  the base-hashed file, fallback = abort if *either* hash changed.
  The item shows the diff itself: 20 lines or fewer inline in full;
  longer diffs show their first 20 lines and the total, and approval
  of a longer diff must quote the diff hash's first six characters
  ("N: approve 3fa9c1"). It is not a standing approval — a changed
  diff, a changed target, or an expired item needs a new item.
  "N: edit: <change>" voids the item; the agent restages as a new
  numbered item (queue numbers are never reused).
- **Executable content escalates out of the queue — judged by effect,
  not file type.** A proposal escalates if it creates a skill, touches
  anything under `scripts/` or any code block, or adds text that tells
  the agent to run a command, call a service, use a credential, send,
  share, delete, or spend. (A skill body is instructions the agent
  follows: a prose line can be executable in effect while looking like
  a text patch.) The verbs bind on actions the text *instructs*, not
  topics it touches: an ordering or wording preference (cheapest-first
  results, terser output) is presentation, not spending, even though
  it is adjacent to money. Escalated proposals need the
  verify-before-install record (module 06) plus an explicit ticket.
  When unsure, escalate. One boundary case, worked: a patch that
  changes *when or how often* an existing, already-gated action
  happens — a reminder's cadence, the wording of an existing
  draft-first flow — adds no new action, recipient, or send, and
  stays a queue item. A patch that adds a send, a recipient, a
  channel, or any new instructed action escalates, however small
  the diff.

### Apply procedure (on approval, in session)

1. Re-read the target live file and the staged diff; compare both
   sha256 values to `base.json`. **Either mismatch → abort, report,
   restage fresh.** No silent rebase — this is module 00's
   abort-on-mismatch rule applied to skills.
2. Apply the diff (or the move, for curator items). One item, one
   application.
3. Verify: re-read the result; for a patch, confirm the changed lines
   are present and the rest of the file is unchanged outside the diff;
   for a create, confirm the skill appears where the index should show
   it; for an archive, confirm the folder listing on both sides.
   **Routing gate:** a diff that touches a frontmatter `name` or
   `description`, or installs a third-party skill (Pattern 4), is not
   applied until its routing check passes — at Lite, spot-check the
   2–3 labeled prompts its proposal staged; at Full, rerun the suite
   and score it against the last run (Pattern 5). A failed check
   means the apply did not complete: put the pre-apply bytes back
   (their hash matches `base.json` again), report, and restage. That
   is the abort path, not the revert step 5 forbids — nothing was
   ever applied.
4. At Full, update the usage ledger (patch counts, `last_patched`,
   curator states). Move the queue item to Resolved with outcome and
   date (and the routing check's outcome, where the gate applied),
   move the staging folder to `staged/applied/` (kept 30 days, then
   cleanup is proposed — not automatic), and log the change.
5. If the skill carries a managed review record, the apply also sets
   its success criterion and a `review_after` date (+30 days), so an
   approved change is itself audited. A change that fails its review
   is staged for revert as a new queue item — never auto-reverted.

## Pattern 3 — The curator (retire) — Full tier only

Deterministic only: a small script plus a ledger. No LLM pass, no
automatic consolidation or merging of skills.

### Usage ledger

One record per custom skill: name, `created` date (or null),
`seeded_on` (the day the ledger first carried the record — the
curator stamps it onto any record that lacks it), pinned flag,
`last_viewed` / `last_used` / `last_patched`, view / use / patch
counts, exemptions, and lifecycle state. Counts are best-effort and
will under-report — a skill applied from the prompt index may leave no
transcript-visible trace. Sources, in order: the nightly sweep's scan
of the day's transcripts (a read of a skill's file = a view; a read
followed by its procedure being applied = a use; when in doubt, count
a view), patch events from the apply procedure (mechanical), and a
one-time seed from verifiable records (anything unverifiable seeds as
null, protected by the grace floor below). Under-reporting biases
toward false "stale" — which is exactly why stale and archive are
proposals, not automatic moves. The reference implementation is
`tools/curator.py` (stdlib only, no network, never moves a folder).

### Lifecycle rules

- **Stale:** no view, use, or patch for **14 days** → state `stale`.
  Effect: a line in the next curator queue item. Nothing moves.
- **Archive candidate:** no activity for **30 days** → staged as an
  archive proposal (`[type: skill-curator]`). On approval, the agent
  moves the folder to `.archive/<name>/` inside the skills folder and
  sets the ledger state to `archived`. **Never delete.** Restore is a
  move back plus a ledger update; no queue item is needed if the user
  asks directly.
- **Grace floor:** a never-used skill is not an archive candidate
  until it is at least 14 days old. Zero uses is absence of evidence,
  not evidence of uselessness.
- **Exemptions** (never stale, never archive candidates; still listed
  in the ledger with their reason):
  - Pinned by the user in the ledger (the agent never pins on its own).
  - Referenced by any scheduled job — matched against `JOBS.md`, the
    scheduler-of-record, at each curator run: a job entry whose name
    is the skill's name, or the skill's name plus a suffix
    (`tax-docs-prep` runs `tax-docs`). When two skill names could
    match one job, the longest wins. (A prose mention of the name
    inside a job's description does not count; references in the
    procedures and other skills are matched as whole tokens.)
  - Referenced by the operating procedures or the agent's main
    instructions.
  - Linked as an amendment to a system skill whose own managed review
    cycle is live; the curator defers to that cycle and takes over
    only if it lapses.
  - Referenced by another active skill or connector doc (scanned at
    run time).

### The curator run

A weekly scheduled job runs the script: rescan the skills folder (new
skills get ledger records), recompute exemptions from live sources,
update states, and file at most **one** batched queue item per run
(the install hand run excepted — it files nothing; the user reviews
its report directly)
covering all stale and archive candidates. Each candidate in a
batched item is individually approvable ("N: approve <skill> only") —
approval applies per skill, never all-or-nothing by default. No
changes → no item, no message. The script never moves a folder; moves
happen only in the apply procedure, after approval, verified by
re-listing.

Deliberate deviation from the source system, which auto-archives at
30 days: here archive is gated because the counts are lossy and the
posture is approval-before-self-modification throughout. There is no
pre-written path to automatic archiving. A user who wants it must
first meet an evidence bar — at least 90 days of curator history, at
least 10 archive decisions, and no archive restored within 30 days of
its move — and the flip itself is a ticket, not a one-line edit.

### Reporting

One line in the morning brief (module 02) only when the curator staged
something. Monthly (the brief's 1st-of-month pass, or the curator
job's own monthly note if no brief is installed): total custom skills,
active / stale / archived counts, exemptions in force. No standalone
curator report.

## Pattern 4 — Intake (third-party skills)

Patterns 1–3 govern skills this install writes. A skill someone else
wrote enters by a different door, once per pinned version: three
checks, in order, and it counts as installed only when all three
have passed and the user has approved the install. A third-party
install creates a skill, so it escalates out of the queue
(Pattern 2) and carries an explicit ticket.

1. **Intake check.** The verify-before-install rule is not restated
   here. It lives in procedures §10, and in Module 06's rule 1 and
   vetting record when Module 06 is installed (this module does not
   depend on it). Run it as written there; the record goes in
   Module 06's vetting log where that is installed, and in the
   install proposal's Intake line where it is not.
2. **License gate.** Read the license at the pin and place it in a
   tier:
   - **Permissive** (MIT, BSD, Apache-2.0, ISC, and the like) → vet.
     The upstream notice stays with the files.
   - **Share-alike** (the GPL family, MPL, CC BY-SA, and the like) →
     vet with attribution. Local changes stay share-alike: a patch
     staged against the skill under Pattern 1 is released on the
     same terms, never folded into a skill under different ones.
   - **No license upstream** → there is nothing to vet, because the
     text is not yours to install. Re-author it clean-room or drop
     it. Clean-room is Module 06's *cherry-pick*: take the idea as a
     pattern and write the skill fresh, copying no text. The result
     is a create of your own, staged under Pattern 1.
   A license that fits no tier, or that cannot be read, is handled
   as no license.
3. **Routing check.** The newcomer's description competes with every
   installed skill's. Its proposal stages 2–3 labeled prompts and its
   near-neighbors (the Description / routing check block), and the
   check runs at apply under Pattern 2's routing gate. A failure
   removes the skill by the removal path its intake recorded; it
   never counted as installed.

**Updates re-enter Pattern 4.** A new upstream version is a new pin
and starts again at step 1. Approval of one version never covers
the next (procedures §10, unchanged).

## Pattern 5 — Routing and descriptions (every skill)

A skill does nothing until its description wins the platform's
routing call against every other installed skill's, so each install
and each description edit changes the contest for the neighbors
too. Routing is a measured surface: a description change is judged
by what fires, not by how it reads. This pattern covers every
skill — the ones this install wrote and the ones it took in.

### Description hygiene

- **Quote values that hold colons.** An unquoted `description: Use
  when: X` is read as something other than what was written, or not
  read at all.
- **The frontmatter mirrors the catalog descriptor.** Where the
  platform keeps a skill catalog with its own descriptor text, the
  two say the same thing; a drifted pair routes on whichever one
  the platform happens to read.
- **The title + category + include_in_prompt triple is set** for
  every catalog entry. A skill left out of the prompt index cannot
  be routed to at all.

At Lite these are checked by hand, on each install and each
description change; the proposal block lists them. At Full,
`tools/skill_lint.py` checks them over the whole skills folder,
read-only; its catalog checks read a JSON export of the catalog that
the installer makes, in the shape given in the linter's header (the
kit ships no catalog reader — the catalog is platform-specific).

### The routing check

At Lite, the labeled prompts live inside the proposal: 2–3 that
should fire the skill, plus one for each near-neighbor that should
fire the neighbor instead. At apply, spot-check them by hand: each
prompt in a fresh session, noting which skill loaded. It passes
when every prompt fires the skill it names. Nothing new is written —
no suite file, no log.

### The suite — Full tier only

The labeled prompts move into one standalone file, `routing-suite.md`
(from `templates/routing-suite.template.md`): 2–3 prompts per
installed skill with expected skill, near-neighbors, and a holdout
flag. About a third of the rows are a **frozen holdout**, chosen
before any tuning, never edited and never read while a change is
drafted. The **measured rerun**: run the suite through your own
adapter (the kit ships no runner; which skill fired is a
platform call) and score it with `tools/routing_score.py` against
the last run, naming the skills the change touched (`--changed`).
It passes when every prompt for a changed skill, and every row new
since the last run, fires the skill it names; no row that hit in the
last run misses now; and no result is missing. A first run, with no
last run, passes only when every row fires the skill it names. One line per run goes to `routing-results.md`.
The template carries a fictional worked example whose printed report
the kit's selfcheck recomputes.

### Overlap management

Two skills that fire on each other's prompts are an overlap. The
first fix is a description, never a new skill.

- **Cluster before you split or merge (Full).** The scorer groups
  skills joined by misfires into overlap clusters. A split or merge
  is proposed only for a cluster the suite shows, never from reading
  descriptions alone.
- **Fold-only merges first (Full).** The first merge for a cluster folds the
  narrower skill into the broader one as a support file (Pattern 1's
  preference order, step 3) and archives the folded skill through
  Pattern 3's gated move. The survivor's body is not rewritten. A
  split, or a merge that rewrites the survivor, comes only after a
  fold has been tried and the rerun still shows the cluster.
- **A per-wave cap (Full).** Description changes apply in waves of
  at most 3, with a suite rerun after each wave and before the next.
  Many changes landing together move each other's neighbors, and a
  rerun cannot tell which one caused a regression.

## Rollout — shadow week (Full tier only)

Lite needs no rollout: its triggers fire in sessions the user is
present for, and its first staged proposal is itself the test. Full
adds machinery that runs while the user is away, so: do not switch
the sweep on live. Roll out in phases:

1. **Format first.** Queue header gains the two item types; staging
   conventions live; ledger built and seeded; curator script written
   and run once by hand, its first output reviewed by the user before
   any job exists. Nothing archives; stale flags only.
2. **Shadow week.** For 7 days, *both* staging triggers — the nightly
   sweep and in-session staging — stage only to `staged/shadow-*`,
   file no queue items, and report only to this module's home. The
   user judges each shadow proposal keep-or-noise. **Pass bar:** at
   least 2 shadow proposals, at least half judged keep. Below the bar,
   tighten the rubric and run another shadow week; fewer than 2
   proposals extends the week by 7 days; two failed weeks means
   recommend in-session-only staging and drop the sweep. Shadow lifts
   only on the user's explicit say-so, recorded as a job change.
   During the shadow week the `shadow-` naming replaces Pattern 2's
   `draft-` naming — everything stages to
   `staged/shadow-<skill-name>-<date>/`. Shadow folders do not expire
   during the week (the expiry runner skips them); at the lift
   decision each is judged — keepers are re-staged as real proposals
   with fresh base hashes and filed, noise moves to
   `staged/expired/`. Nothing shadow-staged is left in limbo.
3. **Curator gating live.** Archive proposals start flowing as queue
   items (still approval-gated).
4. **Review at 30 days** (counted from the day shadow lifts — the
   day the sweep goes live). Acceptance rate (the success bar: at least
   half of staged items approved or edited — below that, the rubric
   is too loose and gets tightened before any expansion), false-stale
   count (an archive restored within 7 days counts as one), restage
   rate (if more than about 1 in 5 applies aborts on hash drift, the
   staging window is too long — shorten the expiry), and queue load.
   Two warnings are read as warnings, not health: **zero rejections
   and zero edits** across the window suggests rubber-stamping, and
   the reviewer reports corrections it saw in transcripts that never
   became proposals (the recall gap) alongside its precision.
   **Starvation check:** from `capture-counts.md`, yield per channel
   (signals per 100 candidate turns reviewed, plus dropped at cap).
   A channel whose candidates existed (recurring shapes counted, or
   signals dropped at cap) yet staged nothing across the window is
   starving: report it with its denominator, and never read it as
   "nothing to learn". A channel that reviewed turns and found no
   signal is not starving on that alone, because "nothing to save"
   stays neutral. The denominator is what tells the two apart.

## Install — Lite

1. Choose the module's home: a workstream folder with a `SCOPE.md`
   (module 00). Create `staged/` inside it, with `staged/applied/`
   and `staged/expired/` holding folders. Defaults, unless the plan
   renames them: home folder `skill-lifecycle/`.
2. Add the `[type: skill-write]` item type to the decision queue's
   header, at its `ext:queue-header` anchor (module 00's
   extension-point registry), using the definition in
   `templates/skill-queue-items.template.md`, and confirm the
   never-consent rule is stated in that header definition.
3. Copy `templates/staged-proposal.template.md` where reviewers
   will find it (the module home).
4. Add a pointer line to the agent's main instruction file, inside
   its `ext:instruction-pointer` anchor: skill
   self-modification stages through this module; nothing writes a
   live skill without the user's approval of the staged diff; a
   third-party skill counts as installed only after Pattern 4's
   intake; and a name or description change is applied only after
   its routing check passes.

That is the whole Lite install: no tools copied, no jobs scheduled,
no ledger created.

## Install — upgrading to Full (F1–F5)

Assumes Lite is installed; nothing below redoes a Lite step.

F1. Add the `[type: skill-curator]` item type to the queue header
    (same template file).
F2. Create `capture-counts.md` in the module home (empty; the sweep
    appends one line per run, per Pattern 1's denominator
    discipline), and `routing-results.md` beside it (empty; one line
    per scorer run, per Pattern 5). Seed the usage ledger
    (`skill-lifecycle/skill-usage.json` by default): one record per
    existing custom skill, created dates
    from verifiable records only — the skills folder's own records,
    a git history, dated session logs (a date asserted only inside
    the skill's own file is taken as given, and recorded as
    taken-as-given, not dressed up as verified) — null when no
    record exists; the curator anchors those to the `seeded_on`
    stamp it writes on every record, and reports dateless records
    as unseeded. Counts are zero where unverifiable — counts are
    never null (a null count reads as "used" to the curator and
    defeats the grace floor; null is for dates only). The ledger's
    record format is the one `tools/curator.py` writes — fields
    listed under Pattern 3 — and seeding matches it exactly, one
    way only: the curator's first hand run (F3) creates records for
    skills not yet ledgered. Do not hand-write records ahead of it.
    A "verifiable" created date is one from a record (a dated log,
    a commit, the user's statement); never backfill a date from a
    file's mtime and call it created.
F3. Copy `tools/curator.py` and `tools/stage_check.py` into the
    module home, point the curator at your skills folder, ledger,
    procedures/instructions files, and job records; run it once by
    hand and show the user its first report. Do not schedule it
    yet. "Pointing" the curator is command-line flags — there is
    no config file — so record the full invocation, flags
    included, in the `JOBS.md` entries when the jobs are created
    (F5); the flags live there.
    Then Pattern 5's tools, each run once by hand and read-only, its
    report shown to the user: copy `tools/skill_lint.py` and run it
    over the skills folder (with the catalog export, where the
    platform keeps a catalog); copy `tools/routing_score.py` and
    `templates/routing-suite.template.md` as `routing-suite.md`,
    fill the suite for every installed skill, freeze the holdout,
    run the prompts through your own adapter, and score the run.
    Its line goes into `routing-results.md` as the baseline. Neither
    tool is scheduled.
F4. Run the shadow week (Rollout, above).
F5. After the user approves the rollout, schedule the two jobs
    (sweep nightly, after the day's work; curator weekly, early
    enough that its item makes the next brief), record both in
    `JOBS.md`, and start the sweep live. The sweep's record names
    both channels it reads: the day's sessions, and the scheduled-job
    run records for the trailing 30 days.

## Verify

See `VERIFY.md` in this module's folder for the checks, split into
at-install and deferred.

## Attribution

The review rubric, the forked-reviewer shape, and the curator
lifecycle are adapted from **Hermes Agent** by Nous Research
(https://github.com/NousResearch/hermes-agent, MIT), studied at source.
The gates-on posture, the staged-diff queue mechanics, the "nothing to
save is neutral" inversion, and the shadow-mode rollout are this kit's
adaptation, not Hermes features.
