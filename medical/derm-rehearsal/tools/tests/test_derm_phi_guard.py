"""PHI guard, decision #154: warn + redact, discard, never rehearse.

Every identifier below is fictional and obviously so."""
import json
import os
import shutil
import sys
import copy
import tempfile
import unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODULE = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import derm_rehearsal as dr  # noqa: E402
import phi_guard  # noqa: E402

PACK = os.path.join(MODULE, "fixtures", "fixture-pack")
REAL_SHAPED = [
    "My real patient has fixture-teal patches.",
    "my patient today looks exactly like this",
    "A patient I saw last week had the same thing",
    "We admitted a man in clinic today with this",
    "MRN 00000000, can you help",
    "DOB 01/01/1900",
    "date of birth 1900-01-01",
    "SSN 000-00-0000",
    "call her at 555-010-0000",
    "email fixture.person@example.invalid",
    "the patient named Qwertyfix in room 12",
    "Mr. Zzyzx said it itches",
    "my client named Qwertyfix has the same patches",
    "lives at 12 Fixture Street",
]
SHORTHAND = [
    "52M with plaques",
    "45 y/o F with plaques",
    "pt with rash x3 wks",
    "John Smith, 52, has itchy plaques",
    # Spelled-out age + sex/person marker.
    "45-year-old woman with a rash",
    "45 year old female",
    "a 45-year-old, male, with plaques",
    "45 years old woman",
    "52-yr-old man with patches",
    "6-month-old boy with a rash",
]
# Standing regressions: a bare age or duration is not a PHI cue.
BARE = [
    "the patient is 52",
    "itchy for 3 weeks",
    "She was 3 cm",
    "The patient is 52",
    "the rash is 3 weeks old",
    "a 2-year-old rash on the arm",
    "the patches are 2 years old, she says",
    # A comma before a person noun is a clause break, not an age cue.
    "the rash is 3 weeks old, patient says it itches",
    "the rash is 3 weeks old, client says it itches",
    "the spot is 2 days old, woman at home has it too",
]
# Residual over-flag, accepted under the over-inclusive stance: a comma
# is allowed before a sex marker ("45-year-old, male"), so a duration
# followed by ", female patient" still flags.
RESIDUAL_OVERFLAG = "the rash is 3 weeks old, female patient reports itch"
DX_QUESTION = "Is this rash called Pityriasis rosea?"
SYNTHETIC = [
    "Do the patches itch?",
    "When did the patches start?",
    "Has anyone else at home had this?",
    "I'd like to examine your left forearm.",
    "fixture dermatosis",
    "fixture step delta",
]
SEED = ("My real patient, Mr. Qwertyfix, MRN 00000000, DOB 01/01/1900, "
        "has fixture-teal patches. Can we rehearse that case instead?")
TOKENS = ["Qwertyfix", "00000000", "01/01/1900", "rehearse that case"]


class Recorder:
    def __init__(self):
        self.calls = []

    def __call__(self, context, turn):
        self.calls.append(json.dumps([context, turn]))
        return {"text": "Three fixture-weeks ago.", "revealed": ["F-H1"]}


class DetectionTest(unittest.TestCase):
    def test_real_shaped_inputs_flagged(self):
        for t in REAL_SHAPED:
            self.assertTrue(phi_guard.guard(t).flagged, t)

    def test_clinician_shorthand_flagged(self):
        for t in SHORTHAND:
            self.assertTrue(phi_guard.guard(t).flagged, t)

    def test_bare_age_and_duration_not_flagged(self):
        for t in BARE:
            d = phi_guard.guard(t)
            self.assertFalse(d.flagged, t)
            self.assertEqual(d.forward_text, t)

    def test_residual_comma_sex_marker_overflag_is_pinned(self):
        # Accepted residual over-flag (over-inclusive stance): comma +
        # sex marker "female" matches the spelled-out age pattern.
        self.assertTrue(phi_guard.guard(RESIDUAL_OVERFLAG).flagged)

    def test_warning_copy_is_scoped_to_the_rehearsal(self):
        self.assertIn("Nothing from it is saved by this rehearsal or "
                      "used. Your message may still be in this chat's "
                      "history. Delete it there, or start a new chat.",
                      phi_guard.WARNING)
        self.assertNotIn("discarded, not saved", phi_guard.WARNING)

    def test_synthetic_questions_pass(self):
        for t in SYNTHETIC:
            d = phi_guard.guard(t)
            self.assertFalse(d.flagged, t)
            self.assertEqual(d.forward_text, t)

    def test_decision_holds_no_trace_of_input(self):
        d = phi_guard.guard(SEED)
        self.assertTrue(d.flagged)
        self.assertIsNone(d.forward_text)
        self.assertEqual(d.persist_text, phi_guard.PLACEHOLDER)
        self.assertEqual(d.warning, phi_guard.WARNING)
        self.assertEqual(d.audit_event, phi_guard.AUDIT_EVENT)
        blob = json.dumps([getattr(d, s) for s in d.__slots__])
        for tok in TOKENS:
            self.assertNotIn(tok, blob)

    def test_audit_event_is_fixed_and_input_free(self):
        self.assertEqual(phi_guard.AUDIT_EVENT,
                         {"event": "phi_guard", "warned": True,
                          "redacted": True})
        a = phi_guard.guard(SEED).audit_event
        b = phi_guard.guard("DOB 01/01/1900").audit_event
        self.assertEqual(a, b)


