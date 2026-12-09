"""Module 16 — runtime_manifest.py and restore_doc.py.
Red when either script is removed or broken."""
import json, os, unittest

from continuity_fixture import Fixture, call
import restore_doc
import runtime_manifest


class RuntimeManifestTest(Fixture):
    def test_scripts_present(self):
        self.assertTrue(os.path.isfile(runtime_manifest.__file__))
        self.assertTrue(os.path.isfile(restore_doc.__file__))

    def test_manifest_from_inventory(self):
        self.write(self.env, "api.cfg", "x\n")
        self.entries.append(("environment", "api.cfg", "reprovision", "Weather API key"))
        self.write_inventory()
        code, out, m = call(runtime_manifest, [self.inv])
        self.assertEqual(code, 0, out)
        self.assertEqual(m["format"], "continuity-manifest/1")
        self.assertEqual(m["rotate"], 7)
        self.assertEqual(m["memory_form"], "git-bundle")
        self.assertIsNone(m["restore_rehearsed_at"])
        self.assertEqual(m["reprovision"], [{"artifact": "environment", "path": "api.cfg",
                                             "disposition": "reprovision", "note": "Weather API key"}])
        self.assertEqual(len(m["inventory_sha256"]), 64)
        self.assertTrue(m["runtime"]["python"])

    def test_bad_inventory_exits_2(self):
        with open(self.inv, "w") as f:
            f.write("identity\tonly-two-columns\n")
        self.assertEqual(call(runtime_manifest, [self.inv])[0], 2)


class RestoreDocTest(Fixture):
    def manifest(self, **over):
        self.write_inventory()
        m = runtime_manifest.build(__import__("gap_walk").parse_inventory(self.inv), date="2026-12-08")
        m.update(over)
        return m

    def test_untested_banner_until_rehearsed(self):
        text = restore_doc.render(self.manifest())
        self.assertIn("**UNTESTED.**", text.splitlines()[2])
        text = restore_doc.render(self.manifest(restore_rehearsed_at="2027-01-15"))
        self.assertNotIn("UNTESTED", text)
        self.assertIn("Restore rehearsed on this host: 2027-01-15", text)

    def test_lists_reprovision_rows_derived_steps_and_forgetting_bound(self):
        m = self.manifest(rotate=5, reprovision=[{"artifact": "environment", "path": "api.cfg",
                                                  "disposition": "reprovision", "note": "Weather API key"}])
        text = restore_doc.render(m)
        self.assertIn("CREDENTIAL-INVENTORY row: Weather API key", text)
        self.assertIn("npm ci in app/", text)
        self.assertIn("up to 5 days", text)
        self.assertIn("git clone memory.bundle", text)

    def test_non_bundle_says_history_is_lost(self):
        text = restore_doc.render(self.manifest(non_bundle=True, memory_form="tar"))
        self.assertIn("history is NOT preserved", text)

    def test_cli(self):
        p = os.path.join(self.d, "MANIFEST.json")
        with open(p, "w") as f:
            json.dump(self.manifest(), f)
        code, out, _ = call(restore_doc, [p])
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("# RESTORE — backup set 2026-12-08"))
        self.assertEqual(call(restore_doc, [os.path.join(self.d, "missing.json")])[0], 2)


if __name__ == "__main__":
    unittest.main()
