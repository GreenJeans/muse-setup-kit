#!/usr/bin/env python3
"""Tests for numbered_register.py (module 00, procedures §3): locked
allocation under concurrency, fail-closed init and migration guard,
clear transitions with a monotonic `next`, check (state-only and
queue reconciliation, every drift class), and the fail-closed exits
(corrupt state, no fcntl)."""
import contextlib
import fcntl
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "numbered_register.py")
TEMPLATE = os.path.join(HERE, "..", "..", "templates",
                        "decision-queue.template.md")
sys.path.insert(0, os.path.join(HERE, ".."))
import numbered_register  # noqa: E402

QUEUE_HEAD = """# Decision Queue

<!-- ext:queue-header -->
<!-- /ext:queue-header -->

"""


def queue_text(open_lines=(), resolved_lines=(), extra=""):
    return (QUEUE_HEAD + "## Open\n\n"
            + "".join(l + "\n" for l in open_lines)
            + "\n## Resolved\n\n"
            + "".join(l + "\n" for l in resolved_lines) + extra)


class RegisterBase(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.sd = os.path.join(self.td.name, "registers")
        self.state = os.path.join(self.sd, "decisions.json")
        self.queue = os.path.join(self.td.name, "decision-queue.md")

    def tearDown(self):
        self.td.cleanup()

    def run_tool(self, *argv, register="decisions"):
        r = subprocess.run(
            [sys.executable, TOOL, argv[0], "--register", register,
             "--state-dir", self.sd, *argv[1:]],
            capture_output=True, text=True)
        self.assertNotIn("Traceback", r.stderr)
        return r

    def body(self, r):
        return json.loads(r.stdout)

    def write_queue(self, text):
        with open(self.queue, "w", encoding="utf-8") as fh:
            fh.write(text)

    def read_state(self):
        with open(self.state, encoding="utf-8") as fh:
            return json.load(fh)

    def write_state(self, st):
        with open(self.state, "w", encoding="utf-8") as fh:
            json.dump(st, fh)

    def init(self, *extra):
        r = self.run_tool("init", *extra)
        self.assertEqual(r.returncode, 0, r.stdout)
        return r

    def add(self, title="Pick a thing"):
        r = self.run_tool("add", "--title", title)
        self.assertEqual(r.returncode, 0, r.stdout)
        return self.body(r)["id"]

    def drift_classes(self, r):
        return {d["class"] for d in self.body(r)["drift"]}


class InitTest(RegisterBase):
    def test_add_before_init_exits_2(self):
        r = self.run_tool("add", "--title", "x")
        self.assertEqual(r.returncode, 2)
        self.assertIn("not initialized", self.body(r)["error"])
        os.makedirs(self.sd)
        r = self.run_tool("add", "--title", "x")
        self.assertEqual(r.returncode, 2)
        for verb in (("clear", "--id", "1"), ("check",)):
            self.assertEqual(self.run_tool(*verb).returncode, 2)

    def test_init_writes_schema(self):
        self.init()
        st = self.read_state()
        self.assertEqual(st, {"schema": 1, "register": "decisions",
                              "prefix": "", "next": 1, "items": {}})
        self.assertTrue(os.path.exists(self.state + ".lock"))

    def test_reinit_refused_and_high_water_kept(self):
        self.init()
        self.add()
        self.add()
        r = self.run_tool("init")
        self.assertEqual(r.returncode, 2)
        self.assertIn("already initialized", self.body(r)["error"])
        r = self.run_tool("init", "--start", "1")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.read_state()["next"], 3)
        self.assertEqual(self.add(), "3")

    def test_start_sets_first_id(self):
        self.init("--start", "41")
        self.assertEqual(self.add(), "41")
        self.assertEqual(self.read_state()["next"], 42)

    def test_start_below_one_refused(self):
        self.assertEqual(self.run_tool("init", "--start", "0")
                         .returncode, 2)
        self.assertFalse(os.path.exists(self.state))

    def test_queue_migration_guard(self):
        self.write_queue(queue_text(
            ["7. **Open item** — ctx", "   12. indented, ignored"],
            ["9. **Old item** — decided"],
            extra="\n## Notes\n\n30. not a queue section\n"))
        for start in ("1", "8", "9"):
            r = self.run_tool("init", "--start", start,
                              "--queue", self.queue)
            self.assertEqual(r.returncode, 2, start)
            self.assertIn("highest ID", self.body(r)["error"])
            self.assertFalse(os.path.exists(self.state))
        r = self.run_tool("init", "--start", "10", "--queue", self.queue)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.body(r)["queue_highest"], 9)
        self.assertEqual(self.add(), "10")

    def test_queue_guard_honours_prefix(self):
        self.write_queue(queue_text(["W-4. waiting on a reply",
                                     "5. other register"]))
        r = self.run_tool("init", "--prefix", "W-", "--start", "4",
                          "--queue", self.queue, register="waiting")
        self.assertEqual(r.returncode, 2)
        r = self.run_tool("init", "--prefix", "W-", "--start", "5",
                          "--queue", self.queue, register="waiting")
        self.assertEqual(r.returncode, 0, r.stdout)
        r = self.run_tool("add", "--title", "chase", register="waiting")
        self.assertEqual(self.body(r)["id"], "W-5")

    def test_template_queue_is_empty_for_migration(self):
        # The shipped template's example item lives in a comment, so
        # a fresh queue migrates at --start 1.
        r = self.run_tool("init", "--queue", TEMPLATE)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.body(r)["queue_highest"], 0)

    def test_unreadable_queue_exits_2(self):
        r = self.run_tool("init", "--queue", self.queue)  # missing
        self.assertEqual(r.returncode, 2)
        self.write_queue("# Not a queue\n\n1. item\n")
        r = self.run_tool("init", "--queue", self.queue)
        self.assertEqual(r.returncode, 2)
        self.assertIn("missing section", self.body(r)["error"])
        self.assertFalse(os.path.exists(self.state))

    def test_register_name_validated(self):
        for bad in ("../evil", "Decisions", "a/b", "", "-x", "a" * 65):
            r = self.run_tool("init", register=bad)
            self.assertEqual(r.returncode, 2, bad)
        self.assertFalse(os.path.exists(os.path.join(self.td.name,
                                                     "evil.json")))

    def test_prefix_validated(self):
        r = self.run_tool("init", "--prefix", "W.")
        self.assertEqual(r.returncode, 2)

    def test_state_dir_from_env(self):
        env = dict(os.environ, REGISTER_STATE_DIR=self.sd)
        r = subprocess.run([sys.executable, TOOL, "init", "--register",
                            "decisions"], capture_output=True,
                           text=True, env=env, cwd=self.td.name)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue(os.path.isfile(self.state))

    def test_state_dir_defaults_to_registers(self):
        env = {k: v for k, v in os.environ.items()
               if k != "REGISTER_STATE_DIR"}
        r = subprocess.run([sys.executable, TOOL, "init", "--register",
                            "decisions"], capture_output=True,
                           text=True, env=env, cwd=self.td.name)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue(os.path.isfile(self.state))


