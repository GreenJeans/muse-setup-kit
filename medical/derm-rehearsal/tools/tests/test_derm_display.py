"""The learner-facing image display step: site binding, first-exam
unbound images, {path, attribution} only, never in a role's context,
fail closed on the cache. Fixture vocabulary only; the image bytes
are fictional and live in temporary pack copies."""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODULE = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import derm_rehearsal as dr  # noqa: E402
import jcs  # noqa: E402
import verify_pack as vp  # noqa: E402
from textnorm import contains_term  # noqa: E402

FIXTURE = os.path.join(MODULE, "fixtures", "fixture-pack")
BLOBS = {
    "IMG-SITE": b"FIXTURE DISPLAY BLOB SITE - not an image\n",
    "IMG-ANY": b"FIXTURE DISPLAY BLOB ANY - not an image\n",
    "IMG-SCALP": b"FIXTURE DISPLAY BLOB SCALP - not an image\n",
}
# exam_target per image; "absent" leaves the field out entirely.
SITES = {"IMG-SITE": "  Left   FOREARM ", "IMG-ANY": None,
         "IMG-SCALP": "scalp"}
E1_TEXT = "Two coin-sized fixture-teal patches with a fine fixture-scale rim."
E2_TEXT = "No fixture-teal patches on the scalp."


def codes(pairs):
    return {c for c, _ in pairs}


def fcodes(findings):
    return {f.code for f in findings}


def image(iid, site="absent"):
    im = {"image_id": iid, "path": f"images/{iid.lower()}.bin",
          "sha256": hashlib.sha256(BLOBS[iid]).hexdigest(),
          "license": vp.FIXTURE_LICENSE,
          "attribution": f"FIXTURE credit line for {iid}",
          "source_url": f"fixture://not-an-image/{iid}",
          "diagnosis_ref": "K-D1", "morphology_ref": "K-M1",
          "deidentified_checked": True}
    if site != "absent":
        im["exam_target"] = site
    return im


def build_pack(dst, images, content=False, write_bytes=True):
    """The fixture pack plus the given images, re-signed. content=True
    recasts it as a content pack (fixture terms, test validator) so
    load_case is reachable."""
    shutil.copytree(FIXTURE, dst)
    mpath = os.path.join(dst, "manifest.json")
    with open(mpath, encoding="utf-8") as fh:
        m = json.load(fh)
    if content:
        m["pack_kind"] = "content"
        for obj in m["cases"] + m["personas"] + [m["lexicon"]]:
            obj["status"] = "validated"
            obj["validated_by"] = "TEST-VALIDATOR"
        for im in images:
            im["license"] = "CC0-1.0"
            im["source_url"] = ("https://images.example.test/"
                                + im["image_id"])
    case = m["cases"][0]
    m["images"] = images
    case["image_refs"] = [im["image_id"] for im in images]
    case["validated_sha256"] = jcs.sha256_hex(jcs.case_hash_input(
        case, {im["image_id"]: im["sha256"] for im in images}))
    with open(mpath, "w", encoding="utf-8") as fh:
        json.dump(m, fh, indent=1)
    if write_bytes:
        os.makedirs(os.path.join(dst, "images"), exist_ok=True)
        for im in images:
            with open(os.path.join(dst, im["path"]), "wb") as fh:
                fh.write(BLOBS[im["image_id"]])
    return m


def exam(target):
    return {"kind": "exam", "text": "May I look?", "target": target}


class Patient:
    """A scripted, protocol-following patient role; records every
    context it is handed."""

    def __init__(self):
        self.contexts = []

    def __call__(self, ctx, turn):
        self.contexts.append(json.dumps(ctx))
        if turn["kind"] == "ask":
            return {"text": "FIXTURE reply.", "revealed": []}
        hits = [f for f in ctx["findings"] if f["kind"] == "exam"
                and dr.norm(f["exam_target"]) == dr.norm(turn["target"])]
        if not hits:
            return {"text": ctx["fixed_exam_line"], "revealed": []}
        return {"text": " ".join(f["text"] for f in hits),
                "revealed": [f["finding_id"] for f in hits]}


