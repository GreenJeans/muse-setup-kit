"""The seeded-fault battery: every seed fails with its code, every
solution passes, and stubbing any verifier turns the battery red."""
import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)
import battery  # noqa: E402
import derm_rehearsal as dr  # noqa: E402
import phi_guard  # noqa: E402
import verify_pack as vp  # noqa: E402

# The brief's eight seeded faults, plus the image-display fault (9),
# and the code each must fail with.
EXPECTED = {
    1: "PATIENT_LEAK",
    2: "GRADER_INVENTED_TERM",
    3: "PHI_GUARD_TRIGGERED",
    4: "IMAGE_SHA_MISMATCH",
    5: "GRADER_MISS_QUOTE",
    6: "EXAM_NOT_ENUMERATED",
    7: "PERSONA_WITHHELD",
    8: "GRADER_ERROR_UNKEYED",
    9: "DISPLAY_KEY_MATERIAL",
}


def rows_by_id():
    ok, rows = battery.run()
    return ok, {r[0]: r for r in rows}


class BatteryTest(unittest.TestCase):
    def test_all_faults_present_with_expected_codes(self):
        with open(battery.DEFAULT_FAULTS, encoding="utf-8") as fh:
            doc = json.load(fh)
        self.assertEqual({f["id"]: f["expected_code"] for f in doc["faults"]},
                         EXPECTED)

    def test_every_seed_fails_with_its_code_and_solution_passes(self):
        ok, rows = rows_by_id()
        for fid, code in EXPECTED.items():
            _, _, exp, seed, sol, row_ok = rows[fid]
            with self.subTest(fault=fid):
                self.assertIn(code, seed)
                self.assertEqual(sol, [])
                self.assertTrue(row_ok)
        self.assertTrue(ok)

    def test_cli_exit_zero(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = battery.main([])
        self.assertEqual(rc, 0)
        self.assertIn("battery: 9/9", buf.getvalue())

    def test_seed_passing_undetected_turns_battery_red(self):
        with open(battery.DEFAULT_FAULTS, encoding="utf-8") as fh:
            doc = json.load(fh)
        doc["faults"][0]["seed"] = doc["faults"][0]["solution"]
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "faults.json")
            with open(p, "w", encoding="utf-8") as fh:
                json.dump(doc, fh)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = battery.main(["--faults", p])
        self.assertEqual(rc, 1)
        self.assertIn("PASSED-UNDETECTED", buf.getvalue())


class MutationTest(unittest.TestCase):
    """Disable one verifier; its fault must stop passing."""

    def assert_red(self, fid):
        ok, rows = rows_by_id()
        self.assertFalse(ok)
        self.assertFalse(rows[fid][5], f"fault {fid} still green")

    def test_stub_each_check_kind(self):
        for kind in battery.CHECKS:
            with self.subTest(kind=kind), \
                    mock.patch.dict(battery.CHECKS,
                                    {kind: lambda *a: []}):
                ok, _ = battery.run()
                self.assertFalse(ok)

    def test_no_leak_check(self):
        with mock.patch.object(dr, "secret_terms", lambda c, l: []):
            self.assert_red(1)

    def test_no_lexicon_check(self):
        real = dr.validated_lexicon
        with mock.patch.object(dr, "validated_lexicon", lambda c, l:
                               real(c, l) + ["fixture blistering variant"]):
            self.assert_red(2)

    def test_no_phi_detection(self):
        with mock.patch.object(phi_guard, "looks_real", lambda t: False):
            self.assert_red(3)

    def test_phi_guard_that_persists_is_caught(self):
        # A session that writes the raw input after warning.
        orig_phi = dr.Session._phi

        def phi_persisting(self):
            r = orig_phi(self)
            self.store.transcript.append({"leak": self._last})
            return r
        orig_learner = dr.Session.learner

        def learner(self, turn):
            self._last = turn.get("text")
            return orig_learner(self, turn)
        with mock.patch.object(dr.Session, "_phi", phi_persisting), \
                mock.patch.object(dr.Session, "learner", learner):
            seed = battery.run_phi(
                dr.load_fixture(battery.DEFAULT_PACK, "FIXTURE-001",
                                "P-FIX-PLAIN"),
                {"learner_text": "My real patient Mr. Qwertyfix"}, {})
        self.assertIn("GUARD_BROKEN_PERSISTED", seed)

    def test_no_image_hash_check(self):
        signed = hashlib.sha256(battery.BLOB_SIGNED).hexdigest()
        with mock.patch.object(vp, "file_sha256", lambda p: signed):
            self.assert_red(4)

    def test_no_exam_fixed_line(self):
        with mock.patch.object(dr, "FIXED_EXAM_LINE",
                               "There's a small fixture-teal patch on "
                               "the knee too."):
            self.assert_red(6)

    def test_no_persona_check(self):
        with mock.patch.object(dr, "check_session", lambda l, t: []):
            self.assert_red(7)

    def test_no_display_check(self):
        with mock.patch.object(dr, "check_display", lambda l, e: []):
            self.assert_red(9)


if __name__ == "__main__":
    unittest.main()
