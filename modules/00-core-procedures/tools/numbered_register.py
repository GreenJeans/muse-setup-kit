#!/usr/bin/env python3
"""numbered_register.py — locked, never-reused numbering (module 00).

The mechanical form of procedures §3 (the decision queue): item
numbers come from a register, not from reading the queue file and
guessing the next number. One tool serves any monotonic register;
module 00 wires it to the decision queue, and an installer may
`init` another (e.g. `--register waiting --prefix W-`).

Usage:
  numbered_register.py init  --register NAME [--prefix P] [--start N]
                             [--queue PATH]
  numbered_register.py add   --register NAME --title TEXT
  numbered_register.py clear --register NAME --id ID
                             [--status decided|parked] [--outcome TEXT]
  numbered_register.py check --register NAME [--queue PATH]

Every verb also takes --state-dir DIR. The state directory is
--state-dir, else $REGISTER_STATE_DIR, else ./registers. State lives
in <state_dir>/<register>.json:

  {"schema": 1, "register": NAME, "prefix": P, "next": N,
   "items": {ID: {"num": N, "title": ..., "status":
             "open|decided|parked", "opened": UTC ISO,
             "closed": UTC ISO|null, "outcome": text|null}}}

An ID is the prefix followed by the number ("7", "W-3"). `next`
only increases and items are never deleted, so a number is never
reused.

Fail-closed rules:
- `init` is required before `add`; an uninitialized register exits
  2. `init` refuses to run over existing state (exit 2) — that
  would reset the high-water mark. `init --start N` migrates an
  existing numbering; with `--queue PATH`, init refuses when N is
  at or below the highest ID already in that queue.
- Every verb holds an exclusive `fcntl.flock` on
  <state_dir>/<register>.json.lock — never on the JSON itself,
  which is replaced atomically (same-dir temp file, flush, fsync,
  os.replace) and so changes inode on every write. POSIX only:
  where `fcntl` is unavailable the tool exits 2; there is no
  unlocked fallback.

`check` validates the state alone, or with --queue PATH reconciles
it against the queue file. The queue's canonical item format is a
column-0 line `<prefix>N. ` under `## Open` or `## Resolved`;
HTML comments, indented lines, and other sections are ignored.
Drift classes: duplicate (an ID listed twice in the queue),
at-or-above-next (an ID >= `next`, in state or queue), state-only,
markdown-only, section-mismatch (open items belong under `## Open`,
decided/parked under `## Resolved`), and malformed-item (a state
item whose ID, status, or closed stamp is inconsistent). Without
--queue only the state-side classes apply: at-or-above-next and
malformed-item.

Output is one JSON object on stdout. Exit codes: 0 ok/clean ·
1 integrity drift (check) or refused transition (clear) · 2 usage,
uninitialized, already initialized, unreadable state or queue, or
no file lock available.
"""
import argparse
import datetime
import json
import os
import re
import sys
import tempfile

try:
    import fcntl
except ImportError:  # POSIX-only; no lock means no register
    fcntl = None

SCHEMA = 1
STATUSES = ("open", "decided", "parked")
CLOSED_STATUSES = ("decided", "parked")
REGISTER_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
PREFIX_RE = re.compile(r"^(?:[A-Za-z][A-Za-z0-9_-]{0,15})?$")
SECTIONS = {"Open": "open", "Resolved": "resolved"}


class Fail(Exception):
    """Exit with a code and a JSON error body."""

    def __init__(self, code, error, **extra):
        super().__init__(error)
        self.code = code
        self.body = {"error": error, **extra}


def now():
    return (datetime.datetime.now(datetime.timezone.utc)
            .replace(microsecond=0).isoformat()
            .replace("+00:00", "Z"))


def state_dir(args):
    return (args.state_dir or os.environ.get("REGISTER_STATE_DIR")
            or "registers")


def paths(args):
    if not REGISTER_RE.match(args.register):
        raise Fail(2, "invalid register name — must match "
                      + REGISTER_RE.pattern)
    d = state_dir(args)
    base = os.path.join(d, args.register + ".json")
    return d, base, base + ".lock"


class Locked:
    """Exclusive flock on the register's .lock file for the block."""

    def __init__(self, lock_path):
        self.lock_path = lock_path
        self.fh = None

    def __enter__(self):
        if fcntl is None:
            raise Fail(2, "no file lock available on this platform "
                          "(fcntl missing) — refusing to run unlocked")
        try:
            self.fh = open(self.lock_path, "a+")
            fcntl.flock(self.fh, fcntl.LOCK_EX)
        except OSError as exc:
            if self.fh:
                self.fh.close()
            raise Fail(2, f"could not lock {self.lock_path}: {exc}")
        return self

    def __exit__(self, *exc):
        try:
            fcntl.flock(self.fh, fcntl.LOCK_UN)
        finally:
            self.fh.close()
        return False