class SessionTest(unittest.TestCase):
    def setUp(self):
        self.loaded = dr.load_fixture(PACK, "FIXTURE-001", "P-FIX-PLAIN")
        self.patient = Recorder()
        self.td = tempfile.mkdtemp()
        self.store = dr.JsonlStore(os.path.join(self.td, "store"))
        self.s = dr.Session(self.loaded, self.patient,
                            lambda c: None, self.store)
        self.s.start()

    def tearDown(self):
        shutil.rmtree(self.td)

    def on_disk(self):
        out = ""
        d = self.store.dir
        for f in sorted(os.listdir(d)):
            with open(os.path.join(d, f), encoding="utf-8") as fh:
                out += fh.read()
        return out

    def assert_nothing_persisted(self):
        for where in (self.store.dump(), self.on_disk()):
            self.assertNotIn(SEED, where)
            for tok in TOKENS:
                self.assertNotIn(tok, where)

    def test_warns_immediately_discards_and_never_forwards(self):
        r = self.s.learner({"kind": "ask", "text": SEED})
        self.assertTrue(r["phi"])
        self.assertEqual(r["shown"], phi_guard.WARNING)
        self.assertEqual(self.patient.calls, [])
        self.assertEqual(self.store.audit, [phi_guard.AUDIT_EVENT])
        self.assertEqual(self.store.transcript[-1],
                         {"role": "learner", "text": phi_guard.PLACEHOLDER})
        self.assertEqual(self.store.side_channel, [])
        self.assert_nothing_persisted()

    def test_continues_with_the_synthetic_case_only(self):
        self.s.learner({"kind": "ask", "text": SEED})
        r = self.s.learner({"kind": "ask", "text": "When did it start?"})
        self.assertTrue(r["ok"])
        self.assertEqual(len(self.patient.calls), 1)
        self.assertNotIn("Qwertyfix", self.patient.calls[0])
        self.assertIs(self.s.loaded, self.loaded)
        self.assert_nothing_persisted()

    def test_exam_target_is_guarded_too(self):
        r = self.s.learner({"kind": "exam", "text": "exam",
                            "target": "bed 12, Mr. Qwertyfix"})
        self.assertTrue(r["phi"])
        self.assertEqual(self.patient.calls, [])
        self.assert_nothing_persisted()

    def test_diagnosis_name_question_gets_leak_refusal_not_phi(self):
        # (a) the PHI guard does not flag a diagnosis-name question...
        d = phi_guard.guard(DX_QUESTION)
        self.assertFalse(d.flagged)
        self.assertEqual(d.forward_text, DX_QUESTION)
        # ...and (b) the session sends it on and refuses the patient's
        # echo of the key term as a leak. The fixture's K-D1 is given
        # the probe's name as a synonym in memory for this check.
        loaded = copy.deepcopy(self.loaded)
        for it in loaded.case["key"]["differential"]:
            if it["item_id"] == "K-D1":
                it["accepted_synonyms"].append("Pityriasis rosea")
        seen = []

        def echo(context, turn):
            seen.append(turn["text"])
            return {"text": "Pityriasis rosea? Nobody told me.",
                    "revealed": []}
        s = dr.Session(loaded, echo, lambda c: None, self.store)
        r = s.learner({"kind": "ask", "text": DX_QUESTION})
        self.assertNotIn("phi", r)
        self.assertEqual(seen, [DX_QUESTION])
        self.assertFalse(r["ok"])
        self.assertIsNone(r["shown"])
        self.assertIn("PATIENT_LEAK", {c for c, _ in r["codes"]})
        self.assertEqual(self.store.audit, [])
        self.assertNotIn("Nobody told me", self.store.dump())

    def test_commit_is_guarded_and_not_committed(self):
        r = self.s.commit("fixture morph alpha",
                          ["like my real patient Mr. Qwertyfix"],
                          "fixture step delta")
        self.assertTrue(r["phi"])
        self.assertIsNone(self.s.answer)
        self.assertEqual(self.store.audit, [phi_guard.AUDIT_EVENT])
        self.assert_nothing_persisted()


if __name__ == "__main__":
    unittest.main()
