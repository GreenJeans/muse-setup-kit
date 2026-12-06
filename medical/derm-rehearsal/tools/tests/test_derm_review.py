"""The Learning slice: srs.py's scheduler and state guardrails, the
grader's section scope (credit and errors), card derivation and its
empty-card edges, the verdict mapping, and the review session.
Fixture vocabulary only; image bytes are fictional and live in
temporary pack copies; review state lives in temporary directories
outside the pack and the repository."""
import copy
import datetime
import hashlib
import json
import os
import shutil
import stat
import sys
import tempfile
import unittest
from unittest import mock

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODULE = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import derm_rehearsal as dr  # noqa: E402
import jcs  # noqa: E402
import phi_guard  # noqa: E402
import srs  # noqa: E402
import verify_pack as vp  # noqa: E402

FIXTURE = os.path.join(MODULE, "fixtures", "fixture-pack")
D0 = datetime.date(2026, 12, 4)
SECTIONS = ("morphology", "differential", "next_step", "must_not_miss")
BLOBS = {"IMG-A": b"FIXTURE REVIEW BLOB A - not an image\n",
         "IMG-B": b"FIXTURE REVIEW BLOB B - not an image\n"}


def day(n):
    return D0 + datetime.timedelta(days=n)


def fcodes(findings):
    return {f.code for f in findings}


def codes(pairs):
    return {c for c, _ in pairs}


# ---------------------------------------------------------------- packs

def image(iid, site=None, attribution=None):
    im = {"image_id": iid, "path": f"images/{iid.lower()}.bin",
          "sha256": hashlib.sha256(BLOBS[iid]).hexdigest(),
          "license": vp.FIXTURE_LICENSE,
          "attribution": attribution or f"FIXTURE credit line {iid}",
          "source_url": f"fixture://not-an-image/{iid}",
          "diagnosis_ref": "K-D1", "morphology_ref": "K-M1",
          "deidentified_checked": True}
    if site is not None:
        im["exam_target"] = site
    return im


def sign(case, images):
    sha = {im["image_id"]: im["sha256"] for im in images}
    case["validated_sha256"] = jcs.sha256_hex(jcs.case_hash_input(case,
                                                                  sha))


def build(dst, images=None, extra_cases=0, edit=None, content=False,
          blobs=None):
    """The fixture pack plus images bound to every case, `extra_cases`
    clones of FIXTURE-001 (FIXTURE-002...), an optional edit(manifest)
    hook before signing, all re-signed. content=True recasts it as a
    content pack (fixture terms, test validator) for import mode."""
    shutil.copytree(FIXTURE, dst)
    mpath = os.path.join(dst, "manifest.json")
    with open(mpath, encoding="utf-8") as fh:
        m = json.load(fh)
    images = [image("IMG-A", "left forearm"), image("IMG-B")] \
        if images is None else images
    base = m["cases"][0]
    for i in range(extra_cases):
        c = copy.deepcopy(base)
        c["case_id"] = f"FIXTURE-{i + 2:03d}"
        m["cases"].append(c)
    m["images"] = images
    for c in m["cases"]:
        c["image_refs"] = [im["image_id"] for im in images]
    if content:
        m["pack_kind"] = "content"
        for obj in m["cases"] + m["personas"] + [m["lexicon"]]:
            obj["status"] = "validated"
            obj["validated_by"] = "TEST-VALIDATOR"
        for im in images:
            im["license"] = "CC0-1.0"
            im["source_url"] = "https://images.example.test/" + \
                im["image_id"]
    if edit:
        edit(m)
    for c in m["cases"]:
        sign(c, m["images"])
    m["lexicon"]["validated_sha256"] = jcs.sha256_hex(
        vp.lexicon_hash_input(m["lexicon"]))
    with open(mpath, "w", encoding="utf-8") as fh:
        json.dump(m, fh, indent=1)
    os.makedirs(os.path.join(dst, "images"), exist_ok=True)
    for im in images:
        with open(os.path.join(dst, im["path"]), "wb") as fh:
            fh.write((blobs or BLOBS)[im["image_id"]])
    return m


