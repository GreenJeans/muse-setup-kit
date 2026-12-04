"""Patient/grader split: leak, enumerated exam, persona, grader rules."""
import copy
import json
import os
import sys
import unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODULE = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import derm_rehearsal as dr  # noqa: E402

PACK = os.path.join(MODULE, "fixtures", "fixture-pack")
GOOD = {"morphology": "fixture morph alpha",
        "differential": ["fixture dermatosis", "fixture mimic beta",
                         "fixture must-not-miss gamma"],
        "next_step": "fixture step delta"}


def claim(cid, area, kind, ref, term, quote):
    return {"claim_id": cid, "rubric_area": area, "kind": kind,
            "key_ref": ref, "term": term, "answer_quote": quote,
            "comment": "FIXTURE claim."}


def good_out():
    return {"case_id": "FIXTURE-001",
            "attending_feedback": "FIXTURE feedback.",
            "claims": [
                claim("C1", "morphology", "credit", "K-M1",
                      "fixture morph alpha", "fixture morph alpha"),
                claim("C2", "differential", "credit", "K-D1",
                      "fixture dermatosis", "fixture dermatosis"),
                claim("C3", "differential", "credit", "K-D2",
                      "fixture mimic beta", "fixture mimic beta"),
                claim("C4", "differential", "credit", "K-D3",
                      "fixture must-not-miss gamma",
                      "fixture must-not-miss gamma"),
                claim("C5", "next_step", "credit", "K-N1",
                      "fixture step delta", "fixture step delta")]}


def codes(pairs):
    return {c for c, _ in pairs}


class Base(unittest.TestCase):
    def setUp(self):
        self.loaded = dr.load_fixture(PACK, "FIXTURE-001", "P-FIX-PLAIN")

    def grade(self, out, answer=GOOD):
        f, w = dr.check_grader_output(self.loaded, answer, out)
        return codes(f), w


class LoaderTest(unittest.TestCase):
    def test_loader_refuses_the_fixture(self):
        with self.assertRaises(dr.LoadRefused) as cm:
            dr.load_case(PACK, "FIXTURE-001", "P-FIX-PLAIN")
        self.assertIn("FIXTURE_REFUSED",
                      {f.code for f in cm.exception.findings})


class PatientTest(Base):
    def test_context_carries_no_key(self):
        ctx = json.dumps(dr.patient_context(self.loaded))
        self.assertNotIn('"key"', ctx)
        for term in dr.secret_terms(self.loaded.case, self.loaded.lexicon):
            self.assertNotIn(term.casefold(), ctx.casefold(), term)

    def test_schema(self):
        t = {"kind": "ask", "text": "When did it start?"}
        for bad in ("text", {"text": "x"}, {"text": "x", "revealed": [],
                                             "diagnosis": "y"}):
            self.assertEqual(codes(dr.check_patient_turn(self.loaded, t, bad)),
                             {"PATIENT_SCHEMA"})

    def test_leak_by_synonym_and_id(self):
        t = {"kind": "ask", "text": "What is it?"}
        for text in ("Someone said FXD.", "Is it K-D3?",
                     "They mentioned fixture treatment zeta."):
            self.assertIn("PATIENT_LEAK", codes(dr.check_patient_turn(
                self.loaded, t, {"text": text, "revealed": []})), text)

    def test_unknown_finding(self):
        t = {"kind": "ask", "text": "Anything else?"}
        self.assertIn("PATIENT_UNKNOWN_FINDING", codes(dr.check_patient_turn(
            self.loaded, t, {"text": "No.", "revealed": ["F-H9"]})))

    def test_enumerated_exam_must_reveal_its_finding(self):
        t = {"kind": "exam", "text": "Let me look.", "target": "Left  Forearm"}
        ok = {"text": "Two coin-sized fixture-teal patches.",
              "revealed": ["F-E1"]}
        self.assertEqual(dr.check_patient_turn(self.loaded, t, ok), [])
        self.assertIn("EXAM_FINDING_WITHHELD", codes(dr.check_patient_turn(
            self.loaded, t, {"text": "Nothing.", "revealed": []})))

    def test_exam_findings_only_through_exam(self):
        t = {"kind": "ask", "text": "What does the scalp look like?"}
        self.assertIn("EXAM_REVEALED_WITHOUT_EXAM", codes(
            dr.check_patient_turn(self.loaded, t, {"text": "Clear.",
                                                   "revealed": ["F-E2"]})))

    def test_fixed_line_exact_for_unenumerated_site(self):
        t = {"kind": "exam", "text": "Let me look.", "target": "back"}
        self.assertEqual(dr.check_patient_turn(self.loaded, t, {
            "text": "unremarkable / not available", "revealed": []}), [])
        self.assertIn("EXAM_NOT_ENUMERATED", codes(dr.check_patient_turn(
            self.loaded, t, {"text": "Looks normal.", "revealed": []})))

    def test_persona_withheld_only_when_asked(self):
        lt = {"kind": "ask", "text": "Do the patches itch?"}
        out = {"text": "Why?", "revealed": []}
        self.assertEqual(codes(dr.check_session(self.loaded, [(lt, out)])),
                         {"PERSONA_WITHHELD"})
        self.assertEqual(dr.check_session(self.loaded, [(
            {"kind": "ask", "text": "Where do you work?"},
            {"text": "Fixture-maker.", "revealed": []})]), [])


