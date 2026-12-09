"""Module 16 — regression tests for the PR #95 council review (2026-12-08):
B1 (with its two canaries), B2, B3, B4, N1, N2, N3, N4 and L-N2. Each
class is named for the item it pins; each test fails on the pre-fix code."""
import json, os, shutil, subprocess, tarfile, unittest
from pathlib import Path
from unittest import mock

from continuity_fixture import Fixture, call, mechanics_dir
import gap_walk
import pack
import restore_doc

BENIGN_ENV = "MODE=quiet\n"          # matches NO content pattern: only the name can stop it


def tar_names(path):
    with tarfile.open(path) as t:
        return t.getnames()


class B1HardGlobsReachTheBundleTest(Fixture):
    """Hard-glob names fail the pack wherever they sit in the memory repo:
    tracked at HEAD, or anywhere in --all history."""

    def test_canary_a_tracked_env_at_head_fails(self):
        self.write(self.mem, ".env", BENIGN_ENV)
        self.commit("track a .env")
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 1, out)
        self.assertEqual([(f["check"], f["path"]) for f in data["findings"]], [("hard_glob_tracked", ".env")])
        self.assertEqual(os.listdir(self.dest), [])
        self.assertNotIn("MODE=quiet", out)
        code, out, data = call(gap_walk, [self.inv])
        self.assertEqual(code, 1, out)
        self.assertIn("hard_glob_tracked", [f["check"] for f in data["findings"]])

    def test_canary_b_env_committed_then_deleted_still_fails(self):
        self.write(self.mem, ".env", BENIGN_ENV)
        self.commit("oops, a .env")
        self.git("rm", "-q", ".env")
        self.commit("remove it")
        self.write_inventory()
        # gap_walk previews the same history walk (2026-12-09 follow-on):
        # the two gates agree — both fail on history alone.
        code, out, data = call(gap_walk, [self.inv])
        self.assertEqual(code, 1, out)
        self.assertIn(("hard_glob_in_history", ".env"),
                      [(f["check"], f["path"]) for f in data["findings"]])
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 1, out)
        self.assertEqual([(f["check"], f["file"]) for f in data["findings"]],
                         [("hard_glob_in_history", "memory:.env")])
        self.assertEqual(os.listdir(self.dest), [])
        self.assertNotIn("MODE=quiet", out)

    def test_history_walk_covers_every_ref_not_just_head(self):
        self.git("checkout", "-q", "-b", "side")
        self.write(self.mem, "keys/deploy.pem", "not a key block\n")
        self.commit("side branch only")
        self.git("checkout", "-q", "-")
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 1, out)
        self.assertEqual([f["file"] for f in data["findings"]], ["memory:keys/deploy.pem"])

    def test_scan_layer_alone_catches_a_tracked_hard_glob(self):
        # Independent of the walk: the scanner reading the finished bundle
        # flags the name even if a tracked .env slipped past the walk.
        self.write(self.mem, "nested/.env.local", BENIGN_ENV)
        self.commit("nested env")
        b = os.path.join(self.d, "m.bundle")
        self.git("bundle", "create", "-q", b, "--all")
        sc = pack.Scanner(pack.load_guard(mechanics_dir(), None))
        sc.scan_bundle(b, lambda p: False)
        self.assertEqual([(f["check"], f["file"]) for f in sc.findings],
                         [("hard_glob_in_history", "memory:nested/.env.local")])


class B2DirGlobsSeeTheWholeTargetTest(Fixture):
    """An escaping, explicitly included file symlink into an outside vault
    folder is excluded: the dir globs read the full resolved target."""

    def link(self, outside_rel):
        target = self.write(self.d, outside_rel, "vault notes\n")
        os.symlink(target, os.path.join(self.env, "app", "notes-link"))
        self.entries.append(("environment", "app/notes-link", "include", "explicit"))

    def test_link_into_outside_vault_is_never_packed(self):
        for folder in ("vault", ".vault", "team-vault"):
            with self.subTest(folder=folder):
                self.tearDown_link()
                self.link(f"outside/{folder}/notes.md")
                code, out, data = self.pack("2026-12-01", "--replace")
                self.assertEqual(code, 0, out)
                self.assertNotIn("app/notes-link",
                                 tar_names(os.path.join(self.dest, "2026-12-01", "environment.tar.gz")))

    def test_control_link_into_plain_folder_is_packed(self):
        self.link("outside/plain/notes.md")
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 0, out)
        self.assertIn("app/notes-link", tar_names(os.path.join(self.dest, "2026-12-01", "environment.tar.gz")))

    def tearDown_link(self):
        p = os.path.join(self.env, "app", "notes-link")
        if os.path.islink(p):
            os.unlink(p)
        self.entries = [e for e in self.entries if e[1] != "app/notes-link"]


