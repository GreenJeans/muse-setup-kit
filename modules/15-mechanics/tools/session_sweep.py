#!/usr/bin/env python3
"""Session sweep: flag multi-agent sessions that stalled, expired, hit
their cap, or closed without a closeout — and propose one action each.

Pure offline stdlib. Reads one normalized room-event JSON file written
by a transport adapter (contract: monotonic per-room `seq`, server UTC
`ts`, room-scoped stable event `id`). Marker grammar:
templates/session-markers.md. Runs OUTSIDE the sessions it watches,
on its own schedule; the caller records the heartbeat field.

The script detects and proposes; the agent acts. With --ledger, each
proposal is recorded as an intent in module 15's effect ledger under
the key parts [f"{room}:{topic}:{open_event_id}", action, target], and
the same action is never proposed twice to the same target for one
session-open. Without
--ledger (or with --report-only) it reports findings and proposes
nothing.

Declared checks: stalled (failure), expired_unclosed (failure),
cap_reached (failure), closeout_pending (failure), orphan_close
(failure), duplicate_open (failure when terms differ, else warning),
gate_refused (failure), record_path_rejected (warning),
legacy_closed_form (warning), term_unparsed (warning).
Notes (never findings): embedded_marker_ignored, threshold_below_floor,
cadence_too_slow.
Actions proposed: re_ring, close, closeout_nudge, escalate (target
human-review).

Usage: session_sweep.py <events.json> [--room R] [--ledger PATH]
         [--report-only] [--stall-threshold 45] [--cadence 15]
         [--closeout-grace 20] [--repo PATH] [--now ISO-UTC]
Exit 0 clean (warnings allowed), 1 action or alert findings,
2 usage error, unreadable input, or unreadable ledger.
"""
import json, os, re, subprocess, sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import effect_ledger  # noqa: E402

SCRIPT = "session_sweep.py"
STUCK = timedelta(hours=2)
HUMAN = "human-review"
MARKER = re.compile(r"^(SESSION OPEN|SESSION CLOSED|SESSION PAUSED|SESSION RESUMED|"
                    r"SESSION CLOSEOUT|FANOUT|AGGREGATE|GATE REFUSED|RE-RING)\b")
FIELD = re.compile(r"^([a-z][a-z0-9_-]*):\s*(.*)$")
TOPIC_ON_LINE0 = re.compile(r"(?:^|\|)\s*topic:\s*([^|]+)")
DURATION = re.compile(r"^(\d+)([mhd])$")


class Unreadable(Exception):
    pass


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_ts(s):
    """Server UTC timestamp. Naive or non-UTC is a contract violation."""
    if not isinstance(s, str):
        raise ValueError(s)
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if dt.tzinfo is None or dt.utcoffset() != timedelta(0):
        raise ValueError(s)
    return dt


def norm_slug(s):
    s = (s or "").strip().strip("`'\"*").strip().lower()
    s = re.sub(r"[\s_]+", "-", s)
    return s.rstrip(".,;:")


def parse_when(value, base):
    """`Nm|Nh|Nd` relative to a server timestamp, or an absolute UTC time."""
    v = (value or "").strip()
    m = DURATION.match(v)
    if m:
        n = int(m.group(1))
        return base + {"m": timedelta(minutes=n), "h": timedelta(hours=n),
                       "d": timedelta(days=n)}[m.group(2)]
    try:
        return parse_ts(v)
    except ValueError:
        return None


def agents(value):
    return [a.strip().lstrip("@") for a in (value or "").split(",") if a.strip()]


def parse_marker(line0):
    """(kind, fields, legacy) for a line-0 marker, else None."""
    m = MARKER.match(line0)
    if not m:
        return None
    kind = m.group(1)
    rest = line0[m.end():]
    parts = [p.strip() for p in rest.split("|")]
    fields, legacy = {}, False
    head = parts[0].lstrip(":").strip()
    if head and kind == "SESSION CLOSED" and not FIELD.match(head):
        # Legacy positional form: SESSION CLOSED <slug> / SESSION CLOSED: <slug>
        fields["topic"], legacy = head.split()[0], True
    for p in parts[1:]:
        f = FIELD.match(p)
        if f:
            fields.setdefault(f.group(1), f.group(2).strip())
        elif p and kind == "SESSION CLOSED" and "topic" not in fields:
            fields["topic"], legacy = p.split()[0], True
    return kind, fields, legacy


