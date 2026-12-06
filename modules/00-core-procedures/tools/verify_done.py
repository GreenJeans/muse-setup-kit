#!/usr/bin/env python3
"""Verifier-gated done for a feature_list.json.

The agent works the list but never edits a feature's `status` or
`verifier` fields. This script is the only thing that sets them:

  init <list> [--force]
      Stamp each feature with a hash of its verifier. Refuses if
      any feature already carries a hash: re-stamping would bless
      a changed verifier, so it is the user's call, via --force,
      never a routine step.
  check <list> [--timeout N]
      First a pre-pass: a feature with no hash is reported NOT
      INITIALIZED and one whose verifier no longer matches its
      hash is reported TAMPER; if either occurs, nothing runs,
      nothing is saved, exit 2. Otherwise every feature's verifier
      runs, including features already marked done — a record
      cannot sit on a flip the gate never made, and a done whose
      verifier now fails flips back to failed. A passing feature
      is stamped with the current git HEAD (`verified_state_sha`).
      Exit 0 when every verifier passes, 1 when any fails or
      times out. A failed feature's `verified_state_sha` is
      cleared. The stamp is written only when the working tree
      is clean (the feature list itself excepted): a stamp
      against a dirty tree would name a state that is not what
      the verifiers ran against.
  check-merge <list>
      The same NOT INITIALIZED / TAMPER pre-pass as check (exit
      2, nothing compared), then: refuse a dirty working tree
      (the feature list itself excepted), and compare current
      HEAD against each done feature's `verified_state_sha`.
      Fails when they differ: the verified state is not what
      would merge, so re-verification is required. Runs no
      verifiers, writes nothing. Exit 0 when every feature is
      done at the current HEAD, 1 otherwise.

Verifier commands run through the system shell from the feature
list's own directory, so a list behaves the same from any working
directory. The hash detects a changed verifier; it does not make
the file proof against an agent willing to forge its own record —
the agent holds write access. What the gate guarantees is that a
status the gate set was set by a verifier run, and that check
re-runs those verifiers rather than trusting the file.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path


def vhash(feature):
    payload = json.dumps(
        {"id": feature["id"], "verifier": feature["verifier"]},
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def load(path):
    return json.loads(Path(path).read_text())


def save(path, data):
    Path(path).write_text(json.dumps(data, indent=2) + "\n")


def head_sha(path):
    try:
        r = subprocess.run(
            ["git", "-C", str(Path(path).resolve().parent),
             "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=10)
        return r.stdout.strip() if r.returncode == 0 else None
    except Exception:
        return None


def dirty_tree(path):
    """True when the list's git work tree has uncommitted changes,
    the feature list file itself excepted (the gate writes it).
    None when git cannot answer (no repo, no git).

    Untracked files are forced visible (--untracked-files=normal)
    so a user's status.showUntrackedFiles=no cannot hide them,
    and the feature list is excluded by its literal repo-relative
    path, never by basename — a same-named file elsewhere in the
    tree is a real change."""
    resolved = Path(path).resolve()
    workdir = resolved.parent
    try:
        top = subprocess.run(
            ["git", "-C", str(workdir), "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, timeout=10)
        if top.returncode != 0:
            return None
        rel = resolved.relative_to(Path(top.stdout.strip()).resolve())
        r = subprocess.run(
            ["git", "-C", str(workdir), "status", "--porcelain",
             "--untracked-files=normal"],
            capture_output=True, text=True, timeout=10)
    except Exception:
        return None
    if r.returncode != 0:
        return None
    for line in r.stdout.splitlines():
        entry = line[3:].strip().strip('"')
        if entry and Path(entry) != rel:
            return True
    return False


def pre_pass(data):
    """The shared NOT INITIALIZED / TAMPER gate for check and
    check-merge. Returns problem lines; empty means proceed."""
    problems = []
    for f in data["features"]:
        if not f.get("verifier_hash"):
            problems.append(f"NOT INITIALIZED {f['id']}: run init first")
        elif f["verifier_hash"] != vhash(f):
            problems.append(f"TAMPER {f['id']}: verifier changed since init"
                            " — refusing to run")
    return problems


def cmd_init(path, force):
    data = load(path)
    stamped = [f["id"] for f in data["features"] if f.get("verifier_hash")]
    if stamped and not force:
        print(f"REFUSED: already initialized ({', '.join(stamped)}). "
              "Re-stamping blesses any verifier change since the first "
              "init; if that is intended, re-run with --force.")
        return 2
    for f in data["features"]:
        f.setdefault("status", "pending")
        f["verifier_hash"] = vhash(f)
    save(path, data)
    print(f"init: stamped {len(data['features'])} feature(s)")
    return 0


def cmd_check(path, timeout):
    data = load(path)
    problems = pre_pass(data)
    if problems:
        print("\n".join(problems))
        return 2
    rc = 0
    workdir = Path(path).resolve().parent
    head = head_sha(path)
    clean = dirty_tree(path) is False
    for f in data["features"]:
        try:
            r = subprocess.run(f["verifier"], shell=True, cwd=workdir,
                               capture_output=True, text=True,
                               timeout=timeout)
            out = (r.stdout + r.stderr).strip()
            passed = r.returncode == 0
        except subprocess.TimeoutExpired:
            out = f"timeout after {timeout}s"
            passed = False
        f["status"] = "done" if passed else "failed"
        if passed and clean:
            f["verified_state_sha"] = head
        elif passed:
            f.pop("verified_state_sha", None)
            out = (out + " [dirty tree: verified_state_sha not stamped]"
                   ).strip()
        else:
            f.pop("verified_state_sha", None)
        f["last_verifier_output"] = out[-500:]
        print(f"{'PASS' if passed else 'FAIL'} {f['id']}: {out[-200:]}")
        if not passed:
            rc = 1
    save(path, data)
    return rc


def cmd_check_merge(path):
    data = load(path)
    problems = pre_pass(data)
    if problems:
        print("\n".join(problems))
        return 2
    if dirty_tree(path):
        print("FAIL: working tree is dirty (feature list excepted) — "
              "the state that would merge is not HEAD; commit or "
              "stash, then re-run check-merge")
        return 1
    head = head_sha(path)
    rc = 0
    for f in data["features"]:
        stamped = f.get("verified_state_sha")
        if f.get("status") != "done":
            print(f"FAIL {f['id']}: not done (status={f.get('status')})"
                  " — nothing verified to merge")
            rc = 1
        elif not stamped or not head:
            print(f"FAIL {f['id']}: no comparable SHA "
                  f"(verified_state_sha={stamped}, HEAD={head})"
                  " — re-verification required")
            rc = 1
        elif stamped != head:
            print(f"FAIL {f['id']}: HEAD {head[:12]} != "
                  f"verified_state_sha {stamped[:12]} — verified state "
                  "no longer matches what would merge; "
                  "re-verification required")
            rc = 1
        else:
            print(f"PASS {f['id']}: HEAD matches "
                  f"verified_state_sha {head[:12]}")
    return rc


def main(argv):
    if len(argv) < 3 or argv[1] not in ("init", "check", "check-merge"):
        print(__doc__)
        return 2
    cmd, path = argv[1], argv[2]
    rest = argv[3:]
    if cmd == "init":
        return cmd_init(path, "--force" in rest)
    if cmd == "check-merge":
        return cmd_check_merge(path)
    timeout = 300
    if "--timeout" in rest:
        timeout = int(rest[rest.index("--timeout") + 1])
    return cmd_check(path, timeout)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
