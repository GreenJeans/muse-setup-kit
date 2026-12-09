#!/usr/bin/env python3
"""Backup pack — module 16 (Continuity & exit).

Stdlib only. Builds one dated backup set from the backup inventory:

  memory.bundle         git bundle of the memory store, all refs, full
                        history (or memory.tar.gz when the inventory
                        elects 'memory-fallback tar' — flagged non-bundle)
  identity.tar.gz       allowlisted identity files
  environment.tar.gz    allowlisted environment files
  MANIFEST.json         runtime-state manifest (runtime_manifest.py)
  RESTORE.md            generated restore steps (restore_doc.py)
  SHA256SUMS            sha256 of every file above

Usage:
  pack.py INVENTORY [--date YYYY-MM-DD] [--mechanics DIR]
                    [--adjudications FILE] [--health FILE] [--replace]
                    [--create-dest]

A missing destination fails the run (destination_missing): it is
usually an off-host mount that is down, and creating it would put the
backup on the local disk silently. --create-dest creates it — for the
very first run only, never in the scheduled job.

Order of work, and why each step is where it is:
  1. Parse the inventory (fails loud on bad columns) and walk the roots
     (gap_walk.py). An escaping symlink, a memory store that is not a
     git repo (with no tar election), or a hard-glob name tracked in the
     memory repo stops the pack before anything is written. Other gaps are reported as warnings: an unlisted file is
     simply never packed.
  2. Build the artifacts in a private scratch directory.
  3. Copy them to <dest>/.staging-<date>-<pid>/, then re-read every file
     FROM THE DESTINATION and verify its sha256.
  4. Scan INSIDE the staged artifacts with module 15's upload_guard
     PATTERNS and scan_text (imported, never shelled out to — the guard's
     file scan skips binaries and files over 5 MB, so a tar or bundle
     would pass unread): every tar member streamed line by line with no
     size limit; every blob and commit message in the bundle's history
     (a secret committed once and later deleted is still in the bundle),
     and every path in that history against the hard globs (a .env
     committed and later deleted fails the pack whatever it held).
     An opaque binary member fails loud unless its inventory entry is
     binary-ok. Findings name artifact, path, line, pattern and the
     sha256 of the line — never the matched value.
  5. Only then rename staging to <dest>/<date>/ and prune the oldest
     dated sets beyond the rotation depth — never the set this run just
     made (a backdated --date keeps its set).
  On any failure the staging directory is removed and every prior set is
  left byte-identical; with --replace, a failed swap puts the prior set
  back under its dated name.

Adjudications (the credential-adjudications file; --adjudications or
the inventory's 'adjudications' line) waive one finding each, keyed by
content hash with no line number — a changed line re-fires:
  <artifact>:<relpath>\t<pattern>\t<sha256-of-line>\t<YYYY-MM-DD>\t<reason>
A wrong column count, a bad hash, date or pattern name fails loud.

Health: one line of JSON is written to --health (or the inventory's
'health' line) on every run — status ok (exit 0), failed (exit 1) or
error (exit 2, the pack did not run) — for module 02's brief Systems
line to read. On exit 2 it is written whenever a health path is known.

Declared checks: symlink_escape, memory_not_git, hard_glob_tracked,
hard_glob_in_history, secret_pattern, opaque_binary, sha256_mismatch,
set_exists, build_error, destination_missing, destination_error
(failures); gaps_open, adjudicated, health_unwritten, stale_entry,
restore_rehearsed_invalid, replaced_leftover (warnings).
Exit 0 set promoted, 1 failure (nothing promoted; prior sets untouched),
2 usage, unreadable inventory/adjudications, or module 15 not found.
Output: one JSON object on stdout; errors are JSON too.
"""
import hashlib, importlib.util, io, json, os, re, shutil, subprocess, sys, tarfile, tempfile
from datetime import datetime
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gap_walk  # noqa: E402
import restore_doc  # noqa: E402
import runtime_manifest  # noqa: E402