def load_events(path):
    try:
        with open(path, encoding="utf-8-sig") as fh:
            data = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        raise Unreadable(f"cannot read events: {exc}")
    events = data.get("events") if isinstance(data, dict) else data
    if not isinstance(events, list):
        raise Unreadable("events file holds no event list")
    last_seq, seen = {}, set()
    out = []
    for i, e in enumerate(events):
        if not isinstance(e, dict):
            raise Unreadable(f"event {i} is not an object")
        missing = [k for k in ("room", "id", "seq", "ts", "sender", "body") if k not in e]
        if missing:
            raise Unreadable(f"event {i} missing {missing}")
        room, seq = e["room"], e["seq"]
        if not isinstance(seq, int) or seq <= last_seq.get(room, float("-inf")):
            raise Unreadable(f"event {i}: seq not monotonic in room {room}")
        if (room, e["id"]) in seen:
            raise Unreadable(f"event {i}: duplicate id in room {room}")
        try:
            ts = parse_ts(e["ts"])
        except ValueError:
            raise Unreadable(f"event {i}: ts is not a server UTC timestamp")
        if not isinstance(e["sender"], str):
            raise Unreadable(f"event {i}: sender is not a string")
        last_seq[room] = seq
        seen.add((room, e["id"]))
        out.append({**e, "sender": e["sender"].strip().lstrip("@"), "_ts": ts})
    return out


# ---- record gate (guard 10) -------------------------------------------------

def normalize_record_path(raw, repo_name=None):
    """(path, None) or (None, reason). Strips a repo prefix, a trailing
    `@ sha`, and trailing parenthetical notes; rejects `..` and leading `/`."""
    p = (raw or "").strip().strip("`").strip()
    while True:
        q = re.sub(r"\s*\([^()]*\)\s*$", "", p)
        q = re.sub(r"\s*@\s*`?[0-9a-fA-F]{4,40}`?\s*$", "", q).strip().strip("`").strip()
        if q == p:
            break
        p = q
    if repo_name:
        for sep in (":", "/", " "):
            if p.startswith(repo_name + sep):
                p = p[len(repo_name) + 1:].strip().strip("`")
                break
    if not p:
        return None, "empty"
    if p.startswith("/"):
        return None, "absolute path"
    if ".." in p.replace("\\", "/").split("/"):
        return None, "parent traversal"
    return p, None


