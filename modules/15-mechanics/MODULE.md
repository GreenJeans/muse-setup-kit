# Module 15 — Mechanics

**Reads:** trace files written by the trace script, the git
working copies it is pointed at, the paths and diffs handed to the
upload guard, and an allowlist kept in the workspace.
**Writes:** trace lines and JSON reports on stdout only — the
caller appends trace lines to its own trace file. The repo
verification step fast-forwards the working copy it checks, unless
told not to pull. **Network:** none, except the repo verification
step's fast-forward pull from the remote a working copy already
tracks. **Jobs:** one stall sweep and one missed-run check on their
own schedule, separate from the workflows they watch; the other
scripts run inline as steps.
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

This module replaces those re-derivations with six small,
deterministic scripts that every agent runs the same way. A
script's exit code and its JSON output are the interface. An
agent step consumes that output — it does not re-check what the
script already checked, and it does not reinterpret a failure as
a pass. The scripts are stdlib Python, offline except where named,
and hold no credentials (they take references, never values).

The module is optional and sits outside every profile: it pays
off once a setup has scheduled workflows worth watching or repos
it pushes to.

## The six scripts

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

## Degraded mode (without scheduling)

Without scheduling there is nothing to sweep on a cadence. The
trace script, the repo verification step, and the upload guard
still install and run inline as procedure steps; the stall sweep
and missed-run check run by hand when a run is in doubt, and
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
