"""Module 15 — stall_sweep.py contract. Red when the script is removed or broken."""
import json, os, subprocess, sys, tempfile, unittest
from datetime import datetime, timedelta, timezone

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "stall_sweep.py")


def ts(minutes_ago):
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


def run(*argv):
    return subprocess.run([sys.executable, SCRIPT, *argv], capture_output=True, text=True)


class StallSweepTest(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)

    def trace(self, lines):
        p = os.path.join(self.td.name, "trace.log")
        with open(p, "w") as f:
            f.write("\n".join(lines) + "\n")
        return p

    def test_script_present(self):
        self.assertTrue(os.path.isfile(SCRIPT), "stall_sweep.py missing from the module")

    def test_old_open_start_is_a_stall(self):
        p = self.trace([f"{ts(120)} | wedged | - | start",
                        f"{ts(100)} | healthy | - | start",
                        f"{ts(90)} | healthy | - | end | cost=usd=0.10"])
        r = run(p, "--timeout-min", "30")
        self.assertEqual(r.returncode, 1, r.stdout)
        out = json.loads(r.stdout)
        self.assertEqual(out["script"], "stall_sweep.py")
        self.assertIn("heartbeat", out)
        self.assertEqual([f["workflow"] for f in out["findings"]], ["wedged"])
        f = out["findings"][0]
        self.assertEqual((f["check"], f["severity"]), ("stalled_run", "failure"))

    def test_young_open_start_and_closed_runs_are_clean(self):
        p = self.trace([f"{ts(5)} | running | - | start",
                        f"{ts(200)} | failed | abc1234 | start",
                        f"{ts(199)} | failed | abc1234 | error",
                        "garbage line that is not a trace"])
        r = run(p)
        self.assertEqual(r.returncode, 0, r.stdout)
        out = json.loads(r.stdout)
        self.assertEqual(out["findings"], [])
        self.assertEqual(out["open_runs"], 1)

    def test_files_after_timeout_flag_are_still_read(self):
        p = self.trace([f"{ts(120)} | wedged | - | start"])
        r = run("--timeout-min", "30", p)
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_missing_file_and_no_args_exit_2(self):
        self.assertEqual(run(os.path.join(self.td.name, "nope.log")).returncode, 2)
        self.assertEqual(run().returncode, 2)
        self.assertEqual(run("--timeout-min", "x", "f").returncode, 2)


if __name__ == "__main__":
    unittest.main()
