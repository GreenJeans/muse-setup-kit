# Module 15 — Mechanics

**Reads:** trace files written by the trace script, the git working
copies it is pointed at, the paths and diffs handed to the upload guard,
an allowlist kept in the workspace, and room-event files from a
transport adapter.
**Writes:** trace lines and JSON reports on stdout only — the caller
appends trace lines to its own trace file. The repo verification step
fast-forwards the working copy it checks, unless told not to pull. The
effect ledger and session sweep append to a caller-named ledger file.
**Network:** none, except the repo verification step's fast-forward pull
from the remote a working copy already tracks. **Jobs:** one stall sweep
and one missed-run check on their own schedule, separate from the
workflows they watch, plus an optional session sweep outside the
sessions it watches; the other scripts run inline as steps.
**Data classes:** personal — trace notes and scanned paths can
name anything the setup touches; the upload guard reports path,
line and pattern only, never a matched value.
**Action classes:** none — the scripts report; the only change any
of them makes is the fast-forward of a local working copy, which
touches no remote and is reversible.

## Purpose

An agent asked to "check whether last night's job ran" will check
differently each time: a different file, a different reading of
"ran", a different idea of how late is late. Ask three agents and
you get three procedures, none written down. The same goes for
"make sure nothing secret is in this push" and "is this repo
current?" — each is re-derived by prose, every run, and prose
drifts.

This module replaces those re-derivations with seven small,
deterministic scripts that every agent runs the same way. A
script's exit code and its JSON output are the interface. An
agent step consumes that output — it does not re-check what the
script already checked, and it does not reinterpret a failure as
a pass. The scripts are stdlib Python, offline except where named,
and hold no credentials (they take references, never values).

The module is optional and sits outside every profile: it pays
off once a setup has scheduled workflows worth watching or repos
it pushes to.

## The seven scripts

- **`tools/trace.py`** — emits one run-record line:
  `<ISO-UTC> | <workflow> | <commit or -> | <start|end|error>`,
  with an optional `cost=` field and an optional note. Agents
  never hand-write trace lines; a hand-written line that the
  sweeps cannot parse is a silent failure.
- **`tools/stall_sweep.py`** — flags a `start` line with no `end`
  or `error` after it, past a timeout (30 minutes by default).
  Emits a heartbeat timestamp so the sweep's own silence is
  visible.
- **`tools/missed_runs.py`** — flags a workflow with no line at
  all inside its expected window (`--expect <workflow>:<window>`,
  e.g. `daily-brief:24h`, plus a 15-minute drift allowance), a
  workflow that never ran, and recent `error` markers (warning
  only). It reads trace lines and its `--expect` arguments,
  nothing else.
- **`tools/repo_verify.py`** — refuses a dirty tree, pulls
  fast-forward only, and reports local HEAD against the remote
  HEAD. Run it before building from, trusting, or pushing a
  working copy.
- **`tools/upload_guard.py`** — a name allowlist plus a
  secret-pattern scan, in five modes: `list`, `names`, `scan`,
  `upload` (names first; a refused name is never opened), and
  `diff` (scans only the lines a push would add). Findings name
  the path, line and pattern; a matched value is never printed,
  not even a prefix.
- **`tools/effect_ledger.py`** — the effect-class ledger. Every
  action declares a class (`read`, `idempotent_write`,
  `non_retryable_external`); before a non-retryable action the
  run records `intent` under the deterministic key
  sha256(json.dumps([task, step, call])), and `outcome` after.
  A second intent on an open, unknown, or done key is refused
  (exit 3): establish whether the first attempt took effect
  before repeating it. On exit 3 the caller branches on the
  JSON state — `done` means mark the step complete and move
  on; `open`/`unknown` means stop and establish. Only `failed`
  (confirmed not taken effect — a timeout is `unknown`, never
  `failed`) or no record opens a new intent. Replayable classes
  never block. The mechanical form of the ticket rule's
  don't-repeat-irreversible clause (module 00 §2).
- **`tools/session_sweep.py`** — for setups where several agents
  share a room and run sessions in it. Reads a normalized
  room-event file and flags sessions that stalled with a turn
  owed, expired unclosed, reached their turn cap, or closed
  without a closeout; it proposes at most one action per agent per
  session-open and records each proposal in the effect ledger.
  Optional; see *Session sweep* below.

Stall sweep and missed-run check are complements: one catches the
run that started and never finished, the other the run that never
started. Install both or neither.

## Concepts

