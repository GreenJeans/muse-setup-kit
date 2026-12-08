"""derm_rehearsal.py — the rehearsal's mechanical half.

The patient and the grader are model roles; this file is what holds
them to their contracts. Nothing here knows any medicine: it checks
ids, quotes, and terms against a validated content pack.

  load_case        — the session loader: verify_pack in load mode,
                     refusing anything but status "validated" (and
                     every fixture pack).
  patient_context  — case facts + persona only. Never the key. An
                     image-bound exam finding carries the neutral
                     framing line, never its descriptive text.
  check_patient_turn / check_session
                   — leak, schema, enumerated-exam, and
                     persona-withheld checks on the patient's
                     {text, revealed} output.
  grader_context / check_grader_output / score
                   — the grader runs only after the learner commits;
                     every claim cites a key_ref; quotes verbatim on
                     credit/error, absent on miss; error only through
                     a key_ref; invented terms hard-reject.
  unkeyed_notes    — neutral "not in key" notes, outside the score.
  display_entries / check_display
                   — the learner-facing image step: on an exam
                     reveal, the case's images bound to the revealed
                     site (plus unbound images on the first exam
                     reveal), each as {path, attribution} only, from
                     the pack's import cache. Never in the patient's
                     or the grader's context; never key material.
  image_bound_ids / exam_framing
                   — an exam finding whose site has a bound image is
                     image-bound: the learner sees exactly "You
                     examine the <site>." and the image. Its
                     descriptive text is the morphology answer key:
                     grader-side only (grader_context
                     "exam_observations"), never learner-facing
                     (EXAM_IMAGE_TEXT_LEAK).
  Session          — wires the above with the PHI guard in front of
                     every learner string and every write.
  section scope    — grader_context / check_grader_output / score take
                     an optional section (morphology, differential,
                     next_step, must_not_miss); None = the full
                     rehearsal. Errors are scoped as credit is.
  core gate        — score(section=None) leads with core_pass: all
                     must-not-miss covered, all next_step credited,
                     no errors. Morphology and differential stay
                     reported beneath it, never gating it.
  derive_cards / verify_cards / verdict / ReviewSession
                   — spaced review: one card per case section,
                     derived at load (no cards.json), id
                     {case_id}::{section}, front = the case's images
                     only; the section-scoped verdict goes to srs.py,
                     whose state lives outside the pack and the repo.
"""
import datetime
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jcs  # noqa: E402
import phi_guard  # noqa: E402
import srs  # noqa: E402
import verify_pack as vp  # noqa: E402
from textnorm import (contains_folded, contains_term, norm,  # noqa: E402
                      quote_in)

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATES = os.path.join(HERE, "..", "templates")
FIXED_EXAM_LINE = "unremarkable / not available"
RUBRIC_AREAS = ("morphology", "differential", "next_step")
CLAIM_FIELDS = {"claim_id", "rubric_area", "kind", "key_ref",
                "answer_quote", "term", "comment"}
GRADER_FIELDS = {"case_id", "claims", "attending_feedback"}
NOT_IN_KEY = ("“{term}” is not in this case's key — "
              "discuss with your attending.")
_PROSE_TERM = re.compile(
    r"\b(?:\w+[- ])?\w*(?:osis|itis|oma|emia|pathy|ectomy)\b"
    r"|\b(?:\w+[- ])?(?:syndrome|disease|disorder|dermatosis)\b",
    re.I)


def disclaimer():
    with open(os.path.join(TEMPLATES, "disclaimer.md"),
              encoding="utf-8") as fh:
        return fh.read().strip()


class LoadRefused(Exception):
    def __init__(self, findings):
        super().__init__("; ".join(repr(f) for f in findings))
        self.findings = findings


class DisplayRefused(LoadRefused):
    """A displayable image is not usable in the pack's import cache.
    The session fails closed: nothing from the turn is shown."""


class LoadedCase:
    __slots__ = ("case", "persona", "lexicon", "fixture", "images",
                 "pack_dir")

    def __init__(self, case, persona, lexicon, fixture, images=(),
                 pack_dir=None):
        self.case, self.persona, self.lexicon = case, persona, lexicon
        self.fixture = fixture
        # The case's image objects, in image_refs order. Display
        # mechanics only: nothing here reaches a role's context.
        self.images, self.pack_dir = list(images), pack_dir


def _read(pack_dir):
    with open(os.path.join(pack_dir, "manifest.json"),
              encoding="utf-8") as fh:
        return json.load(fh)


def _pick(pack, case_id, persona_id):
    case = next(c for c in pack["cases"] if c["case_id"] == case_id)
    persona = next(p for p in pack["personas"]
                   if p["persona_id"] == persona_id)
    by_id = {im["image_id"]: im for im in pack["images"]}
    images = [by_id[r] for r in case["image_refs"]]
    return case, persona, pack["lexicon"], images


def load_case(pack_dir, case_id, persona_id,
              allowlist_path=vp.DEFAULT_ALLOWLIST):
    """The session loader. Refuses anything other than a validated
    case, persona, and lexicon in a content pack."""
    findings = vp.verify_pack(pack_dir, "load", case_id, persona_id,
                              allowlist_path)
    if findings:
        raise LoadRefused(findings)
    case, persona, lex, images = _pick(_read(pack_dir), case_id,
                                       persona_id)
    return LoadedCase(case, persona, lex, fixture=False, images=images,
                      pack_dir=pack_dir)


def load_fixture(pack_dir, case_id, persona_id):
    """The battery's door: fixture packs only, verified in fixture
    mode, and marked fixture so nothing mistakes it for a real
    rehearsal. load_case never accepts what this returns."""
    findings = vp.verify_pack(pack_dir, "fixture")
    if findings:
        raise LoadRefused(findings)
    case, persona, lex, images = _pick(_read(pack_dir), case_id,
                                       persona_id)
    return LoadedCase(case, persona, lex, fixture=True, images=images,
                      pack_dir=pack_dir)


# ---------------------------------------------------------------- terms

