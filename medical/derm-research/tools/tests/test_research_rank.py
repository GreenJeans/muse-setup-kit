"""Ranking: a deterministic rule score the tool computes; weights
from the source list; demotion never hides; ties by date then
PMID; the model never reorders."""
import os
import random
import sys
import unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)
import research as r  # noqa: E402


def a_run(**weights):
    c = r.load_sources(r.STARTER)
    for k, v in weights.items():
        if k in r.PUB_TYPE_KEYS:
            c["weights"]["pub_type"][k] = v
        else:
            c["weights"][k] = v
    tr = r.FixtureTransport(c)
    return r.fetch(c, r.run_time("2026-12-05T08:00", "UTC"), tr,
                   sleep=lambda s: 0)


def order(run, items=None):
    return [it["pmid"][-2:] for it, _ in r.rank(items or run["items"], run)]


class ScoreTest(unittest.TestCase):
    def test_breakdown(self):
        run = a_run()
        bd = dict((it["pmid"], b) for it, b in r.rank(run["items"], run))
        one = bd["990000001"]
        self.assertEqual(one["source_weight"], 3)
        self.assertEqual(one["source_matches"], 2)
        self.assertEqual(one["source_match_points"], 2)
        self.assertEqual((one["pub_type"], one["pub_type_bonus"]),
                         ("guideline", 3))
        self.assertEqual(one["must_not_miss_hits"],
                         ["fixture must-not-miss term"])
        self.assertEqual(one["must_not_miss_points"], 2)
        self.assertEqual(one["total"], 10)
        # Systematic Review + Meta-Analysis is one class, counted once.
        self.assertEqual(bd["990000008"]["pub_type_bonus"], 2)
        self.assertEqual(bd["990000013"]["demote_points"], 1)

    def test_full_order(self):
        run = a_run()
        self.assertEqual(order(run), ["01", "04", "08", "02", "11", "10",
                                      "14", "07", "03", "12", "06", "05",
                                      "13", "09"])

    def test_demotion_never_hides(self):
        run = a_run(demote=10)
        o = order(run)
        self.assertEqual(len(o), 14)
        self.assertEqual(o[-2:], ["13", "09"])

    def test_reweight_without_rebuild(self):
        run = a_run(rct=10)
        self.assertEqual(order(run)[0], "04")

    def test_tie_break_date_then_pmid(self):
        run = a_run()
        bd = {it["pmid"][-2:]: (b["total"], it["entrez_date"])
              for it, b in r.rank(run["items"], run)}
        # 11 and 10: same score, same date -> higher PMID first.
        self.assertEqual(bd["11"], bd["10"])
        o = order(run)
        self.assertLess(o.index("11"), o.index("10"))
        # 06 (Dec 4) before 05 (Dec 3) at the same score.
        self.assertEqual(bd["06"][0], bd["05"][0])
        self.assertLess(o.index("06"), o.index("05"))

    def test_deterministic_under_input_order(self):
        run = a_run()
        want = order(run)
        items = list(run["items"])
        for seed in range(5):
            random.Random(seed).shuffle(items)
            self.assertEqual(order(run, items), want)

    def test_term_hits_fold_case_on_word_boundaries(self):
        t = r.fold("A FIXTURE Must-Not-Miss Term here")
        self.assertTrue(r.term_hit("fixture must-not-miss term", t))
        self.assertFalse(r.term_hit("fixture must", r.fold("fixture mustard")))


if __name__ == "__main__":
    unittest.main()
