#!/usr/bin/env python3
"""Backup inventory parser and gap walk — module 16 (Continuity & exit).

Read-only, offline, stdlib only. Parses the backup inventory (a flat,
line-oriented TSV file) and walks every declared root, so that every
file under a root has a disposition. Zero undispositioned = clean.

Usage:
  gap_walk.py INVENTORY
      Walk the declared roots; report gaps as JSON on stdout.

Inventory grammar (one item per line; blank lines and lines starting
with # are ignored):

  Header lines (keyword, whitespace, value; a path may contain spaces):
    root <artifact> <dir>        declared boundary; artifact is one of
                                 memory, identity, environment
    dest <path>                  where dated backup sets are written
    rotate <n>                   dated sets kept (default 7)
    memory-fallback tar          explicit election: pack a memory store
                                 that is not a git repo as a tar (default
                                 off; flagged non-bundle in the manifest)
    restore_rehearsed_at <date>  set only after a real restore rehearsal
                                 on this host; until then RESTORE.md
                                 carries the UNTESTED banner
    health <path>                where the one-line JSON health is written
    adjudications <path>         the credential-adjudications file
    mechanics <dir>              directory holding module 15's
                                 upload_guard.py

  Entry lines — exactly four TAB-separated columns:
    <artifact>\t<path-or-glob>\t<disposition>\t<note>
  The path is relative to that artifact's root (no leading /, no ..);
  a glob matches the relative path or any of its parent directories;
  the LAST matching entry wins. Dispositions:
    include      packed
    binary-ok    packed, and an opaque binary member is accepted by the
                 content scan (an included binary without it fails loud)
    exclude      never packed
    reprovision  never packed; the note names the module 06
                 CREDENTIAL-INVENTORY row by name (never restates it)
    derived      regenerable (node_modules, .venv, caches); never packed;
                 the note is the rebuild step RESTORE.md lists
  A wrong column count, an unknown artifact or disposition, or an
  unknown header keyword fails loud (exit 2), naming the line.

Rules the walk enforces:
  - Hard globs are absolute: .env, .env.*, *.pem, *.key, *.p12, *.pfx,
    id_*, *.kdbx and vault directories are excluded by construction,
    whatever the inventory says.
  - A file whose name contains token, key, secret, credential or
    password is never covered by a directory-level include: it needs an
    entry of its own (and is content-scanned like everything else).
  - A symlink that leaves its declared root is never followed unless its
    own path is explicitly dispositioned; otherwise it fails loud. An
    explicitly included escaping symlink to a file is packed
    dereferenced; one to a directory is refused (declare the target as
    a root instead).
  - Memory store (bundle mode): tracked files travel in the bundle;
    untracked files need a disposition.

Declared checks: undispositioned (failure), name_needs_disposition
(failure), symlink_escape (failure), memory_untracked (failure),
memory_not_git (failure), stale_entry (warning).
Exit 0 clean (warnings allowed), 1 gaps, 2 usage or unreadable inventory.
Output: one JSON object on stdout; errors are JSON too.
"""
import fnmatch, json, os, subprocess, sys
from pathlib import Path

ARTIFACTS = ("memory", "identity", "environment")
DISPOSITIONS = ("include", "binary-ok", "exclude", "reprovision", "derived")
PACKED = ("include", "binary-ok")
HEADER_KEYS = ("root", "dest", "rotate", "memory-fallback",
               "restore_rehearsed_at", "health", "adjudications", "mechanics")
HARD_FILE_GLOBS = (".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx",
                   "id_*", "*.kdbx")
HARD_DIR_GLOBS = ("vault", ".vault", "vaults", "*.vault", "*-vault", "*_vault")
SOFT_NAME_SUBSTR = ("token", "key", "secret", "credential", "password")


class InventoryError(Exception):
    pass


class Entry:
    __slots__ = ("lineno", "artifact", "pattern", "disposition", "note", "hits")

    def __init__(self, lineno, artifact, pattern, disposition, note):
        self.lineno, self.artifact, self.pattern = lineno, artifact, pattern
        self.disposition, self.note, self.hits = disposition, note, 0

    def as_dict(self):
        return {"artifact": self.artifact, "path": self.pattern,
                "disposition": self.disposition, "note": self.note}


