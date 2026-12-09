# Census table — one per census run (module 14)

Pre-register (write down the method before looking) before the pull (gathering the data): sample, window, dead test (the rule for calling an item dead).
Fill from the platform's own lists and run records, not from
summaries. One row per job, hook (a scheduled trigger that can wake an agent), or refreshed surface (a page updated on a schedule).

- **Census date:**
- **Pre-registration:** (method note + timestamp, recorded
 before data pull)
- **Window:** (cadence-matched per item, sized to how often each one runs, minimum 14 days;
 extended to creation for younger items)
- **Sample:** (every user job incl. disabled + every hook +
 every refreshed surface; system jobs out of scope: count ___)

## Jobs

| id | cadence | last successful run | writes | reader | verdict | evidence |
|---|---|---|---|---|---|---|
|  |  |  |  |  | alive / alive-pending / dead / unread-output / unverifiable |  |
| example: session-sweep (module 15) | 15m | last heartbeat | sweep report; ledger intents | sweep-job step 4 agent |  | heartbeat age; `missed_runs --expect session-sweep:30m` |

## Hooks and detectors

| id | poll cadence | polls in window | wakes in window | detector writes | worker writes | verdict | evidence |
|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  | alive / alive-pending / dead / unread-output / unverifiable |  |

## Refreshed surfaces

| surface | cadence | last successful refresh | expected count vs actual | spot-check vs source | last opened / seen-rate | verdict | evidence |
|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  | alive / alive-pending / dead / unread-output / unverifiable |  |

## Counts (must reconcile)

| verdict | jobs | hooks | surfaces | total |
|---|---|---|---|---|
| alive |  |  |  |  |
| alive-pending |  |  |  |  |
| dead |  |  |  |  |
| unread-output |  |  |  |  |
| unverifiable |  |  |  |  |
| **enumerated** |  |  |  |  |

## Dead list

(One line per dead item: id, why it is dead in substance,
what superseded it if anything.)

## Unread-output list

(One line per item: id, what it writes, the reader check that
failed. Mark forensic-only keeps, items kept only to investigate past problems, with their keep decision and
review date.)

## Duplication pairs (survivors)

(One entry per pair: the two items, the shared trigger or
file, which copy is the guarded one, whether the
detector/worker split, a cheap script that checks and wakes an AI worker, is clean, recommendation.)

## Pair audit (one-writer rule: module 00, procedures §16)

(One row per state file, where a job keeps data between runs, touched by a surviving pair that
serves one surface. Writers come from write evidence, not from
the pair's own description.)

| pair | state file | actual writers | evidence | recorded exception in contract (side / file / field) | finding |
|---|---|---|---|---|---|
|  |  |  |  | none / matches / differs |  |

Duplicate triggers (two wakers, one surface, same cadence,
separate state): (list, each with its contract exception or
finding)

## Weigh-in (injected-file budgets: module 00, procedures §17; module 01 for memory files)

| injected file | size now (bytes) | recorded budget | size at previous census | change | finding |
|---|---|---|---|---|---|
|  |  | (none = finding) | (or "first census") |  | over budget / no budget / — |

## Orphan artifacts

(Logs or state files whose job or hook no longer exists.)

## Dispositions

(One line per dead/unread item: remove / keep forensic-only
(review date ___) / pending adjudication (question stated).
Pair-audit and weigh-in findings get a fix proposal here,
each its own decision.
Removals are separate approved decisions; record each removal
and its verified-absent check, confirming it is really gone, with dates.)

## Caveats

(Pruned history, records that stood in for missing evidence,
reader checks that judge delivery target rather than whether
the user read it, silent-by-design items and how they were
scored.)