class DisplayCase(unittest.TestCase):
    images = ("IMG-SITE", "IMG-ANY", "IMG-SCALP")

    def setUp(self):
        self.td = tempfile.mkdtemp()
        self.pack = os.path.join(self.td, "pack")
        self.manifest = build_pack(
            self.pack, [image(i, SITES[i]) for i in self.images])
        self.loaded = dr.load_fixture(self.pack, "FIXTURE-001",
                                      "P-FIX-PLAIN")
        self.patient = Patient()
        self.graded = []
        self.session = dr.Session(self.loaded, self.patient,
                                  self.grader)

    def tearDown(self):
        shutil.rmtree(self.td)

    def grader(self, ctx):
        self.graded.append(json.dumps(ctx))
        return None

    def p(self, iid):
        return os.path.join(self.pack, f"images/{iid.lower()}.bin")

    def shown(self, r):
        return {(e["path"], e["attribution"]) for e in r["display"]}

    def entry(self, iid):
        return (self.p(iid), f"FIXTURE credit line for {iid}")


class BindingTest(DisplayCase):
    def test_matching_exam_reveal_shows_bound_image_with_attribution(self):
        r = self.session.learner(exam("left forearm"))
        self.assertTrue(r["ok"])
        # Image-bound: the neutral framing, never the descriptive text.
        self.assertEqual(r["shown"], "You examine the left forearm.")
        self.assertIn(self.entry("IMG-SITE"), self.shown(r))
        self.assertNotIn(self.entry("IMG-SCALP"), self.shown(r))
        for e in r["display"]:
            self.assertTrue(os.path.isfile(e["path"]))
            self.assertTrue(os.path.realpath(e["path"]).startswith(
                os.path.realpath(self.pack) + os.sep))

    def test_null_target_image_on_first_exam_reveal_only(self):
        r0 = self.session.learner({"kind": "ask", "text": "When did "
                                   "it start?"})
        self.assertEqual(r0["display"], [])
        r1 = self.session.learner(exam("scalp"))
        self.assertEqual(self.shown(r1), {self.entry("IMG-ANY"),
                                          self.entry("IMG-SCALP")})
        r2 = self.session.learner(exam("left forearm"))
        self.assertEqual(self.shown(r2), {self.entry("IMG-SITE")})
        r3 = self.session.learner(exam("scalp"))
        self.assertEqual(self.shown(r3), {self.entry("IMG-SCALP")})

    def test_absent_exam_target_is_unbound(self):
        shutil.rmtree(self.td)
        self.setUp_with(["IMG-SITE", "IMG-ANY"], {"IMG-ANY": "absent"})
        r = self.session.learner(exam("left forearm"))
        self.assertEqual(self.shown(r), {self.entry("IMG-SITE"),
                                         self.entry("IMG-ANY")})

    def setUp_with(self, ids, sites):
        self.td = tempfile.mkdtemp()
        self.pack = os.path.join(self.td, "pack")
        build_pack(self.pack, [image(i, sites.get(i, SITES[i]))
                               for i in ids])
        self.loaded = dr.load_fixture(self.pack, "FIXTURE-001",
                                      "P-FIX-PLAIN")
        self.session = dr.Session(self.loaded, Patient(), self.grader)

    def test_unlisted_site_fixed_line_and_no_display(self):
        r = self.session.learner(exam("right fixture-knee"))
        self.assertTrue(r["ok"])
        self.assertEqual(r["shown"], dr.FIXED_EXAM_LINE)
        self.assertEqual(r["display"], [])
        # An unlisted site is not the first exam reveal: the unbound
        # image still waits for a real reveal.
        r2 = self.session.learner(exam("scalp"))
        self.assertIn(self.entry("IMG-ANY"), self.shown(r2))

    def test_display_never_changes_which_findings_exist(self):
        # Images change how an exam finding is shown (image + neutral
        # framing), never which findings exist or which an exam turn
        # must reveal.
        plain = dr.load_fixture(FIXTURE, "FIXTURE-001", "P-FIX-PLAIN")
        self.assertEqual(self.loaded.case["findings"],
                         plain.case["findings"])
        for target in ("left forearm", "scalp", "right fixture-knee"):
            with_img = Patient()(dr.patient_context(self.loaded),
                                 exam(target))
            without = Patient()(dr.patient_context(plain), exam(target))
            self.assertEqual(with_img["revealed"], without["revealed"])
            self.assertEqual(
                dr.check_patient_turn(self.loaded, exam(target), with_img),
                [])
            self.assertEqual(
                dr.check_patient_turn(plain, exam(target), without), [])


