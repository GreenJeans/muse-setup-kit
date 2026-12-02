# Module 14 — Silent-Failure Census

**Reads:** the platform's job and hook lists with run and poll
history, refresh schedules, and the outputs each job writes —
state files, logs, delivered messages; the contracts machinery
pairs run under; the size and recorded byte budget of each file
injected into every turn; metadata and freshness first. **Writes:** one census report per run in the workspace,
with a disposition list; removals only as separately approved
decisions, never by the census itself. **Network:** none of its
own; it reads the platform's own records. **Jobs:** one periodic
census (monthly default), or run on demand.
**Data classes:** personal — job definitions, run records, and
outputs can name anything the setup touches; the census reads
metadata and freshness first.
**Action classes:** none — the census itself only reports; any
removal it recommends is a separate decision, approved and
executed under the ticket rule (module 00).

## Purpose

Scheduled machinery rots silently. A job stops succeeding and
nothing says so, because a job that produces nothing looks
exactly like a job with nothing to report. A watch is replaced
by a newer watch and the old one keeps its slot, disabled or
duplicating. A log is written every night for a reader that
stopped reading months ago. A dashboard refreshes on schedule
for an audience of zero. None of this surfaces on its own —
silence is the failure mode, and silence reads as health.

This module is the counter-discipline: a periodic census of
everything the setup runs on a schedule — jobs, event hooks and
detectors, refreshed surfaces — enumerated from the platform's
own lists, classified against evidence, and reconciled to the
count. The census changes nothing. It produces a verdict per
item and a disposition list; removals are separate decisions,
approved one by one under module 00's ticket rule and verified
absent after they happen. The worked run behind the module
censused 77 jobs and hooks on a live setup and found 8 dead and
2 writing output nothing read — none of which had ever been
flagged by the machinery itself.

## Concepts

**Enumerate from the lists, not from memory.** The sample is
every user job (including disabled ones — a disabled job is
still a row) plus every hook, plus every surface with a
refresh schedule. System jobs the platform manages itself are
out of scope, named as out of scope in the report. An orphan
artifact — a log or state file whose job no longer exists — is
itself a finding, recorded as a stale artifact.

**Pre-register the method before the pull.** Window, dead
test, and sample are written down, timestamped, before any
data is read. A census whose window is chosen after seeing the
runs is a story, not a measurement. The report names the
pre-registration and any deviation from it.

**The dead test is cadence-matched.** Dead means: no
successful run inside a window matched to the job's own
cadence, minimum 14 days (extended to the job's creation for
younger jobs), *or* output that nothing reads inside that
window. A weekly job is not dead for missing a day; a daily
job with no success in 14 days is. Where run history is
pruned, the platform's last-success record is the authority,
and the report says so.

**For detectors, count triggers, not fires.** A hook or watch
polls on a cadence and wakes rarely by design. Where the
platform records polls separately from wakes, the dead test
runs on poll counts: a watch that still polls is alive even if
it has never fired. A watch that has stopped polling is dead
however quiet its subject is. Whether a silent watch's
silence is *correct* is a separate spot-check (re-run its
query by hand, compare against its known set) — worth doing
occasionally, scored separately, never folded into the dead
test.

**Every output names its reader.** For each job, the census
records what it writes and who or what reads it: a brief, a
page, another job, the user. Output with no reader is
unread-output, however reliably it is produced. A job that
runs on schedule and produces nothing at all — always
skipping, always empty — is unread-output too: the reader
check fails on the empty set.

**Forensic-only is a disposition, not a verdict.** Some
unread output is kept deliberately as a record for later
investigation. That is legitimate only as an explicit keep
decision with a review date, recorded in the census report.
Unread output without a keep decision is waste awaiting
adjudication; unread output with one is forensic-only until
its review date, when the decision is re-made, not inherited.

**Pair the survivors.** After classification, pair alive
items that watch the same trigger or write the same file.
Duplication hides in pairs: two jobs polling one source, a
hook that superseded a job that was never removed, one job
shape copied across seven schedules. For each pair the census
records which copy is the guarded one (error logging, failure
visibility, the cadence that matters) and whether the split
between detector and worker is clean — one side detects, the
other writes, and a state file with two writers is flagged
for adjudication. Keeping both copies is a decision; the
census makes it a recorded one.

**The pair audit checks the one-writer rule.** Module 00 holds
the rule (procedures §16, state-file writers); the census holds
the periodic check and does not restate it. For every surviving
pair that serves one surface — detector and worker, hook and
scheduled job — list each state file either side touches and
the writers it actually has, from write evidence (the code or
job definition that writes it, modification records), not from
the pair's description of itself. Two actual writers on one
file is a both-writing pair; two wakers on one surface at the
same cadence with separate state is a duplicate trigger. Each
is a finding unless the contract the pair runs under records it
as an exception, and then the census checks that the recorded
exception matches what it found — side, file, field. An
exception that is real but unrecorded is a finding, however
deliberate it sounds.

