# Module 13 — Delivered-Alerts Ledger

**Reads:** the ledger file (recent window), read by each surfacing
worker before it speaks. **Writes:** the ledger — one append-only
JSONL file; workers append through the script only. **Network:**
none. **Jobs:** none of its own; the monthly 90-day trim folds into
an existing maintenance job.

**Data classes:** personal — title-level summaries of what was
surfaced, never amounts, message bodies, or private details.
**Action classes:** none.

## Purpose

An always-on agent usually has several independent surfacers: an
inbox triage worker, a shared-surface watcher, a morning brief,
health monitors. Each keeps its own private memory of what it
already told the user — or none. The same fact gets delivered two
or three times through different doors, and no worker can answer
"did anyone already tell them this?"

The fix is one shared, append-only record of deliveries that every
surfacer reads before speaking and appends to when it does. It is
the "past messages" half of the memory primitive: not what the
agent knows, but what the user has already been told.

## Shape (three parts, no new jobs)

1. **One JSONL file** — append-only, one object per delivery
   decision, never edited in place. Trim to ~90 days on a monthly
   pass folded into an existing maintenance job.
2. **One small script** (`tools/delivered_ledger.py`) owning all
   reads and writes; workers never hand-roll JSON:
   - `append --source <job-id> --key <key> --kind interrupt|rollup|suppressed --summary <≤100 chars> [--dest <chat>] [--last-ref <ref>]`
   - `recent [--hours N | --window-day] [--limit 20]` — compact
     lines a worker can read in ~300–400 tokens worst case.
   - `check --key <key>` — exit 0 if delivered inside the window
     (for script-side detectors).
3. **One surfacing rule** (`surfacing-rule.template.md`) pasted
   into each surfacing worker's instructions.

## Schema (deliberately small — a locator, not a transcript)

```json
{"ts": "<local ISO>", "source": "<job-id>", "key": "<domain>:<stable-id>", "kind": "interrupt", "summary": "<≤100 chars, title-level only>", "dest": "main", "last_ref": "<optional>"}
```

- `kind`: `interrupt` (sent between briefs), `rollup` (delivered
  inside a digest or brief), `suppressed` (a worker held back
  *because* the ledger showed it delivered — suppressions are the
  measurement signal, and how false suppressions get caught).
- `summary`: title-level only. No amounts, no private details, no
  message bodies — this file gets read into many runs.
- `last_ref` (optional, phase 2): the newest message or version
  ref for the topic. Absent means a legacy entry; see the fallback
  rule under Phase 2.

## Key discipline (get this right or the ledger lies)

The pilot behind this module returned a verdict of **adjust**: the
mechanism worked, the keys drifted. One topic accumulated seven
deliveries under three different keys because a worker minted
fresh slugs instead of reusing. Rules that fixed it:

- **Keys are `<domain>:<stable source id>`** — a thread id, task
  id, entity id. Never a title (titles change; ids don't). Where
  no stable id exists, the surfacing worker mints a short slug
  **once** and reuses it verbatim.
- **Lookup-and-reuse before minting**: a worker about to surface a
  topic first checks the ledger for an existing key for that topic
  and reuses it.
- **Double-append guard**: identical source+key+kind within 60
  seconds is a duplicate wake, not a new delivery — the script
  skips the write.
- **Still-open mentions are deliveries**: a digest's "still open"
  half-line for an already-delivered item logs as `rollup`. It
  *is* a surfacing; the ledger's value is being an honest
  delivered-side record.

## The surfacing rule

1. Before surfacing, read the recent window (`recent`).
2. If the item's key appears as `interrupt` or `rollup` and
   nothing material changed (status flipped, deadline moved,
   escalation): do not re-surface; append a `suppressed` entry
   instead. A material change re-surfaces with the change stated,
   appended as a new entry under the same key.
3. If surfacing: append the entry **as the last action before
   sending**. Honest limit: this is discipline, not a transaction.
   A crash between append and send leaves a phantom entry that
   suppresses one repeat; a missing entry causes a duplicate nag.
   Phantom is the cheaper error — append first.
4. **Fail open, always**: a missing or corrupt ledger, or any
   script error, means deliver as normal and note the failure.
   The ledger must never be why a real alert didn't arrive.

## Phase 2 (adopt when volume justifies)

- **Window-day keys**: for sources whose items recur daily
  (health monitors), bucket the key by *window day* (21:30 local
  to next 21:30) so an overnight hold, a morning digest mention,
  and a 09:00 drain share one key. The script's default lookup
  window is already window-day based (24–48h back).
- **`last_ref` wiring**: detectors carry the newest ref in the
  queued item; a lookup hit whose entry has a matching `last_ref`
  suppresses at the detector (no worker run at all). A hit on an
  entry *without* `last_ref` falls back to the worker's
  material-change check — never treated as "new" or "same" by
  default.
- **Fault epochs**: for urgent down/unreachable classes, suffix
  the key with a fault counter that advances after confirmed
  recovery, so a fresh outage is never masked by an earlier
  same-day fault. Non-urgent flaps keep the plain window-day key
  (flap suppression for the rest of the day is intended) with a
  static non-null `last_ref` token — null or absent stays
  reserved for the legacy fallback.
- **Dispositions**: workers record surfaced/held/dismissed per
  item in a separate keyed file (7-day TTL) so detectors can
  clear in-flight work only on disposition and re-queue
  undispositioned items once before marking them failed at 24h.

## Evaluation

Run a 7-day pilot before trusting it (see VERIFY.md). Count from
the ledger itself: deliveries, suppressions, material-change
re-surfaces, per source. Success means zero cross-source
duplicate deliveries of the same key in the window, suppressions
actually happening (proof the read step is real), and no worker
failures attributable to the script. **Any single confirmed false
suppression — an item the user needed, held back on ledger
grounds — pauses the pilot for redesign.** That is the failure
mode that matters.

## Install

1. Copy `tools/delivered_ledger.py` into the workspace's tools
   folder. No dependencies beyond Python 3.9+ stdlib.
2. Choose the ledger path (default `./delivered-alerts/delivered.jsonl`,
   or set `DELIVERED_LEDGER`) and the timezone (`--tz` or
   `LEDGER_TZ`; default local). Every worker must resolve the same
   path — that sameness is the point. (The global flags `--file`,
   `--tz`, and `--window-start` come before the subcommand.)
3. Paste `surfacing-rule.template.md` into each surfacing worker's
   instructions with its own job id filled in.
4. Run the install checks in VERIFY.md, then the 7-day pilot
   before trusting suppressions.
5. Fold the ~90-day trim into an existing monthly maintenance job.

## What this is not

Not an outbox: no pacing, quiet hours, retry, or digest assembly.
No delivery guarantee, no read receipts. It records the *decision
to surface* — the closest point the agent controls. Pair it with
detector-side window gates and coalescing if wake volume itself
is the problem; the ledger's suppression counts are the data to
tune those with.

## Cost

~0 always-on context (only waking workers read it, ≤400 tokens
on those runs); one JSONL file plus one ~200-line script; no new
jobs or hooks. It replaces nothing — workstream-private state
stays; this supersedes only the assumption that private state
prevents repeats.
