"""Module 15 — upload_guard.py contract. Red when the script is removed or broken.

Fake secrets are assembled at runtime so this file never carries a
literal that the guard itself (or any pre-push scan) would flag."""
import json, os, subprocess, sys, tempfile, unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "upload_guard.py")
ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
           GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid",
           GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
FAKE_GH = "gh" + "p_" + "Q7" * 18                      # github_token shape
FAKE_AWS = "AK" + "IA" + "Z3" * 8                      # aws_access_key_id shape
FAKE_KEY_BLOCK = "-----BEGIN " + "RSA PRIVATE KEY-----"


def run(*argv, extra_env=None):
    env = dict(ENV, **extra_env) if extra_env else ENV
    return subprocess.run([sys.executable, SCRIPT, *argv], capture_output=True, text=True, env=env)


class UploadGuardTest(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.d = self.td.name

    def write(self, name, text):
        p = os.path.join(self.d, name)
        with open(p, "w") as f:
            f.write(text)
        return p

    def test_script_present(self):
        self.assertTrue(os.path.isfile(SCRIPT), "upload_guard.py missing from the module")

    def test_scan_flags_patterns_and_never_prints_values(self):
        p = self.write("notes.txt", f"fine line\nremote = {FAKE_GH}\n{FAKE_KEY_BLOCK}\naws {FAKE_AWS}\n")
        r = run("scan", p)
        self.assertEqual(r.returncode, 1, r.stdout)
        out = json.loads(r.stdout)
        got = sorted((f["line"], f["pattern"]) for f in out["findings"])
        self.assertEqual(got, [(2, "github_token"), (3, "private_key_block"), (4, "aws_access_key_id")])
        for secret in (FAKE_GH, FAKE_AWS, FAKE_GH[:12], FAKE_AWS[:10]):
            self.assertNotIn(secret, r.stdout + r.stderr)

    def test_scan_clean_and_binary_skip(self):
        p = self.write("ok.md", "nothing secret here\npassword policy: rotate quarterly\n")
        with open(os.path.join(self.d, "blob.bin"), "wb") as f:
            f.write(b"\x00\x01" + FAKE_GH.encode())
        r = run("scan", self.d)
        self.assertEqual(r.returncode, 0, r.stdout)
        out = json.loads(r.stdout)
        self.assertEqual([f["check"] for f in out["findings"]], ["skipped_binary"])
        self.assertTrue(all(f["severity"] == "warning" for f in out["findings"]))
        self.assertEqual(out["files_scanned"], 2)

    def test_names_banned_beats_allowlist(self):
        allow = self.write("allow.txt", "# comment\nbackup-{date}.tar\n*.env\napi-token.txt\n")
        r = run("names", "--allow", allow, "--date", "2026-01-02",
                "backup-2026-01-02.tar", "backup-2026-01-03.tar", "api-token.txt", ".env")
        self.assertEqual(r.returncode, 1, r.stdout)
        out = json.loads(r.stdout)
        self.assertEqual(out["allowed"], ["backup-2026-01-02.tar"])
        reasons = {f["name"]: f["reason"] for f in out["findings"]}
        self.assertEqual(reasons, {"backup-2026-01-03.tar": "not_on_allowlist",
                                   "api-token.txt": "banned_name:token",
                                   ".env": "banned_name:.env"})

    def test_upload_refused_name_is_never_opened(self):
        allow = self.write("allow.txt", "data.csv\n")
        good = self.write("data.csv", "a,b\n1,2\n")
        r = run("upload", "--allow", allow, good, os.path.join(self.d, "unlisted.csv"))
        self.assertEqual(r.returncode, 1, r.stdout)
        out = json.loads(r.stdout)  # unlisted.csv does not exist: refused by name, never opened
        self.assertEqual(out["allowed"], ["data.csv"])
        self.assertEqual(out["files_scanned"], 1)

    def test_diff_scans_only_added_lines(self):
        repo = os.path.join(self.d, "repo")
        subprocess.run(["git", "init", "-q", repo], check=True, env=ENV)
        with open(os.path.join(repo, "a.txt"), "w") as f:
            f.write("clean\n")
        subprocess.run(["git", "-C", repo, "add", "."], check=True, env=ENV)
        subprocess.run(["git", "-C", repo, "commit", "-q", "-m", "c"], check=True, env=ENV)
        r = run("diff", repo, "--worktree")
        self.assertEqual(r.returncode, 0, r.stdout)
        with open(os.path.join(repo, "a.txt"), "a") as f:
            f.write(f"leak {FAKE_GH}\n")
        r = run("diff", repo, "--worktree")
        self.assertEqual(r.returncode, 1, r.stdout)
        out = json.loads(r.stdout)
        self.assertEqual([(f["file"], f["line"], f["pattern"]) for f in out["findings"]],
                         [("a.txt", 2, "github_token")])
        self.assertNotIn(FAKE_GH, r.stdout)

    def make_repo(self, filename="a.txt", first_line="clean\n"):
        repo = os.path.join(self.d, "repo")
        subprocess.run(["git", "init", "-q", repo], check=True, env=ENV)
        with open(os.path.join(repo, filename), "w") as f:
            f.write(first_line)
        subprocess.run(["git", "-C", repo, "add", "."], check=True, env=ENV)
        subprocess.run(["git", "-C", repo, "commit", "-q", "-m", "c"], check=True, env=ENV)
        return repo

    def append(self, repo, filename, text):
        with open(os.path.join(repo, filename), "a") as f:
            f.write(text)

    def test_diff_plus_plus_lookalike_does_not_skip_file(self):
        repo = self.make_repo()
        self.append(repo, "a.txt", f"++ not a header\nleak {FAKE_GH}\n")
        r = run("diff", repo, "--worktree")
        self.assertEqual(r.returncode, 1, r.stdout)
        out = json.loads(r.stdout)
        self.assertEqual([(f["file"], f["line"], f["pattern"]) for f in out["findings"]],
                         [("a.txt", 3, "github_token")])
        self.assertNotIn(FAKE_GH, r.stdout + r.stderr)

    def test_diff_non_ascii_filename_is_scanned(self):
        repo = self.make_repo(filename="café.txt")
        self.append(repo, "café.txt", f"leak {FAKE_GH}\n")
        r = run("diff", repo, "--worktree")
        self.assertEqual(r.returncode, 1, r.stdout)
        out = json.loads(r.stdout)
        self.assertEqual([(f["line"], f["pattern"]) for f in out["findings"]],
                         [(2, "github_token")])
        self.assertNotIn(FAKE_GH, r.stdout + r.stderr)

    def test_diff_noprefix_config_is_overridden(self):
        repo = self.make_repo()
        self.append(repo, "a.txt", f"leak {FAKE_GH}\n")
        # diff.noprefix via environment config: some git wrappers strip
        # repo-local config keys, env config reaches git either way.
        r = run("diff", repo, "--worktree", extra_env={
            "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "diff.noprefix",
            "GIT_CONFIG_VALUE_0": "true"})
        self.assertEqual(r.returncode, 1, r.stdout)
        out = json.loads(r.stdout)
        self.assertEqual([(f["file"], f["line"], f["pattern"]) for f in out["findings"]],
                         [("a.txt", 2, "github_token")])
        self.assertNotIn(FAKE_GH, r.stdout + r.stderr)

    def test_diff_quoted_filename_fails_closed_without_leaking(self):
        repo = self.make_repo(filename="tab\there.txt")
        self.append(repo, "tab\there.txt", f"leak {FAKE_GH}\n")
        r = run("diff", repo, "--worktree")
        self.assertEqual(r.returncode, 1, r.stdout)
        out = json.loads(r.stdout)
        checks = [f["check"] for f in out["findings"]]
        self.assertIn("unparsed_diff_header", checks)
        self.assertIn("secret_pattern", checks)
        self.assertNotIn(FAKE_GH, r.stdout + r.stderr)

    def test_diff_filename_with_space_has_no_trailing_tab(self):
        repo = self.make_repo(filename="with space.txt")
        self.append(repo, "with space.txt", f"leak {FAKE_GH}\n")
        r = run("diff", repo, "--worktree")
        self.assertEqual(r.returncode, 1, r.stdout)
        out = json.loads(r.stdout)
        self.assertEqual([f["file"] for f in out["findings"]], ["with space.txt"])
        self.assertNotIn(FAKE_GH, r.stdout + r.stderr)

    def test_diff_combined_header_fails_closed_without_leaking(self):
        # A combined (diff --cc) header must fail closed at the header
        # itself. The merge below resolves to content whose added lines
        # are all " +" (added vs the second parent only) — no line
        # starts with "+", so a guard that only reacts to "+" lines
        # would exit 0 having scanned nothing.
        repo = self.make_repo(first_line="a\n")
        def git(*args, check=True):
            return subprocess.run(["git", "-C", repo, *args], check=check,
                                  env=ENV, capture_output=True, text=True)
        git("checkout", "-q", "-b", "side")
        with open(os.path.join(repo, "a.txt"), "w") as f:
            f.write("a\nx\n")
        git("commit", "-q", "-am", "side")
        git("checkout", "-q", "-")
        with open(os.path.join(repo, "a.txt"), "w") as f:
            f.write("a\nb\nc\n")
        git("commit", "-q", "-am", "main")
        git("merge", "side", "-m", "merge", check=False)   # conflict
        with open(os.path.join(repo, "a.txt"), "w") as f:
            f.write("a\nb\n")
        git("add", "a.txt")
        git("commit", "-q", "-m", "merge")
        r = run("diff", repo, "HEAD^!")
        self.assertEqual(r.returncode, 1, r.stdout)
        out = json.loads(r.stdout)
        checks = [f["check"] for f in out["findings"]]
        self.assertIn("unparsed_diff_header", checks)
        self.assertNotIn(FAKE_GH, r.stdout + r.stderr)

    def test_usage_errors_exit_2(self):
        self.assertEqual(run().returncode, 2)
        self.assertEqual(run("names", "x").returncode, 2)                # no --allow
        self.assertEqual(run("scan", os.path.join(self.d, "nope")).returncode, 2)
        self.assertEqual(run("bogus").returncode, 2)
        self.assertEqual(run("list", "--allow", os.path.join(self.d, "nope")).returncode, 2)
        self.assertEqual(run("scan", self.d, "--tz", "Not/AZone").returncode, 2)


if __name__ == "__main__":
    unittest.main()
