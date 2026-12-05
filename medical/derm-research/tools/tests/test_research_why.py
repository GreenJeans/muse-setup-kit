"""The "why it matters" line: model input is title + abstract +
score breakdown only, top N only; the lint refuses directive
phrasing but not descriptive nouns; two distinct fallbacks; the
model never reorders. Fixture vocabulary only."""
import os
import sys
import unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)
import research as r  # noqa: E402


def a_run(**kw):
    c = r.load_sources(r.STARTER)
    c.update(kw)
    tr = r.FixtureTransport(c)
    return r.fetch(c, r.run_time("2026-12-05T08:00", "UTC"), tr,
                   sleep=lambda s: 0)


GOOD = ("Relevant because: consensus statement on a must-not-miss "
        "fixture topic.")


class LintTest(unittest.TestCase):
    def test_directive_phrasing_refused(self):
        bad = [
            "Clinicians should read this before clinic.",
            "Patients must stop fixture agent beta.",
            "Shows you ought to recheck fixture levels.",
            "Treat fixture topic alpha with fixture agent beta.",
            "Treating resistant cases with fixture agent beta works.",
            "Prescribe fixture agent beta first.",
            "Suggests prescribing fixture agent beta earlier.",
            "Start fixture therapy at first visit.",
            "Begin systemic treatment sooner per this trial.",
            "Switch your patients to fixture agent beta.",
            "Give fixture agent beta 10 mg daily.",
            "Gives 2.5 mg of fixture agent beta.",
            "Use fixture agent beta for fixture topic alpha.",
            "Consider starting fixture agent beta.",
            "Avoid fixture agent beta in fixture cohorts.",
            "Discontinue fixture agent beta after a month.",
            "The panel recommends that clinicians test earlier.",
            "Patients need to be screened for fixture topic alpha.",
        ]
        for line in bad:
            with self.subTest(line=line):
                self.assertIn("WHY_DIRECTIVE", r.codes(r.lint_why(line)))

    def test_descriptive_relevance_passes(self):
        good = [
            GOOD,
            "Updated FIXTURE guideline revising first-line staging "
            "recommendations.",
            "Relevant because: guideline update on a must-not-miss topic.",
            "Randomized FIXTURE comparison of two treatment strategies in "
            "a followed journal.",
            "Pooled analysis matching two followed sources; a therapy "
            "comparison relevant to board review.",
            "Treatment outcomes registry for fixture topic alpha.",
            "Reports dosing variation across fixture cohorts.",
        ]
        for line in good:
            with self.subTest(line=line):
                self.assertEqual(r.lint_why(line), [])

    def test_length_cap(self):
        self.assertEqual(r.lint_why(" ".join(["word"] * 25)), [])
        self.assertEqual(r.codes(r.lint_why(" ".join(["word"] * 26))),
                         ["WHY_TOO_LONG"])

    def test_links_and_shape(self):
        for line in ("See https://fulltext.example/x",
                     "Free copy at fixture-mirror.org",
                     "[read](x)", "www.fixture.test copy"):
            with self.subTest(line=line):
                self.assertIn("WHY_LINK", r.codes(r.lint_why(line)))
        self.assertEqual(r.codes(r.lint_why("")), ["WHY_EMPTY"])
        self.assertEqual(r.codes(r.lint_why(None)), ["WHY_EMPTY"])
        self.assertIn("WHY_SCHEMA", r.codes(r.lint_why("one\ntwo")))


class InputTest(unittest.TestCase):
    def test_inputs_are_title_abstract_breakdown_only(self):
        run = a_run()
        ranked = r.rank(run["items"], run)
        ins = r.why_inputs(ranked, 25)
        self.assertTrue(ins)
        for x in ins:
            self.assertEqual(set(x), {"pmid", "title", "abstract",
                                      "score_breakdown"})
            self.assertTrue(x["abstract"])
        # 990000002 has no abstract: never sent.
        self.assertNotIn("990000002", [x["pmid"] for x in ins])
        self.assertEqual(len(ins), 13)

    def test_top_n_caps_the_inputs(self):
        run = a_run(why_top_n=3)
        ranked = r.rank(run["items"], run)
        self.assertEqual([x["pmid"][-2:] for x in r.why_inputs(ranked, 3)],
                         ["01", "04", "08"])


