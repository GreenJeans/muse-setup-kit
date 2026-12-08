# Module 00 — Core Procedures

**Reads:** your existing agent instructions and workspace layout;
if reconciliation is adopted, the mail account's sent folder.
**Writes:** an operating-procedures file, a decision queue and its
numbered-register state file (plus its lock file), a tickets.md
record per topic workspace, SCOPE notes, a JOBS.md, a continuity
handover, and a pointer line in the agent's main instruction file;
when the goal-loop skill is installed, a copy of
skills/goal-loop/SKILL.md in the agent's skills folder.
**Network:** none. **Jobs:** optional: periodic sent-folder
reconciliation, if reconciliation is adopted.
**Data classes:** personal. **Action classes:** none.

## Purpose

Give the agent a constitution: what it may do on its own, what needs a
ticket, how decisions are batched, how it knows a fact, what it does when
reality doesn't match the record, and how workstreams are opened and
closed. Every other module assumes this one.

## Concepts

Summaries, for orientation. The operative text of every rule below
is the operating-procedures template this module installs; where a
summary here and the template differ, the template governs, and the
summary has a bug.

- **One home per topic.** Each workstream lives in exactly one place (a
  chat, a workspace folder) with a `SCOPE.md`: what it owns, what it must
  never do, what done looks like, its source of truth, and a Closed list of
  things already tried and rejected — so dead ends stay dead.
- **The ticket rule.** Reversible work inside scope is pre-authorized:
  finish it, don't re-ask. Irreversible or externally visible actions —
  sends, purchases, bookings, filings, cancellations, deletions,
  submissions — need a *ticket*: the exact action, the exact total, the
  exact fallback, and a content-exclusion list for messages, approved by the
  user in the topic's home. A ticket authorizes exactly one execution and
  is void if any detail changes. An approval counts only when the
  approved message itself carries the elements — a tap on an incomplete
  message approves a draft, not a ticket — and every executed ticket is
  recorded in the topic's `tickets.md`, so the approval can be checked
  against the act later.
- **The decision queue.** Non-urgent decisions go into a numbered queue
  file. The user clears them by number in one reply ("3: yes, 7: park").
  An item may print a low-stakes default; silence is consent only to that
  printed default, never to an irreversible action. Time-sensitive,
  security, money-deadline, and key-person items bypass the queue and
  interrupt.
- **Ground truth.** Every fact has an address. Claims come from the live
  source or the original record; summaries are locators only. Anything the
  agent will act on is re-read at the original in the same session, or it
  stays marked unverified. In document work: quote ambiguous passages
  verbatim, and mark unread sections "not verified", never summarized.
  On the web: fetch a page's text first; a live browser is the last
  resort, not the first (procedures §7).
- **Done means verified.** Completion is checked against live state or the
  original record, never accepted from a worker's report alone. Finished
  and reported are two separate things that can fail separately — verify
  the result landed, and treat a missing report as its own failure.
- **Abort on mismatch.** Unexpected state from a live system — a wrong
  account, an unfamiliar screen, a balance that doesn't match — means stop
  and report, not improvisation. Before acting inside a signed-in system,
  canary-check whose session it is.
- **Room close-out.** When a workstream ends, audit its outstanding work,
  complete it or re-home it, repoint or retire its machinery, sync drifted
  copies, report once, then archive. Nothing open may live only in a
  transcript.
- **Continuity.** The agent accumulates access and context quietly. A
  one-page handover — where things are, who to call, what to stop, how
  to pause the agent itself — is written with the user for the person
  who would pick things up if the user were unavailable, and carries a
  review-by date like any other time-bound claim.
- **One writer per state file.** Paired machinery on one surface
  splits thin-waker / writer; each state file has exactly one
  writer, and a deliberate exception is written into the contract
  or it is a defect.
- **Budgets on injected context.** Every file injected each turn
  has a byte budget; over budget, it becomes a headline plus a
  pointer to the full text, read on demand.
