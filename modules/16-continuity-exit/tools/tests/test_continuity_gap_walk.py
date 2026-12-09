"""Module 16 — gap_walk.py: inventory parsing and the gap walk.
Red when the script is removed or broken. Carries canary 1 (symlink escape)."""
import os, unittest

from continuity_fixture import FAKE_DOTENV, Fixture, call
import gap_walk


class InventoryParseTest(Fixture):
    def walk(self):
        return call(gap_walk, [self.inv])

    def test_script_present(self):
        self.assertTrue(os.path.isfile(gap_walk.__file__))

    def test_clean_inventory_exits_0(self):
        self.write_inventory()
        code, out, data = self.walk()
        self.assertEqual(code, 0, out)
        self.assertTrue(data["clean"])
        self.assertEqual(data["counts"]["undispositioned"], 0)
        self.assertGreaterEqual(data["counts"]["hard_excluded"], 1)   # app/.env

    def test_bad_column_count_fails_loud(self):
        for bad in ("identity\tSOUL.md\tinclude", "identity\tSOUL.md\tinclude\tnote\textra"):
            with self.subTest(bad=bad):
                self.write_inventory()
                with open(self.inv, "a") as f:
                    f.write(bad + "\n")
                code, out, data = self.walk()
                self.assertEqual(code, 2, out)
                self.assertIn("columns, expected 4", data["error"])
                self.assertRegex(data["error"], r":\d+: ")   # names the line

    def test_unknown_disposition_artifact_and_header_fail_loud(self):
        for extra in (("identity", "x", "keep", ""), ("vault", "x", "include", "")):
            with self.subTest(extra=extra):
                self.write_inventory(extra_entries=[extra])
                self.assertEqual(self.walk()[0], 2)
        self.write_inventory(extra_headers=["rotate seven"])
        self.assertEqual(self.walk()[0], 2)

    def test_reprovision_needs_a_row_name(self):
        self.write(self.env, "api.cfg", "x\n")
        self.write_inventory(extra_entries=[("environment", "api.cfg", "reprovision", "")])
        code, out, data = self.walk()
        self.assertEqual(code, 2, out)
        self.assertIn("CREDENTIAL-INVENTORY", data["error"])

    def test_entry_path_must_stay_inside_root(self):
        self.write_inventory(extra_entries=[("identity", "../escape", "include", "")])
        self.assertEqual(self.walk()[0], 2)

    def test_undispositioned_file_is_a_gap(self):
        self.write(self.idn, "stray.md", "unlisted\n")
        self.write_inventory()
        code, out, data = self.walk()
        self.assertEqual(code, 1, out)
        self.assertEqual([(f["check"], f["path"]) for f in data["findings"] if f["severity"] == "failure"],
                         [("undispositioned", "stray.md")])

    def test_hard_globs_win_over_include(self):
        self.write(self.idn, "deploy.pem", "x\n")
        self.write(self.idn, "id_ed25519", "x\n")
        self.write(self.idn, "vault/notes.md", "x\n")
        self.write_inventory(extra_entries=[("identity", "deploy.pem", "include", ""),
                                            ("identity", "id_*", "include", ""),
                                            ("identity", "vault", "include", "")])
        inv = gap_walk.parse_inventory(self.inv)
        w = gap_walk.walk(inv)
        packed = {i["rel"] for i in w["plan"]["identity"]}
        self.assertEqual(packed, {"SOUL.md", "USER.md"})

    def test_sensitive_name_needs_its_own_entry(self):
        # A Standard install's own CREDENTIAL-INVENTORY.md trips the
        # substring rule: a directory-level include does not cover it.
        self.write(self.env, "scripts/CREDENTIAL-INVENTORY.md", "rows by name only\n")
        self.write_inventory()
        code, out, data = self.walk()
        self.assertEqual(code, 1, out)
        self.assertEqual([f["check"] for f in data["findings"] if f["severity"] == "failure"],
                         ["name_needs_disposition"])
        self.entries.append(("environment", "scripts/CREDENTIAL-INVENTORY.md", "include", "names only"))
        self.write_inventory()
        self.assertEqual(self.walk()[0], 0)

    def test_stale_entry_is_a_warning(self):
        self.write_inventory(extra_entries=[("identity", "GONE.md", "include", "")])
        code, out, data = self.walk()
        self.assertEqual(code, 0, out)
        self.assertIn("stale_entry", [f["check"] for f in data["findings"]])

    def test_memory_not_git_is_named(self):
        nogit = os.path.join(self.d, "plainmem")
        self.write(nogit, "MEMORY.md", "x\n")
        self.headers[0] = f"root memory {nogit}"
        self.write_inventory()
        code, out, data = self.walk()
        self.assertEqual(code, 1, out)
        self.assertEqual(data["findings"][0]["check"], "memory_not_git")

    def test_memory_untracked_file_is_a_gap(self):
        self.write(self.mem, "draft.md", "not committed\n")
        self.write_inventory()
        code, out, data = self.walk()
        self.assertEqual(code, 1, out)
        self.assertEqual([(f["check"], f["path"]) for f in data["findings"]], [("memory_untracked", "draft.md")])

    def test_hard_glob_in_history_is_a_gap(self):
        # The bundle carries full history: a hard glob committed and
        # later deleted must fail here too, not only in pack's scan —
        # a clean gap_walk may not disagree with a failing pack.
        self.write(self.mem, ".env", FAKE_DOTENV + "\n")
        self.commit("add env by mistake")
        os.remove(os.path.join(self.mem, ".env"))
        self.commit("remove env")
        self.write_inventory()
        code, out, data = self.walk()
        self.assertEqual(code, 1, out)
        self.assertIn(("hard_glob_in_history", ".env"),
                      [(f["check"], f["path"]) for f in data["findings"] if f["severity"] == "failure"])
        self.assertNotIn("hard_glob_tracked", [f["check"] for f in data["findings"]])


