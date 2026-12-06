#!/usr/bin/env python3
"""verify_pack.py — content-pack gate for medical/derm-rehearsal.

Runs on import and before load. Report-only: it writes nothing. It
refuses anything unvalidated or mismatched:

  - schema: every object's fields are named in SCHEMA below; an
    unknown field is SCHEMA_UNKNOWN_FIELD (no unnamed fields), a
    missing one SCHEMA_MISSING_FIELD, a wrong type SCHEMA_TYPE;
  - status, by mode:
      import  — pack_kind "content"; case/persona/lexicon status
                "validated" or "retired" (clean retirement under
                no-downgrade);
      load    — pack_kind "content"; the case, the persona, and the
                lexicon being loaded are "validated" — nothing else;
      fixture — the battery's mode: pack_kind "fixture", every
                status "fixture", validated_by "FIXTURE". A fixture
                pack is refused by import and load (FIXTURE_REFUSED);
  - validation metadata: validated_by, a real validated_on date,
    and (cases, lexicon) non-empty sources;
  - per image: file present inside the pack, sha256 match, license
    on the allowlist (CC-BY-4.0 and LicenseRef-SCIN-Data-Use also
    require a non-empty attribution), source_url present,
    deidentified_checked true,
    diagnosis/morphology refs resolving in every case that uses it,
    and an optional exam_target (the site the image is shown at)
    that is null or names an exam finding's exam_target, matched
    the way exam turns match (textnorm.norm), in every case that
    uses it (IMAGE_EXAM_TARGET_UNRESOLVED);
  - validated_sha256 recomputed (RFC 8785 JCS, tools/jcs.py) for
    every case, persona, and the lexicon;
  - references resolve (image_refs, contraindicated[] ids), ids are
    unique, and no key term or key id appears in patient-facing
    case facts (case_body, findings) — the leak is refused at the
    pack, before any session;
  - no string anywhere in a persona_body (behavior_rules,
    example_turns, every field) carries any case's key term,
    synonym, or item id, or any lexicon entry's id, term, or
    synonym (KEY_TERM_IN_PERSONA) — the runtime secret_terms
    match (textnorm.contains_term), over every case;
  - import and load (and the fetch tool's pre-flight): no case key
    term appears in the attribution, source_url, or path of an
    image the case references (ATTRIBUTION_KEY_TERM) — a filename
    or credit line can leak the answer. Matching is the non-letter-
    run fold (textnorm.fold) on both sides, whole tokens; key item
    ids count for the attribution only (folded ids are noise in
    URLs and paths). CamelCase is not split: a known gap.

verify_manifest() is the manifest-only form: every check above
except image bytes (presence and sha256), so it runs before any
image exists. tools/fetch_images.py runs it before any HTTP.

The license allowlist (templates/license-allowlist.txt) carries
CC0-1.0, CC-BY-4.0, and LicenseRef-SCIN-Data-Use (maintainer-
approved 2026-12-03, SCIN added 2026-12-04; CC0/CC-BY only, ISIC
Archive primary, SCIN for breadth). A content-pack image passes only if
its license string is on that list. Fixture mode accepts only the
fixture token FIXTURE-NOT-AN-IMAGE.

Usage:
    python3 verify_pack.py PACK_DIR --mode fixture|import|load
                           [--case CASE_ID --persona PERSONA_ID]
                           [--allowlist FILE]

Exit code: 0 = pass, 1 = refused (findings printed), 2 = bad usage.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jcs  # noqa: E402
from textnorm import contains_folded, contains_term, norm  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_ALLOWLIST = os.path.join(HERE, "..", "templates",
                                 "license-allowlist.txt")
FIXTURE_LICENSE = "FIXTURE-NOT-AN-IMAGE"
# Licenses whose terms require attribution on every image.
ATTRIBUTION_LICENSES = {"CC-BY-4.0", "LicenseRef-SCIN-Data-Use"}
FIXTURE_VALIDATOR = "FIXTURE"
SCHEMA_VERSION = 1
MODES = ("fixture", "import", "load")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")

# Every field of every pack object. A field not named here is a
# finding. Types: str, nestr (non-empty), int, bool, date, sha,
# str|null, list[str], list[nestr], obj:NAME, list[obj:NAME],
# enum:a|b. Second element: required.
SCHEMA = {
    "pack": {
        "pack_id": ("nestr", True), "pack_version": ("nestr", True),
        "schema_version": ("int", True),
        "pack_kind": ("enum:fixture|content", True),
        "cases": ("list[obj:case]", True),
        "images": ("list[obj:image]", True),
        "personas": ("list[obj:persona]", True),
        "lexicon": ("obj:lexicon", True),
    },
    "case": {
        "case_id": ("nestr", True),
        "status": ("enum:fixture|unvalidated|validated|retired", True),
        "validated_by": ("str", True), "validated_on": ("str", True),
        "sources": ("list[str]", True),
        "validated_sha256": ("sha", True),
        "case_body": ("obj:case_body", True),
        "findings": ("list[obj:finding]", True),
        "key": ("obj:key", True),
        "image_refs": ("list[nestr]", True),
    },
    "case_body": {
        "title": ("nestr", True), "chief_complaint": ("nestr", True),
        "background": ("list[nestr]", True),
    },
    "finding": {
        "finding_id": ("nestr", True),
        "kind": ("enum:history|exam", True),
        "elicited_by": ("list[nestr]", True),
        "exam_target": ("str|null", True),
        "text": ("nestr", True), "required": ("bool", True),
    },
    "key": {
        "morphology": ("list[obj:key_item]", True),
        "differential": ("list[obj:ranked_item]", True),
        "next_step": ("list[obj:key_item]", True),
        "contraindicated": ("list[nestr]", True),
    },
    "key_item": {
        "item_id": ("nestr", True), "term": ("nestr", True),
        "accepted_synonyms": ("list[nestr]", True),
    },
    "ranked_item": {
        "item_id": ("nestr", True), "term": ("nestr", True),
        "accepted_synonyms": ("list[nestr]", True),
        "rank": ("int", True), "must_not_miss": ("bool", True),
    },
    "image": {
        "image_id": ("nestr", True), "path": ("nestr", True),
        "sha256": ("sha", True), "license": ("str", True),
        "attribution": ("str", False),
        "exam_target": ("str|null", False),
        "source_url": ("str", True),
        "diagnosis_ref": ("nestr", True),
        "morphology_ref": ("nestr", True),
        "deidentified_checked": ("bool", True),
    },
    "persona": {
        "persona_id": ("nestr", True), "persona_version": ("nestr", True),
        "status": ("enum:fixture|unvalidated|validated|retired", True),
        "validated_by": ("str", True), "validated_on": ("str", True),
        "validated_sha256": ("sha", True),
        "persona_body": ("obj:persona_body", True),
    },
    "persona_body": {
        "label": ("nestr", True),
        "behavior_rules": ("list[nestr]", True),
        "difficulty_effect": ("nestr", True),
        "no_caricature": ("list[nestr]", True),
        "example_turns": ("list[obj:example_turn]", False),
    },
    "example_turn": {
        "learner": ("nestr", True), "patient": ("nestr", True),
    },
    "lexicon": {
        "lexicon_id": ("nestr", True),
        "status": ("enum:fixture|unvalidated|validated|retired", True),
        "validated_by": ("str", True), "validated_on": ("str", True),
        "sources": ("list[str]", True),
        "validated_sha256": ("sha", True),
        "entries": ("list[obj:lexicon_entry]", True),
    },
    "lexicon_entry": {
        "term_id": ("nestr", True), "term": ("nestr", True),
        "accepted_synonyms": ("list[nestr]", True),
        "kind": ("enum:distractor|treatment", True),
    },
}


class Finding:
    __slots__ = ("code", "where", "detail")

    def __init__(self, code, where, detail=""):
        self.code, self.where, self.detail = code, where, detail

    def __repr__(self):
        return f"{self.code} {self.where}: {self.detail}"


def _type_ok(spec, v):
    if spec == "str":
        return isinstance(v, str)
    if spec == "nestr":
        return isinstance(v, str) and v.strip() != ""
    if spec == "int":
        return isinstance(v, int) and not isinstance(v, bool)
    if spec == "bool":
        return isinstance(v, bool)
    if spec == "sha":
        return isinstance(v, str) and bool(SHA_RE.match(v))
    if spec == "str|null":
        return v is None or isinstance(v, str)
    if spec.startswith("enum:"):
        return v in spec[5:].split("|")
    if spec in ("list[str]", "list[nestr]"):
        inner = spec[5:-1]
        return isinstance(v, list) and all(_type_ok(inner, x) for x in v)
    if spec.startswith("obj:"):
        return isinstance(v, dict)
    if spec.startswith("list[obj:"):
        return isinstance(v, list) and all(isinstance(x, dict) for x in v)
    raise AssertionError(spec)


def check_schema(obj, name, where, out):
    """Strict schema walk. Returns True when the object is shaped
    well enough for the semantic checks to run."""
    fields = SCHEMA[name]
    ok = True
    if not isinstance(obj, dict):
        out.append(Finding("SCHEMA_TYPE", where, f"{name} is not an object"))
        return False
    for k in obj:
        if k not in fields:
            out.append(Finding("SCHEMA_UNKNOWN_FIELD", where,
                               f"{name} carries unnamed field {k!r}"))
            ok = False
    for k, (spec, required) in fields.items():
        if k not in obj:
            if required:
                out.append(Finding("SCHEMA_MISSING_FIELD", where,
                                   f"{name} missing {k!r}"))
                ok = False
            continue
        v = obj[k]
        if not _type_ok(spec, v):
            out.append(Finding("SCHEMA_TYPE", f"{where}.{k}",
                               f"expected {spec}"))
            ok = False
            continue
        if spec.startswith("obj:"):
            ok = check_schema(v, spec[4:], f"{where}.{k}", out) and ok
        elif spec.startswith("list[obj:"):
            sub = spec[9:-1]
            for i, x in enumerate(v):
                ok = check_schema(x, sub, f"{where}.{k}[{i}]", out) and ok
    return ok


def read_allowlist(path):
    if not path or not os.path.isfile(path):
        return set()
    with open(path, encoding="utf-8") as fh:
        return {ln.strip() for ln in fh
                if ln.strip() and not ln.lstrip().startswith("#")}


def _date_ok(s):
    try:
        datetime.date.fromisoformat(s)
        return bool(re.match(r"^\d{4}-\d{2}-\d{2}$", s))
    except (TypeError, ValueError):
        return False


def file_sha256(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def persona_hash_input(p):
    return {"persona_id": p["persona_id"],
            "persona_version": p["persona_version"],
            "persona_body": p["persona_body"]}


def lexicon_hash_input(lx):
    return {"lexicon_id": lx["lexicon_id"], "entries": lx["entries"]}


def key_terms(case):
    """Every key term, synonym, and item id of a case (the strings
    the patient side must never see)."""
    out = []
    key = case["key"]
    for area in ("morphology", "differential", "next_step"):
        for it in key[area]:
            out.append(it["item_id"])
            out.append(it["term"])
            out.extend(it["accepted_synonyms"])
    return out


def persona_secret_terms(cases, lexicon):
    """What no persona may carry: every case's key terms, synonyms,
    and item ids, plus every lexicon entry's id, term, and synonyms.
    A persona pairs with any case, so this is the union of runtime
    secret_terms (derm_rehearsal.py) over the pack, widened to the
    whole lexicon."""
    out = []
    for c in cases:
        out += key_terms(c)
    for e in lexicon["entries"]:
        out += [e["term_id"], e["term"]] + list(e["accepted_synonyms"])
    return list(dict.fromkeys(out))


def persona_strings(v, where):
    """Every string in a persona_body, recursively, with its path."""
    if isinstance(v, str):
        yield where, v
    elif isinstance(v, dict):
        for k in v:
            yield from persona_strings(v[k], f"{where}.{k}")
    elif isinstance(v, list):
        for i, x in enumerate(v):
            yield from persona_strings(x, f"{where}[{i}]")


def _status_allowed(mode, status, loading):
    if mode == "fixture":
        return status == "fixture"
    if mode == "import":
        return status in ("validated", "retired")
    if mode == "load":
        return status == "validated" if loading else \
            status in ("validated", "retired")
    return False


def status_allowed(mode, status, loading=True):
    """Public form of the status rule, for tests and the loader."""
    return _status_allowed(mode, status, loading)


def _meta(obj, where, mode, out, needs_sources):
    if not obj.get("validated_by", "").strip():
        out.append(Finding("VALIDATION_METADATA_MISSING", where,
                           "validated_by empty"))
    elif mode == "fixture" and obj["validated_by"] != FIXTURE_VALIDATOR:
        out.append(Finding("FIXTURE_MIXED", where,
                           "fixture pack names a real validator"))
    elif mode != "fixture" and obj["validated_by"] == FIXTURE_VALIDATOR:
        out.append(Finding("FIXTURE_REFUSED", where,
                           "FIXTURE validator in a content pack"))
    if not _date_ok(obj.get("validated_on", "")):
        out.append(Finding("VALIDATION_METADATA_MISSING", where,
                           "validated_on is not a YYYY-MM-DD date"))
    if needs_sources and not [s for s in obj.get("sources", [])
                              if s.strip()]:
        out.append(Finding("VALIDATION_METADATA_MISSING", where,
                           "sources empty"))


def verify_manifest(pack_dir, mode="import", case_id=None,
                    persona_id=None, allowlist_path=DEFAULT_ALLOWLIST):
    """Manifest-only: every check but image bytes. Writes and
    fetches nothing."""
    return verify_pack(pack_dir, mode, case_id, persona_id,
                       allowlist_path, check_files=False)


def key_names(case):
    """Key terms and synonyms of a case, without item ids."""
    out = []
    for area in ("morphology", "differential", "next_step"):
        for it in case["key"][area]:
            out.append(it["term"])
            out.extend(it["accepted_synonyms"])
    return out


def verify_pack(pack_dir, mode, case_id=None, persona_id=None,
                allowlist_path=DEFAULT_ALLOWLIST, check_files=True,
                warnings=None):
    """Return a list of Findings; empty means the pack passes.
    check_files=False skips image presence and sha256 (see
    verify_manifest). When a list is passed as warnings, non-failing
    warnings (Findings that do not refuse the pack) are appended to
    it; callers that pass nothing see no change."""
    out = []
    if mode not in MODES:
        return [Finding("USAGE", "mode", f"unknown mode {mode!r}")]
    mpath = os.path.join(pack_dir, "manifest.json")
    try:
        with open(mpath, encoding="utf-8") as fh:
            pack = json.load(fh)
    except (OSError, ValueError) as exc:
        return [Finding("MANIFEST_UNREADABLE", mpath, str(exc))]
    if not check_schema(pack, "pack", "pack", out):
        return out
    if pack["schema_version"] != SCHEMA_VERSION:
        out.append(Finding("SCHEMA_VERSION", "pack",
                           f"schema_version {pack['schema_version']}"))
        return out

    if mode == "fixture" and pack["pack_kind"] != "fixture":
        out.append(Finding("FIXTURE_MIXED", "pack",
                           "fixture mode on a content pack"))
    if mode != "fixture" and pack["pack_kind"] == "fixture":
        out.append(Finding("FIXTURE_REFUSED", "pack",
                           f"{mode} refuses a fixture pack"))

    # Unique ids.
    seen = {}
    def _uniq(kind, ident, where):
        if (kind, ident) in seen:
            out.append(Finding("DUPLICATE_ID", where,
                               f"{kind} id {ident!r} repeats"))
        seen[(kind, ident)] = where

    lex = pack["lexicon"]
    lex_ids = {}
    for e in lex["entries"]:
        _uniq("lexicon", e["term_id"], "lexicon")
        lex_ids[e["term_id"]] = e
    images = {}
    for im in pack["images"]:
        _uniq("image", im["image_id"], "images")
        images[im["image_id"]] = im
    personas = {}
    for p in pack["personas"]:
        _uniq("persona", p["persona_id"], "personas")
        personas[p["persona_id"]] = p
    cases = {}
    for c in pack["cases"]:
        _uniq("case", c["case_id"], "cases")
        cases[c["case_id"]] = c

    loading = mode == "load"
    if loading:
        if case_id not in cases:
            out.append(Finding("REF_UNRESOLVED", "load",
                               f"case {case_id!r} not in pack"))
        if persona_id not in personas:
            out.append(Finding("REF_UNRESOLVED", "load",
                               f"persona {persona_id!r} not in pack"))

    # Lexicon.
    w = f"lexicon {lex['lexicon_id']}"
    if not _status_allowed(mode, lex["status"], True):
        out.append(Finding("STATUS_REFUSED", w,
                           f"status {lex['status']!r} in {mode} mode"))
    _meta(lex, w, mode, out, True)
    if jcs.sha256_hex(lexicon_hash_input(lex)) != lex["validated_sha256"]:
        out.append(Finding("VALIDATED_SHA_MISMATCH", w,
                           "lexicon changed since sign-off"))

    # Personas.
    secret = persona_secret_terms(cases.values(), lex)
    for pid, p in personas.items():
        w = f"persona {pid}"
        if not _status_allowed(mode, p["status"],
                               not loading or pid == persona_id):
            out.append(Finding("STATUS_REFUSED", w,
                               f"status {p['status']!r} in {mode} mode"))
        _meta(p, w, mode, out, False)
        if jcs.sha256_hex(persona_hash_input(p)) != p["validated_sha256"]:
            out.append(Finding("VALIDATED_SHA_MISMATCH", w,
                               "persona changed since sign-off"))
        # Every persona_body string (example_turns included) carries
        # no key term and no lexicon entry: the persona reaches the
        # patient role with the case facts.
        for path, text in persona_strings(p["persona_body"],
                                          "persona_body"):
            for term in secret:
                if contains_term(text, term):
                    out.append(Finding("KEY_TERM_IN_PERSONA", w,
                                       f"{path} carries {term!r}"))

    # Images: bytes, license, provenance, de-identification.
    allow = {FIXTURE_LICENSE} if mode == "fixture" \
        else read_allowlist(allowlist_path)
    root = os.path.realpath(pack_dir)
    for iid, im in images.items():
        w = f"image {iid}"
        target = os.path.realpath(os.path.join(pack_dir, im["path"]))
        if os.path.isabs(im["path"]) or not target.startswith(root + os.sep):
            out.append(Finding("IMAGE_PATH_ESCAPE", w, im["path"]))
        elif not check_files:
            pass
        elif not os.path.isfile(target):
            out.append(Finding("IMAGE_FILE_MISSING", w, im["path"]))
        else:
            actual = file_sha256(target)
            if actual != im["sha256"]:
                out.append(Finding("IMAGE_SHA_MISMATCH", w,
                                   f"file hashes {actual[:12]}…, "
                                   f"manifest says {im['sha256'][:12]}…"))
        if im["license"] not in allow:
            out.append(Finding("LICENSE_NOT_ALLOWLISTED", w,
                               f"license {im['license']!r}"))
        if im["license"] in ATTRIBUTION_LICENSES and \
                not im.get("attribution", "").strip():
            out.append(Finding("ATTRIBUTION_MISSING", w,
                               f"{im['license']} image without attribution"))
        url = im["source_url"].strip()
        if not url:
            out.append(Finding("SOURCE_URL_MISSING", w, ""))
        elif mode == "fixture" and not url.startswith("fixture://"):
            out.append(Finding("FIXTURE_MIXED", w,
                               "fixture image with a real source_url"))
        elif mode != "fixture" and not url.startswith("https://"):
            out.append(Finding("SOURCE_URL_MISSING", w,
                               "source_url is not an https:// URL"))
        if im["deidentified_checked"] is not True:
            out.append(Finding("NOT_DEIDENTIFIED", w,
                               "deidentified_checked is not true"))

    # Cases.
    for cid, c in cases.items():
        w = f"case {cid}"
        if not _status_allowed(mode, c["status"],
                               not loading or cid == case_id):
            out.append(Finding("STATUS_REFUSED", w,
                               f"status {c['status']!r} in {mode} mode"))
        _meta(c, w, mode, out, True)
        fids = set()
        for f in c["findings"]:
            if f["finding_id"] in fids:
                out.append(Finding("DUPLICATE_ID", w,
                                   f"finding {f['finding_id']!r} repeats"))
            fids.add(f["finding_id"])
            if f["kind"] == "exam" and not (f["exam_target"] or "").strip():
                out.append(Finding("SCHEMA_TYPE", w,
                                   f"exam finding {f['finding_id']} "
                                   f"has no exam_target"))
            if f["kind"] == "history" and f["exam_target"] is not None:
                out.append(Finding("SCHEMA_TYPE", w,
                                   f"history finding {f['finding_id']} "
                                   f"has an exam_target"))
        key = c["key"]
        kids = set()
        for area in ("morphology", "differential", "next_step"):
            for it in key[area]:
                if it["item_id"] in kids:
                    out.append(Finding("DUPLICATE_ID", w,
                                       f"key item {it['item_id']!r} repeats"))
                kids.add(it["item_id"])
        for ref in key["contraindicated"]:
            if ref not in lex_ids:
                out.append(Finding("REF_UNRESOLVED", w,
                                   f"contraindicated {ref!r} not in lexicon"))
        morph_ids = {it["item_id"] for it in key["morphology"]}
        sites = {norm(f["exam_target"]) for f in c["findings"]
                 if f["kind"] == "exam" and f["exam_target"]}
        dx_ids = {it["item_id"] for it in key["differential"]}
        for ref in c["image_refs"]:
            if ref not in images:
                out.append(Finding("REF_UNRESOLVED", w,
                                   f"image_ref {ref!r} not in pack"))
                continue
            im = images[ref]
            if im["diagnosis_ref"] not in dx_ids:
                out.append(Finding("REF_UNRESOLVED", w,
                                   f"image {ref} diagnosis_ref "
                                   f"{im['diagnosis_ref']!r}"))
            if im["morphology_ref"] not in morph_ids:
                out.append(Finding("REF_UNRESOLVED", w,
                                   f"image {ref} morphology_ref "
                                   f"{im['morphology_ref']!r}"))
            site = im.get("exam_target")
            if site is not None and norm(site) not in sites:
                out.append(Finding("IMAGE_EXAM_TARGET_UNRESOLVED", w,
                                   f"image {ref} exam_target {site!r} "
                                   f"names no exam finding's site"))
            if site is None and warnings is not None:
                warnings.append(Finding(
                    "IMAGE_EXAM_TARGET_UNBOUND", w,
                    f"image {ref} has no exam_target; it binds no exam "
                    "finding, so the finding's descriptive text (the "
                    "morphology key) stays learner-facing at that site"))
        # Patient-facing facts carry no key term (leak refused at pack).
        facing = [c["case_body"]["title"], c["case_body"]["chief_complaint"]]
        facing += c["case_body"]["background"]
        for f in c["findings"]:
            facing.append(f["text"])
            facing.extend(f["elicited_by"])
            if f["exam_target"]:
                facing.append(f["exam_target"])
        for term in key_terms(c):
            if any(contains_term(s, term) for s in facing):
                out.append(Finding("KEY_TERM_IN_PATIENT_FACTS", w,
                                   f"key term {term!r} in case facts"))
        # Attribution, source_url, and path carry no key term.
        if mode in ("import", "load"):
            names = key_names(c)
            ids = [it["item_id"] for a in ("morphology", "differential",
                                           "next_step")
                   for it in c["key"][a]]
            for ref in c["image_refs"]:
                im = images.get(ref)
                if im is None:
                    continue
                probes = [("attribution", im.get("attribution", ""),
                           names + ids),
                          ("source_url", im["source_url"], names),
                          ("path", im["path"], names)]
                for field, text, terms in probes:
                    for term in terms:
                        if contains_folded(text, term):
                            out.append(Finding(
                                "ATTRIBUTION_KEY_TERM", w,
                                f"image {ref} {field} carries key "
                                f"term {term!r}"))
        if any(r not in images for r in c["image_refs"]):
            continue
        try:
            got = jcs.sha256_hex(jcs.case_hash_input(
                c, {i: im["sha256"] for i, im in images.items()}))
        except jcs.JCSError as exc:
            out.append(Finding("JCS_ERROR", w, str(exc)))
            continue
        if got != c["validated_sha256"]:
            out.append(Finding("VALIDATED_SHA_MISMATCH", w,
                               "case body, findings, key, or a bound "
                               "image changed since sign-off"))
    return out


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pack_dir")
    ap.add_argument("--mode", required=True, choices=MODES)
    ap.add_argument("--case")
    ap.add_argument("--persona")
    ap.add_argument("--allowlist", default=DEFAULT_ALLOWLIST)
    args = ap.parse_args(argv)
    if args.mode == "load" and not (args.case and args.persona):
        print("error: --mode load needs --case and --persona",
              file=sys.stderr)
        return 2
    warnings = []
    findings = verify_pack(args.pack_dir, args.mode, args.case,
                           args.persona, args.allowlist,
                           warnings=warnings)
    for f in findings:
        print(f"- [refused] {f.code} {f.where}: {f.detail}")
    for f in warnings:
        print(f"- [warning] {f.code} {f.where}: {f.detail}")
    print(f"verify_pack: mode={args.mode} "
          f"{'PASS' if not findings else 'REFUSED'} "
          f"findings={len(findings)}")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
