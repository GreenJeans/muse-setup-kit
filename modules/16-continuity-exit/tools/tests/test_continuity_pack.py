"""Module 16 — pack.py: build, stage, verify, scan inside, promote, rotate.
Red when the script is removed or broken. Carries canaries 2 and 3, the
scan-inside-artifact invariants, adjudication re-fire, and a fixture
restore rehearsal."""
import filecmp, hashlib, json, os, shutil, subprocess, tarfile, tempfile, unittest
from unittest import mock

from continuity_fixture import FAKE_AWS, FAKE_DOTENV, FAKE_GH, FAKE_GH2, Fixture, call, mechanics_dir
import pack

DATES = [f"2026-12-0{i}" for i in range(1, 10)]


class PackHappyPathTest(Fixture):
    def test_script_present(self):
        self.assertTrue(os.path.isfile(pack.__file__))

    def test_set_contents_sums_and_health(self):
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 0, out)
        s = os.path.join(self.dest, "2026-12-01")
        self.assertEqual(sorted(os.listdir(s)), ["MANIFEST.json", "RESTORE.md", "SHA256SUMS",
                                                 "environment.tar.gz", "identity.tar.gz", "memory.bundle"])
        with open(os.path.join(s, "SHA256SUMS")) as f:
            for line in f:
                h, name = line.rstrip("\n").split("  ", 1)
                with open(os.path.join(s, name), "rb") as g:
                    self.assertEqual(hashlib.sha256(g.read()).hexdigest(), h, name)
        with open(os.path.join(s, "RESTORE.md")) as f:
            self.assertIn("**UNTESTED.**", f.read())
        with open(os.path.join(s, "MANIFEST.json")) as f:
            m = json.load(f)
        self.assertEqual(m["memory_form"], "git-bundle")
        self.assertFalse(m["non_bundle"])
        self.assertIsNone(m["restore_rehearsed_at"])
        self.assertEqual(m["derived"][0]["path"], "app/node_modules")
        with open(self.health) as f:
            lines = f.read().splitlines()
        self.assertEqual(len(lines), 1)               # one-line JSON for module 02
        h = json.loads(lines[0])
        self.assertEqual((h["status"], h["latest_set"], h["sets"], h["restore"]),
                         ("ok", "2026-12-01", 1, "untested"))
        self.assertFalse([n for n in os.listdir(self.dest) if n.startswith(".")])

    def test_restore_rehearsal_round_trip(self):
        """Fixture restore: pack, restore into a second scratch root, diff."""
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 0, out)
        s = os.path.join(self.dest, "2026-12-01")
        r = os.path.join(self.d, "restored")
        subprocess.run(["git", "clone", "-q", os.path.join(s, "memory.bundle"), os.path.join(r, "memory")],
                       check=True, capture_output=True)
        for art in ("identity", "environment"):
            with tarfile.open(os.path.join(s, f"{art}.tar.gz")) as t:
                kw = {"filter": "data"} if hasattr(tarfile, "data_filter") else {}
                t.extractall(os.path.join(r, art), **kw)
        self.assertEqual(self.snapshot(os.path.join(r, "identity")), self.snapshot(self.idn))
        want_env = {k: v for k, v in self.snapshot(self.env).items()
                    if "node_modules" not in k and not k.endswith(".env")}
        self.assertEqual(self.snapshot(os.path.join(r, "environment")), want_env)
        got_mem = {k: v for k, v in self.snapshot(os.path.join(r, "memory")).items() if not k.startswith(".git")}
        want_mem = {k: v for k, v in self.snapshot(self.mem).items() if not k.startswith(".git")}
        self.assertEqual(got_mem, want_mem)

    def test_rehearsed_host_drops_the_banner(self):
        self.headers.append("restore_rehearsed_at 2027-01-15")
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 0, out)
        with open(os.path.join(self.dest, "2026-12-01", "RESTORE.md")) as f:
            text = f.read()
        self.assertNotIn("UNTESTED", text)
        self.assertIn("2027-01-15", text)
        self.assertEqual(data["health"]["restore"], "rehearsed 2027-01-15")

    def test_rotation_keeps_depth(self):
        for d in DATES[:8]:
            code, out, _ = self.pack(d)
            self.assertEqual(code, 0, out)
        self.assertEqual(sorted(n for n in os.listdir(self.dest)), DATES[1:8])
        self.assertEqual(json.loads(out)["pruned"], [DATES[0]])

    def test_same_date_needs_replace(self):
        self.assertEqual(self.pack("2026-12-01")[0], 0)
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 1, out)
        self.assertEqual(data["findings"][0]["check"], "set_exists")
        self.assertEqual(self.pack("2026-12-01", "--replace")[0], 0)

    def test_tar_fallback_is_flagged_non_bundle(self):
        nogit = os.path.join(self.d, "plainmem")
        self.write(nogit, "MEMORY.md", "x\n")
        self.headers[0] = f"root memory {nogit}"
        self.headers.append("memory-fallback tar")
        self.entries.append(("memory", "MEMORY.md", "include", ""))
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 0, out)
        with open(os.path.join(self.dest, "2026-12-01", "MANIFEST.json")) as f:
            m = json.load(f)
        self.assertEqual((m["memory_form"], m["non_bundle"]), ("tar", True))
        self.assertIn("memory.tar.gz", os.listdir(os.path.join(self.dest, "2026-12-01")))

    def test_memory_not_git_without_election_fails(self):
        nogit = os.path.join(self.d, "plainmem")
        self.write(nogit, "MEMORY.md", "x\n")
        self.headers[0] = f"root memory {nogit}"
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 1, out)
        self.assertEqual(data["findings"][0]["check"], "memory_not_git")

    def test_usage_errors_exit_2(self):
        self.write_inventory()
        self.assertEqual(call(pack, [])[0], 2)
        self.assertEqual(call(pack, [self.inv, "--date", "12/01/2026"])[0], 2)
        self.assertEqual(call(pack, [os.path.join(self.d, "nope.txt")])[0], 2)
        self.assertEqual(call(pack, [self.inv, "--mechanics", self.d])[0], 2)   # no upload_guard there


