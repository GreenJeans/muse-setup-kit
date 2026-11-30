#!/usr/bin/env python3
"""Emit run-record trace lines in the module's fixed format, so agents never
write them by hand.

Usage: trace.py emit <workflow> <start|end|error> [--repo PATH] [--cost TEXT]
                [--note TEXT]
Prints: <ISO-UTC> | <workflow> | <commit|-> | <marker> [| cost=TEXT] [| note]
Commit is the short HEAD of --repo (default: .), or '-' when no repo is
involved (--repo -). Workflow names are lowercase letters, digits and
hyphens: a line the sweeps cannot parse is a silent failure, so an
unparseable name is refused here (exit 2) rather than emitted.
--cost is the optional per-run cost field: free text such as
"tokens=41200" or "usd=0.38" or "bucket=subscription", recorded on the
end (or error) line of the run it describes. The sweeps ignore it.
Exit 0 emitted, 2 usage error.
"""
import re, subprocess, sys
from datetime import datetime, timezone

WORKFLOW = re.compile(r"^[a-z0-9-]+$")
USAGE = ("usage: trace.py emit <workflow> <start|end|error> "
         "[--repo PATH] [--cost TEXT] [--note TEXT]")

def main():
    a = sys.argv[1:]
    if a and a[0] in ("-h", "--help"):
        print(__doc__); return 0
    if len(a) < 3 or a[0] != "emit" or a[2] not in ("start", "end", "error"):
        print(USAGE, file=sys.stderr); return 2
    workflow, marker = a[1], a[2]
    if not WORKFLOW.match(workflow):
        print(f"workflow name must match [a-z0-9-]+: {workflow!r}", file=sys.stderr); return 2
    opts = {"--repo": ".", "--note": "", "--cost": ""}
    rest = a[3:]
    while rest:
        flag = rest.pop(0)
        if flag not in opts or not rest:
            print(USAGE, file=sys.stderr); return 2
        opts[flag] = rest.pop(0)
    repo, note, cost = opts["--repo"], opts["--note"], opts["--cost"]
    if "\n" in note or "\n" in cost or "|" in cost:
        print("--note and --cost must be one line; --cost may not contain '|'", file=sys.stderr); return 2
    commit = "-"
    if repo != "-":
        r = subprocess.run(["git", "-C", repo, "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
        if r.returncode == 0: commit = r.stdout.strip()
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    line = f"{ts} | {workflow} | {commit} | {marker}"
    if cost: line += f" | cost={cost}"
    if note: line += f" | {note}"
    print(line)
    return 0

if __name__ == "__main__":
    sys.exit(main())