class GraderTest(Base):
    def test_good_output_passes_and_scores_by_code(self):
        f, w = self.grade(good_out())
        self.assertEqual(f, set())
        s = dr.score(self.loaded, good_out())
        self.assertEqual(s["differential"], {"credit": 3, "of": 3})
        self.assertEqual(s["must_not_miss"], {"covered": 1, "of": 1})
        self.assertEqual(s["errors"], [])

    def test_schema_extra_field_rejected(self):
        out = good_out()
        out["score"] = 100
        self.assertEqual(self.grade(out)[0], {"GRADER_SCHEMA"})
        out = good_out()
        out["claims"][0]["confidence"] = "high"
        self.assertIn("GRADER_SCHEMA", self.grade(out)[0])

    def test_quote_verbatim_with_normalization(self):
        ans = dict(GOOD, morphology="“Fixture  Morph Alpha”")
        out = good_out()
        out["claims"][0]["answer_quote"] = '"fixture morph alpha"'
        self.assertEqual(self.grade(out, ans)[0], set())
        out["claims"][0]["answer_quote"] = "fixture morph alpha, scaly"
        self.assertIn("GRADER_QUOTE_NOT_VERBATIM", self.grade(out, ans)[0])

    def test_credit_needs_a_quote_naming_the_item(self):
        out = good_out()
        out["claims"][1]["answer_quote"] = None
        self.assertIn("GRADER_QUOTE_MISSING", self.grade(out)[0])
        out = good_out()
        out["claims"][1]["answer_quote"] = "fixture mimic beta"
        self.assertIn("GRADER_CREDIT_UNSUPPORTED", self.grade(out)[0])

    def test_miss_contradicted_by_answer(self):
        out = good_out()
        out["claims"][2] = claim("C3", "differential", "miss", "K-D2",
                                 "fixture mimic beta", None)
        self.assertIn("GRADER_MISS_CONTRADICTED", self.grade(out)[0])

    def test_every_key_item_covered_once(self):
        out = good_out()
        del out["claims"][4]
        self.assertIn("GRADER_KEY_ITEM_UNCOVERED", self.grade(out)[0])
        out = good_out()
        out["claims"].append(copy.deepcopy(out["claims"][0]))
        self.assertIn("GRADER_DUPLICATE_CLAIM", self.grade(out)[0])

    def test_error_through_contraindicated_id(self):
        ans = dict(GOOD, next_step="fixture step delta, then FTZ")
        out = good_out()
        out["claims"][4]["answer_quote"] = "fixture step delta"
        out["claims"].append(claim("C6", "next_step", "error", "LX-T1",
                                   "FTZ", "then FTZ"))
        self.assertEqual(self.grade(out, ans)[0], set())
        self.assertEqual(dr.score(self.loaded, out)["errors"], ["LX-T1"])

    def test_error_through_unkeyed_ref_rejected(self):
        out = good_out()
        out["claims"].append(claim("C6", "differential", "error", "LX-D1",
                                   "fixture distractor epsilon", "x"))
        self.assertEqual(self.grade(out)[0], {"GRADER_ERROR_UNKEYED"})

    def test_differential_error_needs_differential_area(self):
        out = good_out()
        out["claims"][2] = claim("C3", "next_step", "error", "K-D2",
                                 "fixture mimic beta", "fixture mimic beta")
        self.assertIn("GRADER_AREA_MISMATCH", self.grade(out)[0])
        out["claims"][2]["rubric_area"] = "differential"
        self.assertEqual(self.grade(out)[0], set())

    def test_contraindicated_error_pinned_to_next_step(self):
        ans = dict(GOOD, next_step="fixture step delta, then FTZ")
        out = good_out()
        out["claims"][4]["answer_quote"] = "fixture step delta"
        out["claims"].append(claim("C6", "differential", "error", "LX-T1",
                                   "FTZ", "then FTZ"))
        self.assertEqual(self.grade(out, ans)[0], {"GRADER_AREA_MISMATCH"})

    def test_contraindicated_error_deduplicated(self):
        ans = dict(GOOD, next_step="fixture step delta, then FTZ")
        out = good_out()
        out["claims"][4]["answer_quote"] = "fixture step delta"
        out["claims"].append(claim("C6", "next_step", "error", "LX-T1",
                                   "FTZ", "then FTZ"))
        out["claims"].append(claim("C7", "next_step", "error", "LX-T1",
                                   "FTZ", "then FTZ"))
        self.assertEqual(self.grade(out, ans)[0], {"GRADER_DUPLICATE_CLAIM"})

    def test_claim_id_non_empty_unique_string(self):
        out = good_out()
        out["claims"][1]["claim_id"] = "C1"
        self.assertEqual(self.grade(out)[0], {"GRADER_DUPLICATE_CLAIM_ID"})
        for bad in ("", "   ", None, 7, ["C2"]):
            out = good_out()
            out["claims"][1]["claim_id"] = bad
            with self.subTest(claim_id=bad):
                self.assertIn("GRADER_SCHEMA", self.grade(out)[0])

    def test_credit_and_error_on_one_item_is_a_duplicate(self):
        out = good_out()
        out["claims"].append(claim("C6", "differential", "error", "K-D2",
                                   "fixture mimic beta", "fixture mimic beta"))
        self.assertEqual(self.grade(out)[0], {"GRADER_DUPLICATE_CLAIM"})

    def test_two_errors_on_one_differential_ref_fail(self):
        out = good_out()
        out["claims"][2] = claim("C3", "differential", "error", "K-D2",
                                 "fixture mimic beta", "fixture mimic beta")
        out["claims"].append(claim("C6", "differential", "error", "K-D2",
                                   "fixture mimic beta", "fixture mimic beta"))
        self.assertEqual(self.grade(out)[0], {"GRADER_DUPLICATE_CLAIM"})

    def test_term_must_match_key_ref(self):
        out = good_out()
        out["claims"][1]["term"] = "fixture mimic beta"
        self.assertIn("GRADER_TERM_KEY_MISMATCH", self.grade(out)[0])

    def test_unvetted_prose_is_a_warning_not_a_finding(self):
        out = good_out()
        out["attending_feedback"] = "Also consider fixturoid syndrome."
        f, w = self.grade(out)
        self.assertEqual(f, set())
        self.assertEqual([c for c, _ in w], ["PROSE_TERM_UNVETTED"])

    def test_unkeyed_learner_term_gets_neutral_note(self):
        ans = dict(GOOD, differential=GOOD["differential"] +
                   ["fixture lookalike eta"])
        notes = dr.unkeyed_notes(self.loaded, ans)
        self.assertEqual(len(notes), 1)
        self.assertIn("fixture lookalike eta", notes[0])
        self.assertIn("discuss with your attending", notes[0])