def record_gate(repo, raw_path, topic, opened):
    """green / pending / not_configured / rejected / none."""
    if not raw_path:
        return {"state": "none"}
    if not repo:
        return {"state": "not_configured"}
    try:
        top = subprocess.run(["git", "-C", repo, "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return {"state": "not_configured"}
    if top.returncode != 0:
        return {"state": "not_configured"}
    path, why = normalize_record_path(raw_path, os.path.basename(top.stdout.strip()))
    if path is None:
        return {"state": "rejected", "reason": why, "raw": raw_path}
    log = subprocess.run(["git", "-C", repo, "log", f"--since={iso(opened)}",
                          "--format=%H%x1f%B%x1e", "--", path],
                         capture_output=True, text=True, timeout=30)
    if log.returncode != 0:
        return {"state": "not_configured"}
    tok = re.compile(r"(?<![a-z0-9-])" + re.escape(topic) + r"(?![a-z0-9-])")
    for rec in log.stdout.split("\x1e"):
        sha, _, msg = rec.strip().partition("\x1f")
        if sha and tok.search(norm_slug_text(msg)):
            return {"state": "green", "path": path, "commit": sha[:12]}
    return {"state": "pending", "path": path}


def norm_slug_text(s):
    return re.sub(r"[\s_]+", " ", s.lower())


# ---- session state ----------------------------------------------------------

def term(fields, name, parse, ev, findings):
    """Parse a declared term; an unparseable one is a term_unparsed warning,
    never a silent drop."""
    raw = fields.get(name)
    if raw is None or not raw.strip():
        return None
    val = parse(raw)
    if val is None:
        findings.append({"check": "term_unparsed", "room": ev["room"],
                         "topic": norm_slug(fields.get("topic", "")), "event_id": ev["id"],
                         "field": name, "value": raw, "severity": "warning"})
    return val


def parse_cap(raw):
    v = raw.strip()
    return int(v) if v.isdigit() else None


def new_session(room, topic, ev, fields, findings):
    return {"room": room, "topic": topic, "open_id": ev["id"], "opened": ev["_ts"],
            "owner": fields.get("owner", "").lstrip("@") or ev["sender"],
            "terms": fields, "rota": agents(fields.get("turns")), "k": 0, "turns": 0,
            "cap": term(fields, "cap", parse_cap, ev, findings),
            "expires": term(fields, "expires", lambda v: parse_when(v, ev["_ts"]), ev, findings),
            "last": ev["_ts"],
            "paused_at": None, "paused_until": None, "paused_total": timedelta(0),
            "resumed": None, "fanout": None, "refusals": [], "record": fields.get("record")}


def settle_pause(s, at):
    """Close a pause at `at` (explicit RESUMED or lapsed `until:`)."""
    if s["paused_at"] is not None:
        s["paused_total"] += max(at - s["paused_at"], timedelta(0))
        s["resumed"] = at
        s["paused_at"], s["paused_until"] = None, None


def sweep_room(room, events, findings, notes):
    active, closed = {}, []
    for ev in events:
        body = ev["body"] if isinstance(ev["body"], str) else ""
        lines = body.splitlines() or [""]
        line0 = lines[0].strip()
        for n, ln in enumerate(lines[1:], 1):
            if MARKER.match(ln.strip()):
                notes.append({"check": "embedded_marker_ignored", "room": room,
                              "event_id": ev["id"], "line": n,
                              "marker": MARKER.match(ln.strip()).group(1)})
        pm = parse_marker(line0)
        if pm is None:
            t = TOPIC_ON_LINE0.search(line0)
            s = active.get(norm_slug(t.group(1))) if t else None
            if s is not None:
                turn_post(s, ev)
            continue
        kind, fields, legacy = pm
        topic = norm_slug(fields.get("topic", ""))
        if not topic:
            continue
        s = active.get(topic)
        if kind == "SESSION OPEN":
            if s is not None:
                diff = {k: [s["terms"].get(k), fields.get(k)]
                        for k in sorted(set(s["terms"]) | set(fields))
                        if k != "opened" and s["terms"].get(k) != fields.get(k)}
                findings.append({"check": "duplicate_open", "room": room, "topic": topic,
                                 "superseded_open_id": s["open_id"], "open_event_id": ev["id"],
                                 "differing_terms": diff,
                                 "severity": "failure" if diff else "warning"})
            active[topic] = new_session(room, topic, ev, fields, findings)
        elif kind == "SESSION CLOSED":
            if legacy:
                findings.append({"check": "legacy_closed_form", "room": room, "topic": topic,
                                 "event_id": ev["id"], "normalized": f"SESSION CLOSED | topic: {topic}",
                                 "severity": "warning"})
            if s is None:
                findings.append({"check": "orphan_close", "room": room, "topic": topic,
                                 "event_id": ev["id"], "severity": "failure"})
                continue
            s.update(closed_at=ev["_ts"], close_id=ev["id"], closer=ev["sender"],
                     close_fields=fields, closeout=None)
            if fields.get("record"):
                s["record"] = fields["record"]
            closed.append(active.pop(topic))
        elif kind == "SESSION CLOSEOUT":
            # the close: field is a label, not an event id: a receipt naming
            # the topic, posted after the CLOSED, answers the latest close
            for c in reversed(closed):
                if c["topic"] == topic and c["closeout"] is None:
                    c["closeout"] = ev["id"]
                    break
        elif s is None:
            continue
        elif kind == "SESSION PAUSED":
            s["last"] = ev["_ts"]
            if s["paused_at"] is None:
                s["paused_at"] = ev["_ts"]
                s["paused_until"] = term(fields, "until",
                                         lambda v: parse_when(v, ev["_ts"]), ev, findings)
        elif kind == "SESSION RESUMED":
            s["last"] = ev["_ts"]
            if s["paused_until"] is not None and s["paused_until"] < ev["_ts"]:
                settle_pause(s, s["paused_until"])
            settle_pause(s, ev["_ts"])
        elif kind == "FANOUT":
            s["last"] = ev["_ts"]
            s["fanout"] = {"coordinator": ev["sender"], "peers": agents(fields.get("to")),
                           "posted": set(), "at": ev["_ts"],
                           "all_posted_at": None,
                           "deadline": term(fields, "deadline",
                                            lambda v: parse_when(v, ev["_ts"]), ev, findings)}
        elif kind == "AGGREGATE":
            turn_post(s, ev)
            if s["fanout"] and ev["sender"] == s["fanout"]["coordinator"]:
                s["fanout"] = None
        elif kind == "RE-RING":
            continue  # a ring is not a turn and does not reset the quiet clock
        elif kind == "GATE REFUSED":
            s["last"] = ev["_ts"]
            s["refusals"].append({"agent": fields.get("by", "").lstrip("@") or ev["sender"],
                                  "event_id": ev["id"], "gate": fields.get("gate")})
    return active, closed


def turn_post(s, ev):
    s["last"] = ev["_ts"]
    s["turns"] += 1
    if s["k"] < len(s["rota"]) and ev["sender"] == s["rota"][s["k"]]:
        s["k"] += 1
    f = s["fanout"]
    if f and ev["sender"] in f["peers"] and (f["deadline"] is None or ev["_ts"] < f["deadline"]):
        f["posted"].add(ev["sender"])
        if f["all_posted_at"] is None and set(f["peers"]) <= f["posted"]:
            f["all_posted_at"] = ev["_ts"]


UNKNOWN = "unknown"


def owed(s, now):
    """(owing agents, clock start for their quiet time). Owing agents is a
    list, or UNKNOWN when the session declares no rota (guard 5: an unknown
    owed turn blocks a close exactly as a known one does)."""
    f = s["fanout"]
    if f:
        if f["deadline"] is not None and now >= f["deadline"]:
            return [f["coordinator"]], max(s["last"], f["deadline"])
        if f["deadline"] is None and f["all_posted_at"] is not None:
            return [f["coordinator"]], f["all_posted_at"]
        # each silent peer's quiet time runs from the FANOUT itself: a
        # sibling peer's post does not reset it
        return [p for p in f["peers"] if p not in f["posted"]], f["at"]
    if s["cap"] is not None and s["turns"] >= s["cap"]:
        return [], s["last"]
    if not s["rota"]:
        return UNKNOWN, s["last"]
    if s["k"] < len(s["rota"]):
        return [s["rota"][s["k"]]], s["last"]
    return [], s["last"]


# ---- ledger ---------------------------------------------------------------

def session_key(s):
    return f"{s['room']}:{s['topic']}:{s['open_id']}"


def prior(records, s):
    task = session_key(s)
    return [r for r in records if r.get("kind") == "intent" and r.get("task") == task]


def mins(td):
    return round(td.total_seconds() / 60, 1)


def evaluate(s, now, args, findings, wants):
    """Append findings for one session; return its candidate proposals
    [(action, target, reason)] in preference order, plus escalation reasons."""
    base = {"room": s["room"], "topic": s["topic"], "open_event_id": s["open_id"]}
    esc, cands = [], []
    if "closed_at" in s:
        grace_end = s["closed_at"] + timedelta(minutes=args["grace"])
        if now < grace_end:
            return
        gate = record_gate(args["repo"], s.get("record"), s["topic"], s["opened"])
        if gate["state"] == "rejected":
            findings.append({"check": "record_path_rejected", **base, "record": gate,
                             "severity": "warning"})
        gate_clear = gate["state"] in ("green", "none", "not_configured")
        if s["closeout"] and gate_clear:
            return
        findings.append({"check": "closeout_pending", **base, "close_event_id": s["close_id"],
                         "closeout_receipt": s["closeout"], "record_gate": gate,
                         "since_close_min": mins(now - s["closed_at"]), "severity": "failure"})
        if now - s["closed_at"] > STUCK:
            esc.append("stuck_over_2h")
        cands.append(("closeout_nudge", s["closer"], "closeout_pending"))
        wants.append((s, esc, cands))
        return
    if s["paused_at"] is not None:
        if s["paused_until"] is not None and now >= s["paused_until"]:
            settle_pause(s, s["paused_until"])
        else:
            return
    who, clock = owed(s, now)
    unknown = who == UNKNOWN
    if unknown:
        who = []
    if s["resumed"] is not None:
        clock = max(clock, s["resumed"])
    quiet = now - clock
    refusers = {r["agent"] for r in s["refusals"]}
    for r in s["refusals"]:
        findings.append({"check": "gate_refused", **base, "agent": r["agent"],
                         "event_id": r["event_id"], "gate": r["gate"], "severity": "failure"})
    if refusers:
        esc.append("peer_gate_refusal")
    stalled = []
    if who and quiet > timedelta(minutes=args["threshold"]):
        stalled = who
        for a in who:
            findings.append({"check": "stalled", **base, "turn_owed_by": a,
                             "quiet_min": mins(quiet), "severity": "failure"})
    expired = False
    exp = s["expires"]
    if exp is not None:
        exp += s["paused_total"]
        if now > exp:
            expired = True
            findings.append({"check": "expired_unclosed", **base, "expired_at": iso(exp),
                             "turn_owed_by": UNKNOWN if unknown else who,
                             "severity": "failure"})
    capped = s["cap"] is not None and s["turns"] >= s["cap"]
    if capped:
        findings.append({"check": "cap_reached", **base, "cap": s["cap"],
                         "turns": s["turns"], "severity": "failure"})
    if not (stalled or expired or capped or refusers):
        return
    # stuck clock: an owed turn counts from its quiet clock; with no turn
    # owed (or none known), an expired session counts from its expiry
    stuck_for = quiet if who else (now - exp if expired else now - s["last"])
    if (stalled or expired or capped) and stuck_for > STUCK:
        esc.append("stuck_over_2h")
    late = stalled or (who if expired else [])
    for a in late:
        if a not in refusers:
            cands.append(("re_ring", a, "turn_owed"))
    if not who and not unknown and (expired or capped):
        # guard 5: close is proposed only when no turn is (or may be) owed
        cands.append(("close", s["owner"], "expired_unclosed" if expired else "cap_reached"))
    wants.append((s, esc, cands))


def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__); return 0 if a else 2
    opts = {"--room": None, "--ledger": None, "--stall-threshold": "45", "--cadence": "15",
            "--closeout-grace": "20", "--repo": None, "--now": None}
    report_only, files, i = False, [], 0
    while i < len(a):
        if a[i] == "--report-only":
            report_only = True; i += 1
        elif a[i] in opts:
            if i + 1 >= len(a):
                return usage(f"{a[i]} needs a value")
            opts[a[i]] = a[i + 1]; i += 2
        elif a[i].startswith("--"):
            return usage(f"unknown option {a[i]}")
        else:
            files.append(a[i]); i += 1
    if len(files) != 1:
        return usage("need exactly one events file")
    try:
        threshold, cadence = int(opts["--stall-threshold"]), int(opts["--cadence"])
        grace = int(opts["--closeout-grace"])
        now = parse_ts(opts["--now"]) if opts["--now"] else datetime.now(timezone.utc)
    except ValueError:
        return usage("--stall-threshold, --cadence and --closeout-grace take integer "
                     "minutes; --now takes an ISO UTC time")
    if threshold <= 0 or cadence <= 0 or not 15 <= grace <= 30:
        return usage("threshold and cadence must be positive; --closeout-grace is 15-30")
    notes = []
    if threshold < 30:
        notes.append({"check": "threshold_below_floor", "stall_threshold_min": threshold,
                      "note": "legitimate wake/queue latency runs ~30-40m; below 30m re-rings healthy peers"})
    if cadence > threshold / 2:
        notes.append({"check": "cadence_too_slow", "cadence_min": cadence,
                      "note": "keep sweep cadence <= half the stall threshold"})
    try:
        events = load_events(files[0])
    except Unreadable as exc:
        print(json.dumps({"script": SCRIPT, "error": str(exc)})); return 2
    rooms = {}
    for ev in events:
        rooms.setdefault(ev["room"], []).append(ev)
    if opts["--room"] is not None:
        rooms = {opts["--room"]: rooms.get(opts["--room"], [])}
    args = {"threshold": threshold, "grace": grace, "repo": opts["--repo"]}
    findings, wants, n_active = [], [], 0
    for room, evs in rooms.items():
        active, closed = sweep_room(room, evs, findings, notes)
        n_active += len(active)
        for s in list(active.values()) + closed:
            evaluate(s, now, args, findings, wants)
    mode = "report-only" if report_only or not opts["--ledger"] else "act"
    proposals = []
    if mode == "act":
        try:
            proposals = propose(opts["--ledger"], wants, now, threshold)
        except effect_ledger.LedgerUnreadable as exc:
            print(json.dumps({"script": SCRIPT, "error": "ledger unreadable", "line": exc.line_no})); return 2
        except (RuntimeError, OSError) as exc:
            print(json.dumps({"script": SCRIPT, "error": f"ledger: {exc}"})); return 2
    out = {"script": SCRIPT, "heartbeat": iso(now), "mode": mode,
           "stall_threshold_min": threshold, "cadence_min": cadence,
           "rooms": sorted(rooms), "active_sessions": n_active,
           "findings": findings, "proposals": proposals, "notes": notes}
    print(json.dumps(out, indent=1, default=str))
    return 1 if proposals or any(f["severity"] == "failure" for f in findings) else 0


def propose(ledger, wants, now, threshold):
    """At most one proposal per (session-open, action, target) ever — the
    ledger key — recorded as intents."""
    out = []
    with effect_ledger.locked(ledger):
        records = effect_ledger.load(ledger)
        for s, esc, cands in wants:
            done = prior(records, s)
            pairs_done = {(r.get("step"), r.get("call")) for r in done}
            rung = {r.get("call"): r.get("at") for r in done if r.get("step") == "re_ring"}
            for act, t, _ in cands:
                if act == "re_ring" and t in rung and answered_late(rung[t], now, threshold):
                    # the one late re-ring went unanswered past the threshold
                    esc = esc + ["second_unanswered_handoff"]
            if esc:
                cands = [("escalate", HUMAN, ",".join(sorted(set(esc))))]
            for act, target, reason in cands:
                if (act, target) in pairs_done:
                    continue
                task = session_key(s)
                key = effect_ledger.make_key(task, act, target)
                rec = {"kind": "intent", "key": key, "task": task, "step": act, "call": target,
                       "class": "non_retryable_external", "by": SCRIPT, "at": iso(now)}
                effect_ledger.append(ledger, rec)
                records.append(rec)
                pairs_done.add((act, target))
                out.append({"action": act, "target": target, "reason": reason,
                            "room": s["room"], "topic": s["topic"],
                            "open_event_id": s["open_id"],
                            "ledger_key_parts": [task, act, target], "ledger_key": key})
                if act == "escalate":
                    break
    return out


def answered_late(at, now, threshold):
    try:
        return now - parse_ts(at) > timedelta(minutes=threshold)
    except (ValueError, TypeError):
        return True  # an unreadable ring time is treated as long past


def usage(msg):
    print(json.dumps({"script": SCRIPT, "error": msg})); return 2


if __name__ == "__main__":
    sys.exit(main())
