#!/usr/bin/env python3
"""Stall sweep for trace files: flag start lines with no end/error past timeout.

Runs OUTSIDE the workflows it watches (its own schedule), so a wedged runner
never has to flag itself. Reads trace files in the trace.py format.
Declared checks: stalled_run (failure).
Exit 0 clean, 1 stalls, 2 usage/unreadable. JSON on stdout, including a
heartbeat field for the caller to record — the sweep's own silence must be
detectable, so whatever reads its output also checks the heartbeat is fresh.
Usage: stall_sweep.py <trace-file>... [--timeout-min 30]
"""
import json, re, sys
from datetime import datetime, timezone
from pathlib import Path

LINE = re.compile(r"^(?P<ts>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z) \| (?P<wf>[a-z0-9-]+) \| (?P<commit>[0-9a-f]{7,40}|-) \| (?P<marker>start|end|error)")

def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__); return 0 if a else 2
    timeout = 30
    if "--timeout-min" in a:
        i = a.index("--timeout-min")
        try:
            timeout = int(a[i + 1])
        except (IndexError, ValueError):
            print(json.dumps({"script": "stall_sweep.py", "error": "--timeout-min needs an integer"})); return 2
        a = a[:i] + a[i + 2:]
    if not a:
        print(json.dumps({"script": "stall_sweep.py", "error": "need at least one trace file"})); return 2
    now = datetime.now(timezone.utc)
    stalls, open_runs = [], {}
    for f in a:
        p = Path(f)
        if not p.is_file():
            print(json.dumps({"script": "stall_sweep.py", "error": f"trace file not found: {f}"})); return 2
        for line in p.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            m = LINE.match(line.strip())
            if not m: continue
            key = (str(p), m.group("wf"))
            if m.group("marker") == "start":
                open_runs[key] = m.group("ts")
            elif key in open_runs:
                del open_runs[key]
    for (f, wf), ts in open_runs.items():
        age = (now - datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)).total_seconds() / 60
        if age > timeout:
            stalls.append({"check": "stalled_run", "file": f, "workflow": wf, "started": ts, "age_min": round(age, 1), "severity": "failure"})
    out = {"script": "stall_sweep.py", "heartbeat": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "open_runs": len(open_runs), "findings": stalls}
    print(json.dumps(out, indent=1))
    return 1 if stalls else 0

if __name__ == "__main__":
    sys.exit(main())