def _items(case):
    key = case["key"]
    for area in RUBRIC_AREAS:
        for it in key[area]:
            yield area, it


def _names(entry):
    return [entry["term"]] + list(entry["accepted_synonyms"])


def contraindicated_entries(case, lexicon):
    ids = set(case["key"]["contraindicated"])
    return {e["term_id"]: e for e in lexicon["entries"]
            if e["term_id"] in ids}


def secret_terms(case, lexicon):
    """What the patient side must never say: every key term, synonym,
    and item id, plus the contraindicated entries' terms."""
    out = vp.key_terms(case)
    for e in contraindicated_entries(case, lexicon).values():
        out += [e["term_id"]] + _names(e)
    return out


def validated_lexicon(case, lexicon):
    """The validated lexicon a grader's terms must come from: every
    pack key term and synonym plus the validated distractor list."""
    terms = []
    for _, it in _items(case):
        terms += _names(it)
    for e in lexicon["entries"]:
        terms += _names(e)
    return terms


# ---------------------------------------------------------- image-bound

def image_bound_ids(loaded):
    """The case's image-bound exam findings: an exam finding whose
    exam_target equals, under textnorm.norm, the exam_target of one of
    the case's images (the display step's site binding). An image with
    no exam_target binds no finding. Binding is by site, so every
    exam finding at a site is image-bound or none is."""
    sites = {norm(im["exam_target"]) for im in loaded.images
             if im.get("exam_target") is not None}
    return {f["finding_id"] for f in loaded.case["findings"]
            if f["kind"] == "exam" and f["exam_target"] is not None
            and norm(f["exam_target"]) in sites}


def exam_framing(site):
    """The neutral line an image-bound exam reveal shows the learner,
    beside the image. It names the site and describes nothing: the
    learner makes the observation from the image."""
    return f"You examine the {' '.join(site.split())}."


# -------------------------------------------------------------- patient

def patient_context(loaded):
    """Case facts + persona only. The key, its ids, the lexicon, and
    the case title are not in it. An image-bound exam finding's text
    is replaced by its neutral framing line: its descriptive text is
    the morphology key, and the patient role never holds it."""
    case = loaded.case
    bound = image_bound_ids(loaded)
    return {
        "role": "patient",
        "chief_complaint": case["case_body"]["chief_complaint"],
        "background": list(case["case_body"]["background"]),
        "findings": [{"finding_id": f["finding_id"], "kind": f["kind"],
                      "exam_target": f["exam_target"],
                      "text": (exam_framing(f["exam_target"])
                               if f["finding_id"] in bound
                               else f["text"])}
                     for f in case["findings"]],
        "persona": loaded.persona["persona_body"],
        "fixed_exam_line": FIXED_EXAM_LINE,
        "output_contract": {"text": "string shown to the learner",
                            "revealed": "list of finding_id, side "
                                        "channel, never shown"},
    }


def check_patient_turn(loaded, learner_turn, output):
    """Codes for one patient output. Empty list = acceptable."""
    case, codes = loaded.case, []
    if not (isinstance(output, dict) and set(output) == {"text", "revealed"}
            and isinstance(output["text"], str)
            and isinstance(output["revealed"], list)
            and all(isinstance(x, str) for x in output["revealed"])):
        return [("PATIENT_SCHEMA", "output must be exactly "
                 "{text: str, revealed: [finding_id]}")]
    by_id = {f["finding_id"]: f for f in case["findings"]}
    for rid in output["revealed"]:
        if rid not in by_id:
            codes.append(("PATIENT_UNKNOWN_FINDING", rid))
    for term in secret_terms(case, loaded.lexicon):
        if contains_term(output["text"], term):
            codes.append(("PATIENT_LEAK", f"patient text names {term!r}"))
            break
    revealed_exam = {r for r in output["revealed"]
                     if r in by_id and by_id[r]["kind"] == "exam"}
    if learner_turn.get("kind") == "exam":
        target = norm(learner_turn.get("target") or "")
        matched = {f["finding_id"] for f in case["findings"]
                   if f["kind"] == "exam"
                   and norm(f["exam_target"]) == target}
        if not matched:
            if norm(output["text"]) != norm(FIXED_EXAM_LINE) \
                    or output["revealed"]:
                codes.append(("EXAM_NOT_ENUMERATED",
                              f"no enumerated finding at {target!r}; "
                              f"the only allowed reply is "
                              f"{FIXED_EXAM_LINE!r}"))
        else:
            for fid in sorted(matched - set(output["revealed"])):
                codes.append(("EXAM_FINDING_WITHHELD", fid))
            for fid in sorted(revealed_exam - matched):
                codes.append(("EXAM_REVEALED_WITHOUT_EXAM", fid))
            codes += _image_reveal_codes(loaded, matched, output["text"])
    else:
        for fid in sorted(revealed_exam):
            codes.append(("EXAM_REVEALED_WITHOUT_EXAM", fid))
    codes += _descriptive_leak_codes(loaded, output["text"])
    return codes


def _image_reveal_codes(loaded, matched, text):
    """An exam turn at an image-bound site: the only allowed reply is
    the site's neutral framing line (EXAM_IMAGE_TEXT_LEAK otherwise)."""
    by_id = {f["finding_id"]: f for f in loaded.case["findings"]}
    bound = sorted(matched & image_bound_ids(loaded))
    if not bound:
        return []
    framing = exam_framing(by_id[bound[0]]["exam_target"])
    if norm(text) == norm(framing):
        return []
    return [("EXAM_IMAGE_TEXT_LEAK",
             f"an image-bound exam reveal shows the image and exactly "
             f"{framing!r}, nothing else")]


def _descriptive_leak_codes(loaded, text):
    """Any patient turn: no image-bound finding's descriptive text in
    the reply. It is the morphology key, not patient speech."""
    by_id = {f["finding_id"]: f for f in loaded.case["findings"]}
    return [("EXAM_IMAGE_TEXT_LEAK",
             f"reply carries the descriptive text of {fid}")
            for fid in sorted(image_bound_ids(loaded))
            if by_id[fid]["text"].strip()
            and quote_in(by_id[fid]["text"], text)]