DATED = re.compile(r"^\d{4}-\d{2}-\d{2}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
SNIFF = 8192


class UsageError(Exception):
    pass


class PackFailure(Exception):
    def __init__(self, findings):
        super().__init__("pack failed")
        self.findings = findings


# ---------------------------------------------------------------- guard
def load_guard(explicit, inv):
    """Import module 15's upload_guard (PATTERNS, scan_text) from a file path."""
    cands = []
    if explicit:
        cands.append(Path(explicit))
    elif inv.mechanics:
        cands.append(inv.mechanics)
    else:
        cands += [Path(HERE).parent.parent / "15-mechanics" / "tools",   # kit checkout layout
                  Path(HERE).parent / "mechanics",                       # installed side by side
                  Path(HERE)]
    for d in cands:
        f = d / "upload_guard.py"
        if f.is_file():
            spec = importlib.util.spec_from_file_location("continuity_upload_guard", f)
            mod = importlib.util.module_from_spec(spec)
            try:
                spec.loader.exec_module(mod)
            except Exception:
                raise UsageError(f"module 15 upload_guard.py failed to import: {f}")
            if not hasattr(mod, "PATTERNS") or not hasattr(mod, "scan_text"):
                raise UsageError(f"{f} has no PATTERNS / scan_text")
            return mod
    raise UsageError("module 15's upload_guard.py not found; pass --mechanics DIR "
                     "(the directory holding it) or add a 'mechanics' line to the inventory")


# --------------------------------------------------------- adjudications
def load_adjudications(path, pattern_names):
    if path is None:
        return {}
    p = Path(path)
    try:
        lines = p.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError):
        raise UsageError(f"adjudications unreadable: {path}")
    out = {}
    for n, raw in enumerate(lines, 1):
        line = raw.rstrip("\r")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        cols = line.split("\t")
        if len(cols) != 5:
            raise UsageError(f"{path}:{n}: adjudication has {len(cols)} tab-separated columns, expected 5 "
                             f"(<artifact>:<relpath>\\t<pattern>\\t<sha256-of-line>\\t<date>\\t<reason>)")
        target, pat, sha, day, reason = (c.strip() for c in cols)
        if ":" not in target:
            raise UsageError(f"{path}:{n}: first column must be <artifact>:<relpath>")
        if pat not in pattern_names:
            raise UsageError(f"{path}:{n}: unknown pattern '{pat}'")
        if not HEX64.match(sha):
            raise UsageError(f"{path}:{n}: third column must be a 64-hex sha256 of the line")
        try:
            datetime.strptime(day, "%Y-%m-%d")
        except ValueError:
            raise UsageError(f"{path}:{n}: date must be YYYY-MM-DD")
        if not reason:
            raise UsageError(f"{path}:{n}: an adjudication needs a reason")
        out[(target, pat, sha)] = {"line": n, "date": day, "reason": reason}
    return out


# ----------------------------------------------------------------- scan
def iter_lines(first, f):
    """Yield raw lines (no newline) from bytes already read plus a stream."""
    pending = first
    while True:
        parts = pending.split(b"\n")
        pending = parts.pop()
        yield from parts
        chunk = f.read(1 << 16)
        if not chunk:
            if pending:
                yield pending
            return
        pending += chunk