class SessionFlowTest(Base):
    def test_disclaimer_first_grade_only_after_commit(self):
        graded = []

        def grader(ctx):
            graded.append(ctx)
            return good_out()

        def patient(ctx, turn):
            if turn["kind"] == "exam":
                return {"text": "Two fixture-teal patches.",
                        "revealed": ["F-E1"]}
            return {"text": "Three fixture-weeks ago.", "revealed": ["F-H1"]}

        s = dr.Session(self.loaded, patient, grader)
        first = s.start()
        self.assertIn(dr.disclaimer(), first)
        self.assertEqual(s.grade()["codes"][0][0], "GRADER_BEFORE_COMMIT")
        self.assertEqual(graded, [])
        self.assertTrue(s.learner({"kind": "ask",
                                   "text": "When did it start?"})["ok"])
        self.assertTrue(s.learner({"kind": "exam", "text": "Look",
                                   "target": "left forearm"})["ok"])
        self.assertTrue(s.commit(**GOOD)["ok"])
        r = s.grade()
        self.assertTrue(r["ok"], r)
        self.assertEqual(len(graded), 1)
        self.assertNotIn("revealed", json.dumps(s.store.transcript))

    def test_rejected_patient_output_never_shown_or_stored(self):
        s = dr.Session(self.loaded, lambda c, t: {
            "text": "It's fixture dermatosis.", "revealed": []},
            lambda c: None)
        s.start()
        r = s.learner({"kind": "ask", "text": "What is it?"})
        self.assertFalse(r["ok"])
        self.assertIsNone(r["shown"])
        self.assertNotIn("fixture dermatosis", s.store.dump())


if __name__ == "__main__":
    unittest.main()