class OutputTest(unittest.TestCase):
    REQ = ["990000001", "990000004", "990000008"]

    def rows(self, *pmids):
        return {"lines": [{"pmid": p, "line": GOOD} for p in pmids]}

    def test_clean(self):
        self.assertEqual(r.check_why_output(self.REQ, self.rows(*self.REQ)),
                         [])
        # Leaving an item out is allowed (it gets the metadata line).
        self.assertEqual(r.check_why_output(self.REQ, self.rows(
            "990000001", "990000008")), [])

    def test_reorder_unknown_duplicate_schema(self):
        c = r.codes
        self.assertEqual(c(r.check_why_output(self.REQ, self.rows(
            "990000008", "990000001"))), ["WHY_REORDERED"])
        self.assertEqual(c(r.check_why_output(self.REQ, self.rows(
            "990000001", "990000002"))), ["WHY_UNKNOWN_PMID"])
        self.assertEqual(c(r.check_why_output(self.REQ, self.rows(
            "990000001", "990000001"))), ["WHY_DUPLICATE"])
        for bad in ([], {"lines": [], "order": []},
                    {"lines": [{"pmid": "990000001", "line": GOOD,
                                "rank": 1}]}):
            with self.subTest(bad=bad):
                self.assertIn("WHY_SCHEMA", c(r.check_why_output(self.REQ,
                                                                 bad)))


class AssignTest(unittest.TestCase):
    def assign(self, out, **kw):
        run = a_run(**kw)
        ranked = r.rank(run["items"], run)
        whys, findings = r.assign_why(ranked, run, out)
        return ranked, whys, findings

    def test_kinds(self):
        out = {"lines": [
            {"pmid": "990000001", "line": GOOD},
            {"pmid": "990000004", "line": "Clinicians should switch now."},
            {"pmid": "990000002", "line": GOOD},  # never asked: no abstract
        ]}
        ranked, whys, findings = self.assign(out)
        k = {it["pmid"][-2:]: w for (it, _), w in zip(ranked, whys)}
        self.assertEqual(k["01"], {"kind": "generated", "line": GOOD,
                                   "codes": []})
        self.assertEqual(k["04"]["kind"], "lint_refused")
        self.assertEqual(k["04"]["line"], r.FALLBACK_LINT_REFUSED)
        self.assertIn("WHY_DIRECTIVE", k["04"]["codes"])
        self.assertEqual(k["02"]["kind"], "no_abstract")
        self.assertEqual(k["02"]["line"], r.FALLBACK_NO_ABSTRACT)
        self.assertEqual(k["08"]["kind"], "metadata")
        self.assertTrue(k["08"]["line"].startswith("Matched: "))
        self.assertIn("WHY_UNKNOWN_PMID", r.codes(findings))

    def test_two_distinct_fallbacks(self):
        self.assertNotEqual(r.FALLBACK_NO_ABSTRACT, r.FALLBACK_LINT_REFUSED)
        self.assertIn("abstract", r.FALLBACK_NO_ABSTRACT)
        self.assertIn("lint", r.FALLBACK_LINT_REFUSED)

    def test_past_top_n_gets_metadata_line(self):
        out = {"lines": [{"pmid": "990000001", "line": GOOD},
                         {"pmid": "990000011", "line": GOOD}]}
        ranked, whys, findings = self.assign(out, why_top_n=3)
        self.assertEqual(whys[0]["kind"], "generated")
        self.assertTrue(all(w["kind"] == "metadata" for w in whys[3:]))
        self.assertIn("WHY_UNKNOWN_PMID", r.codes(findings))

    def test_metadata_line_shape(self):
        _, whys, _ = self.assign(None)
        self.assertEqual(whys[0]["line"],
                         "Matched: FIXTURE Journal A + FIXTURE query "
                         "alpha, guideline, must-not-miss: fixture "
                         "must-not-miss term")

    def test_model_order_never_changes_the_ranking(self):
        req = ["990000001", "990000004", "990000008"]
        fwd = self.assign({"lines": [{"pmid": p, "line": GOOD}
                                     for p in req]})
        rev = self.assign({"lines": [{"pmid": p, "line": GOOD}
                                     for p in reversed(req)]})
        self.assertEqual([i["pmid"] for i, _ in fwd[0]],
                         [i["pmid"] for i, _ in rev[0]])
        self.assertEqual(fwd[1], rev[1])
        self.assertIn("WHY_REORDERED", r.codes(rev[2]))


if __name__ == "__main__":
    unittest.main()
