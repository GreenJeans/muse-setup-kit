# Sweep job — session sweep (optional)

One scheduled job that runs the session sweep (a check for stalled or unclosed agent conversations) outside every session
it watches. Fill the placeholders, keep this beside the job, and
file a check declaration (`templates/check-declaration.md`) before
its first run.

- **Name:** `session-sweep`
- **Cadence:** (how often it runs) every 15 minutes. Keep cadence at or under half the
 stall threshold.
- **Stall threshold:** (how long silence lasts before a session counts as stuck) 45 minutes. Below 30 the sweep warns:
 ordinary wake and queue latency runs ~30–40 minutes.
- **Close grace:** 20 minutes (15–30).

## Steps

1. Run the transport adapter (a script that exports the chat's messages): write the swept room's recent events
  as normalized JSON (data in a standard format) to `<events file>`.
2. `python3 tools/trace.py emit session-sweep start --repo -` → append to
  `<trace file>`.
3. Run the sweep:
  ```
   python3 tools/session_sweep.py <events file> --room <room> \
     --ledger <ledger file> --stall-threshold 45 --cadence 15 \
     [--repo <record repo working copy>]
   ```
  Without a wake primitive (a way to wake an agent), add `--report-only`.
4. Act on the exit code:
  - **0** — record the heartbeat (a timestamp proving the job ran); done.
  - **1** — apply the ticket rule (module 00) first. Act only
    when the room's `SCOPE.md` (or a ticket) covers in-room
    coordination posts; otherwise report each proposal and stop.
    When covered, for each entry in `proposals` do exactly that
    one action in the session's own room (MODULE.md, *Act versus
    report*), then record its outcome:
    `python3 tools/effect_ledger.py outcome --ledger <ledger file>
    --key <ledger_key> --result done|failed|unknown`.
    Findings with no proposal are reported, not acted on.
  - **2** — the sweep did not run: report it as a failed check.
5. `python3 tools/trace.py emit session-sweep end --repo -` (or `error`) → append
  to `<trace file>`.

## Watched from outside

The sweep's own silence must show. Schedule the missed-run check
with `missed_runs.py <trace file> --expect session-sweep:30m`, and
list the job's heartbeat in the silent-failure census (module 14)
when installed.