class PayloadTest(DisplayCase):
    def test_payload_is_path_and_attribution_only_no_key(self):
        r1 = self.session.learner(exam("scalp"))
        r2 = self.session.learner(exam("left forearm"))
        entries = r1["display"] + r2["display"]
        self.assertEqual(len(entries), 3)
        self.assertEqual(dr.check_display(self.loaded, entries), [])
        secret = dr.secret_terms(self.loaded.case, self.loaded.lexicon)
        for e in entries:
            self.assertEqual(set(e), {"path", "attribution"})
            rel = os.path.relpath(e["path"], self.pack)
            for term in secret + ["K-D1", "K-M1", "fixture://"]:
                for v in (rel, e["attribution"]):
                    self.assertFalse(contains_term(v, term) or
                                     term in v, (term, v))
        dump = json.dumps(entries)
        for field in ("diagnosis_ref", "morphology_ref", "source_url",
                      "exam_target", "sha256", "license"):
            self.assertNotIn(field, dump)

    def test_check_display_rejects_key_fields_and_terms(self):
        good = {"path": self.p("IMG-SITE"),
                "attribution": "FIXTURE credit line"}
        cases = [
            (dict(good, diagnosis_ref="K-D1"), "DISPLAY_KEY_MATERIAL"),
            (dict(good, morphology_ref="K-M1"), "DISPLAY_KEY_MATERIAL"),
            (dict(good, source_url="fixture://x"), "DISPLAY_KEY_MATERIAL"),
            (dict(good, attribution="credit: FXD plate"),
             "DISPLAY_KEY_MATERIAL"),
            (dict(good, attribution="plate K-D3"), "DISPLAY_KEY_MATERIAL"),
            (dict(good, path=os.path.join(
                self.pack, "images", "fixture-dermatosis.bin")),
             "DISPLAY_KEY_MATERIAL"),
            (dict(good, note="x"), "DISPLAY_SCHEMA"),
            ({"path": good["path"]}, "DISPLAY_SCHEMA"),
        ]
        self.assertEqual(dr.check_display(self.loaded, [good]), [])
        for bad, code in cases:
            with self.subTest(bad=bad):
                self.assertIn(code, codes(dr.check_display(self.loaded,
                                                           [bad])))

    def test_session_refuses_a_display_carrying_key_material(self):
        real = dr.display_entries

        def leaky(*a):
            return [dict(e, diagnosis_ref="K-D1") for e in real(*a)]
        orig, dr.display_entries = dr.display_entries, leaky
        try:
            r = self.session.learner(exam("left forearm"))
        finally:
            dr.display_entries = orig
        self.assertFalse(r["ok"])
        self.assertIsNone(r["shown"])
        self.assertIn("DISPLAY_KEY_MATERIAL", codes(r["codes"]))
        self.assertNotIn("K-D1", self.session.store.dump()
                         .replace('"DISPLAY_KEY_MATERIAL"', ""))


class ContextTest(DisplayCase):
    def test_patient_context_image_free_and_framing_only(self):
        # The same context as without images, except that each
        # image-bound exam finding carries its neutral framing line
        # in place of its descriptive text.
        plain = dr.load_fixture(FIXTURE, "FIXTURE-001", "P-FIX-PLAIN")
        want = dr.patient_context(plain)
        for f in want["findings"]:
            if f["finding_id"] in ("F-E1", "F-E2"):
                f["text"] = dr.exam_framing(f["exam_target"])
        self.assertEqual(dr.patient_context(self.loaded), want)
        # An ask turn exercises the patient role (image-bound exam
        # turns are answered by the Session itself now).
        self.session.learner({"kind": "ask",
                              "text": "When did it start?"})
        self.session.learner(exam("scalp"))
        self.session.learner(exam("left forearm"))
        self.assertTrue(self.patient.contexts)
        for ctx in self.patient.contexts:
            for s in ("images/", ".bin", "credit line", "IMG-",
                      "attribution", "image", "fixture://"):
                self.assertNotIn(s, ctx)

    def test_grader_context_carries_no_display(self):
        self.session.learner(exam("left forearm"))
        self.assertEqual(self.graded, [])
        self.session.commit("fixture morph alpha",
                            ["fixture dermatosis"], "fixture step delta")
        self.session.grade()
        self.assertEqual(len(self.graded), 1)
        for s in ("images/", ".bin", "credit line", "IMG-",
                  "attribution", "fixture://"):
            self.assertNotIn(s, self.graded[0])

    def test_display_is_learner_transcript_only(self):
        self.session.learner(exam("left forearm"))
        store = self.session.store
        shown = [t for t in store.transcript if t.get("role") == "display"]
        self.assertEqual(len(shown), 1)
        self.assertEqual(store.side_channel, [{"revealed": ["F-E1"]}])


