"""Skeleton: disclaimer present, package declared, FIXTURE-only."""
import json
import os
import re
import unittest

MODULE = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
DISCLAIMER_PHRASES = ("educational rehearsal only", "not medical advice",
                      "not clinical decision support")
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".tif", ".tiff",
             ".bmp", ".heic", ".dcm", ".svg")


def read(rel):
    with open(os.path.join(MODULE, rel), encoding="utf-8") as fh:
        return fh.read()


def norm(s):
    s = re.sub(r"^>\s?", "", s, flags=re.M)  # blockquote markers
    return re.sub(r"\s+", " ", s).casefold()


class DisclaimerTest(unittest.TestCase):
    def test_disclaimer_file_carries_all_three_claims(self):
        text = norm(read("templates/disclaimer.md"))
        for p in DISCLAIMER_PHRASES:
            self.assertIn(p, text)

    def test_role_prompts_and_module_md_carry_it(self):
        for rel in ("MODULE.md", "templates/interview-protocol.md",
                    "templates/patient-role-prompt.md",
                    "templates/grader-prompt.md",
                    "templates/rubric-template.md"):
            text = norm(read(rel))
            with self.subTest(rel=rel):
                self.assertIn("educational rehearsal only", text)
                self.assertIn("not medical advice", text)
                self.assertIn("clinical decision support", text)


class PackageTest(unittest.TestCase):
    def declared(self):
        return set(re.findall(r"^  - path: (\S+)$", read("module.yaml"),
                              re.M))

    def shipped(self):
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

    def test_declared_equals_shipped(self):
        self.assertEqual(self.declared(), self.shipped())

    def test_every_file_static_verbatim(self):
        classes = re.findall(r"^    class: (\S+)$", read("module.yaml"), re.M)
        self.assertEqual(set(classes), {"static-verbatim"})

    def test_header_parity(self):
        y, md = read("module.yaml"), read("MODULE.md")
        for field, label in (("reads", "Reads"), ("writes", "Writes"),
                             ("network", "Network"), ("jobs", "Jobs")):
            val = re.search(r'^%s: "(.*)"$' % field, y, re.M).group(1)
            self.assertIn(f"**{label}:** {val}", md)
        self.assertIn("data_classes: [health]", y)
        self.assertIn("action_classes: [none]", y)

    def test_no_image_files_anywhere(self):
        for rel in self.shipped():
            self.assertFalse(rel.lower().endswith(IMAGE_EXT), rel)


class FixtureOnlyTest(unittest.TestCase):
    def test_only_case_is_the_fictional_fixture(self):
        pack = json.loads(read("fixtures/fixture-pack/manifest.json"))
        self.assertEqual(pack["pack_kind"], "fixture")
        self.assertEqual([c["case_id"] for c in pack["cases"]],
                         ["FIXTURE-001"])
        statuses = [c["status"] for c in pack["cases"]] + \
            [p["status"] for p in pack["personas"]] + \
            [pack["lexicon"]["status"]]
        self.assertEqual(set(statuses), {"fixture"})
        self.assertEqual(pack["images"], [])

    def test_every_clinical_slot_is_a_fictional_term(self):
        pack = json.loads(read("fixtures/fixture-pack/manifest.json"))
        terms = []
        key = pack["cases"][0]["key"]
        for area in ("morphology", "differential", "next_step"):
            for it in key[area]:
                terms.append(it["term"])
        terms += [e["term"] for e in pack["lexicon"]["entries"]]
        for t in terms:
            self.assertTrue(t.startswith("fixture "), t)


if __name__ == "__main__":
    unittest.main()
