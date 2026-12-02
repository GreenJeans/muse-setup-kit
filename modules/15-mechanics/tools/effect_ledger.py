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
outcome after. Each call's key is sha256("task|step|call") —
deterministic, so a resumed run recomputes the same key with no
registry. A second intent on a key that has an intent but no
outcome (or an outcome of "unknown") is refused: establish
whether the first attempt already took effect before repeating
it. This is the mechanical form of the ticket rule's
don't-repeat-irreversible clause.

Usage:
  effect_ledger.py intent  --ledger <path> --task <id> --step <n>
                           --call <name> [--class <class>]
  effect_ledger.py outcome --ledger <path> --key <sha256>
                           --result done|failed|unknown
  effect_ledger.py check   --ledger <path> --key <sha256>

Exit codes: 0 ok · 1 bad arguments · 3 blocked (open intent) ·
4 unknown key. Records are append-only JSON lines in the ledger
file; the file is created on first intent.
"""
import argparse
import datetime
import hashlib
import json
import os
import sys

CLASSES = ("read", "idempotent_write", "non_retryable_external")
RESULTS = ("done", "failed", "unknown")


def make_key(task, step, call):
    return hashlib.sha256(f"{task}|{step}|{call}".encode()).hexdigest()


def load(path):
    records = []
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    records.append(json.loads(line))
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

    records = load(args.ledger)
    if args.verb == "intent":
        key = make_key(args.task, args.step, args.call)
        if args.cls != "non_retryable_external":
            print(json.dumps({"key": key, "class": args.cls,
                              "blocked": False,
                              "note": "replayable class; no record "
                                      "needed"}))
            return 0
        st = state_of(records, key)
        if st in ("open", "unknown"):
            print(json.dumps({"key": key, "blocked": True,
                              "state": st,
                              "note": "an earlier intent has no "
                                      "confirmed outcome — establish "
                                      "whether it took effect before "
                                      "repeating"}))
            return 3
        append(args.ledger, {"kind": "intent", "key": key,
                             "task": args.task, "step": args.step,
                             "call": args.call, "class": args.cls,
                             "at": now()})
        print(json.dumps({"key": key, "blocked": False}))
        return 0
    if args.verb == "outcome":
        if state_of(records, args.key) is None:
            print(json.dumps({"key": args.key, "error":
                              "unknown key — no intent recorded"}))
            return 4
        append(args.ledger, {"kind": "outcome", "key": args.key,
                             "result": args.result, "at": now()})
        print(json.dumps({"key": args.key, "result": args.result}))
        return 0
    st = state_of(records, args.key)
    print(json.dumps({"key": args.key, "state": st}))
    return 0 if st is not None else 4


if __name__ == "__main__":
    sys.exit(main())
