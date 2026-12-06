"""Digest, ledger, save, routine, audit, and the CLI end to end on
recorded synthetic responses. No network."""
import contextlib
import io
import json
import os
import socket
import stat
import sys
import tempfile
import unittest
from unittest import mock

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODULE = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import research as r  # noqa: E402

GOOD = ("Relevant because: consensus statement on a must-not-miss "
        "fixture topic.")


def setUpModule():
    global _net
    _net = mock.patch.object(socket.socket, "connect",
                             side_effect=AssertionError("network in a test"))
    _net.start()


def tearDownModule():
    _net.stop()


def a_run(now="2026-12-05T08:00", trigger="scheduled", down=(), **kw):
    c = r.load_sources(r.STARTER)
    c.update(kw)
    tr = r.FixtureTransport(c, down=down)
    return r.fetch(c, r.run_time(now, "UTC"), tr, sleep=lambda s: 0,
                   trigger=trigger)


class Base(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.td = self._td.name
        self.digests = os.path.join(self.td, "digests")
        self.ledger = os.path.join(self.td, "seen-pmids.json")

    def tearDown(self):
        self._td.cleanup()

    def render(self, run, why=None):
        before = r.load_ledger(self.ledger)["pmids"]
        path, chat, f = r.render(run, self.digests, self.ledger, why)
        with open(path, encoding="utf-8") as fh:
            md = fh.read()
        return path, md, chat, f, before


class DigestTest(Base):
    def test_header_and_list(self):
        path, md, chat, _, before = self.render(
            a_run(down=["fixture-journal-c"], per_query_cap=5))
        self.assertEqual(os.path.basename(path), "digest-2026-W49.md")
        self.assertIn("# Research digest 2026-W49", md)
        self.assertIn(f"> {r.disclaimer()}", md)
        self.assertIn("- Window: Entrez date 2026-11-28 to 2026-12-04 "
                      "inclusive, UTC", md)
        self.assertIn("- Sources: 4 OK, 1 skipped", md)
        self.assertIn("  - skipped: fixture-journal-c (FIXTURE Journal C): "
                      "TimeoutError", md)
        self.assertIn("  - truncated: fixture-query-alpha: truncated: 2 more",
                      md)
        self.assertIn("https://pubmed.ncbi.nlm.nih.gov/?term=", md)
        self.assertIn("- Items: 11 listed; 0 already in earlier digests", md)
        self.assertIn("1. **fixture topic alpha: a FIXTURE consensus "
                      "statement**", md)
        self.assertIn("PMID 990000001 https://pubmed.ncbi.nlm.nih.gov/"
                      "990000001/", md)
        self.assertEqual(r.audit(json.loads(json.dumps(
            a_run(down=["fixture-journal-c"], per_query_cap=5))), md,
            before), [])

    def test_disclaimer_file_is_the_digest_disclaimer(self):
        with open(os.path.join(MODULE, "templates", "disclaimer.md"),
                  encoding="utf-8") as fh:
            self.assertEqual(r.disclaimer(), fh.read().strip())
        for p in ("educational briefing only", "not medical advice",
                  "not clinical decision support"):
            self.assertIn(p, r.disclaimer().casefold())

    def test_sidecar_breakdown_and_kinds(self):
        run = a_run()
        path, md, _, _, _ = self.render(run, {"lines": [
            {"pmid": "990000001", "line": GOOD}]})
        side = r.load_json(path[:-3] + ".scores.json")
        self.assertEqual([x["rank"] for x in side["items"]],
                         list(range(1, 15)))
        first = side["items"][0]
        self.assertEqual(first["breakdown"]["total"], 10)
        self.assertEqual(first["why"]["kind"], "generated")
        kinds = {x["why"]["kind"] for x in side["items"]}
        self.assertEqual(kinds, {"generated", "no_abstract", "metadata"})
        self.assertIn(f"   {r.WHY_PREFIX}{GOOD}", md)

    def test_chat_message_top_five(self):
        path, _, chat, _, _ = self.render(a_run())
        lines = chat.splitlines()
        self.assertTrue(lines[0].startswith("Research digest 2026-W49: 14 "
                                            "new items"))
        self.assertIn("not medical advice", lines[0])
        self.assertEqual(len(lines), 1 + 5 + 1)
        self.assertTrue(lines[1].startswith("1. fixture topic alpha: a "
                                            "FIXTURE consensus statement"))
        self.assertEqual(lines[-1], f"Full digest: {path}")

    def test_files_private(self):
        path, _, _, _, _ = self.render(a_run())
        for p in (path, path[:-3] + ".scores.json", self.ledger):
            self.assertEqual(stat.S_IMODE(os.stat(p).st_mode), 0o600, p)


class LedgerTest(Base):
    def test_written_only_after_the_digest(self):
        real = r.write_atomic

        def failing(path, text):
            if path.endswith(".md"):
                raise OSError("FIXTURE disk full")
            return real(path, text)
        with mock.patch.object(r, "write_atomic", failing):
            with self.assertRaises(OSError):
                r.render(a_run(), self.digests, self.ledger)
        self.assertFalse(os.path.exists(self.ledger))

    def test_all_failed_records_nothing(self):
        run = a_run()
        for s in run["sources"]:
            s["status"] = "skipped"
        with self.assertRaises(r.Refused) as cm:
            r.render(run, self.digests, self.ledger)
        self.assertEqual(cm.exception.code, "DIGEST_ALL_SOURCES_FAILED")
        self.assertFalse(os.path.exists(self.ledger))
        self.assertFalse(os.path.exists(self.digests))

    def test_manual_run_in_a_digested_week(self):
        self.render(a_run(down=["fixture-journal-c"]))
        path, md, chat, _, before = self.render(
            a_run(now="2026-12-06T09:00", trigger="manual"))
        self.assertEqual(os.path.basename(path),
                         "digest-2026-W49-manual-2.md")
        self.assertIn("- Run: manual, 2026-12-06T09:00+00:00 (week 2026-W49 "
                      "already has digest-2026-W49.md", md)
        self.assertIn("- Items: 2 listed; 12 already in earlier digests", md)
        listed = [p for p, _ in r._item_blocks(md)]
        self.assertEqual(sorted(listed), ["990000005", "990000006"])
        led = r.load_ledger(self.ledger)
        self.assertEqual(led["last_digest"]["file"],
                         "digest-2026-W49-manual-2.md")
        self.assertEqual(led["last_digest"]["trigger"], "manual")
        # A third run the same week: nothing new, still labelled.
        path, md, _, _, _ = self.render(
            a_run(now="2026-12-06T10:00", trigger="manual"))
        self.assertEqual(os.path.basename(path),
                         "digest-2026-W49-manual-3.md")
        self.assertIn("Nothing new in this window.", md)

    def test_scheduled_repeat_in_week_named_apart(self):
        self.render(a_run())
        path, _, _, _, _ = self.render(a_run(now="2026-12-06T08:00"))
        self.assertEqual(os.path.basename(path), "digest-2026-W49-run-2.md")

    def test_prune_at_ninety_days(self):
        led = r.empty_ledger()
        led["pmids"]["1"] = {"first_listed": "2026-09-05", "digest": "old"}
        led["pmids"]["2"] = {"first_listed": "2026-09-06", "digest": "old"}
        r.save_json(self.ledger, led)
        self.render(a_run())
        pm = r.load_ledger(self.ledger)["pmids"]
        self.assertNotIn("1", pm)
        self.assertIn("2", pm)
        self.assertEqual(pm["990000001"], {"first_listed": "2026-12-05",
                                           "digest": "digest-2026-W49.md"})

    def test_unreadable_ledger_refused(self):
        with open(self.ledger, "w") as fh:
            json.dump({"version": 9}, fh)
        with self.assertRaises(r.Refused) as cm:
            r.render(a_run(), self.digests, self.ledger)
        self.assertEqual(cm.exception.code, "LEDGER_UNREADABLE")


class AuditTest(Base):
    def setUp(self):
        super().setUp()
        self.run = a_run(down=["fixture-journal-c"], per_query_cap=5)
        _, self.md, _, _, self.before = self.render(self.run, {"lines": [
            {"pmid": "990000001", "line": GOOD}]})

    def codes(self, md, run=None, before=None):
        return r.codes(r.audit(run or self.run, md,
                               self.before if before is None else before))

    def test_clean(self):
        self.assertEqual(self.codes(self.md), [])

    def test_each_tamper_caught(self):
        md = self.md
        self.assertIn("SOURCE_DOWN_SWALLOWED", self.codes(
            md.replace("- Sources: 4 OK, 1 skipped", "- Sources: 5 OK, 0 "
                       "skipped")))
        self.assertIn("TRUNCATION_HIDDEN", self.codes(
            md.replace("truncated: 2 more", "truncated: 0 more")))
        self.assertIn("DEDUP_MISS", self.codes(md, before={"990000004": {}}))
        lines = md.splitlines()
        i = next(n for n, ln in enumerate(lines) if ln.startswith("2. "))
        dropped = "\n".join(lines[:i] + lines[i + 3:])
        self.assertIn("ITEM_DROPPED", self.codes(dropped))
        self.assertIn("WHY_DIRECTIVE", self.codes(md.replace(
            GOOD, "Clinicians should prescribe fixture agent beta.")))
        self.assertIn("WHY_NO_ABSTRACT", self.codes(md.replace(
            r.FALLBACK_NO_ABSTRACT, "Relevant because: FIXTURE letter.")))
        run = json.loads(json.dumps(self.run))
        run["requests"].append("https://fulltext.example/x")
        self.assertIn("FETCH_NOT_ALLOWED", self.codes(self.md, run=run))
        run["requests"].append(r.efetch_url(["1"], "SECRETKEY"))
        self.assertIn("CREDENTIAL_LOGGED", self.codes(self.md, run=run))

    def test_generated_line_past_top_n(self):
        run = json.loads(json.dumps(self.run))
        run["config"]["why_top_n"] = 0
        self.assertIn("WHY_OUT_OF_SCOPE", self.codes(self.md, run=run))


class SaveTest(Base):
    def test_save(self):
        self.render(a_run())
        saved = os.path.join(self.td, "saved.json")
        today = __import__("datetime").date(2026, 12, 6)
        self.assertTrue(r.save_item(saved, self.digests, "990000004",
                                    "FIXTURE note", today))
        self.assertFalse(r.save_item(saved, self.digests, "990000004"))
        doc = r.load_json(saved)
        self.assertEqual(doc["saved"], [{
            "pmid": "990000004",
            "title": "FIXTURE randomized comparison in fixture topic beta",
            "url": "https://pubmed.ncbi.nlm.nih.gov/990000004/",
            "saved_date": "2026-12-06", "note": "FIXTURE note"}])
        self.assertEqual(stat.S_IMODE(os.stat(saved).st_mode), 0o600)
        r.save_item(saved, self.digests, "990000001", today=today)
        self.assertNotIn("note", r.load_json(saved)["saved"][1])

    def test_save_refusals(self):
        self.render(a_run())
        saved = os.path.join(self.td, "saved.json")
        for pmid, note, code in (("99x", None, "SAVE_BAD_PMID"),
                                 ("123", None, "SAVE_UNKNOWN_PMID"),
                                 ("990000001", "x" * 501, "SAVE_BAD_NOTE")):
            with self.subTest(code=code):
                with self.assertRaises(r.Refused) as cm:
                    r.save_item(saved, self.digests, pmid, note)
                self.assertEqual(cm.exception.code, code)


class RoutineTest(unittest.TestCase):
    def test_created_paused_with_run_now(self):
        spec = r.routine_spec("mon", "07:30", "America/New_York")
        self.assertEqual(spec["state"], "paused")
        self.assertEqual(spec["schedule"], {"every": "week", "day": "mon",
                                            "time": "07:30",
                                            "timezone": "America/New_York"})
        self.assertTrue(spec["run_now"]["same_routine"])
        self.assertEqual(spec["run_now"]["trigger"], "manual")
        self.assertIn("no catch-up", spec["away"])

    def test_bad_arguments(self):
        for args, code in ((("monday", "07:30", "UTC"), "ROUTINE_BAD_DAY"),
                           (("mon", "7:30", "UTC"), "ROUTINE_BAD_TIME"),
                           (("mon", "24:00", "UTC"), "ROUTINE_BAD_TIME"),
                           (("mon", "07:30", "Nowhere/X"), "ROUTINE_BAD_TZ")):
            with self.subTest(args=args):
                with self.assertRaises(r.Refused) as cm:
                    r.routine_spec(*args)
                self.assertEqual(cm.exception.code, code)

    def test_template_says_paused(self):
        with open(os.path.join(MODULE, "templates",
                               "research-routine.template.md"),
                  encoding="utf-8") as fh:
            t = fh.read()
        self.assertIn("**paused**", t)
        self.assertIn("Run now", t)
        self.assertIn("no catch-up", t)


class StateDirTest(unittest.TestCase):
    def test_repo_refused(self):
        for p in (MODULE, os.path.join(MODULE, "state"),
                  os.path.dirname(os.path.dirname(MODULE))):
            with self.subTest(p=p):
                with self.assertRaises(r.Refused) as cm:
                    r.check_state_dir(p)
                self.assertEqual(cm.exception.code, "RESEARCH_STATE_IN_REPO")
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(r.check_state_dir(td), os.path.abspath(td))

    def test_non_git_install_refused(self):
        # No .git above the module: the install tree above the module
        # is the boundary — root and root/docs refused.
        with tempfile.TemporaryDirectory() as td:
            mod = os.path.join(td, "medical", "derm-research")
            os.makedirs(mod)
            for p in (os.path.join(td, "state"),
                      os.path.join(td, "docs", "state")):
                with self.subTest(p=p):
                    with self.assertRaises(r.Refused) as cm:
                        r.check_state_dir(p, mod + os.path.sep)
                    self.assertEqual(cm.exception.code,
                                     "RESEARCH_STATE_IN_REPO")
            with tempfile.TemporaryDirectory() as outside:
                self.assertEqual(r.check_state_dir(outside, mod),
                                 os.path.abspath(outside))

    def test_shallow_install_keeps_default_allowed(self):
        # Climbs landing on /, $HOME, or an ancestor of $HOME keep
        # the boundary at the module itself.
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(r.check_state_dir(td, "/x/y"),
                             os.path.abspath(td))
            home_mod = os.path.join(os.path.expanduser("~"), "modules",
                                    "derm-research")
            self.assertEqual(r.check_state_dir(td, home_mod),
                             os.path.abspath(td))
            # One level under home: the climb lands on an ancestor
            # of $HOME, which must not swallow the default dir. (A
            # temp HOME: the real one may sit in a work tree.)
            fake_home = os.path.join(td, "home", "u")
            shallow = os.path.join(fake_home, "derm-research")
            os.makedirs(shallow)
            with mock.patch.dict(os.environ, {"HOME": fake_home}):
                os.environ.pop("XDG_STATE_HOME", None)
                self.assertEqual(
                    r.check_state_dir(r.default_state_dir(), shallow),
                    os.path.abspath(r.default_state_dir()))

    def test_default_under_xdg_state(self):
        with mock.patch.dict(os.environ, {"XDG_STATE_HOME": "/x/state"}):
            self.assertEqual(r.default_state_dir(),
                             "/x/state/muse-derm-research")


class CliTest(unittest.TestCase):
    def cli(self, *argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), \
                mock.patch.object(r.time, "sleep"):
            rc = r.main(list(argv))
        return rc, buf.getvalue()

    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as td:
            d = ["--dir", td]
            self.assertEqual(self.cli(*d, "init")[0], 0)
            src = os.path.join(td, r.SOURCES_NAME)
            self.assertEqual(stat.S_IMODE(os.stat(src).st_mode), 0o600)
            rc, out = self.cli(*d, "fetch", "--now", "2026-12-05T08:00",
                               "--fixtures", r.FIXTURE_EUTILS)
            self.assertEqual(rc, 0)
            run_file = out.strip()
            rc, out = self.cli(*d, "why-inputs", run_file)
            ins = json.loads(out)["items"]
            self.assertEqual(ins[0]["pmid"], "990000001")
            why = os.path.join(td, "lines.json")
            with open(why, "w") as fh:
                json.dump({"lines": [{"pmid": x["pmid"], "line": GOOD}
                                     for x in ins[:3]]}, fh)
            rc, out = self.cli(*d, "render", run_file, "--why", why)
            self.assertEqual(rc, 0)
            self.assertIn("Full digest:", out)
            dg = os.path.join(td, "digests", "digest-2026-W49.md")
            rc, out = self.cli("audit", run_file, dg)
            self.assertEqual(rc, 0, out)
            self.assertIn("audit: clean", out)
            rc, out = self.cli(*d, "save", "990000001", "--note", "FIXTURE")
            self.assertEqual((rc, out.strip()), (0, "saved"))
            rc, out = self.cli(*d, "run", "--now", "2026-12-06T08:00",
                               "--trigger", "manual", "--fixtures",
                               r.FIXTURE_EUTILS)
            self.assertEqual(rc, 0)
            self.assertIn("0 new items, 14 already listed earlier", out)
            rc, out = self.cli("routine", "--day", "sun", "--time",
                               "18:00", "--tz", "UTC")
            self.assertEqual(json.loads(out)["state"], "paused")

    def test_all_sources_down_exit_1_and_nothing_written(self):
        with tempfile.TemporaryDirectory() as td:
            self.cli("--dir", td, "init")
            argv = ["--dir", td, "run", "--now", "2026-12-05T08:00",
                    "--fixtures", r.FIXTURE_EUTILS]
            for s in r.load_sources(r.STARTER)["sources"]:
                argv += ["--fixture-down", s["id"]]
            rc, out = self.cli(*argv)
            self.assertEqual(rc, 1)
            self.assertIn("DIGEST_ALL_SOURCES_FAILED", out)
            self.assertEqual(sorted(os.listdir(td)), [r.SOURCES_NAME])

    def test_dir_in_repo_refused(self):
        rc, out = self.cli("--dir", MODULE, "init")
        self.assertEqual(rc, 1)
        self.assertIn("RESEARCH_STATE_IN_REPO", out)


if __name__ == "__main__":
    unittest.main()
