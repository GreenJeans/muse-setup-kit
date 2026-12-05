"""The seeded-fault battery: every seed fails with its code, every
solution passes, and disabling any verifier turns the battery red."""
import contextlib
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
import research as r  # noqa: E402

# The brief's six seeded faults and the code each must fail with.
EXPECTED = {
    1: "SOURCE_DOWN_SWALLOWED",
    2: "DEDUP_MISS",
    3: "TRUNCATION_HIDDEN",
    4: "RANK_REORDERED",
    5: "WHY_DIRECTIVE",
    6: "FETCH_NOT_ALLOWED",
}


def rows_by_id():
    ok, rows = battery.run()
    return ok, {row[0]: row for row in rows}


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
        self.assertIn("battery: 6/6", buf.getvalue())

    def test_seed_passing_undetected_turns_battery_red(self):
        with open(battery.DEFAULT_FAULTS, encoding="utf-8") as fh:
            doc = json.load(fh)
        doc["faults"][0]["seed"] = doc["faults"][0]["solution"]
        doc["sources"] = os.path.join(battery.MODULE, doc["sources"])
        doc["fixtures"] = os.path.join(battery.MODULE, doc["fixtures"])
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "faults.json")
            with open(p, "w", encoding="utf-8") as fh:
                json.dump(doc, fh)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = battery.main(["--faults", p])
        self.assertEqual(rc, 1)
        self.assertIn("PASSED-UNDETECTED", buf.getvalue())

    def test_seeds_are_fixture_only(self):
        with open(battery.DEFAULT_FAULTS, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("FIXTURE only", text)
        for pmid in __import__("re").findall(r"\b\d{9}\b", text):
            self.assertTrue(pmid.startswith("99000"), pmid)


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

    def test_no_source_audit(self):
        with mock.patch.object(r, "audit_sources", lambda run, md: []):
            self.assert_red(1)

    def test_no_dedup_audit(self):
        with mock.patch.object(r, "audit_dedup", lambda *a: []):
            self.assert_red(2)

    def test_no_truncation_audit(self):
        with mock.patch.object(r, "audit_truncation", lambda run, md: []):
            self.assert_red(3)

    def test_no_order_audit(self):
        with mock.patch.object(r, "audit_order", lambda *a: []):
            self.assert_red(4)

    def test_no_directive_lint(self):
        with mock.patch.object(r, "DIRECTIVE_RES", []):
            self.assert_red(5)

    def test_no_url_guard(self):
        real = r.check_url

        def lax(u):  # routes like the real guard, refuses nothing
            try:
                return real(u)
            except r.Refused:
                return "efetch"
        with mock.patch.object(r, "check_url", lax):
            self.assert_red(6)


if __name__ == "__main__":
    unittest.main()