class Scanner:
    def __init__(self, guard):
        self.guard = guard
        self.findings = []

    def scan_stream(self, label, first, f):
        for n, raw in enumerate(iter_lines(first, f), 1):
            if raw.endswith(b"\r"):
                raw = raw[:-1]
            text = raw.decode("utf-8", errors="replace")
            nums = [n] * max(1, len(text.splitlines()))
            hits = self.guard.scan_text(label, text, nums)
            if hits:
                sha = hashlib.sha256(raw).hexdigest()
                seen = set()
                for h in hits:
                    if h["pattern"] in seen:
                        continue
                    seen.add(h["pattern"])
                    self.findings.append({"check": "secret_pattern", "file": label, "line": n,
                                          "pattern": h["pattern"], "line_sha256": sha, "severity": "failure"})

    def scan_member(self, label, f, binary_ok):
        first = f.read(SNIFF)
        if b"\x00" in first:
            if not binary_ok:
                self.findings.append({"check": "opaque_binary", "file": label, "severity": "failure",
                                      "reason": "binary content cannot be scanned; mark the entry binary-ok "
                                                "only if you have checked it"})
            return
        self.scan_stream(label, first, f)

    def scan_tar(self, artifact, path, binary_ok):
        with tarfile.open(path, "r:*") as tar:
            for m in tar:
                if not m.isfile():
                    continue
                f = tar.extractfile(m)
                self.scan_member(f"{artifact}:{m.name}", f, m.name in binary_ok)

    def scan_bundle(self, path, binary_ok_path):
        scratch = tempfile.mkdtemp(prefix="continuity-scan-")
        try:
            repo = os.path.join(scratch, "scan.git")
            _git(None, "init", "-q", "--bare", repo)
            _git(repo, "fetch", "-q", str(path), "+refs/*:refs/*")
            # Every path that ever existed in any ref's history (merges
            # diffed against each parent): a hard-glob name anywhere in
            # the bundle fails the pack, tracked now or deleted long ago.
            hist = _git(repo, "log", "--all", "-m", "--no-renames", "--name-only", "--format=", "-z")
            seen_paths = set()
            for tok in hist.split(b"\0"):
                p = tok.strip(b"\n").decode("utf-8", "surrogateescape")
                if p and p not in seen_paths:
                    seen_paths.add(p)
                    if gap_walk.hard_excluded(p):
                        self.findings.append({"check": "hard_glob_in_history", "file": f"memory:{p}",
                                              "severity": "failure",
                                              "reason": "a hard-excluded name is in the bundle's history; untrack "
                                                        "it and rewrite history under a separate ticket"})
            r = _git(repo, "rev-list", "--objects", "--all", text=True)
            paths = {}
            for line in r.splitlines():
                oid, _, p = line.partition(" ")
                if p and oid not in paths:
                    paths[oid] = p
            with subprocess.Popen(["git", "-C", repo, "cat-file", "--batch-all-objects", "--batch"],
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
                out = proc.stdout
                while True:
                    header = out.readline()
                    if not header:
                        break
                    oid, typ, size = header.decode().split()
                    data = out.read(int(size))
                    out.read(1)
                    if typ == "blob":
                        p = paths.get(oid)
                        label = f"memory:{p}" if p else f"memory:blob:{oid}"
                        self.scan_member(label, io.BytesIO(data), bool(p) and binary_ok_path(p))
                    elif typ in ("commit", "tag"):
                        self.scan_stream(f"memory:{typ}:{oid}", b"", io.BytesIO(data))
            if proc.returncode != 0:
                raise PackFailure([{"check": "build_error", "reason": "git cat-file failed on the bundle",
                                    "severity": "failure"}])
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def scan_file(self, label, path):
        with open(path, "rb") as f:
            self.scan_member(label, f, False)


# ---------------------------------------------------------------- build
def _git(repo, *args, text=False):
    argv = ["git"] + (["-C", str(repo)] if repo else []) + list(args)
    r = subprocess.run(argv, capture_output=True, timeout=600)
    if r.returncode != 0:
        msg = r.stderr.decode("utf-8", "replace").strip().splitlines()
        raise PackFailure([{"check": "build_error", "reason": f"git {args[0]} failed: "
                            f"{msg[-1] if msg else 'no output'}", "severity": "failure"}])
    return r.stdout.decode("utf-8", "surrogateescape") if text else r.stdout


def build_tar(out, items):
    with tarfile.open(out, "w:gz") as tar:
        for it in sorted(items, key=lambda i: i["rel"]):
            if it["mode"] == "deref":
                ti = tar.gettarinfo(it["src"], arcname=it["rel"])
                with open(it["src"], "rb") as f:
                    tar.addfile(ti, f)
            else:
                tar.add(it["src"], arcname=it["rel"], recursive=False)
    return len(items)


def sha256(path):
    return runtime_manifest.sha256_file(path)


# ------------------------------------------------------------------ run
def dated_sets(dest):
    if not dest.is_dir():
        return []
    return sorted(d.name for d in dest.iterdir() if d.is_dir() and not d.is_symlink() and DATED.match(d.name))


def write_health(path, obj):
    if path is None:
        return None
    try:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(obj, separators=(",", ":")) + "\n", encoding="utf-8")
        os.replace(tmp, path)
        return None
    except OSError as e:
        return {"check": "health_unwritten", "path": str(path), "severity": "warning"}


def take(a, flag, default=None):
    if flag in a:
        i = a.index(flag)
        if i + 1 >= len(a):
            raise UsageError(f"{flag} needs a value")
        v = a[i + 1]
        del a[i:i + 2]
        return v
    return default


def emit(obj, code):
    print(json.dumps(obj, indent=1))
    return code