class AddClearTest(RegisterBase):
    def test_add_emits_json_id_and_records_item(self):
        self.init()
        r = self.run_tool("add", "--title", "  Renew the lease  ")
        b = self.body(r)
        self.assertEqual((b["id"], b["num"], b["title"]),
                         ("1", 1, "Renew the lease"))
        it = self.read_state()["items"]["1"]
        self.assertEqual(it["status"], "open")
        self.assertIsNone(it["closed"])
        self.assertIsNone(it["outcome"])
        self.assertTrue(it["opened"].endswith("Z"))

    def test_add_rejects_multiline_or_empty_title(self):
        self.init()
        for t in ("", "   ", "a\nb"):
            self.assertEqual(self.run_tool("add", "--title", t)
                             .returncode, 2, repr(t))
        self.assertEqual(self.read_state()["next"], 1)

    def test_clear_transitions_and_monotonic_next(self):
        self.init()
        ids = [self.add(f"item {i}") for i in range(3)]
        self.assertEqual(ids, ["1", "2", "3"])
        r = self.run_tool("clear", "--id", "1", "--outcome", "yes")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.body(r)["status"], "decided")
        r = self.run_tool("clear", "--id", "2", "--status", "parked")
        self.assertEqual(r.returncode, 0, r.stdout)
        st = self.read_state()
        self.assertEqual(st["items"]["1"]["outcome"], "yes")
        self.assertEqual(st["items"]["2"]["status"], "parked")
        self.assertIsNotNone(st["items"]["2"]["closed"])
        self.assertEqual(st["items"]["3"]["status"], "open")
        # Clearing never lowers next and numbers are never reused.
        self.assertEqual(st["next"], 4)
        self.assertEqual(self.add(), "4")
        self.assertEqual(set(self.read_state()["items"]),
                         {"1", "2", "3", "4"})

    def test_clear_refuses_unknown_and_reclose(self):
        self.init()
        self.add()
        r = self.run_tool("clear", "--id", "9")
        self.assertEqual(r.returncode, 1)
        self.assertIn("unknown id", self.body(r)["error"])
        self.assertEqual(self.run_tool("clear", "--id", "1").returncode, 0)
        before = self.read_state()
        for status in ("decided", "parked"):
            r = self.run_tool("clear", "--id", "1", "--status", status)
            self.assertEqual(r.returncode, 1)
            self.assertIn("already closed", self.body(r)["error"])
        self.assertEqual(self.read_state(), before)

    def test_clear_rejects_bad_status(self):
        self.init()
        self.add()
        self.assertEqual(self.run_tool("clear", "--id", "1", "--status",
                                       "open").returncode, 2)

    def test_prefixed_ids(self):
        r = self.run_tool("init", "--prefix", "W-", register="waiting")
        self.assertEqual(r.returncode, 0)
        r = self.run_tool("add", "--title", "reply", register="waiting")
        self.assertEqual(self.body(r)["id"], "W-1")
        r = self.run_tool("clear", "--id", "W-1", register="waiting")
        self.assertEqual(r.returncode, 0, r.stdout)
        r = self.run_tool("add", "--title", "two", register="waiting")
        r = self.run_tool("clear", "--id", "2", register="waiting")
        self.assertEqual(self.body(r)["id"], "W-2")

    def test_registers_are_independent(self):
        self.init()
        self.run_tool("init", "--prefix", "W-", register="waiting")
        self.add()
        self.add()
        r = self.run_tool("add", "--title", "w", register="waiting")
        self.assertEqual(self.body(r)["id"], "W-1")

    def test_write_is_atomic_replace(self):
        self.init()
        ino = os.stat(self.state).st_ino
        self.add()
        self.assertNotEqual(os.stat(self.state).st_ino, ino)
        leftovers = [f for f in os.listdir(self.sd) if f.endswith(".tmp")]
        self.assertEqual(leftovers, [])

    def test_add_refuses_state_with_drift(self):
        self.init()
        self.add()
        st = self.read_state()
        st["next"] = 1  # hand-lowered high-water mark
        self.write_state(st)
        r = self.run_tool("add", "--title", "x")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.read_state()["next"], 1)


