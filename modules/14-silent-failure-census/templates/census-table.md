# Census table — one per census run (module 14)

Pre-register before the pull: sample, window, dead test.
Fill from the platform's own lists and run records, not from
summaries. One row per job, hook, or refreshed surface.

- **Census date:**
- **Pre-registration:** (method note + timestamp, recorded
  before data pull)
- **Window:** (cadence-matched per item, minimum 14 days;
  extended to creation for younger items)
- **Sample:** (every user job incl. disabled + every hook +
  every refreshed surface; system jobs out of scope: count ___)

## Jobs

| id | cadence | last successful run | writes | reader | verdict | evidence |
|---|---|---|---|---|---|---|
|  |  |  |  |  | alive / alive-pending / dead / unread-output / unverifiable |  |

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
failed. Mark forensic-only keeps with their keep decision and
review date.)

## Duplication pairs (survivors)

(One entry per pair: the two items, the shared trigger or
file, which copy is the guarded one, whether the
detector/worker split is clean, recommendation.)

## Orphan artifacts

(Logs or state files whose job or hook no longer exists.)

## Dispositions

(One line per dead/unread item: remove / keep forensic-only
(review date ___) / pending adjudication (question stated).
Removals are separate approved decisions; record each removal
and its verified-absent check with dates.)

## Caveats

(Pruned history, records that stood in for missing evidence,
reader checks that judge delivery target rather than whether
the user read it, silent-by-design items and how they were
scored.)
