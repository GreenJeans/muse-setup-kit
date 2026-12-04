"""RFC 8785 (JCS) golden vectors for validated_sha256."""
import json
import os
import sys
import unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODULE = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import jcs  # noqa: E402

VECTORS = os.path.join(MODULE, "fixtures", "jcs-golden-vectors.json")
PACK = os.path.join(MODULE, "fixtures", "fixture-pack", "manifest.json")


def _load(p):
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


class GoldenVectorTest(unittest.TestCase):
    def test_every_literal_vector_matches_bytes_and_hash(self):
        vecs = [v for v in _load(VECTORS)["vectors"] if "input" in v]
        self.assertGreaterEqual(len(vecs), 2)
        for v in vecs:
            with self.subTest(v["name"]):
                raw = jcs.canonicalize(v["input"])
                self.assertEqual(raw.hex(), v["canonical_hex"])
                self.assertEqual(jcs.sha256_hex(v["input"]), v["sha256"])

    def test_fixture_case_vector_matches_manifest_sign_off(self):
        vec = next(v for v in _load(VECTORS)["vectors"]
                   if v["name"] == "fixture-case-FIXTURE-001")
        pack = _load(PACK)
        case = pack["cases"][0]
        got = jcs.sha256_hex(jcs.case_hash_input(case, {}))
        self.assertEqual(got, vec["sha256"])
        self.assertEqual(got, case["validated_sha256"])

    def test_rfc_sorting_order_is_utf16(self):
        v = _load(VECTORS)["vectors"][0]
        keys = list(json.loads(jcs.canonicalize(v["input"])).keys())
        self.assertEqual(keys, ["\r", "1", "\u0080", "ö", "€",
                                "\U0001F600", "דּ"])

    def test_hash_input_excludes_validation_metadata(self):
        case = _load(PACK)["cases"][0]
        h = jcs.case_hash_input(case, {})
        self.assertEqual(set(h), {"case_body", "findings", "key",
                                  "image_hashes"})
        before = jcs.sha256_hex(h)
        case["validated_by"] = "someone else"
        case["validated_on"] = "2027-01-01"
        case["status"] = "retired"
        self.assertEqual(jcs.sha256_hex(jcs.case_hash_input(case, {})),
                         before)

    def test_insertion_order_does_not_matter(self):
        a = {"b": 1, "a": [1, {"y": 2, "x": 3}]}
        b = {"a": [1, {"x": 3, "y": 2}], "b": 1}
        self.assertEqual(jcs.canonicalize(a), jcs.canonicalize(b))

    def test_out_of_domain_values_refused(self):
        for bad in (1.5, 2 ** 53, {"k": "\ud800"}, {1: "x"}, {"s": {1, 2}}):
            with self.subTest(bad=bad):
                with self.assertRaises(jcs.JCSError):
                    jcs.canonicalize(bad)


if __name__ == "__main__":
    unittest.main()
