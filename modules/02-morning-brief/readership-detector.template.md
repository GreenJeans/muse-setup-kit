# Readership detector — <surface>

A surface (anything the agent publishes for someone to read) that records opens needs something that reads the
record. Without that, the telemetry (usage data the platform records automatically) is a silent failure wearing
a dashboard's clothes. One file per watched surface. The detector
is a watch: script-first (a plain script does the checking; the AI wakes only on a problem), silent when readership is healthy, and
it always writes a run record (a one-line log of each check). It satisfies all eight clauses of
`detector-contract.template.md` and gets a row in that table.

- **Surface:** (the brief, a page, a feed: name and location)
- **Reader:** (who is supposed to open it. A named person or
  role, never "whoever")
- **Read telemetry:** (where opens are recorded: last-opened
  stamp, per-unit seen marks, or reply/acknowledge events used
  as a proxy (a stand-in signal). Name the proxy as a proxy. If the platform
  records nothing, write "declared-not-observable" and stop
  here: no detector, and the gap is recorded in the plan)
- **Units:** (what counts as one delivered item: a brief, a
  feed entry, a page section)
- **Cadence:** (how often the surface is meant to be read)

## Triggers

1. **Stale last-opened.** No open recorded for <N> cadence
   windows (default: 3 for a daily surface, 2 for a weekly
   one). A daily brief nobody opened in three days is unread
   output.
2. **Collapsed seen-rate.** Seen units ÷ delivered units over a
   trailing window of recent days (default 7 days) falls below <floor>
   (default 20%), or reaches zero with any units delivered.
   Opens with nothing seen still count as collapse: a feed that
   is opened but never scrolled is not being read.

Record the denominator every run: delivered units, seen units,
window. A rate printed without its denominator cannot be
checked.

## Behaviour

- **Seeding:** the first run records the baseline silently.
  History from before the detector existed never fires
  (contract clause 4).
- **Fires to:** the brief's Failures section, one line per
  surface: surface, which trigger, last opened, seen/delivered,
  window. Fires once per episode, then stays silent until
  readership recovers or the user decides.
- **Telemetry unreadable:** reported as detector degraded, never
  as healthy readership (contract clause 5).
- **The decision a fire asks for:** keep (and say why it goes
  unread), change the surface, move the reader, or retire it.
  A surface nobody reads is a retirement candidate, not a
  maintenance task.

## Run record

| Run (time) | Delivered | Seen | Window | Last opened | Trigger | Outcome |
|---|---|---|---|---|---|---|
| _(one row per run)_ | | | | | | |
