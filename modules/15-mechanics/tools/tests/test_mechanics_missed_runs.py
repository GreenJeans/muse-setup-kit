"""Module 15 — missed_runs.py contract. Red when the script is removed or broken."""
import json, os, subprocess, sys, tempfile, unittest
from datetime import datetime, timedelta, timezone

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "missed_runs.py")


def ts(minutes_ago):
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


def run(*argv):
    return subprocess.run([sys.executable, SCRIPT, *argv], capture_output=True, text=True)


class MissedRunsTest(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.path = os.path.join(self.td.name, "trace.log")

    def trace(self, lines):
        with open(self.path, "w") as f:
            f.write("\n".join(lines) + "\n")
        return self.path

    def checks(self, out):
        return sorted((f["check"], f["workflow"], f["severity"]) for f in out["findings"])

    def test_script_present(self):
        self.assertTrue(os.path.isfile(SCRIPT), "missed_runs.py missing from the module")

    def test_on_time_run_is_clean(self):
        p = self.trace([f"{ts(60)} | daily | - | start", f"{ts(59)} | daily | - | end"])
        r = run(p, "--expect", "daily:24h")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(json.loads(r.stdout)["findings"], [])

    def test_missed_window_and_never_ran(self):
        # 26h ago against a 24h window: past the 15-minute drift allowance.
        p = self.trace([f"{ts(26 * 60)} | daily | - | start"])
        r = run(p, "--expect", "daily:24h", "--expect", "weekly:90m")
        self.assertEqual(r.returncode, 1, r.stdout)
        out = json.loads(r.stdout)
        self.assertEqual(self.checks(out), [("missed_window", "daily", "failure"),
                                            ("never_ran", "weekly", "failure")])

    def test_drift_allowance(self):
        # 10 minutes past a 60m window is inside the 15-minute allowance.
        p = self.trace([f"{ts(70)} | hourly | - | start"])
        self.assertEqual(run(p, "--expect", "hourly:60m").returncode, 0)

    def test_recent_error_is_warning_only(self):
        p = self.trace([f"{ts(30)} | daily | - | start", f"{ts(29)} | daily | - | error"])
        r = run(p, "--expect", "daily:24h")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.checks(json.loads(r.stdout)), [("recent_error", "daily", "warning")])

    def test_usage_errors_exit_2(self):
        p = self.trace([f"{ts(1)} | daily | - | start"])
        self.assertEqual(run(p).returncode, 2)                          # no --expect
        self.assertEqual(run("--expect", "daily:24h").returncode, 2)    # no files
        self.assertEqual(run(p, "--expect", "daily:1d").returncode, 2)  # bad window
        self.assertEqual(run(os.path.join(self.td.name, "nope"), "--expect", "d:1h").returncode, 2)


if __name__ == "__main__":
    unittest.main()