class ScanInsideArtifactTest(Fixture):
    """The scan reads inside finished artifacts, via module 15's imported
    PATTERNS / scan_text — never by shelling out to upload_guard.py."""

    def test_secret_inside_tar_member_fails_without_printing_it(self):
        self.write(self.env, "app/notes.txt", f"ok\nremote = {FAKE_GH}\n")
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 1, out)
        f = data["findings"][0]
        self.assertEqual((f["check"], f["file"], f["line"], f["pattern"]),
                         ("secret_pattern", "environment:app/notes.txt", 2, "github_token"))
        self.assertEqual(f["line_sha256"], hashlib.sha256(f"remote = {FAKE_GH}".encode()).hexdigest())
        self.assert_no_value(out, FAKE_GH)
        self.assertFalse(os.path.exists(os.path.join(self.dest, "2026-12-01")))
        with open(self.health) as fh:
            self.assertEqual(json.loads(fh.read())["status"], "failed")

    def test_secret_in_bundle_history_fails_even_after_deletion(self):
        self.write(self.mem, "scratch.md", f"aws {FAKE_AWS}\n")
        self.commit("oops")
        os.unlink(os.path.join(self.mem, "scratch.md"))
        self.commit("remove it")
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 1, out)
        self.assertEqual([(f["file"], f["pattern"]) for f in data["findings"]],
                         [("memory:scratch.md", "aws_access_key_id")])
        self.assert_no_value(out, FAKE_AWS)

    def test_secret_in_commit_message_fails(self):
        self.write(self.mem, "b.md", "fine\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", f"token {FAKE_GH}")
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 1, out)
        self.assertTrue(data["findings"][0]["file"].startswith("memory:commit:"))
        self.assert_no_value(out, FAKE_GH)

    def test_never_shells_out_to_upload_guard(self):
        calls = []
        real_run, real_popen = subprocess.run, subprocess.Popen

        def rec_run(argv, *a, **k):
            calls.append(list(argv)); return real_run(argv, *a, **k)

        def rec_popen(argv, *a, **k):
            calls.append(list(argv)); return real_popen(argv, *a, **k)

        self.write(self.mem, "c.md", f"{FAKE_GH}\n")
        self.commit("c")
        with mock.patch("subprocess.run", rec_run), mock.patch("subprocess.Popen", rec_popen):
            code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 1, out)                 # still caught, by the imported scanner
        self.assertTrue(calls)
        self.assertFalse([c for c in calls if any("upload_guard" in str(x) for x in c)], calls)


class FailurePreservesRotationCanaryTest(Fixture):
    """Canary 2: after 7 clean sets, an 8th with a planted secret or a
    sha256 mismatch exits 1, staging is removed, and all 7 prior sets are
    byte-identical."""

    def seven(self):
        for d in DATES[:7]:
            code, out, _ = self.pack(d)
            self.assertEqual(code, 0, out)
        return self.snapshot(self.dest)

    def assert_untouched(self, before):
        self.assertEqual(sorted(os.listdir(self.dest)), DATES[:7])   # no staging left, nothing pruned
        self.assertEqual(self.snapshot(self.dest), before)

    def test_planted_secret(self):
        before = self.seven()
        self.write(self.idn, "USER.md", f"Prefers mornings.\nkey {FAKE_AWS}\n")
        code, out, data = self.pack(DATES[7])
        self.assertEqual(code, 1, out)
        self.assertEqual(data["findings"][0]["check"], "secret_pattern")
        self.assert_untouched(before)

    def test_sha256_mismatch_at_destination(self):
        before = self.seven()

        def corrupt(src, dst):
            shutil.copyfile(src, dst)
            if dst.name == "identity.tar.gz":
                with open(dst, "ab") as f:
                    f.write(b"\x00")

        with mock.patch.object(pack, "copy_to_staging", corrupt):
            code, out, data = self.pack(DATES[7])
        self.assertEqual(code, 1, out)
        self.assertEqual([(f["check"], f["file"]) for f in data["findings"]],
                         [("sha256_mismatch", "identity.tar.gz")])
        self.assert_untouched(before)