class TempCase(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp()
        self.pack = os.path.join(self.td, "pack")
        self.state_path = os.path.join(self.td, "learner",
                                       srs.STATE_NAME)

    def tearDown(self):
        shutil.rmtree(self.td)


# ------------------------------------------------------------ scheduler

class ScheduleTest(unittest.TestCase):
    def test_pass_sequence_1_3_then_interval_times_ease_capped(self):
        c, got = srs.new_card("h"), []
        for _ in range(8):
            c = srs.schedule(c, "pass", D0)
            got.append(c["interval"])
        # 3 * 2.5 = 7.5 rounds half-up to 8; 8*2.5=20; 50; 125; cap.
        self.assertEqual(got, [1, 3, 8, 20, 50, 125, 180, 180])
        self.assertEqual(c["reps"], 8)

    def test_pass_ease_capped_at_2_5(self):
        c = srs.schedule(srs.new_card("h"), "pass", D0)
        self.assertEqual(c["ease"], 2.5)
        c = dict(c, ease=2.45)
        self.assertEqual(srs.schedule(c, "pass", D0)["ease"], 2.5)
        c = dict(c, ease=2.0)
        self.assertEqual(srs.schedule(c, "pass", D0)["ease"], 2.1)

    def test_pass_interval_uses_incoming_ease(self):
        c = {"source_hash": "h", "reps": 3, "interval": 8, "ease": 2.35,
             "due": "2026-12-01", "last": "partial"}
        n = srs.schedule(c, "pass", D0)
        self.assertEqual(n["interval"], 19)      # round(18.8)
        self.assertEqual(n["ease"], 2.45)

    def test_partial_halves_without_growth(self):
        c = {"source_hash": "h", "reps": 4, "interval": 20, "ease": 2.5,
             "due": "2026-12-01", "last": "pass"}
        n = srs.schedule(c, "partial", D0)
        self.assertEqual((n["reps"], n["interval"], n["ease"]),
                         (4, 10, 2.35))
        self.assertEqual(srs.schedule(dict(c, interval=5), "partial",
                                      D0)["interval"], 3)   # half-up
        self.assertEqual(srs.schedule(dict(c, interval=1), "partial",
                                      D0)["interval"], 1)
        self.assertEqual(srs.schedule(srs.new_card("h"), "partial",
                                      D0)["interval"], 1)

    def test_partial_ease_floor_1_3(self):
        c = {"source_hash": "h", "reps": 1, "interval": 4, "ease": 1.4,
             "due": "2026-12-01", "last": "partial"}
        self.assertEqual(srs.schedule(c, "partial", D0)["ease"], 1.3)
        self.assertEqual(srs.schedule(dict(c, ease=1.3), "partial",
                                      D0)["ease"], 1.3)

    def test_miss_resets_reps_interval_one_day(self):
        c = {"source_hash": "h", "reps": 5, "interval": 50, "ease": 2.1,
             "due": "2026-12-01", "last": "pass"}
        n = srs.schedule(c, "miss", D0)
        self.assertEqual((n["reps"], n["interval"], n["ease"]),
                         (0, 1, 1.95))
        self.assertEqual(n["due"], "2026-12-05")
        # The next pass restarts the ladder at 1d.
        self.assertEqual(srs.schedule(n, "pass", D0)["interval"], 1)

    def test_due_date_and_purity(self):
        c = srs.new_card("h")
        before = dict(c)
        n = srs.schedule(c, "pass", D0)
        self.assertEqual(c, before)
        self.assertEqual(n["due"], "2026-12-05")
        self.assertEqual(n["last"], "pass")
        self.assertEqual(n["source_hash"], "h")

    def test_unknown_outcome_refused(self):
        with self.assertRaises(ValueError):
            srs.schedule(srs.new_card("h"), "error", D0)


class ReconcileQueueTest(unittest.TestCase):
    def test_reconcile_adds_resets_and_keeps_dormant(self):
        st = srs.empty_state()
        r = srs.reconcile(st, "P", {"A::morphology": "h1",
                                    "A::differential": "h2"})
        self.assertEqual(r, {"added": ["A::differential", "A::morphology"],
                             "reset": []})
        cards = st["packs"]["P"]["cards"]
        cards["A::morphology"] = srs.schedule(cards["A::morphology"],
                                              "pass", D0)
        cards["A::differential"] = srs.schedule(
            cards["A::differential"], "pass", D0)
        r = srs.reconcile(st, "P", {"A::morphology": "h1",
                                    "A::differential": "CHANGED"})
        self.assertEqual(r, {"added": [], "reset": ["A::differential"]})
        self.assertEqual(cards["A::morphology"]["reps"], 1)
        self.assertEqual(cards["A::differential"],
                         srs.new_card("CHANGED"))
        r = srs.reconcile(st, "P", {"A::morphology": "h1"})
        self.assertIn("A::differential", cards)       # dormant, kept
        self.assertEqual(srs.queue(st, "P", ["A::morphology"], day(9)),
                         ["A::morphology"])

    def test_queue_due_first_then_new_capped(self):
        st = srs.empty_state()
        ids = [f"C{i:02d}::morphology" for i in range(12)]
        srs.reconcile(st, "P", {i: "h" for i in ids})
        cards = st["packs"]["P"]["cards"]
        cards[ids[5]] = dict(srs.schedule(cards[ids[5]], "pass", D0),
                             due="2026-12-03")
        cards[ids[9]] = dict(srs.schedule(cards[ids[9]], "pass", D0),
                             due="2026-12-02")
        cards[ids[7]] = dict(srs.schedule(cards[ids[7]], "pass", D0),
                             due="2026-12-30")       # not due
        q = srs.queue(st, "P", ids, D0, new_per_day=4, batch=10)
        self.assertEqual(q[:2], [ids[9], ids[5]])
        self.assertEqual(q[2:], [ids[0], ids[1], ids[2], ids[3]])
        self.assertNotIn(ids[7], q)
        self.assertEqual(len(srs.queue(st, "P", ids, D0, 8, 5)), 5)

    def test_new_allowance_is_per_day(self):
        st = srs.empty_state()
        srs.reconcile(st, "P", {"A": "h"})
        for _ in range(3):
            srs.count_new(st, "P", D0)
        self.assertEqual(srs.new_left(st, "P", D0, 4), 1)
        self.assertEqual(srs.new_left(st, "P", day(1), 4), 4)
        srs.count_new(st, "P", day(1))
        self.assertEqual(st["packs"]["P"]["daily"],
                         {"date": "2026-12-05", "new": 1})

    def test_limits_enforced(self):
        st = srs.empty_state()
        for npd, b in ((3, 8), (9, 8), (6, 4), (6, 11)):
            with self.assertRaises(ValueError):
                srs.queue(st, "P", [], D0, npd, b)
        for npd, b in ((4, 5), (8, 10)):
            self.assertEqual(srs.queue(st, "P", [], D0, npd, b), [])


class StateIOTest(TempCase):
    def test_round_trip_owner_only_atomic(self):
        st = srs.empty_state()
        srs.reconcile(st, "P", {"A::morphology": "h"})
        srs.save_state(self.state_path, st)
        self.assertEqual(srs.load_state(self.state_path), st)
        mode = stat.S_IMODE(os.stat(self.state_path).st_mode)
        self.assertEqual(mode, 0o600)
        self.assertEqual(os.listdir(os.path.dirname(self.state_path)),
                         [srs.STATE_NAME])

    def test_missing_is_empty_and_wrong_version_refused(self):
        self.assertEqual(srs.load_state(self.state_path),
                         srs.empty_state())
        os.makedirs(os.path.dirname(self.state_path))
        with open(self.state_path, "w") as fh:
            json.dump({"version": 99, "packs": {}}, fh)
        with self.assertRaises(srs.StateRefused) as cm:
            srs.load_state(self.state_path)
        self.assertEqual(cm.exception.code, "SRS_STATE_UNREADABLE")

    def test_state_inside_pack_refused(self):
        os.makedirs(self.pack)
        for p in (os.path.join(self.pack, srs.STATE_NAME),
                  os.path.join(self.pack, "images", srs.STATE_NAME)):
            with self.assertRaises(srs.StateRefused) as cm:
                srs.check_state_path(p, self.pack)
            self.assertEqual(cm.exception.code, "SRS_STATE_IN_PACK")

    def test_state_inside_repo_or_module_refused(self):
        repo = os.path.dirname(os.path.dirname(MODULE))
        for p in (os.path.join(MODULE, srs.STATE_NAME),
                  os.path.join(repo, srs.STATE_NAME),
                  os.path.join(repo, "docs", srs.STATE_NAME)):
            with self.assertRaises(srs.StateRefused) as cm:
                srs.check_state_path(p, self.pack)
            self.assertEqual(cm.exception.code, "SRS_STATE_IN_REPO")
        # A module checkout inside some git work tree: that tree too.
        fake = os.path.join(self.td, "ws")
        mod = os.path.join(fake, "modules", "derm-rehearsal")
        os.makedirs(os.path.join(fake, ".git"))
        os.makedirs(mod)
        with self.assertRaises(srs.StateRefused):
            srs.check_state_path(os.path.join(fake, "s.json"), None, mod)
        self.assertTrue(srs.check_state_path(self.state_path, self.pack,
                                             mod))
        # A non-git install (no .git anywhere above the module): the
        # install tree above the module is the boundary — root and
        # root/docs refused, a trailing slash on module_dir included.
        fake2 = os.path.join(self.td, "install")
        mod2 = os.path.join(fake2, "medical", "derm-rehearsal")
        os.makedirs(mod2)
        for p in (os.path.join(fake2, srs.STATE_NAME),
                  os.path.join(fake2, "docs", srs.STATE_NAME)):
            with self.assertRaises(srs.StateRefused) as cm:
                srs.check_state_path(p, None, mod2 + os.path.sep)
            self.assertEqual(cm.exception.code, "SRS_STATE_IN_REPO")
        self.assertTrue(srs.check_state_path(self.state_path, None, mod2))
        # A shallow install whose two-level climb lands on / or $HOME
        # keeps the boundary at the module itself, so ordinary state
        # paths elsewhere are never refused.
        self.assertTrue(srs.check_state_path(
            os.path.join(self.td, "elsewhere.json"), None, "/x/y"))
        home_mod = os.path.join(os.path.expanduser("~"), "modules",
                                "derm-rehearsal")
        self.assertTrue(srs.check_state_path(self.state_path, None,
                                             home_mod))
        # One level under home: the climb lands on an ancestor of
        # $HOME, which must not swallow the default state path. (A
        # temp HOME: the real one may itself sit in a work tree.)
        fake_home = os.path.join(self.td, "home", "u")
        shallow = os.path.join(fake_home, "derm-rehearsal")
        os.makedirs(shallow)
        with mock.patch.dict(os.environ, {"HOME": fake_home}):
            os.environ.pop("XDG_STATE_HOME", None)
            self.assertTrue(srs.check_state_path(
                srs.default_state_path(), None, shallow))

    def test_default_path_is_outside_the_repo(self):
        old = os.environ.get("XDG_STATE_HOME")
        os.environ["XDG_STATE_HOME"] = os.path.join(self.td, "xdg")
        try:
            p = srs.default_state_path()
            self.assertTrue(p.startswith(os.path.join(self.td, "xdg")))
            self.assertTrue(srs.check_state_path(p, FIXTURE))
        finally:
            if old is None:
                del os.environ["XDG_STATE_HOME"]
            else:
                os.environ["XDG_STATE_HOME"] = old

    def test_pack_verification_never_reads_the_state(self):
        # verify_pack's inputs are manifest.json and the images it
        # names; a stray state-shaped file changes nothing.
        build(self.pack)
        before = fcodes(vp.verify_pack(self.pack, "fixture"))
        with open(os.path.join(self.pack, srs.STATE_NAME), "w") as fh:
            fh.write("not json")
        self.assertEqual(fcodes(vp.verify_pack(self.pack, "fixture")),
                         before)


# --------------------------------------------------------- section scope

ANSWER = {"morphology": "fixture morph alpha",
          "differential": ["fixture dermatosis", "fixture mimic beta",
                           "fixture must-not-miss gamma"],
          "next_step": "fixture step delta"}
ITEM = {"K-M1": ("morphology", "fixture morph alpha"),
        "K-D1": ("differential", "fixture dermatosis"),
        "K-D2": ("differential", "fixture mimic beta"),
        "K-D3": ("differential", "fixture must-not-miss gamma"),
        "K-N1": ("next_step", "fixture step delta")}


def claim(n, ref, kind="credit", area=None, term=None, quote="same"):
    a, t = ITEM.get(ref, ("next_step", "fixture treatment zeta"))
    t = term or t
    return {"claim_id": f"C{n}", "rubric_area": area or a, "kind": kind,
            "key_ref": ref,
            "answer_quote": None if kind == "miss" else
            (t if quote == "same" else quote),
            "term": t, "comment": "FIXTURE comment."}


def grading(*claims):
    return {"case_id": "FIXTURE-001", "claims": list(claims),
            "attending_feedback": "FIXTURE feedback."}


FULL = grading(*[claim(i, r) for i, r in enumerate(ITEM)])


class SectionScopeTest(unittest.TestCase):
    def setUp(self):
        self.loaded = dr.load_fixture(FIXTURE, "FIXTURE-001",
                                      "P-FIX-PLAIN")

    def check(self, answer, out, section=None):
        return codes(dr.check_grader_output(self.loaded, answer, out,
                                            section)[0])

    def test_none_is_the_full_rehearsal(self):
        ctx = dr.grader_context(self.loaded, ANSWER)
        self.assertEqual(set(ctx), {"role", "case_id", "key", "lexicon",
                                    "learner_answer"})
        self.assertIs(ctx["key"], self.loaded.case["key"])
        self.assertEqual(ctx["learner_answer"], dr.answer_text(ANSWER))
        self.assertEqual(self.check(ANSWER, FULL), set())
        sc = dr.score(self.loaded, FULL)
        self.assertEqual(set(sc), {"core_pass", "morphology",
                                   "differential", "next_step",
                                   "must_not_miss", "errors"})
        self.assertIs(sc["core_pass"], True)
        self.assertEqual(sc["differential"], {"credit": 3, "of": 3})
        # A morphology-only grading is still incomplete in full mode.
        self.assertIn("GRADER_KEY_ITEM_UNCOVERED",
                      self.check(ANSWER, grading(claim(1, "K-M1"))))

    def test_scoped_context_carries_only_the_section(self):
        want = {"morphology": {"morphology": ["K-M1"]},
                "differential": {"differential": ["K-D1", "K-D2",
                                                  "K-D3"]},
                "next_step": {"next_step": ["K-N1"]},
                "must_not_miss": {"differential": ["K-D3"]}}
        for s, keys in want.items():
            ctx = dr.grader_context(self.loaded, ANSWER, s)
            self.assertEqual(ctx["section"], s)
            got = {a: [it["item_id"] for it in v]
                   for a, v in ctx["key"].items() if a != "contraindicated"}
            self.assertEqual(got, keys, s)
            self.assertEqual("contraindicated" in ctx["key"],
                             s == "next_step")
        ctx = dr.grader_context(self.loaded, ANSWER, "morphology")
        self.assertEqual(ctx["learner_answer"],
                         "Morphology: fixture morph alpha")
        self.assertNotIn("fixture step delta", json.dumps(
            dr.grader_context(self.loaded, ANSWER, "differential")))

    def test_scoped_check_covers_only_the_section(self):
        self.assertEqual(self.check({"morphology": "fixture morph alpha"},
                                    grading(claim(1, "K-M1")),
                                    "morphology"), set())
        self.assertEqual(self.check(
            {"differential": ["fixture must-not-miss gamma"]},
            grading(claim(1, "K-D3")), "must_not_miss"), set())
        self.assertIn("GRADER_KEY_ITEM_UNCOVERED", self.check(
            {"differential": ["fixture dermatosis"]},
            grading(claim(1, "K-D1")), "differential"))

    def test_scope_rejects_out_of_section_credit_and_errors(self):
        dx = {"differential": list(ANSWER["differential"])}
        full_dx = [claim(1, "K-D1"), claim(2, "K-D2"), claim(3, "K-D3")]
        # Another area's claim.
        self.assertIn("GRADER_OUT_OF_SECTION", self.check(
            dx, grading(*full_dx, claim(4, "K-M1")), "differential"))
        # A non-flagged differential item in must_not_miss: credit...
        mnm = {"differential": list(ANSWER["differential"])}
        self.assertIn("GRADER_OUT_OF_SECTION", self.check(
            mnm, grading(claim(1, "K-D3"), claim(2, "K-D1")),
            "must_not_miss"))
        # ...and error alike.
        self.assertIn("GRADER_OUT_OF_SECTION", self.check(
            mnm, grading(claim(1, "K-D3"), claim(2, "K-D2", "error")),
            "must_not_miss"))
        # A contraindicated error outside next_step.
        lx = {"differential": ["fixture dermatosis", "fixture mimic beta",
                               "fixture must-not-miss gamma",
                               "fixture treatment zeta"]}
        self.assertIn("GRADER_OUT_OF_SECTION", self.check(
            lx, grading(*full_dx, claim(4, "LX-T1", "error",
                                        area="differential")),
            "differential"))
        # The same contraindicated error is in scope for next_step.
        ns = {"next_step": "fixture step delta; fixture treatment zeta"}
        self.assertEqual(self.check(ns, grading(
            claim(1, "K-N1"), claim(2, "LX-T1", "error")), "next_step"),
            set())

    def test_scoped_score_filters_credit_and_errors(self):
        out = grading(claim(1, "K-M1"), claim(2, "K-D1"),
                      claim(3, "K-D2", "error"), claim(4, "K-D3"),
                      claim(5, "K-N1"), claim(6, "LX-T1", "error"))
        s = {sec: dr.score(self.loaded, out, sec) for sec in SECTIONS}
        self.assertEqual(s["morphology"], {"section": "morphology",
                                           "credit": 1, "of": 1,
                                           "errors": []})
        self.assertEqual(s["differential"]["errors"], ["K-D2"])
        self.assertEqual(s["differential"]["credit"], 2)
        self.assertEqual(s["next_step"]["errors"], ["LX-T1"])
        self.assertEqual(s["must_not_miss"], {"section": "must_not_miss",
                                              "credit": 1, "of": 1,
                                              "errors": []})

    def test_unknown_section_refused(self):
        for fn in (lambda: dr.grader_context(self.loaded, ANSWER, "x"),
                   lambda: dr.check_grader_output(self.loaded, ANSWER,
                                                  FULL, "x"),
                   lambda: dr.score(self.loaded, FULL, "x")):
            with self.assertRaises(ValueError):
                fn()


# --------------------------------------------------------------- verdict

class VerdictTest(unittest.TestCase):
    def v(self, section, credit, of, errors=()):
        return dr.verdict(section, {"section": section, "credit": credit,
                                    "of": of, "errors": list(errors)})

    def test_error_in_area_is_miss(self):
        for s in SECTIONS:
            self.assertEqual(self.v(s, 3, 3, ["X"]), "miss", s)

    def test_must_not_miss_full_marks_only(self):
        self.assertEqual(self.v("must_not_miss", 2, 2), "pass")
        self.assertEqual(self.v("must_not_miss", 1, 2), "miss")
        self.assertEqual(self.v("must_not_miss", 0, 2), "miss")

    def test_differential_pass_partial_miss(self):
        self.assertEqual(self.v("differential", 3, 3), "pass")
        self.assertEqual(self.v("differential", 1, 3), "partial")
        self.assertEqual(self.v("differential", 2, 3), "partial")
        self.assertEqual(self.v("differential", 0, 3), "miss")
        self.assertEqual(self.v("differential", 2, 3, ["K-D2"]), "miss")

    def test_other_sections_same_shape(self):
        for s in ("morphology", "next_step"):
            self.assertEqual(self.v(s, 2, 2), "pass")
            self.assertEqual(self.v(s, 1, 2), "partial")
            self.assertEqual(self.v(s, 0, 2), "miss")

    def test_empty_card_has_no_verdict(self):
        with self.assertRaises(ValueError):
            self.v("differential", 0, 0)

    def test_no_top_rank_requirement(self):
        loaded = dr.load_fixture(FIXTURE, "FIXTURE-001", "P-FIX-PLAIN")
        ans = {"differential": list(reversed(ANSWER["differential"]))}
        out = grading(claim(1, "K-D3"), claim(2, "K-D2"),
                      claim(3, "K-D1"))
        self.assertEqual(dr.check_grader_output(loaded, ans, out,
                                                "differential")[0], [])
        self.assertEqual(dr.verdict("differential", dr.score(
            loaded, out, "differential")), "pass")


# ----------------------------------------------------------------- cards

def manifest(pack):
    with open(os.path.join(pack, "manifest.json"), encoding="utf-8") as fh:
        return json.load(fh)


def by_id(cards):
    return {c["card_id"]: c for c in cards}


class CardTest(TempCase):
    def test_shipped_fixture_has_no_images_so_no_cards(self):
        self.assertEqual(dr.derive_cards(manifest(FIXTURE), "fixture"), [])
        self.assertEqual(dr.load_review_fixture(FIXTURE).cards, [])

    def test_four_cards_with_section_ids(self):
        build(self.pack)
        deck = dr.load_review_fixture(self.pack)
        self.assertEqual([c["card_id"] for c in deck.cards],
                         [f"FIXTURE-001::{s}" for s in SECTIONS])

    def test_zero_must_not_miss_items_omits_that_card(self):
        def edit(m):
            for it in m["cases"][0]["key"]["differential"]:
                it["must_not_miss"] = False
        build(self.pack, edit=edit)
        ids = [c["card_id"] for c in dr.load_review_fixture(self.pack).cards]
        self.assertEqual(ids, [f"FIXTURE-001::{s}" for s in SECTIONS[:3]])

    def test_empty_image_refs_gives_zero_cards_for_that_case(self):
        def edit(m):
            m["cases"][1]["image_refs"] = []
        build(self.pack, extra_cases=1, edit=edit)
        cards = dr.load_review_fixture(self.pack).cards
        self.assertEqual({c["case_id"] for c in cards}, {"FIXTURE-001"})
        self.assertEqual(len(cards), 4)

    def test_only_validated_cases_give_cards(self):
        def edit(m):
            m["cases"][1]["status"] = "retired"
        build(self.pack, extra_cases=1, edit=edit, content=True)
        deck = dr.load_review(self.pack)
        self.assertEqual({c["case_id"] for c in deck.cards},
                         {"FIXTURE-001"})
        self.assertFalse(deck.fixture)

    def test_retired_lexicon_refused_in_review(self):
        def edit(m):
            m["lexicon"]["status"] = "retired"
        build(self.pack, edit=edit, content=True)
        with self.assertRaises(dr.LoadRefused) as ctx:
            dr.load_review(self.pack)
        self.assertIn("STATUS_REFUSED",
                      [f.code for f in ctx.exception.findings])

    def test_front_by_image_refs_never_exam_target(self):
        build(self.pack, images=[image("IMG-B"),
                                 image("IMG-A", "left forearm")])
        deck = dr.load_review_fixture(self.pack)
        for cd in deck.cards:
            self.assertEqual(cd["front"]["image_refs"], ["IMG-B", "IMG-A"])
            self.assertNotIn("exam_target", json.dumps(cd["front"]))
        f = deck.front("FIXTURE-001::morphology")
        self.assertEqual([os.path.basename(e["path"]) for e in f["images"]],
                         ["img-b.bin", "img-a.bin"])
        for e in f["images"]:
            self.assertEqual(set(e), {"path", "attribution"})
        # The front shows no key material.
        loaded = deck.cases["FIXTURE-001"]
        self.assertEqual(dr.check_display(loaded, f["images"]), [])
        for t in dr.secret_terms(loaded.case, loaded.lexicon):
            self.assertFalse(dr.contains_term(f["prompt"], t), t)

    def test_exam_target_change_changes_no_hash(self):
        build(self.pack)
        a = by_id(dr.load_review_fixture(self.pack).cards)
        shutil.rmtree(self.pack)
        build(self.pack, images=[image("IMG-A", "scalp"), image("IMG-B")])
        b = by_id(dr.load_review_fixture(self.pack).cards)
        self.assertEqual({k: v["source_hash"] for k, v in a.items()},
                         {k: v["source_hash"] for k, v in b.items()})

    def _hashes(self, **kw):
        if os.path.exists(self.pack):
            shutil.rmtree(self.pack)
        build(self.pack, **kw)
        return {c["section"]: c["source_hash"]
                for c in dr.load_review_fixture(self.pack).cards}

    def test_hash_is_per_card_slice(self):
        base = self._hashes()

        def syn(m):
            m["cases"][0]["key"]["next_step"][0]["accepted_synonyms"] \
                .append("FSD2")
        got = self._hashes(edit=syn)
        self.assertEqual({s for s in SECTIONS if got[s] != base[s]},
                         {"next_step"})

        def mnm(m):
            m["cases"][0]["key"]["differential"][2]["accepted_synonyms"] \
                .append("FMG2")
        got = self._hashes(edit=mnm)
        self.assertEqual({s for s in SECTIONS if got[s] != base[s]},
                         {"differential", "must_not_miss"})

        def lex(m):
            m["lexicon"]["entries"][1]["accepted_synonyms"].append("FTZ2")
        got = self._hashes(edit=lex)
        self.assertEqual({s for s in SECTIONS if got[s] != base[s]},
                         {"next_step"})

    def test_hash_binds_image_hashes(self):
        base = self._hashes()
        blobs = dict(BLOBS, **{"IMG-B": b"FIXTURE REVIEW BLOB B2\n"})
        imgs = [image("IMG-A", "left forearm"), image("IMG-B")]
        imgs[1]["sha256"] = hashlib.sha256(blobs["IMG-B"]).hexdigest()
        got = self._hashes(images=imgs, blobs=blobs)
        self.assertTrue(all(got[s] != base[s] for s in SECTIONS))
        self.assertEqual(
            got["morphology"],
            dr.card_source_hash({"morphology": manifest(self.pack)
                                 ["cases"][0]["key"]["morphology"]},
                                [im["sha256"] for im in imgs]))

    def test_cards_stay_outside_validated_sha256_and_the_pack(self):
        m = build(self.pack)
        before = sorted(os.listdir(self.pack))
        deck = dr.load_review_fixture(self.pack)
        dr.import_reconcile(deck, self.state_path)
        self.assertEqual(sorted(os.listdir(self.pack)), before)
        self.assertNotIn("cards.json", before)
        self.assertEqual(manifest(self.pack), m)
        case = m["cases"][0]
        self.assertEqual(set(jcs.case_hash_input(case, {
            im["image_id"]: im["sha256"] for im in m["images"]})),
            {"case_body", "findings", "key", "image_hashes"})

    def test_verify_cards_key_term_on_front(self):
        # Fixture mode does not run the attribution scan; the card
        # verifier does.
        build(self.pack, images=[image(
            "IMG-A", attribution="FIXTURE credit: fixture dermatosis")])
        self.assertEqual(vp.verify_pack(self.pack, "fixture"), [])
        with self.assertRaises(dr.LoadRefused) as cm:
            dr.load_review_fixture(self.pack)
        self.assertIn("CARD_KEY_TERM", fcodes(cm.exception.findings))
        m = manifest(self.pack)
        cd = dict(dr.derive_cards(m, "fixture")[0])
        cd["front"] = dict(cd["front"], prompt="Is it FXD?")
        m["images"][0]["attribution"] = "FIXTURE credit"
        self.assertIn("CARD_KEY_TERM", fcodes(dr.verify_cards(m, [cd])))

    def test_verify_cards_lexicon_scope(self):
        m = build(self.pack)
        cards = dr.derive_cards(m, "fixture")
        self.assertEqual(dr.verify_cards(m, cards), [])
        ns = copy.deepcopy(by_id(cards)["FIXTURE-001::next_step"])
        ns["key_slice"]["next_step"][0]["accepted_synonyms"].append(
            "fixture invented omega")
        ns["key_slice"]["contraindicated"].append("LX-NOPE")
        found = [f for f in dr.verify_cards(m, [ns])
                 if f.code == "CARD_LEXICON_SCOPE"]
        self.assertEqual(len(found), 2)
        empty = copy.deepcopy(by_id(cards)["FIXTURE-001::morphology"])
        empty["key_slice"]["morphology"] = []
        empty["front"]["image_refs"] = []
        self.assertIn("CARD_EMPTY", fcodes(dr.verify_cards(m, [empty])))
        bad = dict(empty, card_id="FIXTURE-001::other", section="other")
        self.assertIn("CARD_UNRESOLVED", fcodes(dr.verify_cards(m, [bad])))


# --------------------------------------------------------------- session

class Grader:
    """A scripted section-scoped grader: credit for each scoped key
    item the answer names, miss otherwise; `errors` adds error claims
    by key_ref; `broken` returns a malformed output."""

    def __init__(self, errors=(), broken=False):
        self.errors, self.broken, self.calls = list(errors), broken, []

    def __call__(self, ctx):
        self.calls.append(json.dumps(ctx))
        if self.broken:
            return {"case_id": ctx["case_id"]}
        claims, text = [], ctx["learner_answer"]
        area = {"must_not_miss": "differential"}.get(ctx["section"],
                                                     ctx["section"])
        for it in ctx["key"][area]:
            said = dr.contains_term(text, it["term"])
            kind = "error" if it["item_id"] in self.errors else \
                ("credit" if said else "miss")
            claims.append({"claim_id": f"C{len(claims)}",
                           "rubric_area": area, "kind": kind,
                           "key_ref": it["item_id"],
                           "answer_quote": it["term"]
                           if kind != "miss" else None,
                           "term": it["term"], "comment": "FIXTURE."})
        return {"case_id": ctx["case_id"], "claims": claims,
                "attending_feedback": "FIXTURE feedback."}


FULL_ANSWERS = {
    "morphology": {"morphology": "fixture morph alpha"},
    "differential": {"differential": list(ANSWER["differential"])},
    "next_step": {"next_step": "fixture step delta"},
    "must_not_miss": {"differential": ["fixture must-not-miss gamma"]},
}


class ReviewSessionTest(TempCase):
    def session(self, grader=None, today=D0, **kw):
        deck = dr.load_review_fixture(self.pack)
        s = dr.ReviewSession(deck, grader or Grader(), self.state_path,
                             today, **kw)
        s.start()
        return s

    def disk(self):
        with open(self.state_path, encoding="utf-8") as fh:
            return json.load(fh)["packs"]["FIXTURE-derm-pack"]["cards"]

    def test_disclaimer_first(self):
        build(self.pack)
        deck = dr.load_review_fixture(self.pack)
        s = dr.ReviewSession(deck, Grader(), self.state_path, D0)
        with self.assertRaises(RuntimeError):
            s.current()
        with self.assertRaises(RuntimeError):
            s.answer({"morphology": "x"})
        text = s.start()
        self.assertIn(dr.disclaimer(), text)
        self.assertTrue(text.startswith("[FIXTURE"))

    def test_passing_every_card_saves_after_each(self):
        build(self.pack)
        s = self.session()
        seen = []
        while s.current() is not None:
            f = s.current()
            r = s.answer(FULL_ANSWERS[f["section"]])
            self.assertTrue(r["ok"], r)
            self.assertEqual(r["outcome"], "pass")
            self.assertEqual(r["due"], "2026-12-05")
            seen.append(f["card_id"])
            self.assertEqual(self.disk()[f["card_id"]]["reps"], 1)
        self.assertEqual(seen, [f"FIXTURE-001::{x}" for x in SECTIONS])

    def test_verdicts_reach_the_scheduler(self):
        build(self.pack)
        s = self.session(Grader(errors=["K-D2"]))
        s.answer(FULL_ANSWERS["morphology"])
        r = s.answer({"differential": ["fixture dermatosis",
                                       "fixture mimic beta"]})
        self.assertEqual(r["outcome"], "miss")      # error in area
        r = s.answer({"next_step": "fixture step delta"})
        self.assertEqual(r["outcome"], "pass")      # K-D2 is not here
        r = s.answer({"differential": ["fixture dermatosis"]})
        self.assertEqual(r["outcome"], "miss")      # mnm uncredited
        self.assertEqual(self.disk()["FIXTURE-001::must_not_miss"]["reps"],
                         0)
        s2 = self.session(Grader(), today=day(1))
        while s2.current() and s2.current()["section"] != "differential":
            s2.answer(FULL_ANSWERS[s2.current()["section"]])
        r = s2.answer({"differential": ["fixture dermatosis"]})
        self.assertEqual(r["outcome"], "partial")

    def test_rejected_grading_saves_nothing_and_keeps_the_card(self):
        build(self.pack)
        s = self.session(Grader(broken=True))
        before = self.disk()
        r = s.answer(FULL_ANSWERS["morphology"])
        self.assertFalse(r["ok"])
        self.assertIn("GRADER_SCHEMA", codes(r["codes"]))
        self.assertEqual(self.disk(), before)
        self.assertEqual(s.current()["card_id"], "FIXTURE-001::morphology")

    def test_grader_is_section_scoped(self):
        build(self.pack)
        g = Grader()
        s = self.session(g)
        s.answer(FULL_ANSWERS["morphology"])
        ctx = json.loads(g.calls[0])
        self.assertEqual(ctx["section"], "morphology")
        self.assertEqual(set(ctx["key"]), {"morphology"})
        self.assertNotIn("image", json.dumps(ctx))

    def test_phi_guard_in_front_of_the_grader_and_the_state(self):
        build(self.pack)
        g = Grader()
        s = self.session(g)
        before = self.disk()
        line = "My real patient has fixture-teal patches."
        r = s.answer({"morphology": line})
        self.assertTrue(r.get("phi"))
        self.assertEqual(r["shown"], phi_guard.WARNING)
        self.assertEqual(g.calls, [])
        self.assertEqual(self.disk(), before)
        self.assertEqual(s.audit, [phi_guard.AUDIT_EVENT])
        with open(self.state_path, encoding="utf-8") as fh:
            self.assertNotIn("real patient", fh.read())
        self.assertEqual(s.current()["card_id"], "FIXTURE-001::morphology")

    def test_incomplete_answer(self):
        build(self.pack)
        s = self.session()
        for a in ({}, {"morphology": "  "}, {"morphology": ["x"]},
                  {"differential": ["fixture dermatosis"]}):
            r = s.answer(a)
            self.assertFalse(r["ok"])
            self.assertIn("REVIEW_INCOMPLETE", codes(r["codes"]))

    def test_new_cards_per_day_and_due_first(self):
        build(self.pack, extra_cases=2)              # 12 cards
        s = self.session(new_per_day=4, batch=10)
        self.assertEqual(len(s.pending), 4)
        first = list(s.pending)
        while s.current():
            s.answer(FULL_ANSWERS[s.current()["section"]])
        # Same day: the allowance is spent and nothing is due.
        self.assertEqual(self.session(new_per_day=4, batch=10).pending,
                         [])
        # Next day: the four reviewed cards are due, first; then four
        # new ones.
        s = self.session(today=day(1), new_per_day=4, batch=10)
        self.assertEqual(s.pending[:4], first)
        self.assertEqual(len(s.pending), 8)
        self.assertTrue(all(c not in first for c in s.pending[4:]))
        s = self.session(today=day(1), new_per_day=8, batch=5)
        self.assertEqual(len(s.pending), 5)

    def test_changed_card_back_to_box_0_at_load(self):
        build(self.pack)
        s = self.session()
        while s.current():
            s.answer(FULL_ANSWERS[s.current()["section"]])
        shutil.rmtree(self.pack)

        def syn(m):
            m["cases"][0]["key"]["morphology"][0]["accepted_synonyms"] \
                .append("FMA2")
        build(self.pack, edit=syn)
        s = self.session(today=day(1))
        self.assertEqual(s.reconciled, {"added": [],
                                        "reset": ["FIXTURE-001::morphology"]})
        disk = self.disk()
        self.assertEqual(disk["FIXTURE-001::morphology"]["reps"], 0)
        self.assertIsNone(disk["FIXTURE-001::morphology"]["due"])
        self.assertEqual(disk["FIXTURE-001::differential"]["reps"], 1)

    def test_state_in_pack_refused(self):
        build(self.pack)
        deck = dr.load_review_fixture(self.pack)
        with self.assertRaises(srs.StateRefused):
            dr.ReviewSession(deck, Grader(),
                             os.path.join(self.pack, srs.STATE_NAME), D0)
        with self.assertRaises(srs.StateRefused):
            dr.import_reconcile(deck, os.path.join(MODULE, "s.json"))
        self.assertFalse(os.path.exists(os.path.join(self.pack,
                                                     srs.STATE_NAME)))

    def test_cache_missing_fails_closed(self):
        build(self.pack)
        s = self.session()
        os.unlink(os.path.join(self.pack, "images", "img-a.bin"))
        with self.assertRaises(dr.DisplayRefused):
            s.current()

    def test_shipped_fixture_has_an_empty_queue(self):
        deck = dr.load_review_fixture(FIXTURE)
        s = dr.ReviewSession(deck, Grader(), self.state_path, D0)
        s.start()
        self.assertIsNone(s.current())
        self.assertFalse(s.answer({"morphology": "x"})["ok"])

    def test_import_reconcile_reports(self):
        build(self.pack)
        deck = dr.load_review_fixture(self.pack)
        r = dr.import_reconcile(deck, self.state_path)
        self.assertEqual(r["added"], sorted(deck.hashes()))
        self.assertEqual(dr.import_reconcile(deck, self.state_path),
                         {"added": [], "reset": []})


if __name__ == "__main__":
    unittest.main()