class CacheTest(DisplayCase):
    def test_missing_cache_file_refuses_at_load(self):
        os.remove(self.p("IMG-SCALP"))
        with self.assertRaises(dr.LoadRefused) as cm:
            dr.load_fixture(self.pack, "FIXTURE-001", "P-FIX-PLAIN")
        self.assertIn("IMAGE_FILE_MISSING", fcodes(cm.exception.findings))

    def test_missing_cache_file_refuses_in_load_mode(self):
        dst = os.path.join(self.td, "content")
        build_pack(dst, [image(i, SITES[i]) for i in self.images],
                   content=True)
        loaded = dr.load_case(dst, "FIXTURE-001", "P-FIX-PLAIN")
        self.assertFalse(loaded.fixture)
        self.assertEqual(len(loaded.images), 3)
        os.remove(os.path.join(dst, "images", "img-site.bin"))
        with self.assertRaises(dr.LoadRefused) as cm:
            dr.load_case(dst, "FIXTURE-001", "P-FIX-PLAIN")
        self.assertIn("IMAGE_FILE_MISSING", fcodes(cm.exception.findings))

    def test_cache_file_gone_mid_session_fails_closed(self):
        os.remove(self.p("IMG-SITE"))
        r = self.session.learner(exam("left forearm"))
        self.assertFalse(r["ok"])
        self.assertIsNone(r["shown"])
        self.assertIn("IMAGE_CACHE_MISSING", codes(r["codes"]))
        store = self.session.store
        self.assertEqual(store.side_channel, [])
        self.assertNotIn(E1_TEXT, store.dump())
        self.assertEqual(store.results,
                         [{"display_refused": ["IMAGE_CACHE_MISSING"]}])
        self.assertFalse(self.session.exam_shown)

    def test_cache_file_changed_mid_session_fails_closed(self):
        with open(self.p("IMG-ANY"), "wb") as fh:
            fh.write(b"FIXTURE other bytes\n")
        r = self.session.learner(exam("scalp"))
        self.assertFalse(r["ok"])
        self.assertIn("IMAGE_SHA_MISMATCH", codes(r["codes"]))

    def test_unrelated_missing_file_does_not_block_other_sites(self):
        os.remove(self.p("IMG-SITE"))
        r = self.session.learner(exam("scalp"))
        self.assertTrue(r["ok"])


class SchemaTest(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.td)

    def verify(self, images):
        dst = os.path.join(self.td, f"pack{len(os.listdir(self.td))}")
        build_pack(dst, images)
        return fcodes(vp.verify_pack(dst, "fixture"))

    def test_image_with_and_without_exam_target(self):
        self.assertEqual(self.verify([image("IMG-SITE")]), set())
        self.assertEqual(self.verify([image("IMG-ANY", None)]), set())
        self.assertEqual(self.verify([image("IMG-SITE", "left forearm")]),
                         set())
        self.assertEqual(self.verify([image("IMG-SITE",
                                            SITES["IMG-SITE"])]), set())

    def test_exam_target_type_and_resolution(self):
        self.assertIn("SCHEMA_TYPE",
                      self.verify([image("IMG-SITE", 3)]))
        self.assertIn("IMAGE_EXAM_TARGET_UNRESOLVED",
                      self.verify([image("IMG-SITE", "right fixture-knee")]))
        self.assertIn("IMAGE_EXAM_TARGET_UNRESOLVED",
                      self.verify([image("IMG-SITE", "")]))

    def test_manifest_only_checks_the_binding_too(self):
        dst = os.path.join(self.td, "m")
        build_pack(dst, [image("IMG-SITE", "nowhere")], write_bytes=False)
        self.assertIn("IMAGE_EXAM_TARGET_UNRESOLVED",
                      fcodes(vp.verify_manifest(dst, "fixture")))


if __name__ == "__main__":
    unittest.main()