class LargeAndBinaryCanaryTest(Fixture):
    """Canary 3: a fake secret past 5 MB in a text file is still caught;
    an undispositioned (not binary-ok) binary fails loud."""

    def test_secret_past_5mb_is_caught(self):
        filler = ("x" * 99 + "\n") * 60000              # 6,000,000 bytes of text
        self.write(self.env, "app/big.log", filler + f"leak {FAKE_GH}\n")
        self.assertGreater(os.path.getsize(os.path.join(self.env, "app", "big.log")), 5 * 1024 * 1024)
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 1, out)
        self.assertEqual([(f["file"], f["line"], f["pattern"]) for f in data["findings"]],
                         [("environment:app/big.log", 60001, "github_token")])
        self.assert_no_value(out, FAKE_GH)

    def test_undispositioned_binary_fails_loud(self):
        self.write(self.env, "app/blob.bin", b"\x00\x01\x02" + FAKE_GH.encode(), mode="wb")
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 1, out)
        self.assertEqual([(f["check"], f["file"]) for f in data["findings"]],
                         [("opaque_binary", "environment:app/blob.bin")])

    def test_binary_ok_passes(self):
        self.write(self.env, "app/logo.png", b"\x89PNG\x00\x00\x00", mode="wb")
        self.entries.append(("environment", "app/*.png", "binary-ok", "checked by hand"))
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 0, out)

    def test_binary_in_memory_history_fails_unless_binary_ok(self):
        self.write(self.mem, "img/photo.jpg", b"\xff\xd8\x00\x00", mode="wb")
        self.commit("img")
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 1, out)
        self.assertEqual(data["findings"][0]["check"], "opaque_binary")
        self.entries.append(("memory", "img", "binary-ok", "photos"))
        self.assertEqual(self.pack("2026-12-01")[0], 0)


class AdjudicationTest(Fixture):
    def adj(self, *rows):
        p = os.path.join(self.d, "adjudications.txt")
        with open(p, "w") as f:
            f.write("# adjudications\n" + "".join("\t".join(r) + "\n" for r in rows))
        return p

    def test_waiver_then_changed_line_refires(self):
        line = f"example = {FAKE_GH}"
        self.write(self.env, "app/README.md", f"docs\n{line}\n")
        sha = hashlib.sha256(line.encode()).hexdigest()
        p = self.adj(("environment:app/README.md", "github_token", sha, "2026-12-08", "revoked sample in docs"))
        code, out, data = self.pack("2026-12-01", "--adjudications", p)
        self.assertEqual(code, 0, out)
        self.assertEqual([f["check"] for f in data["findings"]], ["adjudicated"])
        # The same file, the line changed: the waiver no longer applies.
        self.write(self.env, "app/README.md", f"docs\nexample = {FAKE_GH2}\n")
        code, out, data = self.pack("2026-12-02", "--adjudications", p)
        self.assertEqual(code, 1, out)
        self.assertEqual(data["findings"][0]["check"], "secret_pattern")
        self.assert_no_value(out, FAKE_GH, FAKE_GH2)

    def test_waiver_has_no_line_number(self):
        line = f"example = {FAKE_GH}"
        self.write(self.env, "app/README.md", f"{line}\n")
        sha = hashlib.sha256(line.encode()).hexdigest()
        p = self.adj(("environment:app/README.md", "github_token", sha, "2026-12-08", "sample"))
        self.assertEqual(self.pack("2026-12-01", "--adjudications", p)[0], 0)
        self.write(self.env, "app/README.md", f"a new first line\n\n{line}\n")   # moved, unchanged
        self.assertEqual(self.pack("2026-12-02", "--adjudications", p)[0], 0)

    def test_bad_adjudication_file_fails_loud(self):
        for row in (("environment:app/x", "github_token", "0" * 64, "2026-12-08"),
                    ("environment:app/x", "no_such_pattern", "0" * 64, "2026-12-08", "r"),
                    ("environment:app/x", "github_token", "abc", "2026-12-08", "r")):
            with self.subTest(row=row):
                code, out, data = self.pack("2026-12-01", "--adjudications", self.adj(row))
                self.assertEqual(code, 2, out)
                self.assertFalse(os.path.exists(self.dest))


if __name__ == "__main__":
    unittest.main()