def load(path, register):
    if not os.path.isfile(path):
        raise Fail(2, f"register '{register}' is not initialized — "
                      "run init first", path=path)
    try:
        with open(path, encoding="utf-8") as fh:
            st = json.load(fh)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise Fail(2, f"state unreadable: {exc}", path=path)
    ok = (isinstance(st, dict) and st.get("schema") == SCHEMA
          and isinstance(st.get("prefix"), str)
          and type(st.get("next")) is int and st["next"] >= 1
          and isinstance(st.get("items"), dict)
          and all(isinstance(v, dict) for v in st["items"].values()))
    if not ok:
        raise Fail(2, "state unreadable: not a schema-1 register",
                   path=path)
    if st.get("register") != register:
        raise Fail(2, f"state names register "
                      f"{st.get('register')!r}, not {register!r}",
                   path=path)
    return st


def save(path, st):
    d = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(dir=d, prefix="." + os.path.basename(path)
                               + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(st, fh, indent=2, sort_keys=True)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
        dfd = os.open(d, os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def strip_comments(text):
    """Remove HTML comments, keeping line numbers stable."""
    return re.sub(r"<!--.*?-->",
                  lambda m: "\n" * m.group(0).count("\n"),
                  text, flags=re.S)


def parse_queue(path, prefix):
    """Return [(id, num, section, line_no)] for column-0 items under
    ## Open and ## Resolved."""
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    except (OSError, UnicodeDecodeError) as exc:
        raise Fail(2, f"queue unreadable: {exc}", queue=path)
    item_re = re.compile(r"^" + re.escape(prefix) + r"(\d+)\.\s+")
    seen_sections = set()
    section = None
    found = []
    in_fence = False
    for n, line in enumerate(strip_comments(text).split("\n"), 1):
        if line.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        h = re.match(r"^##\s+(.+?)\s*$", line)
        if h:
            section = SECTIONS.get(h.group(1))
            if section:
                seen_sections.add(section)
            continue
        if line.startswith("# "):
            section = None
            continue
        if section is None:
            continue
        m = item_re.match(line)
        if m:
            num = int(m.group(1))
            found.append((prefix + str(num), num, section, n))
    missing = set(SECTIONS.values()) - seen_sections
    if missing:
        raise Fail(2, "queue unreadable: missing section(s) "
                      + ", ".join("## " + k for k, v in SECTIONS.items()
                                  if v in missing), queue=path)
    return found


def state_drift(st):
    drift = []
    for iid, it in sorted(st["items"].items()):
        num = it.get("num")
        if type(num) is not int or iid != st["prefix"] + str(num):
            drift.append({"class": "malformed-item", "id": iid,
                          "detail": "id does not match prefix + num"})
            continue
        if num >= st["next"]:
            drift.append({"class": "at-or-above-next", "id": iid,
                          "detail": f"num {num} >= next {st['next']}"})
        status = it.get("status")
        if status not in STATUSES:
            drift.append({"class": "malformed-item", "id": iid,
                          "detail": f"unknown status {status!r}"})
        elif (status == "open") != (it.get("closed") is None):
            drift.append({"class": "malformed-item", "id": iid,
                          "detail": "closed timestamp inconsistent "
                                    "with status"})
    return drift


def queue_drift(st, items):
    drift = []
    where = {}
    for iid, num, section, line in items:
        where.setdefault(iid, []).append((section, line))
        if num >= st["next"]:
            drift.append({"class": "at-or-above-next", "id": iid,
                          "detail": f"queue line {line}: num {num} "
                                    f">= next {st['next']}"})
    for iid, spots in sorted(where.items()):
        if len(spots) > 1:
            drift.append({"class": "duplicate", "id": iid,
                          "detail": "queue lines "
                                    + ", ".join(str(l) for _, l in spots)})
        if iid not in st["items"]:
            drift.append({"class": "markdown-only", "id": iid,
                          "detail": f"queue line {spots[0][1]}: not in "
                                    "register state"})
            continue
        status = st["items"][iid].get("status")
        want = "open" if status == "open" else "resolved"
        for section, line in spots:
            if status in STATUSES and section != want:
                drift.append({"class": "section-mismatch", "id": iid,
                              "detail": f"queue line {line}: status "
                                        f"{status} under ## "
                                        f"{section.capitalize()}"})
    for iid in sorted(set(st["items"]) - set(where)):
        drift.append({"class": "state-only", "id": iid,
                      "detail": "in register state, not in the queue"})
    return drift


def cmd_init(args, d, path, lock):
    if not PREFIX_RE.match(args.prefix):
        raise Fail(2, "invalid prefix — must match " + PREFIX_RE.pattern)
    if args.start < 1:
        raise Fail(2, "--start must be >= 1")
    try:
        os.makedirs(d, exist_ok=True)
    except OSError as exc:
        raise Fail(2, f"state dir unusable: {exc}", path=path)
    with Locked(lock):
        if os.path.exists(path):
            raise Fail(2, f"register '{args.register}' already "
                          "initialized — refusing to reset its "
                          "high-water mark", path=path)
        highest = None
        if args.queue:
            nums = [n for _, n, _, _ in parse_queue(args.queue,
                                                    args.prefix)]
            highest = max(nums) if nums else 0
            if args.start <= highest:
                raise Fail(2, f"--start {args.start} is at or below "
                              f"the highest ID already in the queue "
                              f"({args.prefix}{highest})",
                           queue=args.queue)
        st = {"schema": SCHEMA, "register": args.register,
              "prefix": args.prefix, "next": args.start, "items": {}}
        save(path, st)
    out = {"ok": True, "register": args.register,
           "prefix": args.prefix, "next": args.start, "path": path}
    if highest is not None:
        out["queue_highest"] = highest
    return 0, out


def require_dir(d, register):
    if not os.path.isdir(d):
        raise Fail(2, f"register '{register}' is not initialized — "
                      "run init first", state_dir=d)


def cmd_add(args, d, path, lock):
    title = args.title.strip()
    if not title or "\n" in title or "\r" in title:
        raise Fail(2, "--title must be one non-empty line")
    require_dir(d, args.register)
    with Locked(lock):
        st = load(path, args.register)
        num = st["next"]
        iid = st["prefix"] + str(num)
        if iid in st["items"] or any(
                isinstance(it.get("num"), int) and it["num"] >= num
                for it in st["items"].values()):
            raise Fail(2, "register state has integrity drift — "
                          "run check before allocating", path=path)
        st["items"][iid] = {"num": num, "title": title,
                            "status": "open", "opened": now(),
                            "closed": None, "outcome": None}
        st["next"] = num + 1
        save(path, st)
    return 0, {"ok": True, "id": iid, "num": num, "title": title,
               "register": args.register}


def cmd_clear(args, d, path, lock):
    if args.outcome is not None and (
            "\n" in args.outcome or "\r" in args.outcome):
        raise Fail(2, "--outcome must be one line")
    require_dir(d, args.register)
    with Locked(lock):
        st = load(path, args.register)
        iid = args.id
        if iid not in st["items"] and iid.isascii() and iid.isdigit():
            iid = st["prefix"] + str(int(iid))
        it = st["items"].get(iid)
        if it is None:
            return 1, {"ok": False, "id": args.id,
                       "error": "unknown id — refusing to clear"}
        if it.get("status") != "open":
            return 1, {"ok": False, "id": iid,
                       "status": it.get("status"),
                       "error": "already closed — refusing to "
                                "re-close"}
        it["status"] = args.status
        it["closed"] = now()
        it["outcome"] = args.outcome
        save(path, st)
    return 0, {"ok": True, "id": iid, "status": args.status,
               "closed": it["closed"], "outcome": args.outcome}


def cmd_check(args, d, path, lock):
    require_dir(d, args.register)
    with Locked(lock):
        st = load(path, args.register)
        drift = state_drift(st)
        if args.queue:
            drift += queue_drift(st, parse_queue(args.queue,
                                                 st["prefix"]))
    out = {"ok": not drift, "register": args.register,
           "next": st["next"], "items": len(st["items"]),
           "queue": args.queue, "drift": drift}
    return (1 if drift else 0), out


def build_parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--register", required=True)
    common.add_argument("--state-dir")
    p = argparse.ArgumentParser(prog="numbered_register.py")
    sub = p.add_subparsers(dest="verb", required=True)
    pi = sub.add_parser("init", parents=[common])
    pi.add_argument("--prefix", default="")
    pi.add_argument("--start", type=int, default=1)
    pi.add_argument("--queue")
    pa = sub.add_parser("add", parents=[common])
    pa.add_argument("--title", required=True)
    pc = sub.add_parser("clear", parents=[common])
    pc.add_argument("--id", required=True)
    pc.add_argument("--status", default="decided",
                    choices=CLOSED_STATUSES)
    pc.add_argument("--outcome")
    pk = sub.add_parser("check", parents=[common])
    pk.add_argument("--queue")
    return p


VERBS = {"init": cmd_init, "add": cmd_add, "clear": cmd_clear,
         "check": cmd_check}


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if fcntl is None:
            raise Fail(2, "no file lock available on this platform "
                          "(fcntl missing) — refusing to run unlocked")
        d, path, lock = paths(args)
        code, out = VERBS[args.verb](args, d, path, lock)
    except Fail as exc:
        code, out = exc.code, exc.body
    print(json.dumps(out, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
