"""Module 15 — repo_verify.py contract. Red when the script is removed or broken."""
import json, os, subprocess, sys, tempfile, unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "repo_verify.py")
ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
           GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid",
           GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")


def git(*argv):
    subprocess.run(["git", *argv], check=True, capture_output=True, env=ENV)


def run(*argv):
    return subprocess.run([sys.executable, SCRIPT, *argv], capture_output=True, text=True, env=ENV)


class RepoVerifyTest(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        root = self.td.name
        self.origin = os.path.join(root, "origin.git")
        self.work = os.path.join(root, "work")
        self.other = os.path.join(root, "other")
        git("init", "-q", "--bare", "-b", "main", self.origin)
        git("clone", "-q", self.origin, self.work)
        git("-C", self.work, "checkout", "-q", "-b", "main")
        git("-C", self.work, "commit", "-q", "--allow-empty", "-m", "one")
        git("-C", self.work, "push", "-q", "-u", "origin", "main")
        git("clone", "-q", self.origin, self.other)

    def checks(self, r):
        return sorted(f["check"] for f in json.loads(r.stdout)["findings"])

    def test_script_present(self):
        self.assertTrue(os.path.isfile(SCRIPT), "repo_verify.py missing from the module")

    def test_clean_repo_passes(self):
        r = run(self.work)
        self.assertEqual(r.returncode, 0, r.stdout)
        out = json.loads(r.stdout)
        self.assertEqual(out["findings"], [])
        self.assertEqual(out["head"], out["remote_head"])

    def test_pull_fast_forwards(self):
        git("-C", self.other, "commit", "-q", "--allow-empty", "-m", "two")
        git("-C", self.other, "push", "-q", "origin", "main")
        r = run(self.work)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("two", json.loads(r.stdout)["head_meta"])

    def test_dirty_tree_refused(self):
        with open(os.path.join(self.work, "stray.txt"), "w") as f:
            f.write("x\n")
        r = run(self.work, "--no-pull")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertEqual(self.checks(r), ["dirty_tree"])

    def test_diverged_is_failure(self):
        git("-C", self.other, "commit", "-q", "--allow-empty", "-m", "theirs")
        git("-C", self.other, "push", "-q", "origin", "main")
        git("-C", self.work, "commit", "-q", "--allow-empty", "-m", "ours")
        git("-C", self.work, "fetch", "-q")
        r = run(self.work)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertEqual(self.checks(r), ["head_differs_from_remote", "pull_not_fast_forward"])

    def test_ahead_of_remote_is_warning_only(self):
        git("-C", self.work, "commit", "-q", "--allow-empty", "-m", "unpushed")
        r = run(self.work, "--no-pull")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(self.checks(r), ["head_differs_from_remote"])

    def test_not_a_repo_exit_2(self):
        self.assertEqual(run(self.td.name).returncode, 2)
        self.assertEqual(run().returncode, 2)


if __name__ == "__main__":
    unittest.main()