**The weigh-in checks the budgets.** Module 00 holds the
budget rule for files injected into every turn (procedures
§17), and module 01 applies it to memory files; the census
holds the periodic weigh-in. Each census records, per injected
file: its size now, its recorded budget, and its size at the
previous census. Over budget is a finding that owes the
reshaping §17 describes — the census reports it, it never
trims. An injected file with no recorded budget is a finding
too. Growth under budget is recorded, not flagged: regrowth
after a trim shows between censuses before it shows against
the budget.

**Surfaces get denominators.** A refreshed page or feed is
censused like a job: last successful refresh against its
scheduled cadence, with an expected count (a daily surface
owes roughly one success per day since creation; one missed
refresh is not a pattern, a shortfall is). Where the platform
records opens, the census reads that record: a fresh surface
nobody opens is the surface form of unread-output. And a
refresh that only advances a timestamp while content stands
still is hollow freshness — the census spot-checks sampled
fields against their source rather than trusting the stamp.

**Silent-by-design is alive, on evidence.** Watches that
speak only on exception are alive when their runs succeed and
their silence is the designed output. The census does not
flag them for quiet; it flags failed runs, missing run
records past the cadence window, and detectors whose own
error path is silent. A watch with no run record at all is
unverifiable, and unverifiable is a verdict, not a shrug —
it names what could not be checked and why.

**Verdicts reconcile.** Every enumerated item lands in
exactly one class — alive, alive-pending (created, first run
still in the future), dead, unread-output, unverifiable — and
the counts sum to the sample. A census whose verdicts do not
add up to its enumeration has lost items, which is the one
failure a census may not have.

## Procedure

1. **Pre-register.** Write the method note first: sample
   definition, window, dead test, reader check, pairing rule.
   Timestamp it before pulling data.
2. **Enumerate.** List every user job (enabled and disabled),
   every hook, every refreshed surface. Note system jobs as
   out of scope, by count. Fill one row per item in the census
   table (`templates/census-table.md`): cadence, last success
   or last poll, what it writes, who reads it, verdict,
   evidence.
3. **Classify.** Apply the dead test and the reader check per
   item. Record the evidence for each verdict — the run
   record, the poll count, the named reader — not a summary
   of a summary. Where evidence is pruned or unobservable,
   say which record stood in for it.
4. **Pair.** Pair survivors by trigger and by files written.
   For each pair: which copy is guarded, whether the
   detector/worker split is clean, and the recommendation
   (keep both with reason, keep the guarded copy, fold one
   into the other). Then run the pair audit: actual writers
   per state file, duplicate triggers, and each finding
   checked against the pair's contract for a recorded
   exception.
5. **Weigh in.** Weigh every file injected into every turn
   against its recorded budget and against the previous
   census, in the census table's weigh-in section.
6. **Reconcile.** Sum the verdicts; they must equal the
   enumeration. List the dead and unread-output items
   separately with their evidence, and any orphan artifacts.
7. **Dispositions, separately.** The census recommends; it
   does not remove. Each removal is its own decision under
   module 00's ticket rule — exact job, exact effect, exact
   fallback — and after a removal the census (or the next
   one) verifies the job absent from the platform's list,
   not merely disabled. Forensic-only keeps carry their
   review date into the report. A both-writing pair or an
   over-budget file gets a fix proposal the same way — the
   census names it; the fix is its own decision.
8. **Re-run on cadence.** Monthly by default; quarterly for
   setups with a handful of jobs; always after a wave of
   machinery changes (new hooks replacing jobs is exactly
   when corpses accumulate). Each census is dated and kept;
   verdict changes between censuses are themselves findings.

## Install

1. Copy the module's template to the workspace templates
   folder. There are no tools in this version; the census is
   a procedure run against the platform's own lists.
2. Run the first census (Procedure steps 1–6) before
   scheduling anything. The module's first deliverable is the
   filled census table plus a disposition list, not a cleanup.
3. Schedule the recurring census at the cadence the first run
   justifies, or record the decision to run it on demand.

## Degraded mode (without scheduling)

Without a scheduling capability there are no jobs or hooks to
census, and the dead test does not apply. The module still
installs for its surface half: refreshed pages and feeds are
censused on their denominators, readership, and hollow
freshness, and manual refreshes are treated as jobs with a
human cadence — last run against expected count, reader
named. The weigh-in still runs, by hand on the census's
cadence: injected files exist with or without scheduling.
VERIFY's job-side checks, the pair audit among them, are N/A
until scheduling exists.

One case sits between: a **file-based job register** (job
files plus run records that nothing fires yet) is censusable
as-is — run 32 (2026-12-02) exercised every job-side check,
the dead test and pair audit included, on exactly that. Jobs
installed the same day read as alive-pending until their
first cadence passes; record that rather than calling them
alive.

## Extension points (anchors)

Other modules may attach checks to the census pass — a
readership check on surfaces that record opens, a turn count
for multi-agent work — one recorded owner per attached check,
per module 00's composition rule. The pair audit and the
weigh-in are the census's own checks of rules module 00 holds;
they are not attachments, and the rules stay in module 00. The census owns the enumeration and the
reconciliation; an attached check owns what its column says.
An attached check that stops producing its column is itself
censused like any other job.