class Inventory:
    def __init__(self, path):
        self.path = Path(path)
        self.roots, self.entries = {}, []
        self.dest = self.health = self.adjudications = self.mechanics = None
        self.rotate, self.memory_fallback = 7, False
        self.restore_rehearsed_at = None


def _resolve(base, raw):
    p = Path(os.path.expanduser(raw.strip()))
    return p if p.is_absolute() else (base / p)


def parse_inventory(path):
    """Parse the TSV inventory. Raises InventoryError naming the line."""
    inv = Inventory(path)
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        raise InventoryError(f"inventory unreadable: {path}")
    base = p.resolve().parent
    seen = set()
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip("\r")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        first = line.split(None, 1)[0]
        if first in HEADER_KEYS:
            parts = line.split(None, 2 if first == "root" else 1)
            if len(parts) != (3 if first == "root" else 2):
                raise InventoryError(f"{path}:{n}: header '{first}' needs a value")
            if first == "root":
                art = parts[1]
                if art not in ARTIFACTS:
                    raise InventoryError(f"{path}:{n}: unknown artifact '{art}' (one of {', '.join(ARTIFACTS)})")
                if art in inv.roots:
                    raise InventoryError(f"{path}:{n}: duplicate root for '{art}'")
                inv.roots[art] = _resolve(base, parts[2])
                continue
            val = parts[1].strip()
            if first in seen:
                raise InventoryError(f"{path}:{n}: duplicate header '{first}'")
            seen.add(first)
            if first == "dest":
                inv.dest = _resolve(base, val)
            elif first == "rotate":
                if not val.isdigit() or int(val) < 1:
                    raise InventoryError(f"{path}:{n}: rotate must be a positive integer")
                inv.rotate = int(val)
            elif first == "memory-fallback":
                if val not in ("tar", "off"):
                    raise InventoryError(f"{path}:{n}: memory-fallback is 'tar' or 'off'")
                inv.memory_fallback = (val == "tar")
            elif first == "restore_rehearsed_at":
                inv.restore_rehearsed_at = val
            elif first == "health":
                inv.health = _resolve(base, val)
            elif first == "adjudications":
                inv.adjudications = _resolve(base, val)
            elif first == "mechanics":
                inv.mechanics = _resolve(base, val)
            continue
        cols = line.split("\t")
        if len(cols) != 4:
            raise InventoryError(f"{path}:{n}: entry has {len(cols)} tab-separated columns, expected 4 "
                                 f"(<artifact>\\t<path-or-glob>\\t<disposition>\\t<note>)")
        art, pat, disp, note = (c.strip() for c in cols)
        if art not in ARTIFACTS:
            raise InventoryError(f"{path}:{n}: unknown artifact '{art}' (one of {', '.join(ARTIFACTS)})")
        if disp not in DISPOSITIONS:
            raise InventoryError(f"{path}:{n}: unknown disposition '{disp}' (one of {', '.join(DISPOSITIONS)})")
        pat = pat.rstrip("/")
        if not pat or pat.startswith("/") or ".." in pat.split("/"):
            raise InventoryError(f"{path}:{n}: entry path must be relative to its root, without '..'")
        if disp == "reprovision" and not note:
            raise InventoryError(f"{path}:{n}: reprovision needs the module 06 CREDENTIAL-INVENTORY row name in the note")
        inv.entries.append(Entry(n, art, pat, disp, note))
    if not inv.roots:
        raise InventoryError(f"{path}: no 'root' lines — nothing is declared")
    for e in inv.entries:
        if e.artifact not in inv.roots:
            raise InventoryError(f"{path}:{e.lineno}: entry for '{e.artifact}' but no root declared for it")
    return inv


def hard_excluded(rel):
    parts = rel.split("/")
    for d in parts[:-1]:
        if any(fnmatch.fnmatchcase(d.lower(), g) for g in HARD_DIR_GLOBS):
            return True
    name = parts[-1].lower()
    return any(fnmatch.fnmatchcase(name, g) for g in HARD_FILE_GLOBS)


