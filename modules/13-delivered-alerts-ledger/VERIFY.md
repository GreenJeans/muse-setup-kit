# Verify — Module 13 (Delivered-Alerts Ledger)

## At install

1. `python3 tools/delivered_ledger.py --help` runs clean.
2. Append a test entry, then `recent` shows it and
   `check --key <test-key>` exits 0. `check` on an unknown key
   exits 1.
3. Append the identical source+key+kind again within 60 seconds:
   the file still holds one entry (double-append guard).
4. Append a `suppressed` entry for a fresh key: `check` on that
   key still exits 1 (suppressions are not deliveries).
5. Point `--file` at a missing path: `recent` prints nothing and
   exits 0; `check` exits 1. Workers treat any script failure as
   "ledger unavailable" and deliver as normal (fail-open).
6. Every surfacing worker's instructions carry the surfacing rule
   (`surfacing-rule.template.md`) with its own job id filled in.

## Deferred

### 7-day pilot (before trusting it)

Count from the ledger itself: deliveries, suppressions,
material-change re-surfaces, per source.

- Success: zero cross-source duplicate deliveries of the same key
  in the window; suppressions actually happening (proof the read
  step is real); no worker failures attributable to the script.
- **Any single confirmed false suppression — an item the user
  needed, held back on ledger grounds — pauses the pilot for
  redesign.** That is the failure mode that matters.
- Key audit at day 7: any topic with deliveries under more than
  one key is a key-discipline defect; fix the minting worker, not
  the ledger.
