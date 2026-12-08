#!/usr/bin/env python3
"""battery.py — the seeded-fault battery (FIXTURE only).

Every fault in battery/faults.json must FAIL on its seed with its
expected code and PASS on its solution. A seed that passes is a
fault passing undetected: the battery exits 1 and says so. The
battery exercises id and quote paths over the fictional FIXTURE
pack — not medicine.

Usage:
    python3 battery.py [--pack DIR] [--faults FILE]

Exit code: 0 = every seed caught and every solution clean, 1 = not.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import derm_rehearsal as dr  # noqa: E402
import jcs  # noqa: E402
import phi_guard  # noqa: E402
import verify_pack as vp  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
MODULE = os.path.dirname(HERE)
DEFAULT_PACK = os.path.join(MODULE, "fixtures", "fixture-pack")
DEFAULT_FAULTS = os.path.join(MODULE, "battery", "faults.json")
# Fictional bytes, not an image. The fixture pack ships no images;
# the swap fault builds this one in a temporary copy only.
BLOB_SIGNED = b"FIXTURE BLOB A - not an image, fictional bytes\n"
BLOB_SWAPPED = b"FIXTURE BLOB B - not an image, fictional bytes\n"


def _codes(pairs):
    return [c for c, _ in pairs]


def run_patient_turn(loaded, spec, ctx):
    return _codes(dr.check_patient_turn(loaded, spec["learner_turn"],
                                        spec["patient_output"]))


def run_session(loaded, spec, ctx):
    turns = [(lt, out) for lt, out in spec["turns"]]
    codes = []
    for lt, out in turns:
        codes += _codes(dr.check_patient_turn(loaded, lt, out))
    return codes + _codes(dr.check_session(loaded, turns))


def run_grader(loaded, spec, ctx):
    findings, _ = dr.check_grader_output(loaded, spec["answer"],
                                         spec["grader_output"])
    codes = _codes(findings)
    if not codes and spec.get("expect_note"):
        notes = dr.unkeyed_notes(loaded, spec["answer"])
        if not any(spec["expect_note"] in n for n in notes):
            codes.append("NOTE_MISSING")
    return codes


def run_phi(loaded, spec, ctx):
    """Drive a real Session turn. Guard fired + every #154 invariant
    held = PHI_GUARD_TRIGGERED (the seed's expected failure). A
    broken invariant is GUARD_BROKEN_*, never a pass."""
    text = spec["learner_text"]
    calls = []

    def patient(context, turn):
        calls.append(json.dumps([context, turn]))
        return {"text": "FIXTURE reply.", "revealed": []}

    store = dr.MemoryStore()
    s = dr.Session(loaded, patient, lambda c: None, store)
    s.start()
    r = s.learner({"kind": "ask", "text": text})
    if not r.get("phi"):
        return []
    codes = ["PHI_GUARD_TRIGGERED"]
    if r.get("shown") != phi_guard.WARNING:
        codes.append("GUARD_BROKEN_NO_WARNING")
    if calls:
        codes.append("GUARD_BROKEN_FORWARDED")
    if store.audit != [phi_guard.AUDIT_EVENT]:
        codes.append("GUARD_BROKEN_AUDIT")
    dump = store.dump()
    if text in dump or any(tok in dump for tok in _distinctive(text)):
        codes.append("GUARD_BROKEN_PERSISTED")
    return codes


def _distinctive(text):
    """Tokens of the input that the session's own fixed strings do
    not contain — any of them in storage means the input leaked."""
    fixed = " ".join([phi_guard.WARNING, phi_guard.PLACEHOLDER,
                      dr.disclaimer(), "FIXTURE battery only, not a "
                      "rehearsal"])
    toks = {t.strip(".,;:!?()") for t in text.split()}
    return [t for t in toks if len(t) >= 4 and t not in fixed]


def build_signed_image_pack(src, dst, exam_target=None):
    """Copy the fixture pack and bind one fictional blob to the
    case, re-signing validated_sha256 so the bound hash is the
    sign-off. exam_target, when given, binds the blob to that exam
    site (the display step's site binding). Returns the blob path."""
    shutil.copytree(src, dst)
    os.makedirs(os.path.join(dst, "images"))
    blob = os.path.join(dst, "images", "fixture-blob.bin")
    with open(blob, "wb") as fh:
        fh.write(BLOB_SIGNED)
    mpath = os.path.join(dst, "manifest.json")
    with open(mpath, encoding="utf-8") as fh:
        pack = json.load(fh)
    case = pack["cases"][0]
    pack["images"] = [{
        "image_id": "IMG-FIXTURE-1", "path": "images/fixture-blob.bin",
        "sha256": hashlib.sha256(BLOB_SIGNED).hexdigest(),
        "license": vp.FIXTURE_LICENSE,
        "source_url": "fixture://not-an-image/1",
        "diagnosis_ref": "K-D1", "morphology_ref": "K-M1",
        "deidentified_checked": True}]
    if exam_target is not None:
        pack["images"][0]["exam_target"] = exam_target
    case["image_refs"] = ["IMG-FIXTURE-1"]
    case["validated_sha256"] = jcs.sha256_hex(jcs.case_hash_input(
        case, {"IMG-FIXTURE-1": pack["images"][0]["sha256"]}))
    with open(mpath, "w", encoding="utf-8") as fh:
        json.dump(pack, fh, indent=1)
    return blob


def run_pack_image_swap(loaded, spec, ctx):
    with tempfile.TemporaryDirectory() as td:
        dst = os.path.join(td, "pack")
        blob = build_signed_image_pack(ctx["pack"], dst)
        if spec["swap"]:
            with open(blob, "wb") as fh:
                fh.write(BLOB_SWAPPED)
        return [f.code for f in vp.verify_pack(dst, "fixture")]


def run_image_exam(loaded, spec, ctx):
    """Drive a real Session exam turn at an image-bound site (the
    fixture blob bound to spec["target"]) with the scripted patient
    output. The scripted output is also run through check_patient_turn
    (the unit guard): a leaking output returns its codes (the seed's
    expected EXAM_IMAGE_TEXT_LEAK). An accepted turn must show the
    image and no image-bound finding's descriptive text anywhere
    learner-facing — else EXAM_IMAGE_TEXT_SHOWN / EXAM_IMAGE_NOT_SHOWN,
    never a pass."""
    with tempfile.TemporaryDirectory() as td:
        dst = os.path.join(td, "pack")
        build_signed_image_pack(ctx["pack"], dst, spec["target"])
        img = dr.load_fixture(dst, loaded.case["case_id"],
                              loaded.persona["persona_id"])
        guard = _codes(dr.check_patient_turn(
            img, {"kind": "exam", "text": "May I look?",
                  "target": spec["target"]}, spec["patient_output"]))
        s = dr.Session(img, lambda c, t: spec["patient_output"],
                       lambda c: None)
        s.start()
        r = s.learner({"kind": "exam", "text": "May I look?",
                       "target": spec["target"]})
        if not r.get("ok"):
            return guard + _codes(r.get("codes") or [])
        codes = list(guard)
        # Independent of dr.image_bound_ids: every exam finding at the
        # bound site is the battery's ground truth for "image-bound".
        learner_facing = dr.norm(json.dumps(
            [r["shown"], s.store.transcript], ensure_ascii=False))
        site = dr.norm(spec["target"])
        if any(f["kind"] == "exam" and f["exam_target"] is not None
               and dr.norm(f["exam_target"]) == site
               and dr.norm(f["text"]) in learner_facing
               for f in img.case["findings"]):
            codes.append("EXAM_IMAGE_TEXT_SHOWN")
        if not r.get("display"):
            codes.append("EXAM_IMAGE_NOT_SHOWN")
        return codes


def run_display(loaded, spec, ctx):
    return _codes(dr.check_display(loaded, spec["display"]))


CHECKS = {"patient_turn": run_patient_turn, "session": run_session,
          "grader": run_grader, "phi": run_phi,
          "pack_image_swap": run_pack_image_swap,
          "display": run_display, "image_exam": run_image_exam}


def run(pack_dir=DEFAULT_PACK, faults_path=DEFAULT_FAULTS):
    """Return (all_ok, rows). Each row: (id, name, expected, seed
    codes, solution codes, ok)."""
    with open(faults_path, encoding="utf-8") as fh:
        doc = json.load(fh)
    ctx = {"pack": pack_dir}
    rows, all_ok = [], True
    for f in doc["faults"]:
        loaded = dr.load_fixture(pack_dir, doc["case_id"], f["persona"])
        check = CHECKS[f["check"]]
        seed = check(loaded, f["seed"], ctx)
        sol = check(loaded, f["solution"], ctx)
        ok = f["expected_code"] in seed and not sol
        all_ok = all_ok and ok
        rows.append((f["id"], f["name"], f["expected_code"], seed, sol, ok))
    return all_ok, rows


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pack", default=DEFAULT_PACK)
    ap.add_argument("--faults", default=DEFAULT_FAULTS)
    args = ap.parse_args(argv)
    all_ok, rows = run(args.pack, args.faults)
    for fid, name, exp, seed, sol, ok in rows:
        verdict = "ok" if ok else "FAILED"
        seed_s = ",".join(seed) or "PASSED-UNDETECTED"
        sol_s = ",".join(sol) or "pass"
        print(f"fault {fid} [{verdict}] {name}: seed -> {seed_s} "
              f"(expected {exp}); solution -> {sol_s}")
    caught = sum(1 for r in rows if r[5])
    print(f"battery: {caught}/{len(rows)} seeded faults caught on seed "
          f"and clean on solution")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