def run(inv, date, guard, adjud, replace, create_dest=False):
    """Returns (report, findings). Raises PackFailure on any failure."""
    w = gap_walk.walk(inv)
    fatal = [f for f in w["findings"] if f["check"] in ("symlink_escape", "memory_not_git", "hard_glob_tracked")]
    if fatal:
        raise PackFailure(fatal)
    warnings = [f for f in w["findings"] if f["severity"] == "warning"]
    gaps = [f for f in w["findings"] if f["severity"] == "failure"]
    if gaps:
        warnings.append({"check": "gaps_open", "count": len(gaps), "severity": "warning",
                         "reason": "files under declared roots with no disposition were not packed; run gap_walk.py"})
    if inv.dest is None:
        raise UsageError("inventory has no 'dest' line")
    dest = inv.dest
    if not dest.is_dir():
        # A missing destination is usually an off-host mount that is down:
        # creating it would write the backup to the local disk silently.
        if not create_dest or dest.exists():
            raise PackFailure([{"check": "destination_missing", "path": str(dest), "severity": "failure",
                                "reason": "the destination is not there (is the mount down?); nothing was "
                                          "written. On the very first run only, --create-dest creates it"}])
        try:
            dest.mkdir(parents=True)
        except OSError as e:
            raise PackFailure([{"check": "destination_error", "path": str(dest),
                                "reason": e.strerror or str(e), "severity": "failure"}])
    final = dest / date
    if final.exists() and not replace:
        raise PackFailure([{"check": "set_exists", "path": str(final), "severity": "failure",
                            "reason": "a set for this date already exists; --replace to rebuild it"}])

    build_dir = Path(tempfile.mkdtemp(prefix="continuity-build-"))
    staging = dest / f".staging-{date}-{os.getpid()}"
    try:
        artifacts, binary_ok = [], {}
        for art in sorted(inv.roots):
            if art == "memory" and w["bundle"]:
                out = build_dir / "memory.bundle"
                _git(inv.roots["memory"], "bundle", "create", "-q", str(out), "--all")
                refs = _git(inv.roots["memory"], "for-each-ref", "--format=%(refname)", text=True).split()
                artifacts.append({"name": out.name, "artifact": art, "form": "git-bundle", "members": len(refs)})
                continue
            out = build_dir / f"{art}.tar.gz"
            n = build_tar(out, w["plan"].get(art, []))
            binary_ok[art] = {i["rel"] for i in w["plan"].get(art, []) if i["binary_ok"]}
            artifacts.append({"name": out.name, "artifact": art, "form": "tar", "members": n})
        for a in artifacts:
            p = build_dir / a["name"]
            a["size"], a["sha256"] = p.stat().st_size, sha256(p)
        manifest = runtime_manifest.build(inv, date=date, artifacts=artifacts, bundle=w["bundle"],
                                          counts=w["counts"])
        (build_dir / "MANIFEST.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
        (build_dir / "RESTORE.md").write_text(restore_doc.render(manifest), encoding="utf-8")
        names = [a["name"] for a in artifacts] + ["MANIFEST.json", "RESTORE.md"]
        sums = {n: sha256(build_dir / n) for n in names}
        (build_dir / "SHA256SUMS").write_text("".join(f"{sums[n]}  {n}\n" for n in names), encoding="utf-8")
        sums["SHA256SUMS"] = sha256(build_dir / "SHA256SUMS")

        # Stage at the destination and verify by re-reading from there.
        try:
            staging.mkdir()
            for n in sums:
                copy_to_staging(build_dir / n, staging / n)
        except OSError as e:
            raise PackFailure([{"check": "destination_error", "path": str(dest),
                                "reason": e.strerror or str(e), "severity": "failure"}])
        bad = [{"check": "sha256_mismatch", "file": n, "severity": "failure"}
               for n in sums if sha256(staging / n) != sums[n]]
        if bad:
            raise PackFailure(bad)

        # Scan inside the staged artifacts.
        sc = Scanner(guard)
        for a in artifacts:
            p = staging / a["name"]
            if a["form"] == "git-bundle":
                sc.scan_bundle(p, lambda rel: memory_binary_ok(inv, rel))
            else:
                sc.scan_tar(a["artifact"], p, binary_ok.get(a["artifact"], set()))
        for n in ("MANIFEST.json", "RESTORE.md", "SHA256SUMS"):
            sc.scan_file(f"set:{n}", staging / n)
        fails, waived = [], []
        for f in sc.findings:
            key = (f.get("file"), f.get("pattern"), f.get("line_sha256"))
            if f["check"] == "secret_pattern" and key in adjud:
                waived.append({"check": "adjudicated", "file": f["file"], "line": f["line"],
                               "pattern": f["pattern"], "adjudication_line": adjud[key]["line"],
                               "severity": "warning"})
            else:
                fails.append(f)
        if fails:
            raise PackFailure(fails)
        warnings += waived

        # Promote, then rotate.
        try:
            if final.exists():
                old = dest / f".replaced-{date}-{os.getpid()}"
                os.rename(final, old)
                try:
                    os.rename(staging, final)
                except OSError:
                    # Put the prior set back under its dated name before failing.
                    os.rename(old, final)
                    raise
                shutil.rmtree(old, ignore_errors=True)
                if old.exists():
                    warnings.append({"check": "replaced_leftover", "path": str(old), "severity": "warning"})
            else:
                os.rename(staging, final)
        except OSError as e:
            raise PackFailure([{"check": "destination_error", "path": str(final),
                                "reason": e.strerror or str(e), "severity": "failure"}])
        sets = dated_sets(dest)
        # Never prune the set this run just created (a backdated --date).
        pruned = [d for d in (sets[:-inv.rotate] if len(sets) > inv.rotate else []) if d != date]
        for d in pruned:
            shutil.rmtree(dest / d)
        report = {"set": str(final), "artifacts": artifacts, "pruned": pruned,
                  "sets": dated_sets(dest), "counts": w["counts"]}
        return report, warnings
    finally:
        shutil.rmtree(build_dir, ignore_errors=True)
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)