class B3RestoreRehearsedAtIsValidatedTest(Fixture):
    def test_non_dates_keep_the_banner_and_are_reported(self):
        for bad in ("null", "yesterday", "2026-13-45", "2026-1-5", "2026-12-08x"):
            with self.subTest(value=bad):
                shutil.rmtree(self.dest); os.makedirs(self.dest)
                self.headers = [h for h in self.headers if not h.startswith("restore_rehearsed_at")]
                self.headers.append(f"restore_rehearsed_at {bad}")
                code, out, data = self.pack("2026-12-01")
                self.assertEqual(code, 0, out)
                with open(os.path.join(self.dest, "2026-12-01", "RESTORE.md")) as f:
                    self.assertIn("**UNTESTED.**", f.read())
                self.assertEqual(data["health"]["restore"], "untested")
                with open(self.health) as f:
                    self.assertNotIn("rehearsed", json.loads(f.read())["restore"])
                self.assertIn(("restore_rehearsed_invalid", bad),
                              [(f["check"], f.get("value")) for f in data["findings"]])

    def test_restore_doc_refuses_a_non_date_in_a_manifest(self):
        for bad in ("null", None, "", "soon", 20270115):
            with self.subTest(value=bad):
                self.assertIn("**UNTESTED.**", restore_doc.render({"restore_rehearsed_at": bad}))
        self.assertNotIn("UNTESTED", restore_doc.render({"restore_rehearsed_at": "2027-01-15"}))


class B4PruningRespectsLaterLinesTest(Fixture):
    """Last matching line wins: a non-packed folder is still walked when a
    later include line can match something inside it."""

    def test_later_include_inside_a_derived_tree_is_packed(self):
        self.write(self.env, "app/node_modules/keep/patch.js", "local patch\n")
        self.entries.append(("environment", "app/node_modules/keep", "include", "hand-patched, not regenerable"))
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 0, out)
        names = tar_names(os.path.join(self.dest, "2026-12-01", "environment.tar.gz"))
        self.assertIn("app/node_modules/keep/patch.js", names)
        self.assertNotIn("app/node_modules/dep/index.js", names)

    def test_later_glob_include_reaches_inside_an_excluded_tree(self):
        self.write(self.env, "cache/notes.md", "keep me\n")
        self.write(self.env, "cache/blob.tmp", "drop me\n")
        self.entries += [("environment", "cache", "exclude", "disposable"),
                         ("environment", "cache/*.md", "include", "but keep notes")]
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 0, out)
        names = tar_names(os.path.join(self.dest, "2026-12-01", "environment.tar.gz"))
        self.assertIn("cache/notes.md", names)
        self.assertNotIn("cache/blob.tmp", names)

    def test_without_a_later_line_the_tree_is_still_pruned(self):
        self.write_inventory()
        w = gap_walk.walk(gap_walk.parse_inventory(self.inv))
        self.assertEqual(w["counts"]["derived"], 1)          # one folder, not walked file by file

    def test_could_match_descendant(self):
        cmd = gap_walk.could_match_descendant
        self.assertTrue(cmd("app/node_modules/keep", "app/node_modules"))
        self.assertTrue(cmd("*.md", "cache"))
        self.assertTrue(cmd("app/node*/x.js", "app/node_modules"))
        self.assertFalse(cmd("scripts/*.sh", "app/node_modules"))
        self.assertFalse(cmd("app/node_modules", "app/node_modules"))    # the folder itself, not inside
        self.assertFalse(cmd("app/node_modules2/x", "app/node_modules"))


class N1RefusalNamesTheRuleTest(Fixture):
    def test_each_refusal_names_its_rule(self):
        outside = os.path.join(self.d, "outside-dir")
        os.makedirs(outside)
        os.symlink(outside, os.path.join(self.env, "app", "dirlink"))
        os.symlink(os.path.join(self.d, "gone.txt"), os.path.join(self.env, "app", "deadlink"))
        os.symlink(self.write(self.d, "loose.txt", "x\n"), os.path.join(self.env, "app", "loose"))
        self.entries += [("environment", "app/dirlink", "include", ""),
                         ("environment", "app/deadlink", "include", "")]
        self.write_inventory()
        code, out, data = call(gap_walk, [self.inv])
        self.assertEqual(code, 1, out)
        rules = {f["path"]: (f["rule"], f["reason"]) for f in data["findings"] if f["check"] == "symlink_escape"}
        self.assertEqual({k: v[0] for k, v in rules.items()},
                         {"app/dirlink": "escaping_dir_symlink",
                          "app/deadlink": "escaping_symlink_missing_target",
                          "app/loose": "escaping_symlink_undispositioned"})
        self.assertIn("exactly one root", rules["app/dirlink"][1])
        self.assertNotIn("declare the target as a root", out)