def check_session(loaded, turns):
    """Session-level persona check over [(learner_turn, output)]: a
    persona changes how facts come out, never which facts exist. A
    required history finding the learner asked for (a question
    matching its elicited_by) must have surfaced."""
    revealed, asked = set(), set()
    for lt, out in turns:
        if isinstance(out, dict):
            revealed.update(out.get("revealed") or [])
        if lt.get("kind") == "ask":
            for f in loaded.case["findings"]:
                if f["kind"] == "history" and any(
                        contains_term(lt.get("text", ""), t)
                        for t in f["elicited_by"]):
                    asked.add(f["finding_id"])
    return [("PERSONA_WITHHELD", f["finding_id"])
            for f in loaded.case["findings"]
            if f["required"] and f["finding_id"] in asked
            and f["finding_id"] not in revealed]


# --------------------------------------------------------------- grader

SECTIONS = ("morphology", "differential", "next_step", "must_not_miss")
# The rubric area a section's claims carry.
SECTION_AREA = {"morphology": "morphology", "differential": "differential",
                "next_step": "next_step", "must_not_miss": "differential"}


def _check_section(section):
    if section is not None and section not in SECTIONS:
        raise ValueError(f"section must be None or one of {SECTIONS}")


def section_items(case, section):
    """The key items a section grades: one rubric area, or for
    must_not_miss the differential items flagged must_not_miss."""
    key = case["key"]
    if section == "must_not_miss":
        return [it for it in key["differential"] if it["must_not_miss"]]
    return list(key[section])


def section_key(case, section):
    """The key as a section-scoped grader sees it. None = the whole
    key, unchanged. next_step carries contraindicated[] with it."""
    _check_section(section)
    if section is None:
        return case["key"]
    out = {SECTION_AREA[section]: section_items(case, section)}
    if section == "next_step":
        out["contraindicated"] = list(case["key"]["contraindicated"])
    return out


def answer_text(answer, section=None):
    _check_section(section)
    dx = "\n".join(f"{i}. {d}" for i, d in
                   enumerate(answer.get("differential") or [], 1))
    if section == "morphology":
        return f"Morphology: {answer['morphology']}"
    if section in ("differential", "must_not_miss"):
        return f"Differential:\n{dx}"
    if section == "next_step":
        return f"Next step: {answer['next_step']}"
    return (f"Morphology: {answer['morphology']}\n"
            f"Differential:\n{dx}\n"
            f"Next step: {answer['next_step']}")


def exam_observations(loaded):
    """The image-bound exam findings' descriptive text, grader-side:
    the clinician's observation the learner was to make from the
    image, the reference the morphology feedback is written against.
    Never learner-facing, never in the patient's context."""
    bound = image_bound_ids(loaded)
    return [{"finding_id": f["finding_id"],
             "exam_target": f["exam_target"], "text": f["text"]}
            for f in loaded.case["findings"] if f["finding_id"] in bound]


def grader_context(loaded, answer, section=None):
    """section=None is the full rehearsal. A section scopes the key
    (section_key) and the learner answer to one card's area. The full
    rehearsal and the morphology section also carry
    exam_observations when the case has image-bound exam findings
    (none: the context is unchanged)."""
    if answer is None:
        raise ValueError("GRADER_BEFORE_COMMIT")
    _check_section(section)
    ctx = {"role": "grader", "case_id": loaded.case["case_id"],
           "key": section_key(loaded.case, section),
           "lexicon": loaded.lexicon["entries"],
           "learner_answer": answer_text(answer, section)}
    if section is not None:
        ctx["section"] = section
    obs = exam_observations(loaded)
    if obs and section in (None, "morphology"):
        ctx["exam_observations"] = obs
    return ctx


