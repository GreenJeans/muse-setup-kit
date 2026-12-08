"""Image-bound exam findings: the learner sees the image and a neutral
"You examine the <site>." line, never the finding's descriptive text
(the morphology answer key). The text stays grader-side. Text-only
findings (no image bound to their site) are unchanged. Fixture
vocabulary only; image bytes are fictional, in temporary pack copies."""
import json
import os
import shutil
import sys
import tempfile
import unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import derm_rehearsal as dr  # noqa: E402
from test_derm_display import (E1_TEXT, E2_TEXT, FIXTURE, Patient,  # noqa: E402
                               build_pack, codes, exam, image)

FRAMING = "You examine the left forearm."
ANSWER = {"morphology": "fixture morph alpha",
          "differential": ["fixture dermatosis"],
          "next_step": "fixture step delta"}


class Base(unittest.TestCase):
    # image_id -> exam_target; None = unbound.
    sites = {"IMG-SITE": "  Left   FOREARM "}

    def setUp(self):
        self.td = tempfile.mkdtemp()
        self.pack = os.path.join(self.td, "pack")
        build_pack(self.pack, [image(i, s) for i, s in self.sites.items()])
        self.loaded = dr.load_fixture(self.pack, "FIXTURE-001",
                                      "P-FIX-PLAIN")
        self.patient = Patient()
        self.graded = []
        self.session = dr.Session(self.loaded, self.patient,
                                  self.grade_fn)

    def tearDown(self):
        shutil.rmtree(self.td)

    def grade_fn(self, ctx):
        self.graded.append(ctx)
        return None


class ImageBoundRevealTest(Base):
    """(a) image-bound finding -> image + neutral framing only."""

    def test_binding_is_by_site_and_bound_images_only(self):
        self.assertEqual(dr.image_bound_ids(self.loaded), {"F-E1"})
        self.assertEqual(dr.exam_framing("  left   forearm "), FRAMING)

    def test_learner_sees_image_and_framing_only(self):
        r = self.session.learner(exam("left forearm"))
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["shown"], FRAMING)
        self.assertEqual(len(r["display"]), 1)
        self.assertEqual(set(r["display"][0]), {"path", "attribution"})
        self.assertNotIn(dr.norm(E1_TEXT), dr.norm(r["shown"]))
        # Nowhere the session writes, and never in the patient role.
        self.assertNotIn(E1_TEXT, self.session.store.dump())
        for ctx in self.patient.contexts:
            self.assertNotIn(E1_TEXT, ctx)
        patient_rows = [t for t in self.session.store.transcript
                        if t.get("role") == "patient"]
        self.assertEqual(patient_rows, [{"role": "patient",
                                         "text": FRAMING}])
        self.assertEqual(self.session.store.side_channel,
                         [{"revealed": ["F-E1"]}])

    def test_patient_context_carries_framing_not_description(self):
        ctx = dr.patient_context(self.loaded)
        e1 = next(f for f in ctx["findings"] if f["finding_id"] == "F-E1")
        self.assertEqual(e1["text"], dr.exam_framing("left forearm"))
        self.assertNotIn(E1_TEXT, json.dumps(ctx))

    def test_descriptive_text_on_an_image_bound_reveal_is_rejected(self):
        for text in (E1_TEXT,
                     FRAMING + " " + E1_TEXT,
                     "Two coin-sized fixture-teal patches.",
                     "Here, have a look at my arm."):
            with self.subTest(text=text):
                out = {"text": text, "revealed": ["F-E1"]}
                self.assertIn("EXAM_IMAGE_TEXT_LEAK", codes(
                    dr.check_patient_turn(self.loaded,
                                          exam("left forearm"), out)))
    def test_session_emits_framing_itself(self):
        # The Session answers an image-bound exam turn itself: the
        # patient model is never asked, so it can neither stall nor
        # reword the line, and its (leaking) output never lands.
        called = []

        def bad_patient(ctx, turn):
            called.append(turn)
            return {"text": E1_TEXT, "revealed": ["F-E1"]}

        s = dr.Session(self.loaded, bad_patient, self.grade_fn)
        r = s.learner(exam("left forearm"))
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["shown"], FRAMING)
        self.assertEqual(called, [])
        self.assertNotIn(E1_TEXT, s.store.dump())

    def test_unbound_image_warns_without_refusing(self):
        import verify_pack as vp
        pack = os.path.join(self.td, "pack-unbound")
        build_pack(pack, [image("IMG-ANY", None)])
        warnings = []
        findings = vp.verify_pack(pack, "fixture", warnings=warnings)
        self.assertEqual(findings, [])
        self.assertEqual([w.code for w in warnings],
                         ["IMAGE_EXAM_TARGET_UNBOUND"])
        # A bound image (this class's pack) warns about nothing.
        warnings = []
        findings = vp.verify_pack(self.pack, "fixture",
                                  warnings=warnings)
        self.assertEqual(findings, [])
        self.assertEqual(warnings, [])

    def test_framing_matches_under_norm(self):
        out = {"text": "  you examine the LEFT   forearm. ",
               "revealed": ["F-E1"]}
        self.assertEqual(dr.check_patient_turn(
            self.loaded, exam("Left Forearm"), out), [])

    def test_descriptive_text_on_an_ask_turn_is_rejected(self):
        out = {"text": "Well — " + E1_TEXT, "revealed": []}
        self.assertIn("EXAM_IMAGE_TEXT_LEAK", codes(dr.check_patient_turn(
            self.loaded, {"kind": "ask", "text": "What does it look "
                          "like?"}, out)))

    def test_check_display_is_not_widened(self):
        # The display payload stays exactly {path, attribution}: the
        # framing line is the patient's text, not a display field.
        r = self.session.learner(exam("left forearm"))
        e = dict(r["display"][0], text=FRAMING)
        self.assertIn("DISPLAY_SCHEMA", codes(dr.check_display(
            self.loaded, [e])))