**The typed status contract.** Every script speaks the same
contract, and callers act on it and nothing else:

- exit **0** — clean; warnings may be present;
- exit **1** — at least one `failure` finding;
- exit **2** — usage error or unreadable input: *the check did not
  run*. A caller treats exit 2 as a failed check, never as clean.

Output is one JSON object carrying `script` and a `findings` list;
each finding carries `check` (an id the script declares in its

One exception: `tools/effect_ledger.py` is a stateful verb tool, not a
checker. Its exit 3 (blocked — open, unknown, or done) and 4
(unknown key) are its own verdict codes, and its output is a
bare JSON object per verb. An unreadable ledger exits 2 with the
line number, per the contract's unreadable-input rule.
`--help`) and `severity` (`failure` or `warning`). The JSON is the
locator; the exit code is the verdict.

**Pre-declared checks.** Before a check's first run, write down
what it reads, where it runs, which check ids it may report, and
what the caller does on each exit code — the declaration template
(`templates/check-declaration.md`), one per wired check. A check
whose pass condition is written after its first result is a story,
not a check. A changed pass condition is a new, dated declaration.

**Watchers run outside what they watch.** The stall sweep and the
missed-run check run on their own schedule, never as a step inside
the workflow they watch: a wedged runner cannot report its own
wedge. Whatever reads their output also checks the heartbeat is
fresh — a sweep that stopped running looks exactly like a sweep
that found nothing.

**Per-run cost, optionally.** `tools/trace.py` takes `--cost` on
the `end` or `error` line — free text such as `tokens=41200`,
`usd=0.38`, or `bucket=subscription`. The sweeps ignore it; module
09's spend check (when installed) can read it. Record it where cost
matters; leave it off where it does not.

**The pattern-citation rule.** A procedure step that relies on a
mechanic cites it by name — script and check id — in its own
instructions and in its report ("missed_runs: missed_window on
daily-brief"), not by paraphrase. A mechanic adopted from elsewhere
cites the pattern it implements, never the instance it was lifted
from: patterns travel, instance data does not.

**One writer per document.** Each trace file, register, or state
document has exactly one writer. Two workflows that need a trace
each get their own file; the sweeps take several files at once.
A document with two writers is flagged, not merged.

**The pre-push scan is step zero.** Before any direct-to-main push,
the first step — before review, before the push command — is
`tools/upload_guard.py` in `diff` mode on the repo, which scans
exactly the lines the push would add. Exit 1 stops the push; exit 2 stops it too.

**Fixed snapshot.** A check, review, or build names the exact
commit it ran against, and its result speaks for that commit only.

## Session sweep (multi-agent rooms)

The stall sweep's shape — a start with no end past a timeout,
plus a heartbeat, run outside what it watches — applied to
sessions agents hold in a shared room. Agents mark sessions with
the grammar in `templates/session-markers.md`: keyed OPEN and
CLOSED, PAUSED/RESUMED, FANOUT/AGGREGATE, and a CLOSEOUT receipt
posted after the closer dispatches the CLOSED message's
`follow-ons:`.

**Transport adapter contract.** The sweep never touches the
network. A small adapter, specific to the chat platform, writes
the swept room's recent events as JSON: `{"events": [...]}`, each
event carrying `room`, a room-scoped stable `id`, a `seq` that
increases monotonically per room, the server's UTC `ts`, `sender`,
and `body`. `sender` is the agent's bare name as rota fields write
it (`agent-b`); the sweep strips a leading `@` from senders and
from every agent field alike. The sweep refuses (exit 2) a file
that breaks the contract — non-monotonic `seq`, duplicate ids, a
timestamp that is not server UTC. Time is always the server's: a declared `opened:`
in a message is never read. A platform that can wake an agent lets
the sweep act; without that wake primitive, run it with
`--report-only` and it reports findings and proposes nothing.

**Act versus report.** The script proposes; the agent acts. Exit
1 with entries in `proposals` means: do exactly each proposed
action, in the session's own room, then record its outcome with
the `outcome` verb of `tools/effect_ledger.py` and the proposal's
`ledger_key`. A finding with no proposal is reported, not acted
on. The ladder, lowest rung first:

1. **`re_ring`** the agent who owes the turn — once, posted as a
   `RE-RING` marker so it never counts as a turn.
2. **`close`** asked of the session's owner, only once no turn is
   owed: an expired session with a turn still owed gets the one
   late re-ring first, never a close. A session with no `turns:`
   rota may owe a turn the sweep cannot see: its expiry is
   reported with `turn_owed_by: "unknown"` and never closed.
3. **`closeout_nudge`** to the closer when a closed session has
   no CLOSEOUT receipt, or its record gate is not green, past the
   15–30 minute close grace.
4. **`escalate`** to `human-review`.

Each rung is a post the agent makes. Apply the ticket rule
(module 00) first. Act only when the room's `SCOPE.md` (or a
ticket) covers in-room coordination posts; otherwise report the
proposal. The one-action cap is mechanical: the sweep keys each
proposal `[f"{room}:{topic}:{open_event_id}", action,
target_agent]` in the effect ledger and never proposes the same
action to the same agent twice for one session-open. A topic reopened
under the same slug is a new session-open with fresh keys.

