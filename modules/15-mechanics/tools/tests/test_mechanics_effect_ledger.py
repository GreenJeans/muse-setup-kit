#!/usr/bin/env python3
"""Tests for effect_ledger.py: the intent/outcome block on
non-retryable actions, replayable classes never blocking, and
the kit-pr57-review fix round (done blocks, no outcome
overwrite, delimiter-safe keys, flock, unreadable ledger)."""
import fcntl
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "effect_ledger.py")
sys.path.insert(0, os.path.join(HERE, ".."))
import effect_ledger


def run(*argv):
    return subprocess.run([sys.executable, TOOL, *argv],
                          capture_output=True, text=True)


class EffectLedgerTest(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.ledger = os.path.join(self.td.name, "effects.jsonl")

    def tearDown(self):
        self.td.cleanup()

    def intent(self, cls=None, task="t1", step="2", call="send-mail"):
        argv = ["intent", "--ledger", self.ledger, "--task", task,
                "--step", step, "--call", call]
        if cls:
            argv += ["--class", cls]
        return run(*argv)

    def outcome(self, key, result):
        return run("outcome", "--ledger", self.ledger, "--key", key,
                   "--result", result)

    def test_intent_then_outcome_happy_path(self):
        r = self.intent()
        self.assertEqual(r.returncode, 0, r.stderr)
        key = json.loads(r.stdout)["key"]
        self.assertEqual(self.outcome(key, "done").returncode, 0)
        r = run("check", "--ledger", self.ledger, "--key", key)
        self.assertEqual(r.returncode, 0)
        self.assertEqual(json.loads(r.stdout)["state"], "done")

    def test_second_intent_on_open_key_blocks(self):
        self.assertEqual(self.intent().returncode, 0)
        r = self.intent()
        self.assertEqual(r.returncode, 3)
        self.assertTrue(json.loads(r.stdout)["blocked"])

    def test_done_blocks_repeat_intent(self):
        key = json.loads(self.intent().stdout)["key"]
        self.outcome(key, "done")
        r = self.intent()
        self.assertEqual(r.returncode, 3)
        body = json.loads(r.stdout)
        self.assertEqual(body["state"], "done")
        self.assertIn("mark the step complete", body["note"])

    def test_outcome_on_settled_key_refused(self):
        key = json.loads(self.intent().stdout)["key"]
        self.outcome(key, "done")
        r = self.outcome(key, "failed")
        self.assertEqual(r.returncode, 3)
        r = run("check", "--ledger", self.ledger, "--key", key)
        self.assertEqual(json.loads(r.stdout)["state"], "done")

    def test_unknown_outcome_keeps_the_block(self):
        key = json.loads(self.intent().stdout)["key"]
        self.outcome(key, "unknown")
        self.assertEqual(self.intent().returncode, 3)
        # unknown reconciles: a later outcome may settle it
        self.assertEqual(self.outcome(key, "done").returncode, 0)

    def test_failed_outcome_releases_the_key(self):
        key = json.loads(self.intent().stdout)["key"]
        self.outcome(key, "failed")
        self.assertEqual(self.intent().returncode, 0)

    def test_replayable_classes_never_block(self):
        for cls in ("read", "idempotent_write"):
            self.assertEqual(self.intent(cls).returncode, 0)
            r = self.intent(cls)
            self.assertEqual(r.returncode, 0)
            self.assertFalse(json.loads(r.stdout)["blocked"])

    def test_outcome_for_unknown_key_is_an_error(self):
        self.assertEqual(self.outcome("0" * 64, "done").returncode, 4)

    def test_key_is_deterministic(self):
        k1 = json.loads(self.intent().stdout)["key"]
        other = os.path.join(self.td.name, "other.jsonl")
        r = run("intent", "--ledger", other, "--task", "t1",
                "--step", "2", "--call", "send-mail")
        self.assertEqual(json.loads(r.stdout)["key"], k1)

    def test_key_delimiter_collision(self):
        self.assertNotEqual(effect_ledger.make_key("a|b", "c", "x"),
                            effect_ledger.make_key("a", "b|c", "x"))

    def test_check_exit_codes(self):
        key = json.loads(self.intent().stdout)["key"]
        r = run("check", "--ledger", self.ledger, "--key", key)
        self.assertEqual(r.returncode, 3)  # open
        self.outcome(key, "unknown")
        r = run("check", "--ledger", self.ledger, "--key", key)
        self.assertEqual(r.returncode, 3)  # unknown
        self.outcome(key, "done")
        r = run("check", "--ledger", self.ledger, "--key", key)
        self.assertEqual(r.returncode, 0)  # settled
        r = run("check", "--ledger", self.ledger, "--key", "0" * 64)
        self.assertEqual(r.returncode, 4)  # no record

    def test_unreadable_ledger_exits_2_with_line(self):
        with open(self.ledger, "w") as fh:
            fh.write('{"kind": "intent", "key": "x"}\n{"kind": "out')
        r = self.intent()
        self.assertEqual(r.returncode, 2)
        self.assertEqual(json.loads(r.stdout)["line"], 2)
        self.assertNotIn("Traceback", r.stderr)

    def test_intent_waits_for_the_lock(self):
        # Hold <ledger>.lock in-process; a subprocess intent must
        # not finish until the lock is released.
        lock_path = self.ledger + ".lock"
        with open(lock_path, "a+") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            proc = subprocess.Popen(
                [sys.executable, TOOL, "intent", "--ledger",
                 self.ledger, "--task", "t1", "--step", "2",
                 "--call", "send-mail"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True)
            try:
                proc.wait(timeout=1)
                self.fail("intent finished while the lock was held")
            except subprocess.TimeoutExpired:
                pass
            fcntl.flock(fh, fcntl.LOCK_UN)
            out, _ = proc.communicate(timeout=10)
        self.assertEqual(proc.returncode, 0, out)


if __name__ == "__main__":
    unittest.main()
