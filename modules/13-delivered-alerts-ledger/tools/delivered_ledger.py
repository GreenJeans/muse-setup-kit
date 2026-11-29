#!/usr/bin/env python3
"""Delivered-alerts ledger — anti-repeat memory for proactive agents.

One append-only JSONL file records what surfacing workers have already
told the user, so a waking worker can avoid re-surfacing the same topic
inside the lookup window. See MODULE.md for the surfacing rule and the
key discipline; this script owns all reads and writes.

Commands:
  append --source ID --key KEY --kind interrupt|rollup|suppressed
         --summary TEXT [--dest main] [--last-ref REF]
  recent [--hours N | --window-day] [--limit 20]
         compact lines for a worker to read before surfacing
  check  --key KEY [--hours N | --window-day]
         exit 0 if KEY was delivered (interrupt/rollup) in window

Lookup window: --hours when given; otherwise the window-day (since the
previous window-day start, default 21:30 local — an overnight hold, a
morning digest mention, and a 09:00 drain share one window).

Ledger path: --file PATH, else $DELIVERED_LEDGER, else
./delivered-alerts/delivered.jsonl
Timezone: --tz ZONE, else $LEDGER_TZ, else local time.
Fail-open is the caller's job: a nonzero exit means "ledger
unavailable", never "do not deliver".
"""
import argparse
import json
import os
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

DEFAULT_PATH = os.path.join("delivered-alerts", "delivered.jsonl")
DELIVERED_KINDS = ("interrupt", "rollup")


def tzinfo(args):
    name = getattr(args, "tz", None) or os.environ.get("LEDGER_TZ")
    if name:
        return ZoneInfo(name)
    return datetime.now().astimezone().tzinfo


def ledger_path(args):
    return args.file or os.environ.get("DELIVERED_LEDGER") or DEFAULT_PATH


def load_entries(path):
    """Tolerant read: missing file = no entries; corrupt lines skipped.

    A timestamp with no UTC offset is corrupt for window math and is
    skipped like any other bad line: dropping it can only cause a
    duplicate delivery, never a false suppression, and one bad line
    must not disable dedupe for the whole window.
    """
    entries = []
    try:
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    e = json.loads(line)
                    e["_ts"] = datetime.fromisoformat(e["ts"])
                    if e["_ts"].tzinfo is None:
                        continue
                    entries.append(e)
                except Exception:
                    continue
    except FileNotFoundError:
        pass
    return entries


def window_day_start(now, start_hhmm):
    """Start of the current window-day; lookup goes one window back."""
    hh, mm = (int(x) for x in start_hhmm.split(":"))
    start = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if now < start:
        start -= timedelta(days=1)
    return start - timedelta(days=1)


def window_entries(entries, args):
    tz = tzinfo(args)
    now = datetime.now(tz)
    if getattr(args, "hours", None) is not None:
        cutoff = now - timedelta(hours=args.hours)
    else:
        cutoff = window_day_start(now, args.window_start)
    return [e for e in entries if e["_ts"] >= cutoff]


def compact(e, summary_len=70, key_len=44):
    key = e.get("key", "")
    if len(key) > key_len:
        key = key[: key_len - 1] + "…"
    summary = e.get("summary", "")
    if len(summary) > summary_len:
        summary = summary[: summary_len - 1] + "…"
    return f"{e['_ts']:%m-%d %H:%M} {e.get('source','?')} [{e.get('kind','?')}] {key} {summary}"


def cmd_append(args):
    path = ledger_path(args)
    summary = args.summary.strip()
    if len(summary) > 100:
        summary = summary[:100]
    now = datetime.now(tzinfo(args))
    # Double-append guard: an identical source+key+kind append within
    # 60s is a duplicate wake, not a new delivery — skip the write.
    # Fail-open: any read error falls through to the write.
    try:
        for e in reversed(load_entries(path)):
            age = (now - e["_ts"]).total_seconds()
            if age >= 60:
                break
            if (e.get("source") == args.source and e.get("key") == args.key
                    and e.get("kind") == args.kind):
                return 0
    except Exception:
        pass
    entry = {
        "ts": now.isoformat(timespec="seconds"),
        "source": args.source,
        "key": args.key,
        "kind": args.kind,
        "summary": summary,
        "dest": args.dest,
    }
    if getattr(args, "last_ref", None):
        entry["last_ref"] = args.last_ref
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())
    return 0


def cmd_recent(args):
    entries = window_entries(load_entries(ledger_path(args)), args)
    for e in entries[-args.limit:]:
        print(compact(e))
    return 0


def cmd_check(args):
    entries = window_entries(load_entries(ledger_path(args)), args)
    for e in reversed(entries):
        if e.get("key") == args.key and e.get("kind") in DELIVERED_KINDS:
            print(compact(e))
            return 0
    return 1


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--file", help="ledger path override")
    p.add_argument("--tz", help="IANA timezone (default: local)")
    p.add_argument("--window-start", default="21:30",
                   help="window-day start HH:MM (default 21:30)")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("append")
    a.add_argument("--source", required=True)
    a.add_argument("--key", required=True)
    a.add_argument("--kind", required=True,
                   choices=["interrupt", "rollup", "suppressed"])
    a.add_argument("--summary", required=True)
    a.add_argument("--dest", default="main")
    a.add_argument("--last-ref",
                   help="optional newest-message ref for the topic")
    a.set_defaults(fn=cmd_append)

    r = sub.add_parser("recent")
    r.add_argument("--hours", type=float, default=None)
    r.add_argument("--window-day", action="store_true",
                   help="window-day lookup (the default when --hours is absent)")
    r.add_argument("--limit", type=int, default=20)
    r.set_defaults(fn=cmd_recent)

    c = sub.add_parser("check")
    c.add_argument("--key", required=True)
    c.add_argument("--hours", type=float, default=None)
    c.add_argument("--window-day", action="store_true",
                   help="window-day lookup (the default when --hours is absent)")
    c.set_defaults(fn=cmd_check)

    args = p.parse_args()
    try:
        return args.fn(args)
    except Exception as e:
        # Exit 2 = ledger unavailable (bad --tz, bad --window-start,
        # I/O error). Exit 1 is reserved for check's "not delivered",
        # so the caller can tell a failure from a miss and note it.
        print(f"delivered-ledger: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