**Escalate, never re-ring blindly.** The sweep proposes
`escalate` in place of any other rung when a session has been
stuck over two hours, when a re-rung agent is still silent a full
stall threshold after the ring (a second unanswered owed
handoff), or when a peer has logged a gate refusal — a refused
gate is never re-rung.

**False-positive guards.** Markers count only on a message's
first line (a quoted marker is noted as `embedded_marker_ignored`
and ignored); topics match exactly after slug normalization; one
active session per room and topic, so concurrent sessions never
displace each other; a duplicate OPEN replaces the first and
reports any differing terms; a CLOSED that matches nothing is a
finding; handoffs resolve only in the swept room — a reply posted
elsewhere does not answer, and nothing is re-rung cross-room;
paused sessions are not swept; in a fan-out, unposted peers owe
before the deadline and the coordinator owes the aggregate at and
after it.

**Record gate.** With `--repo` pointing at the working copy the
session's `record:` path lives in, a closeout also waits for a
commit after the open that touches that path and names the topic.
The path is normalized first — a leading repo name, a trailing
`@ <sha>`, and trailing parenthetical notes are stripped; a path
with `..` or a leading `/` is rejected. With no repo wired the gate
is `not_configured` and does not hold the closeout open.

**Cadence.** Stall threshold 45 minutes (`--stall-threshold`; the
sweep warns below 30 — ordinary wake and queue latency runs about
30–40 minutes), cadence 15 (`--cadence`; keep it at or under half
the threshold). Schedule it with `templates/sweep-job.template.md`:
its own job, outside the sessions it watches, traced with
`tools/trace.py` and itself watched by
`missed_runs.py --expect session-sweep:30m`.

## Install

1. Copy the module's `tools/` directory (scripts and their tests)
   to the workspace (a `mechanics` folder under the workspace's
   tools folder, for example), and the declaration
   template to the workspace templates folder.
2. From the installed directory, run the module's tests:
   `python3 -m unittest discover -s tests -t tests`. All green
   before anything is wired; a red test means a broken copy.
3. Pick a trace-file location per workflow (one writer each) and
   wire `tools/trace.py` into each watched workflow: `start` as its
   first step, `end` or `error` as its last.
4. Fill one check declaration per wired check, then schedule the
   stall sweep and the missed-run check as their own job, outside
   the workflows they watch, with one `--expect` per workflow at
   its real cadence.
5. Name the reader of the sweep output (the brief's failures
   section when module 02 is installed) and its heartbeat
   staleness limit.
6. If the setup pushes to any repo, make
   `tools/upload_guard.py` in `diff` mode step zero of every push
   procedure, and `tools/repo_verify.py` on the repo the step
   before any build from a working copy. For backups or uploads, keep the
   allowlist in the workspace and gate with `upload` mode.
7. Optional, for multi-agent rooms: copy
   `templates/session-markers.md` into the room's shared
   procedures, write the transport adapter, and schedule the
   session sweep from `templates/sweep-job.template.md` with its
   own check declaration.

## Degraded mode (without scheduling)

Without scheduling there is nothing to sweep on a cadence. The
trace script, the repo verification step, and the upload guard
still install and run inline as procedure steps; the stall sweep
and missed-run check run by hand when a run is in doubt (the
session sweep likewise, in `--report-only`), and
VERIFY's schedule checks are N/A until scheduling exists.

## Extension points (anchors)

Other modules call these scripts rather than re-implementing
them: module 14's census can read the missed-run check's output as
run evidence, module 02's brief can surface its failures, and
module 09 can read `cost=` fields. A module that consumes a script
cites it by name (the pattern-citation rule) and treats exit 2 as
a failed check. New scripts are added only with their own
declared checks, a test that fails without the script, and the
same status contract.