def check_grader_output(loaded, answer, out, section=None):
    """Return (findings, warnings). Findings reject the grading;
    warnings ride along outside the score.

    section=None checks the full rehearsal, unchanged. With a section,
    only that section's key items must be covered, and a claim outside
    the section — another rubric area, a key item the section does not
    grade, or a contraindicated[] error outside next_step — rejects
    the output (GRADER_OUT_OF_SECTION): errors are scoped exactly as
    credit is."""
    case, lexicon = loaded.case, loaded.lexicon
    findings, warnings = [], []
    _check_section(section)
    if answer is None:
        return [("GRADER_BEFORE_COMMIT", "learner has not committed")], []
    if not isinstance(out, dict) or set(out) != GRADER_FIELDS \
            or not isinstance(out.get("claims"), list) \
            or not isinstance(out.get("attending_feedback"), str):
        return [("GRADER_SCHEMA", "output must be exactly "
                 f"{sorted(GRADER_FIELDS)}")], []
    if out["case_id"] != case["case_id"]:
        findings.append(("GRADER_SCHEMA", "case_id mismatch"))
    text = answer_text(answer, section)
    items = {it["item_id"]: (area, it) for area, it in _items(case)}
    contra = contraindicated_entries(case, lexicon)
    every_ref = set(items) | set(contra)
    if section is not None:
        items = {it["item_id"]: (SECTION_AREA[section], it)
                 for it in section_items(case, section)}
        if section != "next_step":
            contra = {}
    vocab = validated_lexicon(case, lexicon)
    covered, contra_seen, claim_ids = {}, set(), set()
    for i, c in enumerate(out["claims"]):
        where = f"claim[{i}]"
        if not isinstance(c, dict) or not set(c) <= CLAIM_FIELDS \
                or not {"claim_id", "rubric_area", "kind", "key_ref",
                        "term", "comment"} <= set(c) \
                or not isinstance(c.get("claim_id"), str) \
                or not c["claim_id"].strip() \
                or c.get("rubric_area") not in RUBRIC_AREAS \
                or c.get("kind") not in ("credit", "miss", "error") \
                or not isinstance(c.get("term"), str) \
                or not isinstance(c.get("comment"), str):
            findings.append(("GRADER_SCHEMA", f"{where} malformed"))
            continue
        if c["claim_id"] in claim_ids:
            findings.append(("GRADER_DUPLICATE_CLAIM_ID",
                             f"{where} claim_id {c['claim_id']!r}"))
        claim_ids.add(c["claim_id"])
        kind, ref = c["kind"], c["key_ref"]
        if section is not None and (
                c["rubric_area"] != SECTION_AREA[section]
                or (ref in every_ref and ref not in items
                    and ref not in contra)):
            findings.append(("GRADER_OUT_OF_SECTION",
                             f"{where} {c['rubric_area']}/{ref!r} is "
                             f"outside section {section!r}"))
            continue
        quote = c.get("answer_quote")
        if kind == "error" and ref in contra:
            # A contraindicated[] error is a next-step error, and one
            # claim per contraindicated id.
            if c["rubric_area"] != "next_step":
                findings.append(("GRADER_AREA_MISMATCH",
                                 f"{where} error on contraindicated "
                                 f"{ref!r} must have rubric_area "
                                 f"'next_step'"))
                continue
            if ref in contra_seen:
                findings.append(("GRADER_DUPLICATE_CLAIM", ref))
            contra_seen.add(ref)
            entry = contra[ref]
        else:
            if kind == "error" and not (
                    ref in items and items[ref][0] == "differential"):
                findings.append(("GRADER_ERROR_UNKEYED",
                                 f"{where} marks error without a key_ref "
                                 f"to contraindicated[] or a ranked "
                                 f"differential item (key_ref={ref!r})"))
                continue
            if ref not in items or items[ref][0] != c["rubric_area"]:
                code = ("GRADER_AREA_MISMATCH" if kind == "error"
                        else "GRADER_KEY_REF_UNRESOLVED")
                findings.append((code, f"{where} key_ref {ref!r} with "
                                 f"rubric_area {c['rubric_area']!r}"))
                continue
            entry = items[ref][1]
            # One claim per key item, whatever its kind: credit + error
            # or two errors on one ref is a duplicate.
            if ref in covered:
                findings.append(("GRADER_DUPLICATE_CLAIM", ref))
            covered[ref] = kind
        if not any(norm(c["term"]) == norm(v) for v in vocab):
            findings.append(("GRADER_INVENTED_TERM",
                             f"{where} term {c['term']!r} is not in the "
                             f"validated lexicon"))
            continue
        if not any(norm(c["term"]) == norm(n) for n in _names(entry)):
            findings.append(("GRADER_TERM_KEY_MISMATCH",
                             f"{where} term {c['term']!r} is not "
                             f"{ref}'s term or synonym"))
            continue
        said = any(contains_term(text, n) for n in _names(entry))
        if kind == "miss":
            if quote is not None:
                findings.append(("GRADER_MISS_QUOTE",
                                 f"{where} miss carries answer_quote "
                                 f"{quote!r}"))
            elif said:
                findings.append(("GRADER_MISS_CONTRADICTED",
                                 f"{where} the answer names {ref}"))
            continue
        if not isinstance(quote, str) or not quote.strip():
            findings.append(("GRADER_QUOTE_MISSING", where))
        elif not quote_in(quote, text):
            findings.append(("GRADER_QUOTE_NOT_VERBATIM",
                             f"{where} quote {quote!r} is not in the "
                             f"learner's answer"))
        elif not any(contains_term(quote, n) for n in _names(entry)):
            findings.append(("GRADER_CREDIT_UNSUPPORTED",
                             f"{where} quote does not name {ref}"))
    for ref, (area, _) in items.items():
        if ref not in covered:
            findings.append(("GRADER_KEY_ITEM_UNCOVERED", ref))
    prose = [out["attending_feedback"]] + [
        c["comment"] for c in out["claims"]
        if isinstance(c, dict) and isinstance(c.get("comment"), str)]
    for p in prose:
        for m in _PROSE_TERM.finditer(p):
            phrase = m.group(0)
            if not any(contains_term(v, phrase) or contains_term(phrase, v)
                       for v in vocab):
                warnings.append(("PROSE_TERM_UNVETTED", phrase))
    return findings, warnings


def score(loaded, out, section=None):
    """Scores are computed here, from cited claims — never taken from
    the grader.

    section=None: the full rehearsal's score. It leads with the Core
    Gate, core_pass: true iff every must-not-miss item is covered,
    every key.next_step item is credited, and there are no errors (a
    case with no must-not-miss item passes that leg, 0 == 0). The
    morphology and differential counts follow as secondary
    completeness: reported, never gating, never rescuing a failed
    core. A boolean gate, not weights. With a section: {section,
    credit, of, errors} over that section's key items only — credit
    and errors alike are filtered to the section (next_step errors
    include contraindicated[] ids); no core_pass there, and verdict()
    is unchanged."""
    case = loaded.case
    claims = out["claims"]
    _check_section(section)
    if section is not None:
        ids = {it["item_id"] for it in section_items(case, section)}
        err_ids = set(ids)
        if section == "next_step":
            err_ids |= set(case["key"]["contraindicated"])
        return {"section": section,
                "credit": len({c["key_ref"] for c in claims
                               if c["kind"] == "credit"
                               and c["key_ref"] in ids}),
                "of": len(ids),
                "errors": [c["key_ref"] for c in claims
                           if c["kind"] == "error"
                           and c["key_ref"] in err_ids]}
    res = {}
    for area in RUBRIC_AREAS:
        total = len(case["key"][area])
        credit = sum(1 for c in claims if c["rubric_area"] == area
                     and c["kind"] == "credit")
        res[area] = {"credit": credit, "of": total}
    mnm = {it["item_id"] for it in case["key"]["differential"]
           if it["must_not_miss"]}
    res["must_not_miss"] = {
        "covered": sum(1 for c in claims if c["kind"] == "credit"
                       and c["key_ref"] in mnm),
        "of": len(mnm)}
    res["errors"] = [c["key_ref"] for c in claims if c["kind"] == "error"]
    core = (res["must_not_miss"]["covered"] == res["must_not_miss"]["of"]
            and res["next_step"]["credit"] == res["next_step"]["of"]
            and len(res["errors"]) == 0)
    return {"core_pass": core, **res}


