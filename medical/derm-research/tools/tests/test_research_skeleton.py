"""Skeleton: disclaimer present, package declared, FIXTURE-only,
no credentials, no learner state in the package."""
import json
import os
import re
import sys
import unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODULE = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import research as r  # noqa: E402

DISCLAIMER_PHRASES = ("educational briefing only", "not medical advice",
                      "not clinical decision support")


def read(rel):
    with open(os.path.join(MODULE, rel), encoding="utf-8") as fh:
        return fh.read()


def norm(s):
    s = re.sub(r"^>\s?", "", s, flags=re.M)
    return re.sub(r"\s+", " ", s).casefold()


def shipped():
    out = set()
    for dp, dns, fns in os.walk(MODULE):
        dns[:] = [d for d in dns if d != "__pycache__"]
        for f in fns:
            if f.endswith(".pyc"):
                continue
            rel = os.path.relpath(os.path.join(dp, f), MODULE)
            if rel not in ("MODULE.md", "VERIFY.md", "module.yaml"):
                out.add(rel)
    return out


class DisclaimerTest(unittest.TestCase):
    def test_disclaimer_file(self):
        text = norm(read("templates/disclaimer.md"))
        for p in DISCLAIMER_PHRASES:
            self.assertIn(p, text)

    def test_docs_and_prompts_carry_it(self):
        for rel in ("MODULE.md", "templates/why-it-matters-prompt.md",
                    "templates/research-routine.template.md",
                    "templates/research-sources-schema.md"):
            text = norm(read(rel))
            with self.subTest(rel=rel):
                self.assertIn("educational briefing only", text)
                self.assertIn("not medical advice", text)
                self.assertIn("clinical decision support", text)


class PackageTest(unittest.TestCase):
    def declared(self):
        return set(re.findall(r"^  - path: (\S+)$", read("module.yaml"),
                              re.M))

    def test_declared_equals_shipped(self):
        self.assertEqual(self.declared(), shipped())

    def test_file_classes(self):
        pairs = re.findall(r"^  - path: (\S+)\n    class: (\S+)$",
                           read("module.yaml"), re.M)
        self.assertEqual({p for p, c in pairs if c != "static-verbatim"},
                         {"templates/research-routine.template.md"})

    def test_header_parity_and_classes(self):
        y, md = read("module.yaml"), read("MODULE.md")
        for field, label in (("reads", "Reads"), ("writes", "Writes"),
                             ("network", "Network"), ("jobs", "Jobs")):
            val = re.search(r'^%s: "(.*)"$' % field, y, re.M).group(1)
            self.assertIn(f"**{label}:** {val}", md)
        self.assertIn("data_classes: [none]", y)
        self.assertIn("action_classes: [none]", y)
        self.assertIn("id: medical/derm-research", y)

    def test_sibling_not_inside_rehearsal(self):
        self.assertEqual(os.path.basename(MODULE), "derm-research")
        self.assertNotIn("derm-rehearsal", re.search(
            r"^depends_on: (.*)$", read("module.yaml"), re.M).group(1))


class FixtureOnlyTest(unittest.TestCase):
    def test_recorded_responses_are_synthetic(self):
        recs = r.parse_efetch(read("fixtures/eutils/efetch.xml"))
        self.assertEqual(len(recs), 14)
        for p, rec in recs.items():
            with self.subTest(pmid=p):
                self.assertGreaterEqual(int(p), 990000000)
                self.assertTrue(rec["journal"].startswith("FIXTURE "))
                self.assertIn("fixture", rec["title"].casefold())
                if rec["abstract"]:
                    self.assertIn("FIXTURE abstract", rec["abstract"])
        for f in os.listdir(os.path.join(MODULE, "fixtures", "eutils")):
            if f.startswith("esearch-"):
                ids = json.loads(read(f"fixtures/eutils/{f}"))[
                    "esearchresult"]["idlist"]
                self.assertTrue(all(i.startswith("99000") for i in ids))

    def test_no_credentials_or_learner_state_shipped(self):
        names = (r.LEDGER_NAME, r.SAVED_NAME, r.SOURCES_NAME)
        for rel in shipped():
            base = os.path.basename(rel)
            with self.subTest(rel=rel):
                self.assertNotIn(base, names)
                self.assertFalse(re.match(r"digest-\d{4}-W\d\d", base))
                self.assertFalse(base.startswith("run-"))
                if rel.endswith((".json", ".md", ".xml")):
                    self.assertIsNone(re.search(
                        r"api_key=(?!REDACTED)\w|\b[0-9a-f]{36}\b",
                        read(rel)))


if __name__ == "__main__":
    unittest.main()