def memory_binary_ok(inv, rel):
    e, _ = gap_walk.match(inv, "memory", rel)
    return e is not None and e.disposition == "binary-ok"


def copy_to_staging(src, dst):
    shutil.copyfile(src, dst)
    with open(dst, "rb") as f:
        os.fsync(f.fileno())


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if a and a[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    base = {"script": "pack.py"}
    date, health_path, inv = None, None, None

    def did_not_run(msg):
        # Exit 2 writes health too: silence would look like a dead job.
        sets = dated_sets(inv.dest) if inv is not None and inv.dest is not None else []
        restore = (f"rehearsed {inv.restore_rehearsed_at}" if inv is not None and inv.restore_rehearsed_at
                   else "untested")
        health = {"module": "continuity-exit", "check": "backup", "status": "error", "date": date,
                  "latest_set": sets[-1] if sets else None, "sets": len(sets), "restore": restore,
                  "reason": "did_not_run"}
        hp = health_path or (inv.health if inv is not None else None)
        hw = write_health(hp, health) if hp else {"check": "health_unwritten", "path": None, "severity": "warning",
                                                  "reason": "no health path known (pass --health)"}
        return emit({**base, "error": msg, "health": health, "findings": [hw] if hw else []}, 2)

    try:
        health_path = take(a, "--health")
        date = take(a, "--date")
        mech = take(a, "--mechanics")
        adj_path = take(a, "--adjudications")
        flags = {f: (f in a) for f in ("--replace", "--create-dest")}
        for f, on in flags.items():
            if on:
                a.remove(f)
        if len(a) != 1 or a[0].startswith("-"):
            raise UsageError("usage: pack.py INVENTORY [--date YYYY-MM-DD] [--mechanics DIR] "
                             "[--adjudications FILE] [--health FILE] [--replace] [--create-dest]")
        if date:
            try:
                datetime.strptime(date, "%Y-%m-%d")
            except ValueError:
                date = None
                raise UsageError("--date must be YYYY-MM-DD")
        else:
            date = datetime.now().astimezone().strftime("%Y-%m-%d")
        inv = gap_walk.parse_inventory(a[0])
        guard = load_guard(mech, inv)
        adjud = load_adjudications(adj_path or inv.adjudications, {n for n, _ in guard.PATTERNS})
    except (UsageError, gap_walk.InventoryError) as e:
        return did_not_run(str(e))
    health_path = health_path or inv.health
    restore = (f"rehearsed {inv.restore_rehearsed_at}" if inv.restore_rehearsed_at else "untested")
    try:
        report, warnings = run(inv, date, guard, adjud, flags["--replace"], flags["--create-dest"])
    except (gap_walk.InventoryError, UsageError) as e:
        return did_not_run(str(e))
    except PackFailure as e:
        sets = dated_sets(inv.dest) if inv.dest else []
        health = {"module": "continuity-exit", "check": "backup", "status": "failed", "date": date,
                  "latest_set": sets[-1] if sets else None, "sets": len(sets), "restore": restore,
                  "reason": e.findings[0]["check"] if e.findings else "unknown"}
        hw = write_health(health_path, health)
        return emit({**base, "date": date, "promoted": False, "health": health,
                     "findings": e.findings + ([hw] if hw else [])}, 1)
    gaps = next((f["count"] for f in warnings if f["check"] == "gaps_open"), 0)
    health = {"module": "continuity-exit", "check": "backup", "status": "ok", "date": date,
              "latest_set": report["sets"][-1] if report["sets"] else None, "sets": len(report["sets"]),
              "gaps": gaps, "restore": restore, "reason": None}
    hw = write_health(health_path, health)
    return emit({**base, "date": date, "promoted": True, **report, "health": health,
                 "findings": warnings + ([hw] if hw else [])}, 0)


if __name__ == "__main__":
    sys.exit(main())