class SymlinkEscapeCanaryTest(Fixture):
    """Canary 1: a symlink inside an included root pointing at an outside
    .env is refused — never followed, never packed."""

    def setUp(self):
        super().setUp()
        self.outside = self.write(self.d, "outside/.env", FAKE_DOTENV + "\n")
        os.symlink(self.outside, os.path.join(self.env, "app", "settings"))

    def test_gap_walk_refuses_escaping_symlink(self):
        self.write_inventory()
        code, out, data = call(gap_walk, [self.inv])
        self.assertEqual(code, 1, out)
        self.assertEqual([(f["check"], f["path"]) for f in data["findings"]],
                         [("symlink_escape", "app/settings")])
        self.assertNotIn(FAKE_DOTENV, out)

    def test_pack_refuses_and_writes_nothing(self):
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 1, out)
        self.assertFalse(data["promoted"])
        self.assertEqual(data["findings"][0]["check"], "symlink_escape")
        self.assertFalse(os.path.exists(os.path.join(self.dest, "2026-12-01")))
        self.assertEqual([n for n in os.listdir(self.dest)] if os.path.isdir(self.dest) else [], [])
        self.assertNotIn(FAKE_DOTENV, out)

    def test_hard_glob_target_stays_out_even_when_link_is_included(self):
        self.entries.append(("environment", "app/settings", "include", "explicit"))
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 0, out)
        import tarfile
        with tarfile.open(os.path.join(self.dest, "2026-12-01", "environment.tar.gz")) as t:
            self.assertNotIn("app/settings", t.getnames())

    def test_explicit_exclude_clears_it(self):
        self.entries.append(("environment", "app/settings", "exclude", "points at host env"))
        self.write_inventory()
        self.assertEqual(call(gap_walk, [self.inv])[0], 0)

    def test_in_root_symlink_is_kept_as_a_link(self):
        os.unlink(os.path.join(self.env, "app", "settings"))
        os.symlink("config.toml", os.path.join(self.env, "app", "current.toml"))
        code, out, data = self.pack("2026-12-01")
        self.assertEqual(code, 0, out)
        import tarfile
        with tarfile.open(os.path.join(self.dest, "2026-12-01", "environment.tar.gz")) as t:
            self.assertTrue(t.getmember("app/current.toml").issym())


if __name__ == "__main__":
    unittest.main()