class ClearInputTest(RegisterBase):
    def setUp(self):
        super().setUp()
        self.init()
        self.add()

    def test_clear_unicode_digit_id_refused_cleanly(self):
        r = self.run_tool("clear", "--id", "²")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("unknown id", self.body(r)["error"])

    def test_clear_multiline_outcome_refused(self):
        r = self.run_tool("clear", "--id", "1",
                          "--outcome", "line one\nline two")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertEqual(self.read_state()["items"]["1"]["status"],
                         "open")


class ConcurrencyTest(RegisterBase):
    def test_concurrent_adds_get_unique_ids(self):
        self.init()
        n = 24
        procs = [subprocess.Popen(
            [sys.executable, TOOL, "add", "--register", "decisions",
             "--state-dir", self.sd, "--title", f"item {i}"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            for i in range(n)]
        ids = []
        for p in procs:
            out, err = p.communicate(timeout=60)
            self.assertEqual(p.returncode, 0, out + err)
            ids.append(json.loads(out)["id"])
        self.assertEqual(sorted(ids, key=int),
                         [str(i) for i in range(1, n + 1)])
        st = self.read_state()
        self.assertEqual(st["next"], n + 1)
        self.assertEqual(len(st["items"]), n)
        self.assertEqual(self.run_tool("check").returncode, 0)

    def test_add_waits_for_the_lock(self):
        self.init()
        with open(self.state + ".lock", "a+") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            proc = subprocess.Popen(
                [sys.executable, TOOL, "add", "--register", "decisions",
                 "--state-dir", self.sd, "--title", "contended"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                proc.wait(timeout=1)
                self.fail("add finished while the lock was held")
            except subprocess.TimeoutExpired:
                pass
            self.assertEqual(self.read_state()["next"], 1)
            fcntl.flock(fh, fcntl.LOCK_UN)
            out, _ = proc.communicate(timeout=10)
        self.assertEqual(proc.returncode, 0, out)
        self.assertEqual(json.loads(out)["id"], "1")


class FailClosedTest(RegisterBase):
    def test_corrupt_state_exits_2(self):
        self.init()
        self.add()
        for bad in ('{"schema": 1, "next": ', "[]",
                    '{"schema": 2, "register": "decisions", "prefix": "",'
                    ' "next": 1, "items": {}}',
                    '{"schema": 1, "register": "decisions", "prefix": "",'
                    ' "next": "3", "items": {}}'):
            with open(self.state, "w") as fh:
                fh.write(bad)
            for verb in (("add", "--title", "x"), ("clear", "--id", "1"),
                         ("check",)):
                r = self.run_tool(*verb)
                self.assertEqual(r.returncode, 2, (bad, verb))
                self.assertIn("unreadable", self.body(r)["error"])

    def test_state_for_another_register_exits_2(self):
        self.init()
        st = self.read_state()
        st["register"] = "waiting"
        self.write_state(st)
        self.assertEqual(self.run_tool("check").returncode, 2)

    def test_no_fcntl_exits_2(self):
        orig = numbered_register.fcntl
        numbered_register.fcntl = None
        try:
            for argv in (["init"], ["add", "--title", "x"],
                         ["clear", "--id", "1"], ["check"]):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    code = numbered_register.main(
                        [argv[0], "--register", "decisions",
                         "--state-dir", self.sd, *argv[1:]])
                self.assertEqual(code, 2, argv)
                self.assertIn("no file lock",
                              json.loads(buf.getvalue())["error"])
        finally:
            numbered_register.fcntl = orig
        self.assertFalse(os.path.exists(self.state))

    def test_no_fcntl_blocks_writes_on_initialized_register(self):
        self.init()
        before = self.read_state()
        orig = numbered_register.fcntl
        numbered_register.fcntl = None
        try:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = numbered_register.main(
                    ["add", "--register", "decisions", "--state-dir",
                     self.sd, "--title", "x"])
        finally:
            numbered_register.fcntl = orig
        self.assertEqual(code, 2)
        self.assertIn("no file lock", json.loads(buf.getvalue())["error"])
        self.assertEqual(self.read_state(), before)


class CheckTest(RegisterBase):
    def setUp(self):
        super().setUp()
        self.init()
        for t in ("one", "two", "three"):
            self.add(t)
        self.run_tool("clear", "--id", "1", "--outcome", "yes")
        self.run_tool("clear", "--id", "2", "--status", "parked")

    def clean_queue(self, **kw):
        return queue_text(
            ["3. **three** — ctx",
             "   Decision: whether",
             "   1. an indented sub-list is ignored"],
            ["2. **two** — parked 2026-12-06",
             "1. **one** — yes 2026-12-06"],
            **kw)

    def test_clean_state_only_and_with_queue(self):
        r = self.run_tool("check")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertTrue(self.body(r)["ok"])
        self.write_queue(self.clean_queue(
            extra="\n## Notes\n\n9. other sections are not scanned\n"
                  "<!-- 8. nor are comments -->\n"))
        r = self.run_tool("check", "--queue", self.queue)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.body(r)["drift"], [])

    def test_fenced_example_in_open_is_ignored(self):
        text = self.clean_queue().replace(
            "## Open\n\n", "## Open\n\n```\n2. **example**\n```\n")
        self.write_queue(text)
        r = self.run_tool("check", "--queue", self.queue)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.body(r)["drift"], [])

    def test_comment_example_in_open_is_ignored(self):
        text = self.clean_queue().replace(
            "## Open\n\n", "## Open\n\n<!--\n4. **example**\n-->\n")
        self.write_queue(text)
        self.assertEqual(self.run_tool("check", "--queue", self.queue)
                         .returncode, 0)

    def test_duplicate_in_queue(self):
        self.write_queue(self.clean_queue().replace(
            "## Resolved\n\n", "## Resolved\n\n1. **one again**\n"))
        r = self.run_tool("check", "--queue", self.queue)
        self.assertEqual(r.returncode, 1)
        self.assertIn("duplicate", self.drift_classes(r))

    def test_duplicate_with_leading_zero_in_queue(self):
        self.write_queue(self.clean_queue().replace(
            "3. **three** — ctx", "3. **three** — ctx\n03. **three again**"))
        r = self.run_tool("check", "--queue", self.queue)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.drift_classes(r), {"duplicate"})

    def test_malformed_item_id(self):
        st = self.read_state()
        st["items"]["01"] = dict(st["items"]["1"])
        self.write_state(st)
        r = self.run_tool("check")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.drift_classes(r), {"malformed-item"})

    def test_queue_id_at_or_above_next(self):
        self.write_queue(self.clean_queue().replace(
            "3. **three**", "3. **three** — ctx\n4. **four**"))
        r = self.run_tool("check", "--queue", self.queue)
        self.assertEqual(r.returncode, 1)
        classes = self.drift_classes(r)
        self.assertIn("at-or-above-next", classes)
        self.assertIn("markdown-only", classes)

    def test_state_item_at_or_above_next(self):
        st = self.read_state()
        st["next"] = 3
        self.write_state(st)
        r = self.run_tool("check")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.drift_classes(r), {"at-or-above-next"})

    def test_state_only(self):
        self.write_queue(self.clean_queue().replace(
            "3. **three** — ctx\n", ""))
        r = self.run_tool("check", "--queue", self.queue)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.drift_classes(r), {"state-only"})
        self.assertEqual(self.body(r)["drift"][0]["id"], "3")

    def test_markdown_only(self):
        st = self.read_state()
        st["next"] = 10
        self.write_state(st)
        self.write_queue(self.clean_queue().replace(
            "3. **three** — ctx", "3. **three** — ctx\n7. **hand-numbered**"))
        r = self.run_tool("check", "--queue", self.queue)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.drift_classes(r), {"markdown-only"})

    def test_open_item_under_resolved(self):
        self.write_queue(queue_text(
            [], ["3. **three**", "2. **two**", "1. **one**"]))
        r = self.run_tool("check", "--queue", self.queue)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.drift_classes(r), {"section-mismatch"})

    def test_closed_item_under_open(self):
        self.write_queue(queue_text(
            ["3. **three**", "2. **two**"], ["1. **one**"]))
        r = self.run_tool("check", "--queue", self.queue)
        self.assertEqual(r.returncode, 1)
        drift = self.body(r)["drift"]
        self.assertEqual([(d["class"], d["id"]) for d in drift],
                         [("section-mismatch", "2")])

    def test_malformed_state_items(self):
        st = self.read_state()
        st["items"]["3"]["status"] = "maybe"
        st["items"]["2"]["closed"] = None
        self.write_state(st)
        r = self.run_tool("check")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.drift_classes(r), {"malformed-item"})

    def test_unreadable_queue_exits_2(self):
        r = self.run_tool("check", "--queue", self.queue)  # missing
        self.assertEqual(r.returncode, 2)

    def test_check_does_not_write(self):
        self.write_queue(self.clean_queue())
        before = os.stat(self.state)
        self.run_tool("check", "--queue", self.queue)
        after = os.stat(self.state)
        self.assertEqual((before.st_ino, before.st_mtime_ns),
                         (after.st_ino, after.st_mtime_ns))


if __name__ == "__main__":
    unittest.main()
