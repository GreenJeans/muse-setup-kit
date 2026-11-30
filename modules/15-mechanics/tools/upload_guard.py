#!/usr/bin/env python3
"""Upload / push guard: name allowlist + secret-pattern scan.

Read-only, offline, deterministic. Findings name the file, line and pattern
ONLY — a matched value is never printed, logged or put in JSON (not even a
prefix or length).

Modes:
  upload_guard.py list   --allow FILE [--date YYYY-MM-DD]
      Print the resolved allowlist.
  upload_guard.py names  --allow FILE [--date YYYY-MM-DD] NAME...
      Name check only; no file is opened.
  upload_guard.py scan   PATH...
      Secret-pattern scan of files (directories are walked, .git skipped).
  upload_guard.py upload --allow FILE [--date YYYY-MM-DD] PATH...
      Backup/upload gate: name check on each basename, then a content scan of
      the paths that passed it. A refused name is never opened.
  upload_guard.py diff   REPO [RANGE | --staged | --worktree]
      Scan lines added in a git diff (default RANGE: @{upstream}..HEAD, i.e. the
      unpushed commits) — step zero before a direct-to-main push.

Allowlist file (kept in the agent's own workspace, never in a shared repo): one
name or fnmatch glob per line; blank lines and lines starting with # are
ignored; the token {date} becomes --date (default: today in the machine's
local zone, or in --tz ZONE when given).

Banned names are checked first and are absolute (refused even if allowlisted):
any name containing token, key, secret, credential or password
(case-insensitive), and .env, *.pem, *.p12, *.pfx, id_rsa*, id_ecdsa*,
id_ed25519*.

Declared checks: refused_name (failure), secret_pattern (failure),
unparsed_diff_header (failure), skipped_too_large (warning),
skipped_binary (warning).
Exit 0 clean (warnings allowed), 1 refused names, secret findings
or unparsed diff headers, 2 usage or unreadable input.
Output: one JSON object on stdout; errors are JSON too.
"""
import fnmatch, json, os, re, subprocess, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

BANNED_SUBSTR = ("token", "key", "secret", "credential", "password")
BANNED_GLOBS = (".env", "*.pem", "*.p12", "*.pfx", "id_rsa*", "id_ecdsa*", "id_ed25519*")
MAX_BYTES = 5 * 1024 * 1024