- **Parents for tracked items.** Items get a parent where one
  fits, at most six per parent; what fits nowhere after one pass
  stays unparented and is marked reviewed, not forced.

## Where each rule lives (canonical text)

Each constitutional rule has exactly one operative statement — in
the procedures template, at the section named here. Other modules
apply the rules to their own subject (module 08's gate applies the
ticket rule; module 02's watches apply the silence rules) and point
back rather than restating. Edit a rule in its home section only;
if an application elsewhere seems to disagree, the home section
governs and the application has a bug.

| Rule | Operative text |
|---|---|
| Homes and scope | procedures §1 |
| Ticket rule; one execution per ticket; content-exclusion lists | procedures §2 |
| Decision queue; silence never consents to an irreversible action | procedures §3 |
| Silence rules; detector silence is a failure | procedures §4 |
| The brief; "done" requires a verified deliverable | procedures §5 |
| Memory discipline (application: module 01) | procedures §6 |
| Ground truth; summaries are locators | procedures §7 |
| Abort on mismatch; session canary | procedures §8 |
| Room close-out | procedures §9 |
| Standing rules (grants, retitle-before-share, install-page instructions) | procedures §10 |
| Audit cadence | procedures §11 |
| Verify-before-install (application: module 06) | procedures §10 |
| Billing buckets; declare before heavy work (application: module 09) | procedures §12 |
| Sensitive records — where financial, health, and third-party data may live; document numbers never recorded (applications: modules 01, 02, 03, 04, 05, 06, 08, 09, 10, and this module's continuity handover) | procedures §13 |
| Follow-up timers — schedules vs reminders vs follow-ups; the `followup-` convention, caps, expiry, misfire policy | procedures §14 |
| Run hygiene — background runs read context from files; persist progress during the run, not after | procedures §15 |
| State-file writers — thin-waker / writer split, one writer per state file; deliberate exceptions recorded in the contract (applications: module 02's detector contract, clause 1; check: module 14's census) | procedures §16 |
| Injected-file budgets — a byte budget per injected file; stub-and-locator as the over-budget default (applications: module 01's memory-file budgets; check: module 14's census) | procedures §17 |
| Tracked-item parenting — a parent where one fits, at most six children per parent, unparented-and-reviewed after one pass (application: module 10) | procedures §18 |
| Findings & deferrals — five explicit finding states (`needs_validation` carries no severity; `landed-unproven` until a dated non-recurrence closes it), three senses of "verified", deferral likelihood + basis, protected classes need the user's recorded yes | procedures §19 |
| Trace, relay & suspicion — the trace rule, relay discipline, name what did not happen, pointed vs vague suspicions, the missing-check test, grants are loans | procedures §20 |
| Council build shape — council designs and files a record, a build brief is the work order, one coding agent per named branch, the integrating agent integrates, the user merges; stop condition is §8's | procedures §21 |
| Auto-implementation classes — four classes, all suspended until the user signs the enabling edit; common gate, landing check, daily audit, one-line revocation; ticket-class actions never auto-routed | procedures §22 |
| Taint blocking — untrusted content taints the run; no non-retryable action for the rest of it | procedures §23 |
| Reaction semantics — a reaction is heard-only unless it is an agreed go / stop / park signal, and never a ticket (glyph map: module 11) | procedures §2 |
| Background-pass health — a pass reports its own health; silence is a failure; guards thin out in stages (check: module 14's census) | procedures §15 |

## Mechanical forms (machinery shipped with this module)

Four of this module's rules have mechanical forms, shipped as tools
and templates here. The gate implements §5, and the numbered
register implements §3. The other two forms carry
their rule with them: the retry rule (Error compaction) extends §7,
and the pause rule (Pause and resume) extends §9, and this section
is those two rules' home — the templates and tools point back here
rather than restating them.

**Verifier-gated done** (implements §5: "done" requires a verified
deliverable). A workstream may keep a `feature_list.json` (from
`templates/feature_list.template.json`): features, each with a
verifier command. The agent works the features but never edits the
file's status or verifier fields. Only `tools/verify_done.py` sets
a status: done when the verifier exits 0, failed otherwise. At
creation (`init`) the tool stamps a hash of each verifier, and
refuses to re-stamp a list that already carries hashes —
re-stamping would bless a changed verifier, so it needs `--force`
and is the user's call, never a routine step. `check` validates
every hash before running anything (a missing hash is reported as
not initialized, a mismatch as tampering; either stops the run,
exit 2), then re-runs every verifier, including for features
already marked done — a done whose verifier now fails flips back
to failed. A passing feature is stamped with the current git HEAD
(`verified_state_sha`), but only when the working tree is clean
(the feature list itself excepted — the gate writes it): a stamp
against a dirty tree would name a state the verifiers did not run
against. A failed feature's stamp is cleared. `check-merge` closes
the loop before a merge: it runs the same hash pre-pass, refuses a
dirty tree, and fails when HEAD no longer matches a done feature's
`verified_state_sha` — the verified state is not what would merge,
so re-verification is required. It runs no verifiers and writes
nothing. "Done" stops being a claim the agent makes and becomes
a state a script checked. One limit, stated plainly: the agent
holds write access to the file, so no stamp inside it makes the
record proof against an agent willing to forge its own record.
What the gate guarantees is that a status it set was set by a
verifier run, and that check re-verifies rather than trusting the
file. Verifier commands run through the system shell; the
examples assume a POSIX shell.

**One canonical-hash recipe.** Any JSON that a pin, stamp, or
ledger hashes is canonicalized under one named scheme: RFC 8785
(JCS) — sorted keys, no insignificant whitespace, JCS string
escaping and number formatting — and the record names the scheme
it used. A hand-rolled recipe is acceptable only with every
parameter spelled out (sort order, separators, escaping, number
formatting); "sorted keys, compact" alone is not a scheme,
because two captures of unchanged content must hash identically
or every re-check reads as drift. Any field removed before
hashing (module 06's ttlMs/cacheScope) is part of the recipe
and named in the record. verify_done.py's verifier stamp
predates this rule and uses a spelled-out hand-rolled recipe:
Python json.dumps over {id, verifier}, sort_keys=True,
separators ", " and ": ", ensure_ascii=True, UTF-8, SHA-256
truncated to 16 hex; feature_list.json stores no scheme
field. Tools that emit JSON for
humans to read are exempt — the recipe governs hashes, not
output formatting. Module 06's manifest pin is the worked case.

**What the gate is, measured.** The maintainer's Track B
comparison (module 05; the job records are not shipped with the
kit) ran the gate against prose records: 30 trials, model fixed,
short fully-specified tasks. Both arms passed 15/15; the
pre-registered adoption bar was not met. On tasks like these the
model does not produce the premature "done" the gate guards
against, so its correctness benefit is **unproven** — and the
conditions it was designed for (long, multi-session,
underspecified work) are the ones a task-run eval cannot
reproduce. Its measured benefit is the record: in all 12 gated
trials — the feature-list trials; 3 of the 15 gate-arm trials
ran a task with no feature list — the scope record ended
accurate and hash-stamped, where the prose arm's list on the
seed task still read "pending" in 3 of 3 trials after the work
was done. Ship the gate as a record and audit mechanism. Do not
claim it makes the work more correct until a long-horizon eval
shows that.

**The gate on live work.** The comparison above ran on
fixtures; the gate has since run on live work, and the example
is worth having for shape rather than weight. In the
maintainer's installation, one real workstream — a multi-week
program of work, not an eval task — kept a live feature list,
and three features were flipped to done only through the gate:
each verifier a check against artifacts on disk (a report
carrying the figures its record claimed; one feature whose
acceptance was, self-referentially, that a gated flip had been
recorded at all — the honest shape of a first live exercise).
What it establishes is that the mechanics bind outside a
fixture: on real work, statuses changed by verifier runs and
never by the agent's say-so. One workstream is an anecdote
beside a 30-trial comparison, and the classification above
stands unchanged — a record and audit mechanism, its
correctness benefit unproven.

**What a verifier is shown.** The gate's verifier is a script,
but when a second agent does the verifying, its inputs are part
of the mechanism. Give it the task and the resulting state — the
diff, the files, the test output — and not the builder's working
notes or chain of reasoning. A verifier that reads the reasoning
tends to ratify it: the assumptions that produced the work read,
in the builder's own telling, as justifications for it. Fresh
eyes are the entire value of the second agent; the builder's
scratch work spends them. The ratification claim — here, and in
the stop condition below — is the kit's working assumption,
offered as design rationale rather than a measured result; it
changes nothing about the gate's standing above as a record and
audit mechanism.

**Error compaction** (implements §7, ground truth; 12-Factor Agents
factor 9). When a failed command is retried, the raw log does not
re-enter context. `tools/compact_error.py` reduces it to a bounded
block: the first error, file:line references, the tail, and a hash
plus line count of the original. The original stays where it was,
addressable by that hash; the compact block is a locator, never a
replacement for the source.

**Goal contracts** (companion skill). When a run is handed to a
persistent agent loop (a `/goal` command or equivalent), the loop
runs under a written contract: one-sentence objective, read-first
list, constraints, a validation command, checkpoints, and a
verifiable stop condition. `skills/goal-loop/SKILL.md` drafts that
contract and covers setup, monitoring, and drift recovery; it is
invoked on request, not ambient. `tools/verify_done.py` can serve
as the validation command inside a contract. A goal is not a
budget command or a safety boundary; the ticket rule still gates
anything irreversible the loop touches.

**What compaction is, measured.** The maintainer's Track B
comparison (module 05; records not shipped) retried failures two
ways: 18 trials, model fixed, one arm with the full raw log, the
other with only the compact block — about 600 characters against
logs up to 7.5 KB and 184 lines, one log's first error a caught
red herring placed ahead of the real failure. Both arms passed
9/9; no pass-rate difference, and none was the claim. The block
was diagnostically sufficient in every retry, herring included,
at about a twelfth of the size. The claim the evidence supports
is context economy without measured diagnostic loss, at this
scale; production logs run far larger, and that regime is
untested. The run also confirmed why the tool surfaces a
traceback's exception line rather than its first error line: a
headline can be a herring, and a bare "Traceback" line says
nothing — diagnosis rides on the references and the tail.

**Declare the check before an unattended run.** No task enters
an unattended run (a retry loop, a scheduled job that acts, a
best-of-N sampling) without its pass/fail check written down
first: the command or test whose output decides whether the run
did what it claimed. The check is declared where the task is
declared (the feature list, the job record, the run's opening
note), before the work starts, never reconstructed from the
result afterward. When a run fails, the failure return carries
the check's output itself, not a summary of it: the output is
the evidence, and a summary of evidence is a claim. A loop that
fails its check three times exits blocked and reports rather
than grinding. Three failures against one declared check is a
fact about the task or about the check, and either way it
belongs in front of a human, not inside a fourth attempt.

**Pause and resume** (12-Factor Agents factor 6). A long task keeps
a `STATE.md` card (from `templates/STATE.template.md`) in its
workspace: status, what is verified-done with addresses, the next
single step, the blocker, what not to redo. A task is pausable only
while its card is current, and resumable only from the card, not
from a chat transcript. Room close-out (§9) is this card's final
form; the card is the same discipline applied mid-flight.

**Numbered register** (implements §3: queue numbers are never
reused). A decision-queue number is allocated by
`tools/numbered_register.py`, not by reading the queue and guessing
the next one — two sessions guessing at once hand out the same
number, and a deleted item lets its number come back. The tool
keeps a small JSON state file per register (`next` plus every item
ever allocated, never deleted) in the state directory
(`--state-dir`, else `$REGISTER_STATE_DIR`, else `./registers`).
`init` creates a register once and refuses to run again over it;
`init --start N --queue <queue file>` migrates an existing
numbering and refuses an N at or below the highest number already
in the queue. `add --title …` allocates the next number and prints
it as JSON; `clear --id N --status decided|parked` closes an item
and refuses unknown or already-closed ones. `check` validates the
state; `check --queue <queue file>` reconciles it against the
queue's `## Open` and `## Resolved` sections and exits 1 on drift —
a number listed twice, a number at or past `next`, an item in only
one of the two places, or an open item filed under Resolved (or the
reverse). The queue item format it reads is pinned in
`templates/decision-queue.template.md`: each item starts at
column 0 as `N. `. Every verb holds an exclusive `fcntl.flock` on
`<register>.json.lock` beside the state and writes the state by
atomic replace. It is POSIX-only by design: where `fcntl` is
unavailable the tool exits 2 rather than run unlocked. The same
tool serves any other monotonic register an installer wants — for
example `init --register waiting --prefix W-` for numbered
waiting-on items; the kit ships no template for one.

**Choosing a shape for multi-agent work.** More agents is a
shape, not an upgrade. Pick by the work: a simple task goes to a
single thread; a medium one to a builder plus a verifier (the
gate above, or a second agent under the input rule just stated);
work that divides cleanly goes to parallel lanes; a hard task
with a deterministic gate goes to best-of-N sampling (below);
a hard question whose answers can be checked against a source —
a review, an audit, a factual dispute — goes to a council
(module 04), and a question of taste goes to one decider; a
large or risky change finishes with lens reviewers (module 05's
audit method).

**Best-of-N, in production.** Sampling one task N times and
keeping the best result is a way of doing work. It is not
module 05's Track B: Track B *measures* setups by running tasks
repeatedly, and its trials per arm are a different N from this
one — here N is samples of a single task. Production sampling
pays only when a gate can reject: a deterministic check, or a
verifier strong enough to tell the best sample from a plausible
one. Cap N by that gate's strength; the coverage arithmetic,
and why coverage is not a pass rate, is in module 05's Track B.

Modules 04 and 05 are optional, and the routing above assumes
them. Where they are not installed, the shapes collapse:
builder plus verifier covers the medium and hard cases, and a
question that would have gone to a council goes in front of
the human instead.

Lanes are a coordination problem before they are a parallelism
win. In CooperBench (Khatua et al., COLM 2026,
arXiv:2601.13295; 652 coding tasks), two agents cooperating on
shared code succeeded about 30% less often than one agent doing
both tasks, and frontier models lost closer to 50% — both
figures relative, not percentage points — not because their
edits collided,
but because coordination failed: messages went unread,
commitments drifted, each agent's picture of the other's work
went stale. So split only on a frozen contract: the interface
between the lanes' parts is fixed in writing before work
starts, each lane states in advance what it will touch, and the
merge runs an integration check against the contract, not just
each lane's own tests. And cap the lane count by review
bandwidth — every lane's output lands on the same human, and
past the number they can actually review, extra lanes produce
unreviewed work, not speed.

**Lane results carry a typed status.** When a coordinator
dispatches work to a lane (a runner that calls a model or
provider on its behalf), the result comes back headed by a
status from a fixed vocabulary, so the coordinator acts on it
without interpreting a free-text report. **ok**: usable output.
**failed**: the call ran and errored; the error travels with
the result. **timeout**: no answer inside the window.
**empty**: the call succeeded and returned nothing usable.
**limit**: a rate or spend limit stopped the call; fall back
to the next lane, and never loop-retry the lane that just
reported limit. **auth**: the credentials were rejected;
surface it to the human, because no fallback lane fixes it.
**model**: the named model does not exist or is not available;
switch the model id, since waiting never helps. Each status
carries its prescribed response, and a result with no status
is treated as failed: an unclassified result gets no second
interpretation.

**Report the spend with the win.** A multi-agent result quoted
without its token multiplier is marketing, not measurement.
Anthropic's own decomposition of its BrowseComp results (Jun
2025) found token usage alone explained about 80% of the
performance variance — much of a multi-agent win is permission
to spend more, in parallel fresh windows, and their figures put
a multi-agent system at roughly 15x a single chat's tokens. So
compare shapes at roughly equal spend, or say plainly that the
comparison did not: the honest baseline for a multi-agent run
is a single agent allowed a comparable budget, not a single
agent at default settings.

**Stop condition.** Multi-agent shapes get one chance to fail
cheap. If a builder and a second-agent verifier disagree twice
on the same change, or two lanes turn out to touch a shared
contract neither declared, stop parallelizing: collapse to a single
thread and put the disagreement in front of the human. A
failure rooted in a shared assumption is not fixed by more
agents — each new agent inherits the assumption and returns a
more confident version of the same wrong answer. This is abort
on mismatch (§8) applied to agent teams.

**Declarations are not controls.** A lane scope declaration that
nothing checks at landing is theater — a prompt rule cited as a
control. A declaration paired with a landing check (compare the
actual diff against the declared set; an undeclared path trips
to the human) is a real control, but a narrow one: it covers
writes and ownership only. It does not see read coupling or
cross-file invariants, and surfaces that cannot be checked
mechanically belong in the declaration as declared-not-observable
— named, never counted as covered. This pattern is staged, not
promoted: it earns promotion only after a measured run (a fixed
window logging trips, false positives, and
declaration-widening clearances, with zero missed
undeclared-path landings).

## Two files named AGENTS.md

Sooner or later the user will meet the name collision. A
personal-agent `AGENTS.md` — the operating manual this kit's
procedures live beside — is one thing. A repo-local `AGENTS.md` in
the open agents.md format is another: build, test, and PR
instructions for coding agents working in that repository —
guidance for tools, not a constitution and not a security
boundary. Neither file's rules bind the other's reader. Tools
load by filename, not by audience, though: a coding agent opened
at the personal workspace root will read the personal file as
project instructions. Keep coding-agent sessions inside the repo
they are working on. When the user works in code repositories,
`templates/AGENTS.repo.template.md` is the repo kind; keep the
two separate, and name each for its audience.

## Further reading

- **12-Factor Agents** (HumanLayer; github.com/humanlayer/12-factor-agents):
  a checklist this module borrows from twice (factors 6 and 9
  above). Worth reading whole; apply it as a checklist, not a
  framework.
- **Learn Harness Engineering** (walkinglabs;
  https://github.com/walkinglabs/learn-harness-engineering/blob/HEAD/README.md):
  a project-based course on the environment around a coding agent —
  instructions, state, verification, scope. Module 05's Track B and
  the verifier gate above both come from this line of thinking.
- **Spec Kit** (GitHub): the heavyweight spec-first option —
  constitution, specify, plan, tasks, converge — for users whose
  work is mostly building software. Named here so the choice is
  visible; it is not this kit's default process, which stays
  procedures-first.

## Extension points (anchors)

Core prose files that other modules amend carry **named anchors**:
HTML comments of the form `<!-- ext:<name> -->`. The rules:

- A module may amend a core file **only at a declared anchor** — it
  never appends wherever it likes, and it never renumbers sections.
- Completing a section's own canonical text in its home section is
  not an amendment and needs no anchor — module 06 confirming that
  §10 is present in full, for instance. The canonical-location rule
  above governs those edits. Anchors govern *inserted blocks*:
  content a module adds to a file another module owns.
- Each anchor has exactly **one owner** at a time. The owner's block
  runs from the anchor comment to the matching
  `<!-- /ext:<name> -->` marker. The install plan (SETUP-PLAN.md)
  records which module owns each anchor it uses.
- One anchor is a *registration* anchor: `ext:brief-sources` in
  the brief job file. Module 02 owns the anchor itself; each
  module that registers a block inside it owns that block,
  recorded in the plan like any other ownership. Registration
  there is the only way contributed surfacing enters the brief —
  a module never free-edits the brief job file.
- Uninstalling the owner removes its block, and nothing else.
- A new anchor is added by editing this registry and the target file
  in the same change. An anchor with no registry entry is a defect;
  so is a registry entry with no anchor.
- Anchor comments are never deleted as "template comments" — they
  are the mechanism, not commentary. The procedures template's
  header says so at its head.

Registry, as shipped:

| Anchor | File | Purpose | Owner |
|---|---|---|---|
| `ext:billing-buckets` | OPERATING_PROCEDURES.md (from this module's procedures template) | Module 09 inserts its bucket register and declare-before-heavy-work rule as §12 | module 09 (cost-guardrails), when installed |
| `ext:brief-sources` | The brief job file (from module 02's brief template) | Modules whose surfacing rides the brief register their source lines here, each in its own delimited block keyed by its qualified module id (see Registered blocks, below) | module 02 (host); each registered block is owned by the module that registered it |
| `ext:brief-steps` | The brief job file (from module 02's brief template) | A module whose surfacing is an instruction to the brief (not a source to read) registers a step block here, in the same delimited form | module 02 (host); each registered block is owned by the module that registered it |
| `ext:queue-header` | The decision queue (from this module's queue template) | Module 08 adds its queue item-type definitions (`[type: skill-write]`, `[type: skill-curator]`) between the markers | module 08 (skill-lifecycle), when installed |
| `ext:instruction-pointer` | The agent's main instruction file (the anchor pair is planted by this module's Install step 5 when the file is first created or amended) | Pointer lines other modules add: module 08's skill-lifecycle pointer, the wizard's session-start line. Each line inside is owned by the module that added it; uninstalling that module removes its line | module 00 (the anchor); lines as noted in Purpose |

### Registered blocks

Inside a *registration* anchor (`ext:brief-sources`,
`ext:brief-steps`), each module's contribution is a **delimited
block**, keyed by the module's qualified id — never by its bare
name, which another library's module could share:

```
<!-- ext:brief-sources:block <library>/<module> -->
- [IF <library>/<module> installed] <the module's source lines>
<!-- /ext:brief-sources:block <library>/<module> -->
```

The block's first content line is its own
`[IF <qualified-id> installed]` line. The delimiters are what
make the block mechanical to find: uninstall removes exactly the
delimited block — from its opening marker to its closing marker —
and nothing else in the file, and re-stamps the host file's
baseline line in the same approved plan (a removal that leaves
the old hash standing reads as drift on the next doctor run).
Any re-render of the host file — an upgrade, a rollback, a
reconfigure of the host module — extracts every registered block
first and re-inserts each one verbatim at the anchor, shown in
the diff the user approves, before the host's baseline line is
re-stamped. A re-render that drops a block silently has deleted
another module's surfacing; the extraction step is not optional.

## Install

1. Copy `templates/OPERATING_PROCEDURES.template.md` to the workspace as
   `OPERATING_PROCEDURES.md`; fill the Local configuration placeholders
   with the user (names, timezone, brief time, VIP list, and a
   byte budget for each file injected every turn — §17).
2. Apply the interview's autonomy answer (wizard Q2) to §2: (b) installs
   as written; (a) adds the user-named classes to the ticket list; (c)
   replaces pre-approval with a same-day reporting duty for the named
   classes, recorded in the plan in the user's words.
3. Create the decision queue from `templates/decision-queue.template.md`
   (its example item is an HTML comment — the first real item is #1),
   then initialize its register once step 8 has copied the tools:
   `numbered_register.py init --register decisions --queue
   <queue file>`, with `--state-dir` (or `$REGISTER_STATE_DIR`) set
   to the state directory the plan names. Where the user already
   keeps a numbered queue, add `--start N` with N one past its
   highest number; the tool refuses any lower N. From then on new
   items take their number from `add`, never from reading the file
   (Mechanical forms: Numbered register).
4. For each workstream named in the interview (wizard Q7), create a
   `SCOPE.md` from `templates/SCOPE.template.md`, in the workstream's
   home folder — create `workspace/<workstream-slug>/` when it has
   none; the plan names each home. The SCOPE's fields are drafted with
   the user and approved as part of the plan, not invented after it.
   Create the workstream's `tickets.md` from
   `templates/tickets.template.md` in the same folder (run 32,
   F-29-10: the writes disclosure promised the record; no template
   shipped).
5. Add a pointer line to the agent's main instruction file (wizard Q7;
   create `INSTRUCTIONS.md` if none exists): "Operating procedures live
   in OPERATING_PROCEDURES.md and govern daily work." Plant the
   `ext:instruction-pointer` anchor pair (see the registry above)
   around the line: later modules add their own pointer lines inside
   the same markers, each line owned by the module that added it.
6. Create `JOBS.md` at the workspace root from `templates/JOBS.template.md` — header and entry format, no jobs yet. The format is canonical: module 01's linter and module 08's curator both parse this file, and the brief's detector-silence check reads cadences from it. Do not improvise a different shape. The template also carries the slim-definitions rule — job bodies are short pointers, baselines and long instructions live in state files and design docs — which every later module's job files follow.
   Every later module records its scheduled jobs there; the morning
   brief and the memory linter read it. (This module's VERIFY checks
   for it — a step that creates what the check requires.)
7. Create the continuity handover from
   `templates/continuity-handover.template.md`, filled with the user:
   where things live, who to call, what to stop, how to pause the
   agent. It carries a review-by date. Its default home is
   `continuity-handover.md` at the workspace root — a file whose
   purpose is to be found later, by a stressed human or a fresh
   agent, gets a findable name. The user may name another home; the
   plan records the path and who the handover is for either way. A
   handover filled in part is a normal state, not a failure: the
   load-bearing fields — who picks things up if the user is
   unavailable, and how to pause the agent — are filled at install;
   the rest (account details, further contacts, the open-threads
   list) may be marked not-yet-supplied in the file, with the
   completion ledgered as a deferred check. An unfilled handover is
   ledgered as a deferred check, never silently skipped. Record
   the handover in the plan's installed-file baseline as
   `accumulating` — it is filled in and revised by design, and
   hashing it would make ordinary updates read as drift.
8. Copy the module's tools (`tools/verify_done.py`,
   `tools/compact_error.py`, `tools/numbered_register.py`) into the
   workspace tools folder named in the plan, and run step 3's
   register `init`. The register needs a POSIX system (`fcntl`); on
   one without it the tool refuses to run, and the plan records
   that the queue is numbered by hand. Also copy `skills/goal-loop/SKILL.md`
   into the agent's skills folder, keeping its invoked-on-request
   posture. The remaining templates are per-task, not
   install-time: `templates/feature_list.template.json` is copied
   into a workstream when it adopts verifier-gated done,
   `templates/STATE.template.md` into a task's workspace when the
   task becomes long enough to pause, and
   `templates/AGENTS.repo.template.md` into a code repository the
   user works in. The plan records which workstreams adopt the
   feature-list gate at install; the rest adopt it when they need
   it, and the module's mechanical-forms section is the reference.

## Verify

See `VERIFY.md` in this module's folder for the checks, split into
at-install and deferred.
