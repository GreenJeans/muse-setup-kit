#!/usr/bin/env python3
"""effect_ledger.py — effect-class intent/outcome ledger (module 15).

Every action declares an effect class:

  read                  no state change; replay freely
  idempotent_write      state change that converges on repeat
                        (set-to-value, upsert by key); replay freely
  non_retryable_external  state change outside the agent's control
                        that does not converge (send, charge, file,
                        delete, post); replay blocked until the
                        first attempt's outcome is confirmed

The ledger records intent before a non-retryable action and its
outcome after. Each call's key is sha256(json.dumps([task, step,
call])) — deterministic, so a resumed run recomputes the same
key with no registry. A second intent on a key that is open,
unknown, or done is refused (exit 3): establish whether the
first attempt already took effect before repeating it. On exit 3
the caller branches on the JSON state: "done" means mark the
step complete and move on; "open" or "unknown" means stop and
establish what happened. Only "failed" — confirmed not taken
effect — or no record opens a new intent. A timeout or anything
ambiguous is recorded as "unknown", never "failed": recording
failed on an ambiguous attempt reopens the key for a possible
double send. This is the mechanical form of the ticket rule's
don't-repeat-irreversible clause.

Usage:
  effect_ledger.py intent  --ledger <path> --task <id> --step <n>
                           --call <name> [--class <class>]
  effect_ledger.py outcome --ledger <path> --key <sha256>
                           --result done|failed|unknown
  effect_ledger.py check   --ledger <path> --key <sha256>

Exit codes: 0 ok/settled · 2 usage error, unreadable ledger, or
no file lock available · 3 blocked (open, unknown, or done) ·
4 unknown key. Records are append-only JSON lines in the ledger
file; the file is created on first intent. Intent and outcome
hold an exclusive flock on <ledger>.lock around read-check-
append, so concurrent wakes cannot both pass on one key.
"""
import argparse
import datetime
import hashlib
import json
import os
import sys

try:
    import fcntl
except ImportError:  # POSIX-only; no lock means no writes
    fcntl = None

CLASSES = ("read", "idempotent_write", "non_retryable_external")
RESULTS = ("done", "failed", "unknown")


class LedgerUnreadable(Exception):
    def __init__(self, line_no):
        self.line_no = line_no


def make_key(task, step, call):
    return hashlib.sha256(
        json.dumps([task, step, call]).encode()).hexdigest()


def load(path):
    records = []
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as fh:
            for n, line in enumerate(fh, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError:
                    raise LedgerUnreadable(n)
    return records


def append(path, record):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")


def state_of(records, key):
    """None (no record), 'open' (intent, no closing outcome), or
    the closing result."""
    state = None
    for r in records:
        if r.get("key") != key:
            continue
        if r.get("kind") == "intent":
            state = "open"
        elif r.get("kind") == "outcome":
            state = r.get("result")
    return state


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def locked(ledger_path):
    """Exclusive lock on <ledger>.lock, held for the with-block.
    Raises RuntimeError when no lock is available."""
    if fcntl is None:
        raise RuntimeError("no file lock available on this platform")
    os.makedirs(os.path.dirname(os.path.abspath(ledger_path)),
                exist_ok=True)
    fh = open(ledger_path + ".lock", "a+")
    fcntl.flock(fh, fcntl.LOCK_EX)
    return fh


def main(argv=None):
    p = argparse.ArgumentParser(prog="effect_ledger.py")
    sub = p.add_subparsers(dest="verb", required=True)
    pi = sub.add_parser("intent")
    pi.add_argument("--ledger", required=True)
    pi.add_argument("--task", required=True)
    pi.add_argument("--step", required=True)
    pi.add_argument("--call", required=True)
    pi.add_argument("--class", dest="cls",
                    default="non_retryable_external", choices=CLASSES)
    po = sub.add_parser("outcome")
    po.add_argument("--ledger", required=True)
    po.add_argument("--key", required=True)
    po.add_argument("--result", required=True, choices=RESULTS)
    pc = sub.add_parser("check")
    pc.add_argument("--ledger", required=True)
    pc.add_argument("--key", required=True)
    args = p.parse_args(argv)

    try:
        if args.verb == "intent":
            key = make_key(args.task, args.step, args.call)
            if args.cls != "non_retryable_external":
                print(json.dumps({"key": key, "class": args.cls,
                                  "blocked": False,
                                  "note": "replayable class; no record "
                                          "needed"}))
                return 0
            with locked(args.ledger):
                st = state_of(load(args.ledger), key)
                if st in ("open", "unknown", "done"):
                    note = ("already done — mark the step complete "
                            "and move on" if st == "done" else
                            "an earlier intent has no confirmed "
                            "outcome — establish whether it took "
                            "effect before repeating")
                    print(json.dumps({"key": key, "blocked": True,
                                      "state": st, "note": note}))
                    return 3
                append(args.ledger, {"kind": "intent", "key": key,
                                     "task": args.task,
                                     "step": args.step,
                                     "call": args.call,
                                     "class": args.cls, "at": now()})
            print(json.dumps({"key": key, "blocked": False}))
            return 0
        if args.verb == "outcome":
            with locked(args.ledger):
                st = state_of(load(args.ledger), args.key)
                if st is None:
                    print(json.dumps({"key": args.key, "error":
                                      "unknown key — no intent "
                                      "recorded"}))
                    return 4
                if st not in ("open", "unknown"):
                    print(json.dumps({"key": args.key, "error":
                                      f"key already settled as {st} — "
                                      "outcomes do not overwrite"}))
                    return 3
                append(args.ledger, {"kind": "outcome",
                                     "key": args.key,
                                     "result": args.result,
                                     "at": now()})
            print(json.dumps({"key": args.key,
                              "result": args.result}))
            return 0
        st = state_of(load(args.ledger), args.key)
        print(json.dumps({"key": args.key, "state": st}))
        if st is None:
            return 4
        return 3 if st in ("open", "unknown") else 0
    except LedgerUnreadable as exc:
        print(json.dumps({"error": "ledger unreadable",
                          "line": exc.line_no}))
        return 2
    except RuntimeError as exc:
        print(json.dumps({"error": str(exc)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