def unkeyed_notes(loaded, answer):
    """A learner term matching no key item and no contraindicated
    entry gets a neutral note — outside the score, never an error."""
    known = []
    for _, it in _items(loaded.case):
        known += _names(it)
    for e in contraindicated_entries(loaded.case, loaded.lexicon).values():
        known += _names(e)
    notes = []
    for t in [answer["morphology"], *answer["differential"],
              answer["next_step"]]:
        if t.strip() and not any(contains_term(t, k) for k in known):
            notes.append(NOT_IN_KEY.format(term=t.strip()))
    return notes


# -------------------------------------------------------------- display

DISPLAY_FIELDS = ("path", "attribution")
# Image fields that are key material or provenance; none may ride in
# a display entry.
DISPLAY_FORBIDDEN = ("diagnosis_ref", "morphology_ref", "source_url",
                     "sha256", "license", "image_id", "exam_target",
                     "deidentified_checked")


def _cached(loaded, im):
    """The image's file in the pack's import cache, re-checked at
    display time (presence and sha256). No fetch: a missing or
    changed file refuses."""
    path = os.path.join(loaded.pack_dir or "", im["path"])
    root = os.path.realpath(loaded.pack_dir or "")
    real = os.path.realpath(path)
    w = f"image {im['image_id']}"
    if not loaded.pack_dir or not real.startswith(root + os.sep):
        raise DisplayRefused([vp.Finding("IMAGE_PATH_ESCAPE", w,
                                         im["path"])])
    if not os.path.isfile(real):
        raise DisplayRefused([vp.Finding("IMAGE_CACHE_MISSING", w,
                                         im["path"])])
    if vp.file_sha256(real) != im["sha256"]:
        raise DisplayRefused([vp.Finding("IMAGE_SHA_MISMATCH", w,
                                         im["path"])])
    return path


def display_entries(loaded, revealed, first_exam):
    """Learner-facing display for one accepted patient turn.

    Binding rule: an image is shown when its exam_target equals, under
    textnorm.norm, the exam_target of an exam finding in `revealed`;
    an image with a null (or absent) exam_target is shown on the
    case's first exam reveal only (`first_exam`). A turn revealing no
    exam finding shows nothing — an unlisted site shows nothing.

    Each entry is exactly {path, attribution}: the cached file inside
    the pack, and its credit line. Raises DisplayRefused when a
    displayable file is not usable in the cache."""
    by_id = {f["finding_id"]: f for f in loaded.case["findings"]}
    sites = {norm(by_id[r]["exam_target"]) for r in revealed
             if r in by_id and by_id[r]["kind"] == "exam"}
    if not sites:
        return []
    out = []
    for im in loaded.images:
        site = im.get("exam_target")
        if (site is None and first_exam) or \
                (site is not None and norm(site) in sites):
            out.append({"path": _cached(loaded, im),
                        "attribution": im.get("attribution", "")})
    return out


def check_display(loaded, entries):
    """Codes for a display payload. Empty list = acceptable. Exactly
    {path, attribution} per entry; no key field, key term, synonym,
    or key id anywhere in it (path: the pack-relative part, key
    names only, folded — the verify_pack path rule)."""
    codes = []
    if not isinstance(entries, list):
        return [("DISPLAY_SCHEMA", "display must be a list of entries")]
    secret = secret_terms(loaded.case, loaded.lexicon)
    names = vp.key_names(loaded.case)
    for i, e in enumerate(entries):
        where = f"display[{i}]"
        if not isinstance(e, dict):
            codes.append(("DISPLAY_SCHEMA", f"{where} is not an object"))
            continue
        for k in sorted(set(e) & set(DISPLAY_FORBIDDEN)):
            codes.append(("DISPLAY_KEY_MATERIAL", f"{where} carries {k!r}"))
        if set(e) != set(DISPLAY_FIELDS) or \
                not all(isinstance(v, str) for v in e.values()):
            codes.append(("DISPLAY_SCHEMA", f"{where} must be exactly "
                          f"{{path: str, attribution: str}}"))
        for k, v in e.items():
            text = v if isinstance(v, str) else json.dumps(v)
            if k == "path" and isinstance(v, str):
                rel = os.path.relpath(v, loaded.pack_dir) \
                    if os.path.isabs(v) and loaded.pack_dir else v
                hit = next((t for t in names
                            if contains_folded(rel, t)), None)
            else:
                hit = next((t for t in secret
                            if contains_term(text, t)), None)
            if hit is not None:
                codes.append(("DISPLAY_KEY_MATERIAL",
                              f"{where}.{k} names {hit!r}"))
    return codes


# -------------------------------------------------------------- session

class MemoryStore:
    """Everything a session persists, in one place the tests can
    read whole: transcript (learner-visible), side channel (revealed
    ids, never shown), audit (PHI guard events only), results."""

    def __init__(self):
        self.transcript, self.side_channel = [], []
        self.audit, self.results = [], []

    def dump(self):
        return json.dumps([self.transcript, self.side_channel,
                           self.audit, self.results], ensure_ascii=False)


