# Verify — Module 15 (Mechanics)

## At install

1. Each script's `--help` exits 0 from the installed directory.
2. The installed tests pass:
   `python3 -m unittest discover -s tests -t tests` reports OK,
   seven test files, none skipped.
3. Trace round-trip: emit a `start` line for a test workflow into
   a scratch trace file; `stall_sweep.py` on it exits 0 with
   `open_runs: 1`; emit its `end` line; the sweep reports
   `open_runs: 0`. `missed_runs.py` with `--expect <test>:1h`
   exits 0; with an unseen workflow name it exits 1 (`never_ran`).
4. Exit-2 handling: point each sweep at a missing trace file and
   confirm the caller's wiring treats the exit 2 as a failed
   check, not as clean.
5. One check declaration filled per wired check, dated before its
   first run.
6. The stall sweep and missed-run check are scheduled as their own
   job, not as steps inside a workflow they watch. N/A without
   scheduling.
7. If the session sweep is wired: run it on a fixture events file
   holding one session opened an hour ago with a turn owed; it
   exits 1 with one `re_ring` proposal, and a second run against
   the same ledger proposes nothing. N/A without the sweep.
8. If the setup pushes to repos: `upload_guard.py diff <repo>` is
   step zero in each push procedure, and runs clean on the current
   unpushed range (or reports findings that are then fixed before
   any push). N/A if the setup pushes nowhere.

## Deferred

### First week (before trusting it)

- **Seeded miss:** skip one watched run deliberately (or expect a
  workflow that is not running); the next missed-run check reports
  it as `missed_window` or `never_ran`, and the named reader sees
  it.
- **Seeded wedge:** emit a `start` with no `end` for a test
  workflow; the next sweep past the timeout reports `stalled_run`.
- **Heartbeat:** stop the sweep job once; the reader flags the
  stale heartbeat inside its staleness limit. A sweep whose
  absence nobody notices has failed this check.
- Trace lines across the week parse: every watched workflow shows
  matched `start`/`end` pairs, and no hand-written lines.
