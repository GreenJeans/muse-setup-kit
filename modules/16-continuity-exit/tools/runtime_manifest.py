#!/usr/bin/env python3
"""Runtime-state manifest — module 16 (Continuity & exit).

Read-only, offline, stdlib only. Records what a backup set holds and
the runtime it was taken on, so a restore knows what it is restoring
onto and what it must rebuild or reprovision. pack.py writes it into
every set as MANIFEST.json; RESTORE.md is generated from it.

Usage:
  runtime_manifest.py INVENTORY
      Print the runtime part of the manifest (no artifacts) as JSON —
      what the next pack would record about this host and inventory.

The manifest carries: the date; the platform, Python and git versions;
the inventory's sha256; each declared root; the rotation depth; the
memory artifact's form (git bundle, or the elected tar fallback,
flagged non_bundle); every reprovision entry (the module 06
CREDENTIAL-INVENTORY row name, never a value) and every derived entry
(with its rebuild note); restore_rehearsed_at (null until a real
restore rehearsal on this host); and, when written by pack.py, each
artifact's name, size, sha256 and member count.

Exit 0 ok, 2 usage or unreadable inventory.
"""
import hashlib, json, os, platform, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gap_walk  # noqa: E402

FORMAT = "continuity-manifest/1"


def git_version():
    try:
        r = subprocess.run(["git", "--version"], capture_output=True, text=True, timeout=30)
        return r.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build(inv, date=None, artifacts=None, bundle=None, counts=None):
    """The manifest dict. artifacts: list of {name, artifact, form, size, sha256, members}."""
    by = lambda d: [e.as_dict() for e in inv.entries if e.disposition == d]
    if bundle is None:
        bundle = "memory" in inv.roots and not inv.memory_fallback
    return {
        "format": FORMAT,
        "date": date,
        "runtime": {"platform": platform.platform(), "python": platform.python_version(),
                    "git": git_version()},
        "inventory_sha256": sha256_file(inv.path),
        "roots": {a: str(p) for a, p in sorted(inv.roots.items())},
        "rotate": inv.rotate,
        "memory_form": (None if "memory" not in inv.roots else ("git-bundle" if bundle else "tar")),
        "non_bundle": ("memory" in inv.roots and not bundle),
        "reprovision": by("reprovision"),
        "derived": by("derived"),
        "restore_rehearsed_at": inv.restore_rehearsed_at,
        "counts": counts or {},
        "artifacts": artifacts or [],
    }


def main(argv=None):
    a = sys.argv[1:] if argv is None else argv
    if a and a[0] in ("-h", "--help"):
        print(__doc__); return 0
    if len(a) != 1 or a[0].startswith("-"):
        print(json.dumps({"script": "runtime_manifest.py", "error": "usage: runtime_manifest.py INVENTORY"}))
        return 2
    try:
        inv = gap_walk.parse_inventory(a[0])
    except gap_walk.InventoryError as e:
        print(json.dumps({"script": "runtime_manifest.py", "error": str(e)}))
        return 2
    print(json.dumps(build(inv), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