def hard_excluded_dir(rel):
    return any(fnmatch.fnmatchcase(d.lower(), g) for d in rel.split("/") for g in HARD_DIR_GLOBS)


def match(inv, artifact, rel):
    """Return (entry, direct) for the last entry matching rel, or (None, False).
    direct is True when the entry's pattern matches rel itself, not a parent."""
    prefixes = []
    parts = rel.split("/")
    for i in range(1, len(parts)):
        prefixes.append("/".join(parts[:i]))
    found, direct = None, False
    for e in inv.entries:
        if e.artifact != artifact:
            continue
        if fnmatch.fnmatchcase(rel, e.pattern):
            found, direct = e, True
        elif any(fnmatch.fnmatchcase(p, e.pattern) for p in prefixes):
            found, direct = e, False
    return found, direct


def soft_name(rel):
    low = rel.rsplit("/", 1)[-1].lower()
    return next((s for s in SOFT_NAME_SUBSTR if s in low), None)


def is_git_repo(root):
    try:
        r = subprocess.run(["git", "-C", str(root), "rev-parse", "--is-inside-work-tree", "--show-toplevel"],
                           capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return False
    if r.returncode != 0:
        return False
    lines = r.stdout.splitlines()
    return len(lines) == 2 and os.path.realpath(lines[1]) == os.path.realpath(str(root))


def _git_untracked(root):
    r = subprocess.run(["git", "-C", str(root), "ls-files", "--others", "-z"],
                       capture_output=True, timeout=120)
    if r.returncode != 0:
        raise InventoryError(f"git ls-files failed in {root}")
    return sorted(x.decode("utf-8", "surrogateescape") for x in r.stdout.split(b"\0") if x)


def _inside(path, root):
    try:
        return os.path.commonpath([path, root]) == root
    except ValueError:
        return False


def walk(inv):
    """Walk every declared root. Returns a dict:
      plan:     {artifact: [{"rel", "src", "mode": file|link|deref, "binary_ok"}]}
      findings: list of finding dicts (failure / warning)
      counts:   per-status counters
      bundle:   True when the memory root packs as a git bundle
    """
    plan, findings = {a: [] for a in inv.roots}, []
    counts = {"packed": 0, "excluded": 0, "hard_excluded": 0, "reprovision": 0, "derived": 0,
              "undispositioned": 0, "memory_tracked_in_bundle": 0}
    bundle = False

    def classify(art, rel):
        if hard_excluded(rel):
            counts["hard_excluded"] += 1
            return None
        e, direct = match(inv, art, rel)
        if e is None:
            counts["undispositioned"] += 1
            findings.append({"check": "undispositioned", "artifact": art, "path": rel, "severity": "failure"})
            return None
        e.hits += 1
        if e.disposition in PACKED:
            s = soft_name(rel)
            if s and not direct:
                counts["undispositioned"] += 1
                findings.append({"check": "name_needs_disposition", "artifact": art, "path": rel,
                                 "reason": f"name contains '{s}'", "severity": "failure"})
                return None
            counts["packed"] += 1
            return e
        counts["excluded" if e.disposition == "exclude" else e.disposition] += 1
        return None

    for art, root in sorted(inv.roots.items()):
        if not root.is_dir():
            raise InventoryError(f"root for '{art}' is not a directory: {root}")
        rroot = os.path.realpath(str(root))
        if art == "memory" and not inv.memory_fallback:
            if not is_git_repo(root):
                findings.append({"check": "memory_not_git", "artifact": art, "path": str(root),
                                 "reason": "memory store is not a git repo (the bundle needs one; a tar fallback is "
                                           "an explicit 'memory-fallback tar' election)", "severity": "failure"})
                continue
            bundle = True
            r = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True, timeout=120)
            counts["memory_tracked_in_bundle"] = len([x for x in r.stdout.split(b"\0") if x])
            for rel in _git_untracked(root):
                if hard_excluded(rel):
                    counts["hard_excluded"] += 1
                    continue
                e, _ = match(inv, art, rel)
                if e is not None:
                    e.hits += 1
                if e is None or e.disposition in PACKED:
                    counts["undispositioned"] += 1
                    findings.append({"check": "memory_untracked", "artifact": art, "path": rel,
                                     "reason": "untracked: not in the bundle — commit it, or disposition it",
                                     "severity": "failure"})
                else:
                    counts["excluded" if e.disposition == "exclude" else e.disposition] += 1
            continue
        for dirpath, dirs, files in os.walk(root, followlinks=False):
            reldir = os.path.relpath(dirpath, root)
            reldir = "" if reldir == "." else reldir.replace(os.sep, "/")
            if art == "memory" and reldir == "":
                dirs[:] = [d for d in dirs if d != ".git"]
            keep, names = [], sorted(files)
            for d in sorted(dirs):
                full = os.path.join(dirpath, d)
                rel = f"{reldir}/{d}" if reldir else d
                if os.path.islink(full):
                    names.append(d)  # handled as a link item below
                    continue
                if hard_excluded_dir(rel):
                    counts["hard_excluded"] += 1
                    continue
                e, _ = match(inv, art, rel)
                if e is not None and e.disposition not in PACKED:
                    e.hits += 1
                    counts["excluded" if e.disposition == "exclude" else e.disposition] += 1
                    continue  # whole tree dispositioned: do not descend
                keep.append(d)
            dirs[:] = keep
            for f in sorted(names):
                full = os.path.join(dirpath, f)
                rel = f"{reldir}/{f}" if reldir else f
                if os.path.islink(full):
                    target = os.path.realpath(full)
                    if _inside(target, rroot):
                        e = classify(art, rel)
                        if e:
                            plan[art].append({"rel": rel, "src": full, "mode": "link",
                                              "binary_ok": e.disposition == "binary-ok"})
                        continue
                    # Escapes its declared root: explicit disposition or refuse.
                    e, direct = match(inv, art, rel)
                    if e is None or not direct:
                        counts["undispositioned"] += 1
                        findings.append({"check": "symlink_escape", "artifact": art, "path": rel,
                                         "reason": "symlink leaves its declared root; refused (disposition the link "
                                                   "path explicitly to change that)", "severity": "failure"})
                        continue
                    e.hits += 1
                    if e.disposition not in PACKED:
                        counts["excluded" if e.disposition == "exclude" else e.disposition] += 1
                        continue
                    if hard_excluded(rel) or hard_excluded(os.path.basename(target)):
                        counts["hard_excluded"] += 1
                        continue
                    if not os.path.isfile(target):
                        findings.append({"check": "symlink_escape", "artifact": art, "path": rel,
                                         "reason": "escaping symlink to a directory or missing target is never "
                                                   "followed; declare the target as a root", "severity": "failure"})
                        continue
                    counts["packed"] += 1
                    plan[art].append({"rel": rel, "src": target, "mode": "deref",
                                      "binary_ok": e.disposition == "binary-ok"})
                    continue
                e = classify(art, rel)
                if e:
                    plan[art].append({"rel": rel, "src": full, "mode": "file",
                                      "binary_ok": e.disposition == "binary-ok"})
    for e in inv.entries:
        if e.hits == 0 and e.artifact in inv.roots:
            findings.append({"check": "stale_entry", "artifact": e.artifact, "path": e.pattern,
                             "line": e.lineno, "severity": "warning"})
    return {"plan": plan, "findings": findings, "counts": counts, "bundle": bundle}


def emit(obj, code):
    print(json.dumps(obj, indent=1)); return code


def main(argv=None):
    a = sys.argv[1:] if argv is None else argv
    if a and a[0] in ("-h", "--help"):
        print(__doc__); return 0
    if len(a) != 1 or a[0].startswith("-"):
        return emit({"script": "gap_walk.py", "error": "usage: gap_walk.py INVENTORY"}, 2)
    try:
        inv = parse_inventory(a[0])
        w = walk(inv)
    except InventoryError as e:
        return emit({"script": "gap_walk.py", "error": str(e)}, 2)
    fails = [f for f in w["findings"] if f["severity"] == "failure"]
    return emit({"script": "gap_walk.py", "inventory": str(inv.path), "clean": not fails,
                 "counts": w["counts"], "findings": w["findings"]}, 1 if fails else 0)


if __name__ == "__main__":
    sys.exit(main())
