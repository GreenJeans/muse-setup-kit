"""Module 15 — trace.py contract. Red when the script is removed or broken."""
import os, re, subprocess, sys, tempfile, unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "trace.py")
LINE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z \| [a-z0-9-]+ \| (?:[0-9a-f]{7,40}|-) \| (?:start|end|error)")


def run(*argv, cwd=None):
    return subprocess.run([sys.executable, SCRIPT, *argv], capture_output=True, text=True, cwd=cwd)


class TraceTest(unittest.TestCase):
    def test_script_present(self):
        self.assertTrue(os.path.isfile(SCRIPT), "trace.py missing from the module")

    def test_emit_no_repo_line_shape(self):
        r = run("emit", "nightly-backup", "start", "--repo", "-")
        self.assertEqual(r.returncode, 0, r.stderr)
        line = r.stdout.strip()
        self.assertRegex(line, LINE)
        self.assertTrue(line.endswith(" | nightly-backup | - | start"), line)

    def test_cost_and_note_fields_order(self):
        r = run("emit", "brief", "end", "--repo", "-", "--note", "ok", "--cost", "tokens=41200")
        self.assertEqual(r.returncode, 0, r.stderr)
        line = r.stdout.strip()
        self.assertRegex(line, LINE)
        self.assertTrue(line.endswith(" | end | cost=tokens=41200 | ok"), line)

    def test_commit_from_repo(self):
        with tempfile.TemporaryDirectory() as td:
            g = ["git", "-C", td, "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
            subprocess.run(["git", "init", "-q", td], check=True)
            subprocess.run(g + ["commit", "-q", "--allow-empty", "-m", "x"], check=True)
            head = subprocess.run(["git", "-C", td, "rev-parse", "--short", "HEAD"],
                                  capture_output=True, text=True).stdout.strip()
            r = run("emit", "job", "error", "--repo", td)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn(f" | job | {head} | error", r.stdout)

    def test_usage_errors_exit_2(self):
        self.assertEqual(run("emit", "job", "begin").returncode, 2)
        self.assertEqual(run("emit", "Bad Name", "start", "--repo", "-").returncode, 2)
        self.assertEqual(run("emit", "job", "start", "--cost", "a|b").returncode, 2)
        self.assertEqual(run("emit", "job", "start", "--bogus", "x").returncode, 2)
        self.assertEqual(run().returncode, 2)


if __name__ == "__main__":
    unittest.main()