# High-confidence patterns. Names are the only thing ever reported.
PATTERNS = [
    ("private_key_block", re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
    ("github_fine_grained_pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{50,}\b")),
    ("matrix_access_token", re.compile(r"\b(?:syt|mct)_[A-Za-z0-9_+/=-]{20,}")),
    ("aws_access_key_id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("slack_token", re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("sk_style_api_key", re.compile(r"\bsk-(?:proj-|ant-[a-z0-9]+-)?[A-Za-z0-9_-]{32,}")),
    ("stripe_live_key", re.compile(r"\b[rs]k_live_[0-9A-Za-z]{20,}")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("authorization_header", re.compile(r"(?i)\bauthorization\s*[:=]\s*[\"']?(?:bearer|token|basic)\s+[A-Za-z0-9._~+/=-]{16,}")),
    ("bearer_token", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{30,}")),
    ("url_embedded_credentials", re.compile(r"\b[a-z][a-z0-9+.-]*://[^/\s:@\"'<>]+:[^/\s@\"'<>]{6,}@")),
    # key = value where the value is a long mixed letter+digit run (base64/hex-like).
    ("secret_assignment", re.compile(
        r"(?i)\b(?:password|passwd|secret|token|api[_-]?key|access[_-]?key|client[_-]?secret|auth[_-]?token|private[_-]?key)"
        r"[\"']?\s*[:=]\s*[\"']?(?=[A-Za-z0-9+/=_.-]*\d)(?=[A-Za-z0-9+/=_.-]*[A-Za-z])[A-Za-z0-9+/=_.-]{24,}")),
]

def emit(obj, code):
    print(json.dumps(obj, indent=1)); return code

def err(msg):
    return emit({"script": "upload_guard.py", "error": msg}, 2)

def banned_reason(name):
    low = name.lower()
    for b in BANNED_SUBSTR:
        if b in low:
            return f"banned_name:{b}"
    for g in BANNED_GLOBS:
        if fnmatch.fnmatchcase(low, g):
            return f"banned_name:{g}"
    return None

def load_allow(path, day):
    p = Path(path)
    if not p.is_file():
        return None, f"allowlist not found: {path}"
    try:
        lines = p.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError) as e:
        return None, f"allowlist unreadable: {path}"
    pats = [l.strip().replace("{date}", day) for l in lines if l.strip() and not l.strip().startswith("#")]
    return pats, None

def check_names(names, allow):
    allowed, refused = [], []
    for n in names:
        r = banned_reason(n)
        if r:
            refused.append({"check": "refused_name", "name": n, "reason": r, "severity": "failure"})
        elif any(fnmatch.fnmatchcase(n, a) for a in allow):
            allowed.append(n)
        else:
            refused.append({"check": "refused_name", "name": n, "reason": "not_on_allowlist", "severity": "failure"})
    return allowed, refused

def scan_text(label, text, line_numbers=None):
    found = []
    for idx, line in enumerate(text.splitlines()):
        for name, rx in PATTERNS:
            if rx.search(line):
                ln = line_numbers[idx] if line_numbers else idx + 1
                found.append({"check": "secret_pattern", "file": label, "line": ln, "pattern": name, "severity": "failure"})
    return found

def scan_file(p: Path, label):
    """Returns (findings, warnings, error). Never returns file content."""
    try:
        if p.stat().st_size > MAX_BYTES:
            return [], [{"check": "skipped_too_large", "file": label, "severity": "warning"}], None
        data = p.read_bytes()
    except OSError as e:
        return None, None, f"unreadable: {label} ({e.strerror})"
    if b"\x00" in data[:8192]:
        return [], [{"check": "skipped_binary", "file": label, "severity": "warning"}], None
    return scan_text(label, data.decode("utf-8", errors="replace")), [], None

def iter_paths(paths):
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            for root, dirs, files in os.walk(p):
                dirs[:] = sorted(d for d in dirs if d not in (".git", "__pycache__"))
                for f in sorted(files):
                    yield Path(root) / f
        else:
            yield p

def run_scan(paths):
    findings, warnings, scanned = [], [], 0
    for p in iter_paths(paths):
        if not p.exists():
            return None, f"path not found: {p}"
        f, w, e = scan_file(p, str(p))
        if e:
            return None, e
        findings += f; warnings += w; scanned += 1
    return {"files_scanned": scanned, "findings": findings + warnings}, None

def git(repo, *args):
    try:
        r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=60, errors="replace")
    except (OSError, subprocess.SubprocessError):
        return 1, ""
    return r.returncode, r.stdout

def run_diff(repo, spec):
    if not (Path(repo) / ".git").exists():
        return None, f"not a git repo: {repo}"
    if spec == "--staged":
        args, label = ["diff", "--cached"], "staged"
    elif spec == "--worktree":
        args, label = ["diff", "HEAD"], "worktree"
    else:
        rng = spec or "@{upstream}..HEAD"
        a, sep, b = rng.partition("..")
        if sep and not b.startswith("."):   # A..B -> "diff A B" (also works when A is a tree, e.g. the empty tree)
            args, label = ["diff", a or "HEAD", b or "HEAD"], rng
        else:
            args, label = ["diff", rng], rng
    rc, out = git(repo, "-c", "core.quotePath=false", *args,
                  "--src-prefix=a/", "--dst-prefix=b/", "--no-textconv",
                  "--unified=0", "--no-color", "--no-ext-diff", "--text")
    if rc != 0:
        return None, f"git diff failed for {label}"
    findings, files, cur, new_ln = [], set(), None, 0
    added, numbers = {}, {}
    in_header, in_hunk, unknown_reported = False, False, False
    for line in out.splitlines():
        if line.startswith("diff --git "):
            cur, in_header, in_hunk, unknown_reported = None, True, False, False
        elif line.startswith("diff "):
            # diff --cc / --combined or any other header form: fail closed.
            findings.append({"check": "unparsed_diff_header", "file": "<unknown>",
                             "line": new_ln, "severity": "failure"})
            cur, in_header, in_hunk, unknown_reported = None, False, False, True
        elif in_header and line.startswith("+++ "):
            cur = line[6:].rstrip("\t") if line.startswith("+++ b/") else None
            if cur: files.add(cur)
        elif line.startswith("@@"):
            in_header, in_hunk, unknown_reported = False, True, False
            m = re.search(r"\+(\d+)", line); new_ln = int(m.group(1)) if m else 0
        elif in_hunk and line.startswith("+"):
            key = cur if cur is not None else "<unknown>"
            if cur is None and not unknown_reported:
                findings.append({"check": "unparsed_diff_header", "file": "<unknown>",
                                 "line": new_ln, "severity": "failure"})
                unknown_reported = True
            added.setdefault(key, []).append(line[1:]); numbers.setdefault(key, []).append(new_ln); new_ln += 1
    for f in sorted(added):
        findings += scan_text(f, "\n".join(added[f]), numbers[f])
    return {"range": label, "files_changed": len(files), "added_lines": sum(len(v) for v in added.values()), "findings": findings}, None

def take(a, flag, default=None):
    if flag in a:
        i = a.index(flag)
        if i + 1 >= len(a):
            raise ValueError(f"{flag} needs a value")
        v = a[i + 1]; del a[i:i + 2]; return v
    return default

def main():
    a = sys.argv[1:]
    if a and a[0] in ("-h", "--help"):
        print(__doc__); return 0
    if not a:
        return err("usage: upload_guard.py list|names|scan|upload|diff ... (see --help)")
    mode, rest = a[0], a[1:]
    try:
        allow_file = take(rest, "--allow"); day = take(rest, "--date"); tz = take(rest, "--tz")
    except ValueError as e:
        return err(str(e))
    if day:
        try: datetime.strptime(day, "%Y-%m-%d")
        except ValueError: return err("--date must be YYYY-MM-DD")
    else:
        try: day = (datetime.now(ZoneInfo(tz)) if tz else datetime.now().astimezone()).strftime("%Y-%m-%d")
        except Exception: return err(f"unknown --tz {tz}")
    if mode in ("list", "names", "upload"):
        if not allow_file:
            return err(f"{mode} needs --allow FILE")
        allow, e = load_allow(allow_file, day)
        if e: return err(e)
        if mode == "list":
            return emit({"script": "upload_guard.py", "mode": mode, "date": day, "allowlist": allow, "findings": []}, 0)
        if not rest:
            return err(f"{mode} needs at least one name/path")
        if any(x.startswith("-") for x in rest):
            return err(f"unknown option {[x for x in rest if x.startswith('-')][0]}")
        if mode == "names":
            ok, refused = check_names(rest, allow)
            return emit({"script": "upload_guard.py", "mode": mode, "date": day, "allowed": ok, "findings": refused}, 1 if refused else 0)
        # upload: names first (on basenames), then content scan of passing paths only
        base = {p: Path(p).name for p in rest}
        ok_names, refused = check_names(list(base.values()), allow)
        passing = [p for p in rest if base[p] in ok_names]
        for p in passing:
            if not Path(p).is_file():
                return err(f"path not found or not a file: {p}")
        sc, e = run_scan(passing)
        if e: return err(e)
        findings = refused + sc["findings"]
        return emit({"script": "upload_guard.py", "mode": mode, "date": day, "allowed": [base[p] for p in passing],
                     "files_scanned": sc["files_scanned"], "findings": findings},
                    1 if any(f["severity"] != "warning" for f in findings) else 0)
    if mode == "scan":
        if not rest or any(x.startswith("-") for x in rest):
            return err("usage: upload_guard.py scan PATH...")
        sc, e = run_scan(rest)
        if e: return err(e)
        return emit({"script": "upload_guard.py", "mode": mode, **sc}, 1 if any(f["severity"] != "warning" for f in sc["findings"]) else 0)
    if mode == "diff":
        if not rest or len(rest) > 2:
            return err("usage: upload_guard.py diff REPO [RANGE | --staged | --worktree]")
        repo = rest[0]; spec = rest[1] if len(rest) > 1 else ""
        rc, head = (git(repo, "rev-parse", "--short", "HEAD") if Path(repo).is_dir() else (1, ""))
        d, e = run_diff(repo, spec)
        if e: return err(e)
        return emit({"script": "upload_guard.py", "mode": mode, "repo": repo, "head": head.strip() or "unknown", **d}, 1 if d["findings"] else 0)
    return err(f"unknown mode {mode}")

if __name__ == "__main__":
    sys.exit(main())
