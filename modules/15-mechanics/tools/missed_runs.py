#!/usr/bin/env python3
"""Missed-run check: catches the run that never started.

Complements stall_sweep.py: stall_sweep catches start-without-end; this catches
no start line inside the expected window at all, plus recent error markers.
Reads only trace lines in the trace.py format and the --expect declarations
given on the command line; nothing else is read.
Declared checks: never_ran (failure), missed_window (failure),
recent_error (warning).
Usage: missed_runs.py <trace-file>... --expect <workflow>:<window> [--expect ...]
Window: Nh or Nm (e.g. 24h, 90m); 15 min drift allowance added. JSON on stdout.
Exit 0 clean (warnings allowed), 1 findings, 2 usage/unreadable.
"""
import json, re, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

LINE = re.compile(r"^(?P<ts>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z) \| (?P<wf>[a-z0-9-]+) \| (?P<commit>[0-9a-f]{7,40}|-) \| (?P<marker>start|end|error)")

def parse_window(w):
    m = re.match(r"^(\d+)([hm])$", w)
    if not m: return None
    n = int(m.group(1))
    return timedelta(hours=n) if m.group(2) == "h" else timedelta(minutes=n)

def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__); return 0 if a else 2
    expects, files = {}, []
    i = 0
    while i < len(a):
        if a[i] == "--expect" and i + 1 < len(a):
            wf, _, win = a[i + 1].partition(":")
            td = parse_window(win)
            if td is None:
                print(json.dumps({"error": f"bad window: {win}"})); return 2
            expects[wf] = td; i += 2
        else:
            files.append(a[i]); i += 1
    if not files or not expects:
        print(json.dumps({"error": "need trace files and at least one --expect"})); return 2
    now = datetime.now(timezone.utc)
    latest, errors = {}, []
    for f in files:
        p = Path(f)
        if not p.is_file():
            print(json.dumps({"error": f"trace file not found: {f}"})); return 2
        for line in p.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            m = LINE.match(line.strip())
            if not m: continue
            ts = datetime.strptime(m.group("ts"), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            wf = m.group("wf")
            if wf not in latest or ts > latest[wf]: latest[wf] = ts
            if m.group("marker") == "error" and now - ts <= timedelta(hours=24):
                errors.append({"workflow": wf, "at": m.group("ts"), "file": f})
    findings = []
    for wf, win in expects.items():
        last = latest.get(wf)
        if last is None:
            findings.append({"check": "never_ran", "workflow": wf, "severity": "failure"})
        elif now - last > win + timedelta(minutes=15):
            findings.append({"check": "missed_window", "workflow": wf,
                             "last": last.strftime("%Y-%m-%dT%H:%M:%SZ"),
                             "age_h": round((now - last).total_seconds() / 3600, 1), "severity": "failure"})
    for e in errors:
        findings.append({"check": "recent_error", **e, "severity": "warning"})
    out = {"script": "missed_runs.py", "checked_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
           "latest": {k: v.strftime("%Y-%m-%dT%H:%M:%SZ") for k, v in latest.items()}, "findings": findings}
    print(json.dumps(out, indent=1))
    return 1 if any(f.get("severity") != "warning" for f in findings) else 0

if __name__ == "__main__":
    sys.exit(main())
