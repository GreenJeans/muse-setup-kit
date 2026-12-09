# Backup job — daily continuity backup

One scheduled job that packs one dated backup set a day. Fill the
placeholders, keep this beside the job, and file a check declaration
(module 15's `check-declaration.md`) before its first run. The job is
read-only toward everything it backs up; its only writes are the new
set, the deletion of sets past the rotation depth, and the health line.

- **Name:** `continuity-backup`
- **Cadence:** daily, at a quiet hour: `<HH:MM local>`.
- **Inventory:** `<path to backup-inventory.txt>`
- **Destination:** `<dest from the inventory>` — off-host if at all
  possible; a backup on the same disk does not survive the disk.
  If the destination is a mount point, verify the mount itself, not
  just the path (`mountpoint <dest>` before the first run and after
  any reboot): the bare directory exists even when the mount is
  down, and a set written to the unmounted directory lands on the
  wrong disk and reads as missing at restore time.
- **Rotation:** `<rotate from the inventory, default 7>` dated sets.
- **Health line:** `<health path from the inventory>`; its reader is
  the morning brief's Systems line (module 02).
- **Restore status:** UNTESTED until a real restore rehearsal on this
  host; scheduled for `<date — or install + 60 days>`.

## Steps

1. `python3 <mechanics>/trace.py emit continuity-backup start --repo -`
   → append to `<trace file>`.
2. Run the pack:
   ```
   python3 <continuity tools>/pack.py <inventory>
   ```
   (The inventory's `mechanics`, `adjudications` and `health` lines
   supply the rest; flags override them.)
3. Act on the exit code:
   - **0** — a new set is promoted and rotation pruned. If the
     report carries `gaps_open`, run `gap_walk.py <inventory>` and
     add the missing dispositions — an unlisted file is not backed
     up.
   - **1** — nothing was promoted and every earlier set is
     untouched. Report the findings to the user by check, file and
     pattern (never a value). `secret_pattern`: remove or rotate
     the secret, or — only if it is not live — add an adjudication
     line. `opaque_binary`: look at the file, then mark it
     `binary-ok` or exclude it. `symlink_escape`: its `rule` says
     which refusal fired. `hard_glob_tracked` /
     `hard_glob_in_history`: a credential-shaped name is in the
     memory repo — untrack it and rewrite history under a separate
     ticket. `destination_missing`: the destination is not there
     (mount down?) — never add `--create-dest` here.
     `sha256_mismatch` / `destination_error`: the destination is
     failing — check it before the next run.
   - **2** — the pack did not run: report it as a failed check,
     never as clean.
4. `python3 <mechanics>/trace.py emit continuity-backup end --repo -`
   (or `error` on exit 1 or 2) → append to `<trace file>`.

## Watched from outside

The job's own silence must show. Schedule the missed-run check with
`missed_runs.py <trace file> --expect continuity-backup:24h` on its
own schedule, list this job in the silent-failure census (module 14)
when installed, and let the brief read the health line's `date`: a
health line older than a day is a failed backup, whatever its
`status` says.
