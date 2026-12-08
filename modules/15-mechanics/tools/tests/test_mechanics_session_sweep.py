"""Module 15 — session_sweep.py contract. Red when the script is removed or broken.

One test per false-positive guard (1-10), the exit-code contract, the
effect-ledger key shape and one-action cap, closeout grace, and the
record_gate normalization and rejection cases. Room and agent names
are generic fixtures.
"""
import hashlib, json, os, subprocess, sys, tempfile, unittest
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "session_sweep.py")
NOW = datetime(2026, 1, 10, 12, 0, tzinfo=timezone.utc)


def ts(minutes_ago):
    return (NOW - timedelta(minutes=minutes_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


def run(*argv, now=NOW):
    extra = ["--now", now.strftime("%Y-%m-%dT%H:%M:%SZ")] if now else []
    return subprocess.run([sys.executable, SCRIPT, *argv, *extra],
                          capture_output=True, text=True)


class SessionSweepTest(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.ledger = os.path.join(self.td.name, "ledger.jsonl")
        self.seq = 0

    def ev(self, minutes_ago, sender, body, room="room-a", eid=None):
        self.seq += 1
        return {"room": room, "id": eid or f"ev{self.seq}",
                "ts": ts(minutes_ago), "sender": sender, "body": body}

    def events(self, evs):
        p = os.path.join(self.td.name, "events.json")
        evs = [e if "seq" in e else {**e, "seq": n} for n, e in enumerate(evs, 1)]
        with open(p, "w") as f:
            json.dump({"events": evs}, f)
        return p

    def sweep(self, evs, *argv, ledger=True):
        args = [self.events(evs), *argv]
        if ledger:
            args += ["--ledger", self.ledger]
        r = run(*args)
        self.assertIn(r.returncode, (0, 1), r.stdout + r.stderr)
        return r.returncode, json.loads(r.stdout)

    def checks(self, out):
        return sorted(f["check"] for f in out["findings"])

    def ledger_records(self):
        if not os.path.exists(self.ledger):
            return []
        with open(self.ledger) as f:
            return [json.loads(l) for l in f if l.strip()]

    # ---- basics / exit-code contract ---------------------------------------

    def test_script_present_and_help(self):
        self.assertTrue(os.path.isfile(SCRIPT), "session_sweep.py missing from the module")
        self.assertEqual(run("--help", now=None).returncode, 0)

    def test_exit_codes(self):
        # 0: healthy session (turn owed but young)
        code, out = self.sweep([self.ev(20, "agent-a", "SESSION OPEN | topic: t1 | turns: agent-b")])
        self.assertEqual(code, 0)
        self.assertEqual(out["script"], "session_sweep.py")
        self.assertEqual(out["heartbeat"], "2026-01-10T12:00:00Z")
        self.assertEqual(out["active_sessions"], 1)
        # 1: stalled
        code, out = self.sweep([self.ev(90, "agent-a", "SESSION OPEN | topic: t1 | turns: agent-b")])
        self.assertEqual(code, 1)
        self.assertEqual(self.checks(out), ["stalled"])
        # 2: missing file, bad JSON, contract violations, bad options
        self.assertEqual(run(os.path.join(self.td.name, "nope.json")).returncode, 2)
        bad = os.path.join(self.td.name, "bad.json")
        with open(bad, "w") as f:
            f.write("{not json")
        self.assertEqual(run(bad).returncode, 2)
        e1, e2 = self.ev(10, "a", "x"), self.ev(5, "a", "y")
        e1["seq"] = e2["seq"] = 7
        self.assertEqual(run(self.events([e1, e2])).returncode, 2, "non-monotonic seq")
        e3 = self.ev(5, "a", "y"); e3["ts"] = "2026-01-10T11:00:00"
        self.assertEqual(run(self.events([e3])).returncode, 2, "naive timestamp")
        self.assertEqual(run().returncode, 2)
        ok = self.events([])
        self.assertEqual(run(ok, "--stall-threshold", "x").returncode, 2)
        self.assertEqual(run(ok, "--closeout-grace", "45").returncode, 2)
        with open(self.ledger, "w") as f:
            f.write("garbage\n")
        r = run(self.events([self.ev(90, "agent-a", "SESSION OPEN | topic: t1 | turns: agent-b")]),
                "--ledger", self.ledger)
        self.assertEqual(r.returncode, 2, "unreadable ledger")

    def test_threshold_and_cadence_defaults_and_warnings(self):
        code, out = self.sweep([])
        self.assertEqual((out["stall_threshold_min"], out["cadence_min"]), (45, 15))
        self.assertEqual(out["notes"], [])
        code, out = self.sweep([], "--stall-threshold", "20")
        self.assertEqual(sorted(n["check"] for n in out["notes"]),
                         ["cadence_too_slow", "threshold_below_floor"])
        self.assertEqual(code, 0, "config warnings are notes, not findings")

    def test_report_only_proposes_nothing(self):
        evs = [self.ev(90, "agent-a", "SESSION OPEN | topic: t1 | turns: agent-b")]
        code, out = self.sweep(evs, ledger=False)
        self.assertEqual((code, out["mode"], out["proposals"]), (1, "report-only", []))
        code, out = self.sweep(evs, "--report-only")
        self.assertEqual(out["proposals"], [])
        self.assertEqual(self.ledger_records(), [])

    # ---- false-positive guards ---------------------------------------------

    def test_guard1_symmetric_keyed_exact_match_and_orphan_close(self):
        evs = [self.ev(30, "agent-a", "SESSION OPEN | topic: kit-sweep | turns: agent-b"),
               self.ev(20, "agent-a", "SESSION CLOSED | topic: kit | follow-ons: none"),
               self.ev(10, "agent-b", "TURN | topic: kit-sweep")]
        code, out = self.sweep(evs)
        self.assertEqual(self.checks(out), ["orphan_close"], "a prefix is not a match")
        self.assertEqual(out["active_sessions"], 1)
        evs = [self.ev(30, "agent-a", "SESSION OPEN | topic: kit-sweep"),
               self.ev(10, "agent-a", "SESSION CLOSED | topic: Kit-Sweep | follow-ons: none")]
        code, out = self.sweep(evs)
        self.assertEqual(out["active_sessions"], 0)
        self.assertEqual(code, 0, "closed inside grace, nothing pending yet")

    def test_guard2_duplicate_open_newest_wins_with_differing_terms(self):
        evs = [self.ev(30, "agent-a", "SESSION OPEN | topic: t1 | turns: agent-b | cap: 4", eid="o1"),
               self.ev(20, "agent-a", "SESSION OPEN | topic: t1 | turns: agent-c | cap: 4", eid="o2")]
        code, out = self.sweep(evs)
        dup = [f for f in out["findings"] if f["check"] == "duplicate_open"][0]
        self.assertEqual(dup["open_event_id"], "o2")
        self.assertEqual(dup["superseded_open_id"], "o1")
        self.assertEqual(dup["differing_terms"], {"turns": ["agent-b", "agent-c"]})
        self.assertEqual(dup["severity"], "failure")
        same = [self.ev(30, "agent-a", "SESSION OPEN | topic: t2 | opened: 2026-01-01T00:00:00Z"),
                self.ev(20, "agent-a", "SESSION OPEN | topic: t2 | opened: 2026-01-02T00:00:00Z")]
        code, out = self.sweep(same)
        self.assertEqual(code, 0, "identical terms (declared opened: aside) is a warning only")

    def test_guard3_server_timestamps_not_declared_opened(self):
        evs = [self.ev(10, "agent-a",
                       "SESSION OPEN | topic: t1 | expires: 1h | opened: 2025-01-01T00:00:00Z")]
        code, out = self.sweep(evs)
        self.assertEqual((code, out["findings"]), (0, []))
        evs = [self.ev(90, "agent-a",
                       f"SESSION OPEN | topic: t2 | expires: 1h | opened: {ts(0)}")]
        code, out = self.sweep(evs)
        self.assertEqual(self.checks(out), ["expired_unclosed"])

    def test_guard4_handoffs_resolve_in_swept_room_only(self):
        evs = [self.ev(90, "agent-a", "SESSION OPEN | topic: t1 | turns: agent-b", room="room-a"),
               self.ev(5, "agent-b", "TURN | topic: t1", room="room-b")]
        code, out = self.sweep(evs, "--room", "room-a")
        self.assertEqual(self.checks(out), ["stalled"], "a post in another room does not answer")
        p = out["proposals"][0]
        self.assertEqual((p["action"], p["target"], p["room"]), ("re_ring", "agent-b", "room-a"))

    def test_guard5_no_close_while_turn_owed_one_late_rering_first(self):
        evs = [self.ev(130, "agent-a", "SESSION OPEN | topic: t1 | turns: agent-b, agent-c | expires: 1h"),
               self.ev(100, "agent-b", "TURN | topic: t1")]
        code, out = self.sweep(evs, "--stall-threshold", "240", "--cadence", "60")
        self.assertEqual(self.checks(out), ["expired_unclosed"])
        self.assertEqual([(p["action"], p["target"]) for p in out["proposals"]],
                         [("re_ring", "agent-c")])
        # nothing owed any more: now the close is proposed, to the owner
        evs.append(self.ev(50, "agent-c", "TURN | topic: t1"))
        os.remove(self.ledger)
        code, out = self.sweep(evs)
        self.assertEqual([(p["action"], p["target"]) for p in out["proposals"]],
                         [("close", "agent-a")])

    def test_guard6_paused_sessions_are_not_swept_until_resumed_or_lapsed(self):
        evs = [self.ev(200, "agent-a", "SESSION OPEN | topic: t1 | turns: agent-b"),
               self.ev(190, "agent-a", "SESSION PAUSED | topic: t1")]
        code, out = self.sweep(evs)
        self.assertEqual((code, out["findings"]), (0, []))
        lapsed = [self.ev(200, "agent-a", "SESSION OPEN | topic: t2 | turns: agent-b"),
                  self.ev(190, "agent-a", "SESSION PAUSED | topic: t2 | until: 3h")]
        code, out = self.sweep(lapsed)
        self.assertEqual(code, 0, "until: lapsed 10m ago; quiet counts from the lapse")
        lapsed[1]["body"] = "SESSION PAUSED | topic: t2 | until: 2h"
        code, out = self.sweep(lapsed)
        self.assertEqual(self.checks(out), ["stalled"], "lapsed 70m ago, no resume needed")
        resumed = [self.ev(200, "agent-a", "SESSION OPEN | topic: t3 | turns: agent-b"),
                   self.ev(190, "agent-a", "SESSION PAUSED | topic: t3"),
                   self.ev(100, "agent-a", "SESSION RESUMED | topic: t3")]
        code, out = self.sweep(resumed)
        self.assertEqual(self.checks(out), ["stalled"])
        other = [self.ev(200, "agent-a", "SESSION OPEN | topic: t4 | turns: agent-b"),
                 self.ev(190, "agent-a", "SESSION PAUSED | topic: t5")]
        code, out = self.sweep(other)
        self.assertEqual(self.checks(out), ["stalled"], "a pause is topic-scoped")

    def test_guard7_concurrent_sessions_in_one_room_do_not_displace(self):
        evs = [self.ev(100, "agent-a", "SESSION OPEN | topic: t1 | turns: agent-b"),
               self.ev(90, "agent-c", "SESSION OPEN | topic: t2 | turns: agent-d"),
               self.ev(5, "agent-d", "TURN | topic: t2")]
        code, out = self.sweep(evs)
        self.assertEqual(out["active_sessions"], 2)
        self.assertEqual([(f["check"], f["topic"]) for f in out["findings"]], [("stalled", "t1")])
        evs.append(self.ev(1, "agent-a", "SESSION CLOSED | topic: t1 | reason: superseded | follow-ons: none"))
        code, out = self.sweep(evs)
        self.assertEqual((code, out["active_sessions"]), (0, 1))

    def test_guard8_line0_only_slug_normalization_and_legacy_close(self):
        evs = [self.ev(30, "agent-a", "SESSION OPEN | topic: `Kit_Sweep`"),
               self.ev(20, "agent-b", "quoting the opener:\nSESSION CLOSED | topic: kit-sweep")]
        code, out = self.sweep(evs)
        self.assertEqual(out["active_sessions"], 1, "a mid-body marker does not close")
        self.assertEqual([n["check"] for n in out["notes"]], ["embedded_marker_ignored"])
        evs.append(self.ev(10, "agent-a", "SESSION CLOSED kit-sweep"))
        code, out = self.sweep(evs)
        self.assertEqual(out["active_sessions"], 0)
        legacy = [f for f in out["findings"] if f["check"] == "legacy_closed_form"][0]
        self.assertEqual((legacy["severity"], legacy["normalized"]),
                         ("warning", "SESSION CLOSED | topic: kit-sweep"))
        self.assertEqual(code, 0)

    def test_guard9_fanout_owed_set_then_coordinator_owes_aggregate(self):
        evs = [self.ev(120, "agent-a", "SESSION OPEN | topic: t1"),
               self.ev(110, "agent-a", "FANOUT | topic: t1 | to: agent-b, agent-c | deadline: 3h"),
               self.ev(100, "agent-b", "TURN | topic: t1")]
        code, out = self.sweep(evs)
        self.assertEqual([f["turn_owed_by"] for f in out["findings"]], ["agent-c"])
        late = [self.ev(300, "agent-a", "SESSION OPEN | topic: t2"),
                self.ev(290, "agent-a", "FANOUT | topic: t2 | to: agent-b, agent-c | deadline: 3h"),
                self.ev(280, "agent-b", "TURN | topic: t2")]
        code, out = self.sweep(late)
        self.assertEqual([f["turn_owed_by"] for f in out["findings"]], ["agent-a"],
                         "deadline passed 1h ago: the coordinator owes the aggregate")
        late.append(self.ev(5, "agent-a", "AGGREGATE | topic: t2"))
        code, out = self.sweep(late)
        self.assertEqual((code, out["findings"]), (0, []))

    def test_guard10_record_gate_normalization_and_rejection(self):
        sys.path.insert(0, os.path.join(HERE, ".."))
        import session_sweep as ss
        n = ss.normalize_record_path
        self.assertEqual(n("knowledge platforms/REC.md @ a31e602 (council record)", "knowledge"),
                         ("platforms/REC.md", None))
        self.assertEqual(n("`knowledge/platforms/REC.md` @ `a31e602`", "knowledge"),
                         ("platforms/REC.md", None))
        self.assertEqual(n("knowledge:docs/x.md (draft) (v2)", "knowledge"), ("docs/x.md", None))
        self.assertEqual(n("docs/x.md", "knowledge"), ("docs/x.md", None))
        self.assertEqual(n("/etc/passwd", "knowledge"), (None, "absolute path"))
        self.assertEqual(n("docs/../../secret", "knowledge"), (None, "parent traversal"))
        self.assertEqual(ss.record_gate(None, "docs/x.md", "t1", NOW)["state"], "not_configured")
        self.assertEqual(ss.record_gate(self.td.name, "docs/x.md", "t1", NOW)["state"],
                         "not_configured", "a folder that is not a git repo")
        self.assertEqual(ss.record_gate(None, None, "t1", NOW)["state"], "none")

    def test_record_gate_green_on_post_open_commit_naming_topic(self):
        repo = os.path.join(self.td.name, "knowledge")
        os.makedirs(os.path.join(repo, "docs"))
        git = lambda *a, **env: subprocess.run(
            ["git", "-C", repo, *a], check=True, capture_output=True,
            env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                 "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid", **env})
        git("init", "-q")
        with open(os.path.join(repo, "docs", "rec.md"), "w") as f:
            f.write("x\n")
        git("add", "-A")
        when = (datetime.now(timezone.utc) - timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
        git("commit", "-q", "-m", "record for other-topic", GIT_COMMITTER_DATE=when, GIT_AUTHOR_DATE=when)
        sys.path.insert(0, os.path.join(HERE, ".."))
        import session_sweep as ss
        opened = datetime.now(timezone.utc) - timedelta(hours=1)
        self.assertEqual(ss.record_gate(repo, "knowledge/docs/rec.md", "t1", opened)["state"], "pending")
        with open(os.path.join(repo, "docs", "rec.md"), "a") as f:
            f.write("y\n")
        git("commit", "-q", "-am", "Record: t1 converged", GIT_COMMITTER_DATE=when, GIT_AUTHOR_DATE=when)
        g = ss.record_gate(repo, "knowledge docs/rec.md @ abc1234 (record)", "t1", opened)
        self.assertEqual((g["state"], g["path"]), ("green", "docs/rec.md"))
        late = datetime.now(timezone.utc)
        self.assertEqual(ss.record_gate(repo, "docs/rec.md", "t1", late)["state"], "pending",
                         "a commit before the open does not count")
        self.assertEqual(ss.record_gate(repo, "../rec.md", "t1", opened)["state"], "rejected")

    # ---- closeout ----------------------------------------------------------

    def closed_session(self, close_ago, extra=()):
        return [self.ev(close_ago + 60, "agent-a", "SESSION OPEN | topic: t1"),
                self.ev(close_ago, "agent-b", "SESSION CLOSED | topic: t1 | follow-ons: none", eid="c1"),
                *extra]

    def test_closeout_grace(self):
        code, out = self.sweep(self.closed_session(10))
        self.assertEqual((code, out["findings"]), (0, []), "inside the 20m default grace")
        code, out = self.sweep(self.closed_session(25))
        self.assertEqual(self.checks(out), ["closeout_pending"])
        self.assertEqual([(p["action"], p["target"]) for p in out["proposals"]],
                         [("closeout_nudge", "agent-b")])
        code, out = self.sweep(self.closed_session(25), "--closeout-grace", "30")
        self.assertEqual(out["findings"], [], "grace is configurable within 15-30m")

    def test_closeout_receipt_clears(self):
        rcpt = self.ev(5, "agent-b", "SESSION CLOSEOUT | topic: t1 | close: c1 | dispatched: none")
        code, out = self.sweep(self.closed_session(60, [rcpt]))
        self.assertEqual((code, out["findings"]), (0, []))

    def test_closeout_free_text_close_label_clears(self):
        rcpt = self.ev(5, "agent-b",
                       "SESSION CLOSEOUT | topic: t1 | close: sign-off (agent-c, standalone) | dispatched: none")
        code, out = self.sweep(self.closed_session(60, [rcpt]))
        self.assertEqual((code, out["findings"]), (0, []), "close: is a label, not an event id")
        early = [self.ev(130, "agent-b", "SESSION CLOSEOUT | topic: t1 | dispatched: none"),
                 *self.closed_session(60)]
        code, out = self.sweep(early)
        self.assertEqual(self.checks(out), ["closeout_pending"],
                         "a receipt posted before the CLOSED does not answer it")

    def test_closeout_waits_on_record_gate_when_wired(self):
        repo = os.path.join(self.td.name, "knowledge")
        os.makedirs(repo)
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
               "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
        subprocess.run(["git", "-C", repo, "init", "-q"], check=True)
        subprocess.run(["git", "-C", repo, "commit", "-q", "--allow-empty", "-m", "init"],
                       check=True, env=env)
        evs = [self.ev(120, "agent-a", "SESSION OPEN | topic: t1 | record: docs/rec.md"),
               self.ev(60, "agent-b", "SESSION CLOSED | topic: t1 | follow-ons: none", eid="c1"),
               self.ev(50, "agent-b", "SESSION CLOSEOUT | topic: t1 | close: c1 | dispatched: none")]
        code, out = self.sweep(evs, "--repo", repo)
        f = out["findings"][0]
        self.assertEqual((f["check"], f["record_gate"]["state"]), ("closeout_pending", "pending"))
        code, out = self.sweep(evs)
        self.assertEqual(code, 0, "not_configured does not hold a closeout open")

    # ---- act ladder / effect ledger ----------------------------------------

    def test_ledger_key_shape_and_one_action_cap(self):
        evs = [self.ev(90, "agent-a", "SESSION OPEN | topic: t1 | turns: agent-b", eid="o1")]
        code, out = self.sweep(evs)
        p = out["proposals"][0]
        parts = ["room-a:t1:o1", "re_ring", "agent-b"]
        self.assertEqual(p["ledger_key_parts"], parts)
        self.assertEqual(p["ledger_key"], hashlib.sha256(json.dumps(parts).encode()).hexdigest())
        recs = self.ledger_records()
        self.assertEqual([(r["kind"], r["task"], r["step"], r["call"]) for r in recs],
                         [("intent", "room-a:t1:o1", "re_ring", "agent-b")])
        # second sweep: still stalled, still a finding, no second action
        code, out = self.sweep(evs)
        self.assertEqual((code, self.checks(out), out["proposals"]), (1, ["stalled"], []))
        self.assertEqual(len(self.ledger_records()), 1)
        # a reopened topic is a new session-open: a fresh key
        evs += [self.ev(85, "agent-a", "SESSION CLOSED | topic: t1 | reason: superseded | follow-ons: none"),
                self.ev(84, "agent-a", "SESSION CLOSEOUT | topic: t1 | dispatched: none"),
                self.ev(80, "agent-a", "SESSION OPEN | topic: t1 | turns: agent-b", eid="o2")]
        code, out = self.sweep(evs)
        self.assertEqual([p["ledger_key_parts"][0] for p in out["proposals"]], ["room-a:t1:o2"])

    def test_effect_ledger_reads_the_sweeps_records(self):
        evs = [self.ev(90, "agent-a", "SESSION OPEN | topic: t1 | turns: agent-b", eid="o1")]
        code, out = self.sweep(evs)
        key = out["proposals"][0]["ledger_key"]
        el = os.path.join(HERE, "..", "effect_ledger.py")
        r = subprocess.run([sys.executable, el, "check", "--ledger", self.ledger, "--key", key],
                           capture_output=True, text=True)
        self.assertEqual((r.returncode, json.loads(r.stdout)["state"]), (3, "open"))
        r = subprocess.run([sys.executable, el, "outcome", "--ledger", self.ledger, "--key", key,
                            "--result", "done"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)

    def test_escalation_second_unanswered_handoff(self):
        evs = [self.ev(50, "agent-a", "SESSION OPEN | topic: t1 | turns: agent-b", eid="o1")]
        self.sweep(evs)  # re-ring recorded at NOW
        r = run(self.events(evs), "--ledger", self.ledger,
                now=NOW + timedelta(minutes=50))
        out = json.loads(r.stdout)
        self.assertEqual([(p["action"], p["target"], p["reason"]) for p in out["proposals"]],
                         [("escalate", "human-review", "second_unanswered_handoff")])
        r = run(self.events(evs), "--ledger", self.ledger, now=NOW + timedelta(minutes=70))
        self.assertEqual(json.loads(r.stdout)["proposals"], [], "one escalation per session-open")

    def test_escalation_stuck_over_two_hours_and_gate_refusal(self):
        code, out = self.sweep([self.ev(150, "agent-a", "SESSION OPEN | topic: t1 | turns: agent-b")])
        self.assertEqual([(p["action"], p["reason"]) for p in out["proposals"]],
                         [("escalate", "stuck_over_2h")])
        os.remove(self.ledger)
        evs = [self.ev(60, "agent-a", "SESSION OPEN | topic: t2 | turns: agent-b"),
               self.ev(55, "agent-b", "GATE REFUSED | topic: t2 | gate: autonomy")]
        code, out = self.sweep(evs)
        self.assertIn("gate_refused", self.checks(out))
        self.assertEqual([(p["action"], p["target"]) for p in out["proposals"]],
                         [("escalate", "human-review")], "never re-ring into a refused gate")

    def test_rering_post_is_not_a_turn(self):
        evs = [self.ev(90, "agent-a", "SESSION OPEN | topic: t1 | turns: agent-b | cap: 1"),
               self.ev(30, "agent-a", "RE-RING | topic: t1 | to: agent-b")]
        code, out = self.sweep(evs)
        self.assertEqual(self.checks(out), ["stalled"])
        self.assertEqual(out["findings"][0]["quiet_min"], 90.0)

    def test_cap_reached_proposes_close(self):
        evs = [self.ev(60, "agent-a", "SESSION OPEN | topic: t1 | turns: agent-b, agent-c | cap: 1"),
               self.ev(50, "agent-b", "TURN | topic: t1")]
        code, out = self.sweep(evs)
        self.assertEqual(self.checks(out), ["cap_reached"])
        self.assertEqual([(p["action"], p["target"]) for p in out["proposals"]], [("close", "agent-a")])

    # ---- review round 2 regressions ----------------------------------------

    def test_b1_no_rota_never_proposes_close(self):
        evs = [self.ev(90, "agent-a", "SESSION OPEN | topic: t1 | expires: 1h")]
        code, out = self.sweep(evs)
        f = out["findings"][0]
        self.assertEqual((f["check"], f["turn_owed_by"]), ("expired_unclosed", "unknown"))
        self.assertNotIn("close", [p["action"] for p in out["proposals"]])
        self.assertEqual(code, 1)
        self.assertEqual(out["proposals"], [], "reported only until stuck")
        # still never a close, even long after expiry: escalation instead
        evs = [self.ev(300, "agent-a", "SESSION OPEN | topic: t1 | expires: 1h")]
        code, out = self.sweep(evs)
        self.assertEqual([p["action"] for p in out["proposals"]], ["escalate"])

    def test_b2_unparsed_terms_emit_term_unparsed(self):
        evs = [self.ev(30, "agent-a",
                       "SESSION OPEN | topic: t1 | expires: 2026-12-08 08:45 PT | cap: 8 turns / 90 min")]
        code, out = self.sweep(evs)
        bad = sorted((f["field"], f["value"], f["severity"]) for f in out["findings"]
                     if f["check"] == "term_unparsed")
        self.assertEqual(bad, [("cap", "8 turns / 90 min", "warning"),
                               ("expires", "2026-12-08 08:45 PT", "warning")])
        self.assertEqual(code, 0, "a warning, not a failure")
        evs = [self.ev(30, "agent-a", "SESSION OPEN | topic: t2"),
               self.ev(20, "agent-a", "FANOUT | topic: t2 | to: agent-b | deadline: soon"),
               self.ev(10, "agent-a", "SESSION PAUSED | topic: t2 | until: later")]
        code, out = self.sweep(evs)
        self.assertEqual(sorted(f["field"] for f in out["findings"] if f["check"] == "term_unparsed"),
                         ["deadline", "until"])

    def test_l1_at_prefixed_sender_matches_rota(self):
        evs = [self.ev(90, "@agent-a", "SESSION OPEN | topic: t1 | turns: agent-b"),
               self.ev(5, "@agent-b", "TURN | topic: t1")]
        code, out = self.sweep(evs)
        self.assertEqual((code, out["findings"]), (0, []), "@agent-b answers the rota's agent-b")
        evs = [self.ev(90, "@agent-a", "SESSION OPEN | topic: t2 | turns: @agent-b | cap: 1"),
               self.ev(80, " agent-b", "TURN | topic: t2")]
        code, out = self.sweep(evs)
        self.assertEqual([(p["action"], p["target"]) for p in out["proposals"]],
                         [("close", "agent-a")], "owner from a normalized sender")

    def test_l2_stuck_clock_counts_from_expiry(self):
        # rota finished 3h ago; expired 1 minute ago: close, not escalate
        evs = [self.ev(240, "agent-a", "SESSION OPEN | topic: t1 | turns: agent-b | expires: 239m"),
               self.ev(180, "agent-b", "TURN | topic: t1")]
        code, out = self.sweep(evs)
        self.assertEqual([(p["action"], p["reason"]) for p in out["proposals"]],
                         [("close", "expired_unclosed")])
        os.remove(self.ledger)
        evs[0]["body"] = "SESSION OPEN | topic: t1 | turns: agent-b | expires: 1h"
        code, out = self.sweep(evs)
        self.assertEqual([(p["action"], p["reason"]) for p in out["proposals"]],
                         [("escalate", "stuck_over_2h")], "expired 3h ago is stuck")

    def test_l3_cap_keyed_by_action_and_target(self):
        evs = [self.ev(300, "agent-a", "SESSION OPEN | topic: t1 | turns: agent-b | cap: 1", eid="o1"),
               self.ev(290, "agent-b", "TURN | topic: t1")]
        code, out = self.sweep(evs)
        self.assertEqual([(p["action"], p["target"]) for p in out["proposals"]],
                         [("escalate", "human-review")])
        # a close to agent-a was proposed earlier and taken; the closeout
        # nudge to the same agent is a different action and is not capped
        os.remove(self.ledger)
        evs = [self.ev(120, "agent-a", "SESSION OPEN | topic: t1 | cap: 1", eid="o1"),
               self.ev(110, "agent-b", "TURN | topic: t1")]
        code, out = self.sweep(evs)
        self.assertEqual([(p["action"], p["target"]) for p in out["proposals"]], [("close", "agent-a")])
        evs.append(self.ev(60, "agent-a", "SESSION CLOSED | topic: t1 | follow-ons: none"))
        code, out = self.sweep(evs)
        self.assertEqual([(p["action"], p["target"]) for p in out["proposals"]],
                         [("closeout_nudge", "agent-a")])
        code, out = self.sweep(evs)
        self.assertEqual(out["proposals"], [], "the same (action, target) is still capped")

    def test_l4_fanout_peer_clock_from_fanout_marker(self):
        evs = [self.ev(100, "agent-a", "SESSION OPEN | topic: t1"),
               self.ev(90, "agent-a", "FANOUT | topic: t1 | to: agent-b, agent-c | deadline: 4h"),
               self.ev(5, "agent-b", "TURN | topic: t1")]
        code, out = self.sweep(evs)
        f = [f for f in out["findings"] if f["check"] == "stalled"]
        self.assertEqual([(x["turn_owed_by"], x["quiet_min"]) for x in f], [("agent-c", 90.0)],
                         "agent-b's post does not hide agent-c's silence")
        resumed = [self.ev(100, "agent-a", "SESSION OPEN | topic: t2"),
                   self.ev(90, "agent-a", "FANOUT | topic: t2 | to: agent-b | deadline: 4h"),
                   self.ev(85, "agent-a", "SESSION PAUSED | topic: t2"),
                   self.ev(20, "agent-a", "SESSION RESUMED | topic: t2")]
        code, out = self.sweep(resumed)
        self.assertEqual(code, 0, "the peer clock is clamped by the resume")

    def test_l4_fanout_no_deadline_coordinator_owes_aggregate(self):
        evs = [self.ev(120, "agent-a", "SESSION OPEN | topic: t1"),
               self.ev(110, "agent-a", "FANOUT | topic: t1 | to: agent-b, agent-c"),
               self.ev(100, "agent-b", "TURN | topic: t1"),
               self.ev(90, "agent-c", "TURN | topic: t1")]
        code, out = self.sweep(evs)
        self.assertEqual([(f["check"], f["turn_owed_by"], f["quiet_min"]) for f in out["findings"]],
                         [("stalled", "agent-a", 90.0)])
        evs.append(self.ev(5, "agent-a", "AGGREGATE | topic: t1"))
        code, out = self.sweep(evs)
        self.assertEqual((code, out["findings"]), (0, []))


if __name__ == "__main__":
    unittest.main()
