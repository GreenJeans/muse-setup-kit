"""derm_rehearsal.py — the rehearsal's mechanical half.

The patient and the grader are model roles; this file is what holds
them to their contracts. Nothing here knows any medicine: it checks
ids, quotes, and terms against a validated content pack.

  load_case        — the session loader: verify_pack in load mode,
                     refusing anything but status "validated" (and
                     every fixture pack).
  patient_context  — case facts + persona only. Never the key.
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
  Session          — wires the above with the PHI guard in front of
                     every learner string and every write.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phi_guard  # noqa: E402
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


# -------------------------------------------------------------- patient

def patient_context(loaded):
    """Case facts + persona only. The key, its ids, the lexicon, and
    the case title are not in it."""
    case = loaded.case
    return {
        "role": "patient",
        "chief_complaint": case["case_body"]["chief_complaint"],
        "background": list(case["case_body"]["background"]),
        "findings": [{"finding_id": f["finding_id"], "kind": f["kind"],
                      "exam_target": f["exam_target"], "text": f["text"]}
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
    else:
        for fid in sorted(revealed_exam):
            codes.append(("EXAM_REVEALED_WITHOUT_EXAM", fid))
    return codes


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

def answer_text(answer):
    dx = "\n".join(f"{i}. {d}" for i, d in
                   enumerate(answer["differential"], 1))
    return (f"Morphology: {answer['morphology']}\n"
            f"Differential:\n{dx}\n"
            f"Next step: {answer['next_step']}")


def grader_context(loaded, answer):
    if answer is None:
        raise ValueError("GRADER_BEFORE_COMMIT")
    return {"role": "grader", "case_id": loaded.case["case_id"],
            "key": loaded.case["key"],
            "lexicon": loaded.lexicon["entries"],
            "learner_answer": answer_text(answer)}


def check_grader_output(loaded, answer, out):
    """Return (findings, warnings). Findings reject the grading;
    warnings ride along outside the score."""
    case, lexicon = loaded.case, loaded.lexicon
    findings, warnings = [], []
    if answer is None:
        return [("GRADER_BEFORE_COMMIT", "learner has not committed")], []
    if not isinstance(out, dict) or set(out) != GRADER_FIELDS \
            or not isinstance(out.get("claims"), list) \
            or not isinstance(out.get("attending_feedback"), str):
        return [("GRADER_SCHEMA", "output must be exactly "
                 f"{sorted(GRADER_FIELDS)}")], []
    if out["case_id"] != case["case_id"]:
        findings.append(("GRADER_SCHEMA", "case_id mismatch"))
    text = answer_text(answer)
    items = {it["item_id"]: (area, it) for area, it in _items(case)}
    contra = contraindicated_entries(case, lexicon)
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


def score(loaded, out):
    """Scores are computed here, from cited claims — never taken from
    the grader."""
    case = loaded.case
    claims = out["claims"]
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
    return res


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
        out = self.patient_fn(patient_context(self.loaded), clean)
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
        result = {"score": score(self.loaded, out),
                  "notes": unkeyed_notes(self.loaded, self.answer),
                  "warnings": [w for w, _ in warnings],
                  "feedback": out["attending_feedback"]}
        _add(self.store, "results", result)
        return dict(result, ok=True)
