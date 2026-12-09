# Surfacing rule — paste into each surfacing worker's instructions

Before surfacing (showing or sending) anything to the user:

1. Read the recent window:
  `python3 tools/delivered_ledger.py recent`
2. If the item's key (its stable ID) appears as `interrupt` or `rollup` and nothing
  material changed (status flipped, deadline moved, escalation): do
  not re-surface. Append a `suppressed` entry instead:
  `python3 tools/delivered_ledger.py append --source <your-job-id> --key <key> --kind suppressed --summary "<title-level, ≤100 chars>"`
  A material change re-surfaces with the change stated, appended as
  a new entry under the same key.
3. If surfacing: append the entry as the last action before sending
  (`--kind interrupt` between digests, `--kind rollup` inside one).
  This is discipline, not a transaction (an all-or-nothing operation): a crash between append and
  send leaves a phantom entry (a record of an alert that never went out) that suppresses one repeat; a missing
  entry causes a duplicate nag. Phantom is the cheaper error —
  append first.
4. Fail open, always: a missing or corrupt ledger (the log of alerts already sent), or any script
  error, means deliver as normal and note the failure. The ledger
  must never be why a real alert didn't arrive.

Keys are `<domain>:<stable source id>` — a thread id, task id, entity
id. Never a title. Check the ledger for an existing key for the topic
and reuse it before minting a new one.