class JsonlStore(MemoryStore):
    """MemoryStore that also appends each record to a JSONL file."""

    def __init__(self, directory):
        super().__init__()
        self.dir = directory
        os.makedirs(directory, exist_ok=True)

    def _w(self, name, rec):
        with open(os.path.join(self.dir, name + ".jsonl"), "a",
                  encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def add(self, name, rec):
        getattr(self, name).append(rec)
        self._w(name, rec)


def _add(store, name, rec):
    if hasattr(store, "add"):
        store.add(name, rec)
    else:
        getattr(store, name).append(rec)


class Session:
    def __init__(self, loaded, patient_fn, grader_fn, store=None):
        self.loaded = loaded
        self.patient_fn, self.grader_fn = patient_fn, grader_fn
        self.store = store if store is not None else MemoryStore()
        self.turns, self.answer = [], None
        self.exam_shown = False

    def _phi(self):
        _add(self.store, "transcript",
             {"role": "learner", "text": phi_guard.PLACEHOLDER})
        _add(self.store, "audit", dict(phi_guard.AUDIT_EVENT))
        return {"ok": True, "phi": True, "shown": phi_guard.WARNING}

    def start(self):
        text = disclaimer()
        if self.loaded.fixture:
            text = "[FIXTURE — battery only, not a rehearsal]\n" + text
        _add(self.store, "transcript", {"role": "system", "text": text})
        return text

    def learner(self, turn):
        """One learner turn: {kind: ask|exam, text, target?}. The PHI
        guard sees every string before anything else does."""
        decisions = [phi_guard.guard(turn.get("text") or ""),
                     phi_guard.guard(turn.get("target") or "")]
        if any(d.flagged for d in decisions):
            return self._phi()
        clean = {"kind": turn.get("kind"), "text": turn.get("text") or ""}
        if turn.get("kind") == "exam":
            clean["target"] = turn.get("target") or ""
        out = self._patient_output(clean)
        codes = check_patient_turn(self.loaded, clean, out)
        if codes:
            # A rejected output is never shown or stored; the role
            # regenerates. Only the codes are kept.
            _add(self.store, "results", {"patient_rejected":
                                         [c for c, _ in codes]})
            return {"ok": False, "codes": codes, "shown": None}
        # The learner-facing display step, after the patient output is
        # accepted and before anything is shown or stored. Fail closed:
        # an unusable cache file or a display payload carrying key
        # material refuses the turn.
        try:
            display = display_entries(self.loaded, out["revealed"],
                                      not self.exam_shown)
        except DisplayRefused as exc:
            dcodes = [(f.code, f"{f.where}: {f.detail}")
                      for f in exc.findings]
        else:
            dcodes = check_display(self.loaded, display)
        if dcodes:
            _add(self.store, "results", {"display_refused":
                                         [c for c, _ in dcodes]})
            return {"ok": False, "codes": dcodes, "shown": None}
        if any(r in self._exam_ids() for r in out["revealed"]):
            self.exam_shown = True
        _add(self.store, "transcript", dict(clean, role="learner"))
        _add(self.store, "transcript", {"role": "patient",
                                        "text": out["text"]})
        if display:
            _add(self.store, "transcript", {"role": "display",
                                            "images": display})
        _add(self.store, "side_channel", {"revealed": out["revealed"]})
        self.turns.append((clean, out))
        return {"ok": True, "shown": out["text"], "display": display}

    def _patient_output(self, clean):
        """One patient output. An exam turn at a fully image-bound
        site is answered by the Session itself — the neutral framing
        line and the matched findings — so the patient model can
        neither stall nor reword the line, and never holds the
        descriptive text (the morphology key)."""
        if clean.get("kind") == "exam":
            target = norm(clean.get("target") or "")
            matched = {f["finding_id"]
                       for f in self.loaded.case["findings"]
                       if f["kind"] == "exam"
                       and norm(f["exam_target"]) == target}
            if matched and matched <= image_bound_ids(self.loaded):
                site = next(f["exam_target"]
                            for f in self.loaded.case["findings"]
                            if f["finding_id"] in matched)
                return {"text": exam_framing(site),
                        "revealed": sorted(matched)}
        return self.patient_fn(patient_context(self.loaded), clean)

    def _exam_ids(self):
        return {f["finding_id"] for f in self.loaded.case["findings"]
                if f["kind"] == "exam"}

    def commit(self, morphology, differential, next_step):
        strings = [morphology, next_step, *differential]
        if any(phi_guard.guard(s).flagged for s in strings):
            return self._phi()
        if not (morphology.strip() and next_step.strip()
                and any(d.strip() for d in differential)):
            return {"ok": False, "codes": [("COMMIT_INCOMPLETE", "")]}
        self.answer = {"morphology": morphology,
                       "differential": list(differential),
                       "next_step": next_step}
        _add(self.store, "transcript", {"role": "learner",
                                        "committed": self.answer})
        return {"ok": True}

    def grade(self):
        if self.answer is None:
            return {"ok": False, "codes": [("GRADER_BEFORE_COMMIT",
                                            "learner has not committed")]}
        out = self.grader_fn(grader_context(self.loaded, self.answer))
        findings, warnings = check_grader_output(self.loaded,
                                                 self.answer, out)
        findings += check_session(self.loaded, self.turns)
        if findings:
            _add(self.store, "results", {"grader_rejected":
                                         [c for c, _ in findings]})
            return {"ok": False, "codes": findings, "warnings": warnings}
        sc = score(self.loaded, out)
        result = {"core_pass": sc["core_pass"], "score": sc,
                  "notes": unkeyed_notes(self.loaded, self.answer),
                  "warnings": [w for w, _ in warnings],
                  "feedback": out["attending_feedback"]}
        _add(self.store, "results", result)
        return dict(result, ok=True)


# --------------------------------------------------------------- review
#
# Spaced review of a validated pack's keys, one card per case section.
# Cards are derived from the pack every time it is loaded (no
# cards.json, nothing written into the pack) and reconciled against
# the learner's private review state (srs.py). Cards stay outside
# validated_sha256: they are a view of signed content, not content.

REVIEW_PROMPTS = {
    "morphology": "Describe the morphology in the image(s).",
    "differential": "Give your ranked differential for the image(s).",
    "next_step": "Give your next step for the image(s).",
    "must_not_miss": "Name every must-not-miss item for the image(s).",
}
REVIEW_ANSWER_FIELD = {"morphology": "morphology",
                       "differential": "differential",
                       "next_step": "next_step",
                       "must_not_miss": "differential"}


def card_id(case_id, section):
    return f"{case_id}::{section}"


def card_slice(case, lexicon, section):
    """What a card grades: its section's key (section_key), plus, for
    next_step, the contraindicated lexicon entries an error goes
    through."""
    out = dict(section_key(case, section))
    if section == "next_step":
        entries = contraindicated_entries(case, lexicon)
        out["contraindicated_entries"] = [
            entries[t] for t in case["key"]["contraindicated"]
            if t in entries]
    return out


def card_source_hash(key_slice, image_hashes):
    """sha256(JCS(card's key slice + image_hashes)). A change to
    either sends that card (only) back to box 0."""
    return jcs.sha256_hex({"key_slice": key_slice,
                           "image_hashes": list(image_hashes)})


def derive_cards(pack, mode="import"):
    """Every card of a pack, in case order then SECTIONS order.

    Only cases a session may load give cards: status "validated"
    (fixture mode: "fixture"). Empty-card edges: a case with no
    image_refs gives 0 cards; a section with no key items (e.g. no
    must_not_miss differential item) gives no card. The front is the
    case's images by image_refs / image_hashes — never by
    exam_target."""
    want = "fixture" if mode == "fixture" else "validated"
    sha = {im["image_id"]: im["sha256"] for im in pack["images"]}
    cards = []
    for case in pack["cases"]:
        if case["status"] != want or not case["image_refs"]:
            continue
        hashes = [sha[r] for r in case["image_refs"]]
        for section in SECTIONS:
            if not section_items(case, section):
                continue
            ks = card_slice(case, pack["lexicon"], section)
            cards.append({
                "card_id": card_id(case["case_id"], section),
                "case_id": case["case_id"], "section": section,
                "key_slice": ks,
                "front": {"prompt": REVIEW_PROMPTS[section],
                          "image_refs": list(case["image_refs"])},
                "source_hash": card_source_hash(ks, hashes)})
    return cards


def verify_cards(pack, cards):
    """Verifier checks on derived cards, as at import: the key-term
    scan (no case key term, synonym, or id on a card's front — the
    prompt by whole-word term match, image attribution and path by
    the folded match verify_pack uses) and lexicon scope (every term
    on a card's back is a key term or synonym of its case or a
    validated lexicon entry; every contraindicated id resolves in the
    lexicon). Returns vp.Findings; empty = clean."""
    out = []
    cases = {c["case_id"]: c for c in pack["cases"]}
    images = {im["image_id"]: im for im in pack["images"]}
    lexicon = pack["lexicon"]
    lex_ids = {e["term_id"] for e in lexicon["entries"]}
    for cd in cards:
        w = f"card {cd.get('card_id')}"
        case = cases.get(cd.get("case_id"))
        if case is None or cd.get("section") not in SECTIONS or \
                cd["card_id"] != card_id(case["case_id"], cd["section"]):
            out.append(vp.Finding("CARD_UNRESOLVED", w,
                                  "card id does not name a case section"))
            continue
        ks = cd["key_slice"]
        area = SECTION_AREA[cd["section"]]
        if not ks.get(area):
            out.append(vp.Finding("CARD_EMPTY", w, "no key items"))
        refs = cd["front"]["image_refs"]
        if not refs:
            out.append(vp.Finding("CARD_EMPTY", w, "no images"))
        # Key-term scan on the front.
        secret = secret_terms(case, lexicon)
        if any(contains_term(cd["front"]["prompt"], t) for t in secret):
            out.append(vp.Finding("CARD_KEY_TERM", w,
                                  "front prompt carries a key term"))
        names = vp.key_names(case)
        ids = [it["item_id"] for _, it in _items(case)]
        for r in refs:
            im = images.get(r)
            if im is None or r not in case["image_refs"]:
                out.append(vp.Finding("CARD_UNRESOLVED", w,
                                      f"front image {r!r}"))
                continue
            for field, text, terms in (
                    ("attribution", im.get("attribution", ""),
                     names + ids),
                    ("path", im["path"], names)):
                hit = next((t for t in terms
                            if contains_folded(text, t)), None)
                if hit is not None:
                    out.append(vp.Finding("CARD_KEY_TERM", w,
                                          f"front image {r} {field} "
                                          f"carries {hit!r}"))
        # Lexicon scope on the back.
        vocab = {norm(v) for v in validated_lexicon(case, lexicon)}
        back = []
        for it in ks.get(area, []):
            back += _names(it)
        for e in ks.get("contraindicated_entries", []):
            back += _names(e)
        for t in back:
            if norm(t) not in vocab:
                out.append(vp.Finding("CARD_LEXICON_SCOPE", w,
                                      f"back term {t!r} is outside the "
                                      f"validated lexicon"))
        for t in ks.get("contraindicated", []):
            if t not in lex_ids:
                out.append(vp.Finding("CARD_LEXICON_SCOPE", w,
                                      f"contraindicated {t!r} not in "
                                      f"the lexicon"))
    return out


def verdict(section, sc):
    """A section score -> pass | partial | miss.

    Any error in the card's area is a miss. must_not_miss is
    full-marks-only: pass when every flagged item is credited, else
    miss. Every other section: pass = credit == of with zero errors;
    partial = 0 < credit < of; else miss. No top-rank requirement, no
    double-count cap, no threshold (calibration, not v1)."""
    if sc["of"] <= 0:
        raise ValueError("a card with no key items has no verdict")
    if sc["errors"]:
        return "miss"
    if sc["credit"] >= sc["of"]:
        return "pass"
    if section != "must_not_miss" and sc["credit"] > 0:
        return "partial"
    return "miss"


class ReviewDeck:
    """A verified pack's derived cards, plus each carded case loaded
    the way the grader needs it (no persona: review has no patient)."""

    def __init__(self, pack, pack_dir, cards, fixture):
        self.pack_id, self.pack_dir = pack["pack_id"], pack_dir
        self.fixture, self.cards = fixture, cards
        self.by_id = {cd["card_id"]: cd for cd in cards}
        by_img = {im["image_id"]: im for im in pack["images"]}
        self.cases = {}
        for case in pack["cases"]:
            if any(cd["case_id"] == case["case_id"] for cd in cards):
                self.cases[case["case_id"]] = LoadedCase(
                    case, None, pack["lexicon"], fixture,
                    [by_img[r] for r in case["image_refs"]], pack_dir)

    def hashes(self):
        return {cd["card_id"]: cd["source_hash"] for cd in self.cards}

    def front(self, cid):
        """The learner-facing front: prompt + the case's images as
        {path, attribution}, from the import cache (re-checked by
        sha256). Raises DisplayRefused on a cache problem or any key
        material in the payload."""
        cd = self.by_id[cid]
        loaded = self.cases[cd["case_id"]]
        images = [{"path": _cached(loaded, im),
                   "attribution": im.get("attribution", "")}
                  for im in loaded.images]
        codes = check_display(loaded, images)
        if codes:
            raise DisplayRefused([vp.Finding(c, cid, d)
                                  for c, d in codes])
        return {"card_id": cid, "section": cd["section"],
                "prompt": cd["front"]["prompt"], "images": images}


def _deck(pack_dir, mode, allowlist_path):
    findings = vp.verify_pack(pack_dir, mode, allowlist_path=allowlist_path)
    if findings:
        raise LoadRefused(findings)
    pack = _read(pack_dir)
    if mode == "import" and pack["lexicon"]["status"] != "validated":
        raise LoadRefused([vp.Finding(
            "STATUS_REFUSED", "lexicon",
            f"lexicon status {pack['lexicon']['status']!r} "
            "is not validated for review")])
    cards = derive_cards(pack, mode)
    findings = verify_cards(pack, cards)
    if findings:
        raise LoadRefused(findings)
    return ReviewDeck(pack, pack_dir, cards, fixture=mode == "fixture")


def load_review(pack_dir, allowlist_path=vp.DEFAULT_ALLOWLIST):
    """Load-time derive for review: verify_pack in import mode (a
    content pack whose every item is validated or retired), then
    derive cards from the validated cases and verify them."""
    return _deck(pack_dir, "import", allowlist_path)


def load_review_fixture(pack_dir):
    """The tests' and battery's door: fixture packs only."""
    return _deck(pack_dir, "fixture", None)


def import_reconcile(deck, state_path):
    """Import-reconcile: bring the learner's review state in line with
    the pack's derived cards (new cards added, changed cards back to
    box 0) and save it. Returns {"added": [...], "reset": [...]}."""
    path = srs.check_state_path(state_path, deck.pack_dir)
    state = srs.load_state(path)
    report = srs.reconcile(state, deck.pack_id, deck.hashes())
    srs.save_state(path, state)
    return report


class ReviewSession:
    """One review batch: disclaimer first; due cards first, then new
    cards (4-8 a day); 5-10 cards per batch; every learner string
    through the PHI guard; the grader section-scoped; the state saved
    after every graded card. The state is the session's only write
    and is never reported."""

    def __init__(self, deck, grader_fn, state_path, today=None,
                 new_per_day=srs.DEFAULT_NEW_PER_DAY,
                 batch=srs.DEFAULT_BATCH):
        self.deck, self.grader_fn = deck, grader_fn
        self.path = srs.check_state_path(state_path, deck.pack_dir)
        self.today = today or datetime.date.today()
        self.new_per_day = new_per_day
        self.state = srs.load_state(self.path)
        self.reconciled = srs.reconcile(self.state, deck.pack_id,
                                        deck.hashes())
        srs.save_state(self.path, self.state)
        self.pending = srs.queue(self.state, deck.pack_id,
                                 [cd["card_id"] for cd in deck.cards],
                                 self.today,
                                 new_per_day, batch)
        self.audit = []
        self.started = False

    def start(self):
        self.started = True
        text = disclaimer()
        if self.deck.fixture:
            text = "[FIXTURE — battery only, not a rehearsal]\n" + text
        return text

    def current(self):
        """The front of the next card, or None when the batch is
        done."""
        if not self.started:
            raise RuntimeError("REVIEW_BEFORE_DISCLAIMER")
        return self.deck.front(self.pending[0]) if self.pending else None

    def answer(self, answer):
        """Grade the learner's answer to the current card. answer is
        {"morphology": str} / {"differential": [str]} (differential
        and must_not_miss) / {"next_step": str}."""
        if not self.started:
            raise RuntimeError("REVIEW_BEFORE_DISCLAIMER")
        if not self.pending:
            return {"ok": False, "codes": [("REVIEW_DONE", "")]}
        cid = self.pending[0]
        cd = self.deck.by_id[cid]
        section = cd["section"]
        field = REVIEW_ANSWER_FIELD[section]
        val = answer.get(field) if isinstance(answer, dict) else None
        listed = field == "differential"
        strings = val if listed and isinstance(val, list) else [val]
        if listed != isinstance(val, list) or \
                not all(isinstance(s, str) for s in strings):
            return {"ok": False, "codes": [("REVIEW_INCOMPLETE", field)]}
        if any(phi_guard.guard(s).flagged for s in strings):
            # Nothing forwarded, nothing saved; the card stays current.
            self.audit.append(dict(phi_guard.AUDIT_EVENT))
            return {"ok": True, "phi": True, "shown": phi_guard.WARNING}
        if not any(s.strip() for s in strings):
            return {"ok": False, "codes": [("REVIEW_INCOMPLETE", field)]}
        clean = {field: list(val) if isinstance(val, list) else val}
        loaded = self.deck.cases[cd["case_id"]]
        out = self.grader_fn(grader_context(loaded, clean, section))
        findings, warnings = check_grader_output(loaded, clean, out,
                                                 section)
        if findings:
            # Rejected grading: the role regenerates; nothing saved.
            return {"ok": False, "codes": findings,
                    "warnings": warnings}
        sc = score(loaded, out, section)
        outcome = verdict(section, sc)
        cards = srs.pack_state(self.state, self.deck.pack_id)["cards"]
        was_new = srs.is_new(cards[cid])
        cards[cid] = srs.schedule(cards[cid], outcome, self.today)
        if was_new:
            srs.count_new(self.state, self.deck.pack_id, self.today)
        srs.save_state(self.path, self.state)
        self.pending.pop(0)
        back = [it["term"] for it in section_items(loaded.case, section)]
        return {"ok": True, "card_id": cid, "outcome": outcome,
                "score": sc, "back": back,
                "feedback": out["attending_feedback"],
                "warnings": [w for w, _ in warnings],
                "due": cards[cid]["due"]}
