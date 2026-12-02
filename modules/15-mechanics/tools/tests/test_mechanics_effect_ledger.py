#!/usr/bin/env python3
"""Tests for effect_ledger.py: the intent/outcome block on
non-retryable actions, and replayable classes never blocking."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "effect_ledger.py")


def run(*argv):
    return subprocess.run([sys.executable, TOOL, *argv],
                          capture_output=True, text=True)


class EffectLedgerTest(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.ledger = os.path.join(self.td.name, "effects.jsonl")

    def tearDown(self):
        self.td.cleanup()

    def intent(self, cls=None):
        argv = ["intent", "--ledger", self.ledger, "--task", "t1",
                "--step", "2", "--call", "send-mail"]
        if cls:
            argv += ["--class", cls]
        return run(*argv)

    def test_intent_then_outcome_happy_path(self):
        r = self.intent()
        self.assertEqual(r.returncode, 0, r.stderr)
        key = json.loads(r.stdout)["key"]
        r = run("outcome", "--ledger", self.ledger, "--key", key,
                "--result", "done")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = run("check", "--ledger", self.ledger, "--key", key)
        self.assertEqual(json.loads(r.stdout)["state"], "done")

    def test_second_intent_on_open_key_blocks(self):
        self.assertEqual(self.intent().returncode, 0)
        r = self.intent()
        self.assertEqual(r.returncode, 3)
        self.assertTrue(json.loads(r.stdout)["blocked"])

    def test_unknown_outcome_keeps_the_block(self):
        key = json.loads(self.intent().stdout)["key"]
        run("outcome", "--ledger", self.ledger, "--key", key,
            "--result", "unknown")
        self.assertEqual(self.intent().returncode, 3)

    def test_failed_outcome_releases_the_key(self):
        key = json.loads(self.intent().stdout)["key"]
        run("outcome", "--ledger", self.ledger, "--key", key,
            "--result", "failed")
        self.assertEqual(self.intent().returncode, 0)

    def test_replayable_classes_never_block(self):
        for cls in ("read", "idempotent_write"):
            r1 = self.intent(cls)
            r2 = self.intent(cls)
            self.assertEqual(r1.returncode, 0)
            self.assertEqual(r2.returncode, 0)
            self.assertFalse(json.loads(r2.stdout)["blocked"])

    def test_outcome_for_unknown_key_is_an_error(self):
        r = run("outcome", "--ledger", self.ledger, "--key", "0" * 64,
                "--result", "done")
        self.assertEqual(r.returncode, 4)

    def test_key_is_deterministic(self):
        k1 = json.loads(self.intent().stdout)["key"]
        other = os.path.join(self.td.name, "other.jsonl")
        r = run("intent", "--ledger", other, "--task", "t1",
                "--step", "2", "--call", "send-mail")
        self.assertEqual(json.loads(r.stdout)["key"], k1)


if __name__ == "__main__":
    unittest.main()
