# Detector contract

Every script-first detector (watch), a small program that checks a source on a timer and wakes the AI only on news, in this installation
satisfies all eight clauses. The conformance table below is
re-checked whenever a detector is touched — read the scripts,
don't trust memory.

## The eight clauses

1. **State location.** Detector state in one known place
   (`hooks/state/<hook-id>.json`); worker-written disposition (the woken AI's record of how it handled each event)
   files beside it (`<hook-id>-dispositions.json`). One writer
   per file — detectors never write worker files (except a 24h
   "failed" mark), workers never write detector state.
2. **Atomic writes.** Temp file + rename, always. Dry runs never
   write state.
3. **Checkpoint-only-on-complete.** A seen-set (the list of items already handled), line-count,
   baseline, or time checkpoint (a saved marker of how far it has read) advances only for sources read
   fully this run. Multi-source detectors checkpoint per
   source/leg (each separate thing it reads). A failed leg keeps its old checkpoint and re-reads
   next poll — duplicates are cheap, loss is not.
4. **Baseline seeding.** First run (or a new source/leg) seeds
   silently: pre-existing state never wakes anyone.
5. **Failure guardrail.** A consecutive-failure counter per
   detector (per leg where legs are independent). N straight
   total failures (default 2, or the watch's own N) wake once —
   "detector degraded" — then silence until a good poll resets.
6. **Event identity.** Every queued event carries a stable key
   (`<domain>:<stable source id>`) and a version ref where the
   source has one. No title-derived identity.
7. **Fail-open state reads.** Missing/corrupt state → reseed
   baseline silently and log; never crash-loop, never wake on
   reseed.
8. **Testability.** State paths env-overridable (changeable by an environment variable, a setting passed in at launch); time-dependent
   logic reads a test-clock env var (unset in production); a
   dry-run mode that exercises the real read path without
   writing.

Watch for the two common defects: **pending clears on wake**
(clear only on worker disposition; re-queue once; failed mark at
24h) and **stale detector window** (the quiet-hours gate (the rule that keeps it silent overnight) belongs
in the detector; the worker prompt's sentence is a backstop
only).

## Conformance table

| Detector | 1 State | 2 Atomic | 3 Checkpoint | 4 Seeding | 5 Guardrail | 6 Identity | 7 Fail-open | 8 Testable | Notes |
|---|---|---|---|---|---|---|---|---|---|
| _(one row per detector)_ | | | | | | | | | |

Grandfathered legacy choices (explicit, with reason):

- _(none yet)_
