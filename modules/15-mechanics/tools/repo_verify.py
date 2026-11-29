#!/usr/bin/env python3
"""Repo verification step: run before trusting, building from, or pushing a
working copy.

pull --ff-only, refuse a dirty tree, print HEAD hash/date/subject + remote HEAD.
Declared checks: dirty_tree (failure), pull_not_fast_forward (failure),
head_differs_from_remote (warning).
Exit 0 ok (warnings allowed), 1 dirty/non-ff/diverged, 2 usage/unreadable.
JSON on stdout.
Usage: repo_verify.py <repo> [--no-pull]
"""
import json, subprocess, sys
from pathlib import Path

def git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=60)
    return r.returncode, r.stdout.strip(), r.stderr.strip()

def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__); return 0 if a else 2
    repo = Path(a[0])
    if not (repo / ".git").exists():
        print(json.dumps({"script": "repo_verify.py", "error": f"not a git repo: {repo}"})); return 2
    findings = []
    _, dirty, _ = git(repo, "status", "--porcelain")
    if dirty:
        findings.append({"check": "dirty_tree", "severity": "failure"})
    if "--no-pull" not in a:
        rc, _, err = git(repo, "pull", "--ff-only")
        if rc != 0:
            findings.append({"check": "pull_not_fast_forward", "detail": err[:200], "severity": "failure"})
    _, head, _ = git(repo, "rev-parse", "--short", "HEAD")
    _, meta, _ = git(repo, "log", "-1", "--format=%cI %s")
    _, remote, _ = git(repo, "rev-parse", "--short", "@{upstream}")
    if remote and remote != head:
        findings.append({"check": "head_differs_from_remote", "local": head, "remote": remote, "severity": "warning"})
    out = {"script": "repo_verify.py", "repo": str(repo), "head": head, "head_meta": meta, "remote_head": remote or None, "findings": findings}
    print(json.dumps(out, indent=1))
    return 1 if any(f.get("severity") != "warning" for f in findings) else 0

if __name__ == "__main__":
    sys.exit(main())
