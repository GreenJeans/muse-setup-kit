# Verify — Module 16 (Continuity & exit)

## At install

1. Each tool's `--help` exits 0 from the installed folder.
2. The installed tests pass:
   `python3 -m unittest discover -s tests -t tests` reports OK, five
   test files, none skipped. They carry the three canaries and the
   mutation proof (stub any tool and its tests go red).
3. **Fixture rehearsal.** In a scratch folder, pack a fixture memory
   repo, identity tree and environment tree, then restore the set
   into a second scratch root per its RESTORE.md and diff against the
   fixture: memory files and history match; identity and environment
   match, except hard-excluded and derived files.
4. **Canary 1 — symlink escape.** In the fixture, add a symlink
   inside an included folder pointing at a `.env` outside the root.
   `gap_walk.py` and `pack.py` both exit 1 with `symlink_escape`;
   nothing is written to the destination.
5. **Canary 2 — failure preserves rotation.** Pack seven clean dated
   sets (`--date`), plant a fake secret in an included file, pack an
   eighth: exit 1, no staging folder left, and all seven prior sets
   byte-identical (compare checksums before and after).
6. **Canary 3 — large file and opaque binary.** A fake secret placed
   after the first 5 MB of a text file is caught; an included binary
   without `binary-ok` fails with `opaque_binary`.
7. The live inventory's `gap_walk.py` run exits 0, and every
   reprovision note names a module 06 credential-inventory row.
8. The first live pack exits 0; its RESTORE.md opens with the
   UNTESTED banner; the health file holds one line of JSON with
   `"status": "ok"`. With the destination unmounted or renamed, a
   pack exits 1 with `destination_missing` and creates nothing.
9. `git -C <memory store> log --all --name-only --format=` lists no
   hard-glob name (`.env`, `*.pem`, `id_*`, …): the pack would refuse
   it (`hard_glob_in_history`).
10. The backup job is scheduled on its own, traced, with a check
   declaration and a `missed_runs` expectation. N/A without
   scheduling.

## Deferred

### First week (install + 7 days; fallback: install + 14 days)

- Seven dated sets exist and rotation pruned cleanly: the eighth
  run removed the oldest set and nothing else.
- Module 02's brief Systems line reads live backup health from the
  health file, and flags a stale one.
- Module 14's census row for the backup job is live (when
  installed).
- **Seeded miss:** skip one backup run deliberately; the next
  `missed_runs` check reports it, and the named reader sees it.

### First live restore rehearsal (scheduled date; fallback: install + 60 days)

- Restore the latest set into a scratch root on this host, following
  its RESTORE.md exactly, and diff it against the live trees. Record
  the result. Only on a clean diff does the inventory get its
  `restore_rehearsed_at` line, and only then does RESTORE.md drop the
  UNTESTED banner.
- If the date passes without a rehearsal, the brief says so until it
  happens: an unrehearsed restore past its fallback date is a
  standing failure, not a quiet one.