class TextOnlyTest(Base):
    """(b) a finding with no image bound to its site: unchanged."""

    # Only an unbound image: it shows on the first exam reveal but
    # binds no finding, so every finding stays text-only.
    sites = {"IMG-ANY": None}

    def test_no_image_bound_findings(self):
        self.assertEqual(dr.image_bound_ids(self.loaded), set())

    def test_patient_context_unchanged(self):
        plain = dr.load_fixture(FIXTURE, "FIXTURE-001", "P-FIX-PLAIN")
        self.assertEqual(dr.patient_context(self.loaded),
                         dr.patient_context(plain))

    def test_text_is_the_finding(self):
        r = self.session.learner(exam("left forearm"))
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["shown"], E1_TEXT)
        r = self.session.learner(exam("scalp"))
        self.assertEqual(r["shown"], E2_TEXT)
        self.assertEqual(r["display"], [])

    def test_no_images_at_all_unchanged(self):
        plain = dr.load_fixture(FIXTURE, "FIXTURE-001", "P-FIX-PLAIN")
        s = dr.Session(plain, Patient(), self.grade_fn)
        r = s.learner(exam("left forearm"))
        self.assertEqual((r["ok"], r["shown"], r["display"]),
                         (True, E1_TEXT, []))
        self.assertEqual(dr.check_patient_turn(
            plain, exam("left forearm"),
            {"text": E1_TEXT, "revealed": ["F-E1"]}), [])

    def test_grader_context_unchanged(self):
        ctx = dr.grader_context(self.loaded, ANSWER)
        self.assertNotIn("exam_observations", ctx)
        self.assertEqual(set(ctx), {"role", "case_id", "key", "lexicon",
                                    "learner_answer"})


class MixedSitesTest(Base):
    """One site image-bound, the other text-only, in one case."""

    sites = {"IMG-SCALP": "scalp"}

    def test_each_site_by_its_own_binding(self):
        self.assertEqual(dr.image_bound_ids(self.loaded), {"F-E2"})
        r1 = self.session.learner(exam("left forearm"))
        self.assertEqual((r1["shown"], r1["display"]), (E1_TEXT, []))
        r2 = self.session.learner(exam("scalp"))
        self.assertEqual(r2["shown"], "You examine the scalp.")
        self.assertEqual(len(r2["display"]), 1)
        self.assertNotIn(E2_TEXT, self.session.store.dump())


class GraderKeyTest(Base):
    """(c) the descriptive text still reaches the grader."""

    def test_full_rehearsal_grader_gets_the_observation(self):
        self.session.learner(exam("left forearm"))
        self.session.commit(*ANSWER.values())
        self.session.grade()
        self.assertEqual(len(self.graded), 1)
        self.assertEqual(self.graded[0]["exam_observations"],
                         [{"finding_id": "F-E1",
                           "exam_target": "left forearm",
                           "text": E1_TEXT}])

    def test_morphology_section_only(self):
        ctx = dr.grader_context(self.loaded, ANSWER, "morphology")
        self.assertEqual([o["text"] for o in ctx["exam_observations"]],
                         [E1_TEXT])
        for s in ("differential", "next_step", "must_not_miss"):
            self.assertNotIn("exam_observations",
                             dr.grader_context(self.loaded, ANSWER, s))

    def test_grading_still_scores_against_the_key(self):
        self.session.learner(exam("left forearm"))
        self.session.commit(*ANSWER.values())
        ctx = dr.grader_context(self.loaded, self.session.answer)
        self.assertIs(ctx["key"], self.loaded.case["key"])


if __name__ == "__main__":
    unittest.main()