class N2MissingDestinationFailsLoudTest(Fixture):
    def test_missing_destination_is_not_created(self):
        os.rmdir(self.dest)
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 1, out)
        self.assertEqual(data["findings"][0]["check"], "destination_missing")
        self.assertFalse(os.path.exists(self.dest))
        with open(self.health) as f:
            self.assertEqual(json.loads(f.read())["status"], "failed")

    def test_create_dest_is_the_explicit_first_run_path(self):
        os.rmdir(self.dest)
        code, out, data = self.pack("2026-12-01", "--create-dest")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isdir(os.path.join(self.dest, "2026-12-01")))

    def test_destination_that_is_a_file_fails(self):
        os.rmdir(self.dest)
        with open(self.dest, "w") as f:
            f.write("not a folder\n")
        code, out, data = self.pack("2026-12-01", "--create-dest")
        self.assertEqual(code, 1, out)
        self.assertEqual(data["findings"][0]["check"], "destination_missing")


class N3BackdatedSetIsNotPrunedByItsOwnRunTest(Fixture):
    def test_backdated_set_survives_its_run(self):
        for d in [f"2026-12-0{i}" for i in range(2, 9)]:
            self.assertEqual(self.pack(d)[0], 0)
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 0, out)
        self.assertEqual(data["pruned"], [])
        self.assertTrue(os.path.isdir(os.path.join(self.dest, "2026-12-01")))


class N4ExitTwoWritesHealthTest(Fixture):
    def health_line(self, path):
        with open(path) as f:
            lines = f.read().splitlines()
        self.assertEqual(len(lines), 1)
        return json.loads(lines[0])

    def test_usage_error_with_health_flag(self):
        self.write_inventory()
        code, out, data = call(pack, [self.inv, "--date", "12/01/2026", "--health", self.health])
        self.assertEqual(code, 2, out)
        h = self.health_line(self.health)
        self.assertEqual((h["status"], h["reason"]), ("error", "did_not_run"))

    def test_unreadable_inventory_with_health_flag(self):
        code, out, data = call(pack, [os.path.join(self.d, "nope.txt"), "--health", self.health])
        self.assertEqual(code, 2, out)
        self.assertEqual(self.health_line(self.health)["status"], "error")

    def test_bad_adjudications_uses_the_inventory_health_line(self):
        hp = os.path.join(self.d, "state", "backup-health.json")
        adj = self.write(self.d, "adj.txt", "too\tfew\n")
        self.headers.append(f"health {hp}")
        self.write_inventory()
        code, out, data = call(pack, [self.inv, "--mechanics", mechanics_dir(), "--adjudications", adj])
        self.assertEqual(code, 2, out)
        self.assertEqual(self.health_line(hp)["status"], "error")

    def test_no_health_path_known_is_reported(self):
        code, out, data = call(pack, [os.path.join(self.d, "nope.txt")])
        self.assertEqual(code, 2, out)
        self.assertEqual(data["findings"][0]["check"], "health_unwritten")


class LN2ReplaceIsFailureSafeTest(Fixture):
    def test_failed_swap_restores_the_prior_set(self):
        self.assertEqual(self.pack("2026-12-01")[0], 0)
        before = self.snapshot(os.path.join(self.dest, "2026-12-01"))
        self.write(self.idn, "USER.md", "changed\n")
        real = os.rename

        def flaky(src, dst, *a, **k):
            if Path(src).name.startswith(".staging-"):
                raise OSError(5, "simulated I/O error")
            return real(src, dst, *a, **k)

        with mock.patch("os.rename", flaky):
            code, out, data = self.pack("2026-12-01", "--replace")
        self.assertEqual(code, 1, out)
        self.assertEqual(data["findings"][0]["check"], "destination_error")
        self.assertEqual(sorted(os.listdir(self.dest)), ["2026-12-01"])   # no .replaced-*, no .staging-*
        self.assertEqual(self.snapshot(os.path.join(self.dest, "2026-12-01")), before)


if __name__ == "__main__":
    unittest.main()
