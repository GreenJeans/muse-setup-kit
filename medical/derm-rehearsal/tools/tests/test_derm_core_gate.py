"""Core Gate (#192): score(section=None) leads with core_pass.

core_pass iff every must-not-miss item is covered, every key.next_step
item is credited, and there are no errors. Morphology and differential
completeness are reported beneath it and never gate it. FIXTURE only:
fictional terms, no clinical content.
"""
import copy
import os
import sys
import unittest

TESTS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TESTS)
from test_derm_roles import GOOD, Base, claim, good_out  # noqa: E402
import derm_rehearsal as dr  # noqa: E402


def replace(out, cid, new):
    out = copy.deepcopy(out)
    out["claims"] = [new if c["claim_id"] == cid else c
                     for c in out["claims"]]
    return out


class CoreGateTest(Base):
    def keyed(self, edit):
        """A copy of the loaded fixture with its key edited in place."""
        loaded = copy.deepcopy(self.loaded)
        edit(loaded.case["key"])
        return loaded

    def test_core_pass_happy_path_and_leads(self):
        self.assertEqual(self.grade(good_out())[0], set())
        s = dr.score(self.loaded, good_out())
        self.assertIs(s["core_pass"], True)
        self.assertEqual(list(s)[0], "core_pass")
        self.assertEqual(s["morphology"], {"credit": 1, "of": 1})
        self.assertEqual(s["differential"], {"credit": 3, "of": 3})

    def test_must_not_miss_miss_fails_despite_full_morphology(self):
        out = replace(good_out(), "C4",
                      claim("C4", "differential", "miss", "K-D3",
                            "fixture must-not-miss gamma", None))
        answer = dict(GOOD, differential=GOOD["differential"][:2])
        self.assertEqual(self.grade(out, answer)[0], set())
        s = dr.score(self.loaded, out)
        self.assertEqual(s["morphology"], {"credit": 1, "of": 1})
        self.assertEqual(s["must_not_miss"], {"covered": 0, "of": 1})
        self.assertIs(s["core_pass"], False)

    def test_next_step_partial_fails_core(self):
        loaded = self.keyed(lambda k: k["next_step"].append(
            {"item_id": "K-N2", "term": "fixture step epsilon",
             "accepted_synonyms": []}))
        s = dr.score(loaded, good_out())
        self.assertEqual(s["next_step"], {"credit": 1, "of": 2})
        self.assertEqual(s["must_not_miss"], {"covered": 1, "of": 1})
        self.assertEqual(s["errors"], [])
        self.assertIs(s["core_pass"], False)

    def test_one_differential_error_fails_core(self):
        out = replace(good_out(), "C3",
                      claim("C3", "differential", "error", "K-D2",
                            "fixture mimic beta", "fixture mimic beta"))
        s = dr.score(self.loaded, out)
        self.assertEqual(s["must_not_miss"], {"covered": 1, "of": 1})
        self.assertEqual(s["next_step"], {"credit": 1, "of": 1})
        self.assertEqual(s["errors"], ["K-D2"])
        self.assertIs(s["core_pass"], False)

    def test_one_contraindicated_error_fails_core(self):
        out = good_out()
        out["claims"].append(claim("C6", "next_step", "error", "LX-T1",
                                   "fixture taboo", "fixture taboo"))
        s = dr.score(self.loaded, out)
        self.assertEqual(s["next_step"], {"credit": 1, "of": 1})
        self.assertEqual(s["errors"], ["LX-T1"])
        self.assertIs(s["core_pass"], False)

    def test_secondary_never_rescues_and_never_gates(self):
        # Full differential and morphology cannot rescue a missed step.
        out = replace(good_out(), "C5",
                      claim("C5", "next_step", "miss", "K-N1",
                            "fixture step delta", None))
        self.assertIs(dr.score(self.loaded, out)["core_pass"], False)
        # Missing morphology and a non-flagged differential item does
        # not fail the gate.
        out = replace(good_out(), "C1",
                      claim("C1", "morphology", "miss", "K-M1",
                            "fixture morph alpha", None))
        out = replace(out, "C2",
                      claim("C2", "differential", "miss", "K-D1",
                            "fixture dermatosis", None))
        s = dr.score(self.loaded, out)
        self.assertEqual(s["morphology"], {"credit": 0, "of": 1})
        self.assertEqual(s["differential"], {"credit": 2, "of": 3})
        self.assertIs(s["core_pass"], True)

    def test_benign_case_reduces_to_next_step_and_no_errors(self):
        def benign(k):
            for it in k["differential"]:
                it["must_not_miss"] = False
        loaded = self.keyed(benign)
        s = dr.score(loaded, good_out())
        self.assertEqual(s["must_not_miss"], {"covered": 0, "of": 0})
        self.assertIs(s["core_pass"], True)
        miss_step = replace(good_out(), "C5",
                            claim("C5", "next_step", "miss", "K-N1",
                                  "fixture step delta", None))
        self.assertIs(dr.score(loaded, miss_step)["core_pass"], False)

    def test_section_scoped_score_unchanged(self):
        for section in dr.SECTIONS:
            s = dr.score(self.loaded, good_out(), section)
            self.assertEqual(set(s), {"section", "credit", "of", "errors"})
            self.assertNotIn("core_pass", s)
            self.assertEqual(dr.verdict(section, s), "pass")
        s = dr.score(self.loaded, good_out(), "must_not_miss")
        self.assertEqual(s, {"section": "must_not_miss", "credit": 1,
                             "of": 1, "errors": []})

    def test_session_result_leads_with_core_verdict(self):
        def patient(ctx, turn):
            return {"text": "Three fixture-weeks ago.", "revealed": ["F-H1"]}

        s = dr.Session(self.loaded, patient, lambda ctx: good_out())
        s.start()
        self.assertTrue(s.commit(**GOOD)["ok"])
        r = s.grade()
        self.assertTrue(r["ok"], r)
        self.assertEqual(list(r)[0], "core_pass")
        self.assertIs(r["core_pass"], True)
        self.assertIs(r["score"]["core_pass"], True)


if __name__ == "__main__":
    unittest.main()
