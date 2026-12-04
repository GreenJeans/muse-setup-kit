"""verify_pack.py: schema, status, metadata, images, sign-off hash."""
import contextlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODULE = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import battery  # noqa: E402
import jcs  # noqa: E402
import verify_pack as vp  # noqa: E402

PACK = os.path.join(MODULE, "fixtures", "fixture-pack")


def codes(findings):
    return {f.code for f in findings}


class PackCase(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp()
        self.pack = os.path.join(self.td, "pack")
        shutil.copytree(PACK, self.pack)

    def tearDown(self):
        shutil.rmtree(self.td)

    def manifest(self):
        with open(os.path.join(self.pack, "manifest.json"),
                  encoding="utf-8") as fh:
            return json.load(fh)

    def write(self, m):
        with open(os.path.join(self.pack, "manifest.json"), "w",
                  encoding="utf-8") as fh:
            json.dump(m, fh)

    def resign_case(self, m):
        c = m["cases"][0]
        c["validated_sha256"] = jcs.sha256_hex(jcs.case_hash_input(
            c, {i["image_id"]: i["sha256"] for i in m["images"]}))


class FixtureModeTest(PackCase):
    def test_fixture_pack_passes_fixture_mode(self):
        self.assertEqual(vp.verify_pack(PACK, "fixture"), [])

    def test_import_and_load_refuse_fixture_pack(self):
        self.assertIn("FIXTURE_REFUSED",
                      codes(vp.verify_pack(PACK, "import")))
        got = codes(vp.verify_pack(PACK, "load", "FIXTURE-001",
                                   "P-FIX-PLAIN"))
        self.assertIn("FIXTURE_REFUSED", got)
        self.assertIn("STATUS_REFUSED", got)

    def test_committed_fixture_pack_has_no_images(self):
        m = self.manifest()
        self.assertEqual(m["images"], [])
        self.assertEqual(sorted(os.listdir(PACK)), ["manifest.json"])

    def test_non_fixture_status_in_fixture_pack_refused(self):
        m = self.manifest()
        m["cases"][0]["status"] = "unvalidated"
        self.write(m)
        self.assertIn("STATUS_REFUSED",
                      codes(vp.verify_pack(self.pack, "fixture")))


class StatusRuleTest(unittest.TestCase):
    def test_load_accepts_validated_only(self):
        for s, ok in (("validated", True), ("retired", False),
                      ("unvalidated", False), ("fixture", False)):
            self.assertEqual(vp.status_allowed("load", s), ok, s)

    def test_import_accepts_validated_and_retired(self):
        for s, ok in (("validated", True), ("retired", True),
                      ("unvalidated", False), ("fixture", False)):
            self.assertEqual(vp.status_allowed("import", s), ok, s)


class SchemaTest(PackCase):
    def test_unnamed_field_refused_at_every_level(self):
        for path in ([], ["cases", 0], ["cases", 0, "case_body"],
                     ["cases", 0, "findings", 0], ["cases", 0, "key"],
                     ["cases", 0, "key", "differential", 0],
                     ["personas", 0, "persona_body"], ["lexicon"],
                     ["lexicon", "entries", 0]):
            with self.subTest(path=path):
                m = self.manifest()
                obj = m
                for p in path:
                    obj = obj[p]
                obj["surprise"] = "x"
                self.write(m)
                self.assertIn("SCHEMA_UNKNOWN_FIELD",
                              codes(vp.verify_pack(self.pack, "fixture")))

    def test_missing_and_mistyped_fields(self):
        m = self.manifest()
        del m["cases"][0]["sources"]
        self.write(m)
        self.assertIn("SCHEMA_MISSING_FIELD",
                      codes(vp.verify_pack(self.pack, "fixture")))
        m = self.manifest()
        m["cases"][0]["findings"][0]["required"] = "yes"
        self.write(m)
        self.assertIn("SCHEMA_TYPE",
                      codes(vp.verify_pack(self.pack, "fixture")))

    def test_schema_doc_names_exactly_the_code_fields(self):
        with open(os.path.join(MODULE, "templates",
                               "content-pack-schema.md"),
                  encoding="utf-8") as fh:
            doc = fh.read()
        doc_fields = set(re.findall(r"^\| `([a-z_0-9]+)` \|", doc, re.M))
        code_fields = {f for spec in vp.SCHEMA.values() for f in spec}
        self.assertEqual(doc_fields, code_fields)


class SignOffTest(PackCase):
    def test_case_key_change_breaks_sign_off(self):
        m = self.manifest()
        m["cases"][0]["key"]["differential"][0]["rank"] = 2
        self.write(m)
        self.assertIn("VALIDATED_SHA_MISMATCH",
                      codes(vp.verify_pack(self.pack, "fixture")))

    def test_persona_and_lexicon_changes_break_sign_off(self):
        m = self.manifest()
        m["personas"][1]["persona_body"]["behavior_rules"].append("x")
        m["lexicon"]["entries"][0]["kind"] = "treatment"
        self.write(m)
        got = [f for f in vp.verify_pack(self.pack, "fixture")
               if f.code == "VALIDATED_SHA_MISMATCH"]
        self.assertEqual(len(got), 2)

    def test_validation_metadata_required(self):
        m = self.manifest()
        m["cases"][0]["validated_on"] = "03/12/2026"
        m["lexicon"]["sources"] = []
        self.write(m)
        got = [f for f in vp.verify_pack(self.pack, "fixture")
               if f.code == "VALIDATION_METADATA_MISSING"]
        self.assertEqual(len(got), 2)

    def test_real_validator_name_in_fixture_pack_refused(self):
        m = self.manifest()
        m["personas"][0]["validated_by"] = "Somebody Real"
        self.write(m)
        self.assertIn("FIXTURE_MIXED",
                      codes(vp.verify_pack(self.pack, "fixture")))


class ImageTest(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp()
        self.pack = os.path.join(self.td, "pack")
        self.blob = battery.build_signed_image_pack(PACK, self.pack)

    def tearDown(self):
        shutil.rmtree(self.td)

    def mutate(self, fn):
        p = os.path.join(self.pack, "manifest.json")
        with open(p, encoding="utf-8") as fh:
            m = json.load(fh)
        fn(m)
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(m, fh)

    def got(self):
        return codes(vp.verify_pack(self.pack, "fixture"))

    def test_signed_image_pack_passes(self):
        self.assertEqual(self.got(), set())

    def test_swapped_bytes_fail_image_check(self):
        with open(self.blob, "wb") as fh:
            fh.write(battery.BLOB_SWAPPED)
        self.assertEqual(self.got(), {"IMAGE_SHA_MISMATCH"})

    def test_rehashing_the_swap_fails_the_case_sign_off(self):
        import hashlib
        with open(self.blob, "wb") as fh:
            fh.write(battery.BLOB_SWAPPED)
        new = hashlib.sha256(battery.BLOB_SWAPPED).hexdigest()
        self.mutate(lambda m: m["images"][0].update(sha256=new))
        self.assertEqual(self.got(), {"VALIDATED_SHA_MISMATCH"})

    def test_license_url_deid_path_checks(self):
        cases = [
            (lambda m: m["images"][0].update(license="CC-BY-4.0"),
             "LICENSE_NOT_ALLOWLISTED"),
            (lambda m: m["images"][0].update(source_url=""),
             "SOURCE_URL_MISSING"),
            (lambda m: m["images"][0].update(deidentified_checked=False),
             "NOT_DEIDENTIFIED"),
            (lambda m: m["images"][0].update(path="../escape.bin"),
             "IMAGE_PATH_ESCAPE"),
            (lambda m: m["images"][0].update(path="images/none.bin"),
             "IMAGE_FILE_MISSING"),
            (lambda m: m["images"][0].update(diagnosis_ref="K-X"),
             "REF_UNRESOLVED"),
        ]
        mpath = os.path.join(self.pack, "manifest.json")
        with open(mpath, encoding="utf-8") as fh:
            orig = fh.read()
        for fn, code in cases:
            with self.subTest(code=code):
                with open(mpath, "w", encoding="utf-8") as fh:
                    fh.write(orig)
                self.mutate(fn)
                self.assertIn(code, self.got())

    def test_cc_by_requires_attribution(self):
        def run():
            return codes(vp.verify_pack(self.pack, "import"))
        self.mutate(lambda m: m["images"][0].update(license="CC-BY-4.0"))
        self.assertIn("ATTRIBUTION_MISSING", run())
        self.mutate(lambda m: m["images"][0].update(
            attribution="Fixture Author, CC BY 4.0"))
        self.assertNotIn("ATTRIBUTION_MISSING", run())
        self.mutate(lambda m: m["images"][0].update(
            license="CC0-1.0", attribution=""))
        self.assertNotIn("ATTRIBUTION_MISSING", run())
        self.mutate(lambda m: m["images"][0].update(
            license="LicenseRef-SCIN-Data-Use"))
        self.assertIn("ATTRIBUTION_MISSING", run())
        self.mutate(lambda m: m["images"][0].update(
            attribution="SCIN Dataset, SCIN Data Use License, "
                        "https://github.com/google-research-datasets/"
                        "scin/blob/main/LICENSE"))
        self.assertNotIn("ATTRIBUTION_MISSING", run())

    def test_shipped_allowlist_is_approved_set(self):
        # Maintainer-approved 2026-12-03 (+SCIN 2026-12-04): CC0/CC-BY
        # only, ISIC primary, SCIN for breadth.
        self.assertEqual(vp.read_allowlist(vp.DEFAULT_ALLOWLIST),
                         {"CC0-1.0", "CC-BY-4.0",
                          "LicenseRef-SCIN-Data-Use"})


class LeakAndRefTest(PackCase):
    def test_key_term_in_patient_facts_refused(self):
        m = self.manifest()
        m["cases"][0]["findings"][0]["text"] = "Fixture dermatosis, I read."
        self.resign_case(m)
        self.write(m)
        self.assertIn("KEY_TERM_IN_PATIENT_FACTS",
                      codes(vp.verify_pack(self.pack, "fixture")))

    def test_unresolved_contraindicated_refused(self):
        m = self.manifest()
        m["cases"][0]["key"]["contraindicated"] = ["LX-NOPE"]
        self.resign_case(m)
        self.write(m)
        self.assertIn("REF_UNRESOLVED",
                      codes(vp.verify_pack(self.pack, "fixture")))


class CliTest(unittest.TestCase):
    def run_cli(self, *argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), \
                contextlib.redirect_stderr(io.StringIO()):
            rc = vp.main(list(argv))
        return rc, buf.getvalue()

    def test_exit_codes(self):
        rc, out = self.run_cli(PACK, "--mode", "fixture")
        self.assertEqual(rc, 0)
        self.assertIn("PASS findings=0", out)
        rc, out = self.run_cli(PACK, "--mode", "import")
        self.assertEqual(rc, 1)
        rc, _ = self.run_cli(PACK, "--mode", "load")
        self.assertEqual(rc, 2)

    def test_verify_md_load_command_is_a_real_refusal(self):
        # The exact load-mode command VERIFY.md names refuses the
        # fixture pack (exit 1, FIXTURE_REFUSED), not a usage error.
        with open(os.path.join(MODULE, "VERIFY.md"),
                  encoding="utf-8") as fh:
            doc = " ".join(fh.read().split())
        cmd = ("python3 tools/verify_pack.py fixtures/fixture-pack "
               "--mode load --case FIXTURE-001 --persona P-FIX-PLAIN")
        self.assertIn(cmd, doc)
        argv = cmd.split()[2:]
        argv[0] = os.path.join(MODULE, argv[0])
        rc, out = self.run_cli(*argv)
        self.assertEqual(rc, 1)
        self.assertIn("FIXTURE_REFUSED", out)
        self.assertIn("mode=load REFUSED", out)


if __name__ == "__main__":
    unittest.main()
