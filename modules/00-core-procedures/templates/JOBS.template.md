# Jobs

The scheduler-of-record (the one official list of scheduled tasks): every standing job (a task that runs on a schedule) the agent runs, in one
place, in one canonical (fixed, standard) form. The procedures file (the agent's operating manual) names jobs in
backticks; this file is where they are defined.

## Entry format (canonical — two kit tools parse this file)

One bullet per job, exactly this shape (the example line below
is guidance, not an entry — enumerations skip the literal name
`job-name`; run 32, F-29-15):

- `job-name` — cadence; what it owes; where it delivers; run record: <path or "the brief">

Rules both parsers, the tools that read this file (module 01's linter, module 08's curator) rely
on, and a fresh agent's future jobs must keep:

- The bullet starts with the job name in backticks, lowercase
 letters, digits, and hyphens (`morning-brief`, `skill-curator`).
 Bold (`**name**`) is also accepted by both parsers; backticks are
 the house style.
- One job per bullet. A job named in the procedures but missing
 here is a linter (automatic checker) finding; a job here that nothing runs is drift (record and reality out of step)
 for the morning brief's reconciliation (the daily summary's check of this list against what really runs).
- When a job is created, changed, or retired, this file changes in
 the same edit. The brief's detector-silence check (which flags jobs that stopped reporting) reads run
 records (each job's log of its runs) against the cadences (how often each job runs) stated here: a job whose run record
 is 48 hours past its cadence is flagged as silent, and detector
 silence is a failure, not an all-clear.
- Job definitions stay slim. This bullet is a pointer, and the
 job's own instructions are a short pointer too: baselines (reference values to compare against),
 tables, and long instructions live in the state files (saved working records) and
 design docs the job reads, not copied into the job body —
 a job body that carries its own copy of a baseline is a second
 source of truth, and it drifts. Jobs carry watermarks or
 seen-ID lists (markers of where the last run stopped) in their state files, so each run reads only
 what is new since the last run instead of re-reading the
 whole source to find the delta. Two kinds of job are the
 named exceptions, and carry their instructions in full by
 design: a job that is itself an instruction surface (the
 brief's job file hosts the brief's instructions and its
 registered anchors, marked spots other modules may add to), and a job whose work is reading
 everything (the memory linter's review-by sweep, the monthly
 manifest re-hash, re-fingerprinting each tool server's tool list). Slimming either would delete the work,
 not the overhead.

## Jobs

<!-- Entries land here as modules install them, e.g.:
- `sample-brief` — EXAMPLE ONLY: daily at 07:19; the failures-first brief; delivers to the main chat; run record: the brief itself
- `sample-spend-check` — EXAMPLE ONLY: monthly on the 1st (rides sample-brief); bucket usage vs caps; delivers via the brief; run record: the brief's monthly section
A check that rides another job still gets its own bullet, marked as
riding — detector silence reads the cadences stated here. -->

## Planned (not yet scheduled)

Jobs approved in a plan but not yet scheduled (module 08's rollout
waits for the user's scheduling approval, for instance) are recorded
here, in the same bullet shape, with the approval they wait on named.
Detector silence does not read this section. When a job is scheduled,
its bullet moves up to Jobs in the same edit.
