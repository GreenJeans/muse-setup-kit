# Content-pack schema, version 1 (skeleton)

> Educational rehearsal only — not medical advice, not clinical
> decision support. Synthetic cases only.

Cases, images, keys, personas, and the lexicon are **not module
files**. They travel as a separate, versioned bundle: a directory
with `manifest.json` (and any image files it names). Every field is
named below; `tools/verify_pack.py` refuses any field not named here
(SCHEMA_UNKNOWN_FIELD). The tables and the code's `SCHEMA` are
checked against each other by the module's tests.

## pack

| Field | Type | Notes |
|---|---|---|
| `pack_id` | string | |
| `pack_version` | string | display label |
| `schema_version` | int | `1` |
| `pack_kind` | `fixture` or `content` | import and load refuse `fixture` |
| `cases` | list of case | |
| `images` | list of image | |
| `personas` | list of persona | |
| `lexicon` | lexicon | |

## case

| Field | Type | Notes |
|---|---|---|
| `case_id` | string | |
| `status` | `fixture`, `unvalidated`, `validated`, `retired` | load: `validated` only; import: `validated` or `retired` |
| `validated_by` | string | the validating clinician |
| `validated_on` | YYYY-MM-DD | |
| `sources` | list of string | non-empty |
| `validated_sha256` | 64 hex | JCS over `{case_body, findings, key, image_hashes}` |
| `case_body` | case_body | patient-facing |
| `findings` | list of finding | patient-facing |
| `key` | key | grader only, never patient |
| `image_refs` | list of image id | order defines `image_hashes` |

## case_body

| Field | Type | Notes |
|---|---|---|
| `title` | string | not shown to the patient role |
| `chief_complaint` | string | |
| `background` | list of string | facts the patient may state freely |

> **Authoring note — write findings in lay terms.** Everything in
> `case_body` and `findings` is patient-facing (an image-bound exam
> finding's `text` is grader-side, and the rule holds for it too). `tools/verify_pack.py`
> refuses a case whose patient-facing text contains any key term,
> synonym, or item id — morphology terms included
> (`KEY_TERM_IN_PATIENT_FACTS`). Describe what the patient would say
> or what is seen in plain words; keep the rubric's morphology terms
> in `key` only.

## finding

| Field | Type | Notes |
|---|---|---|
| `finding_id` | string | |
| `kind` | `history` or `exam` | |
| `elicited_by` | list of string | question cues for history findings |
| `exam_target` | string or null | the site, exam findings only |
| `text` | string | what the patient reveals; for an image-bound exam finding (an image's `exam_target` matches this finding's), the clinician's observation from the image — grader-side only, never shown to the learner or given to the patient role, who reveal `You examine the <site>.` and the image instead |
| `required` | bool | must surface when asked well |

## key

| Field | Type | Notes |
|---|---|---|
| `morphology` | list of key_item | |
| `differential` | list of ranked_item | |
| `next_step` | list of key_item | |
| `contraindicated` | list of lexicon `term_id` | maps dangerous wrong management to `error` |

## key_item / ranked_item

| Field | Type | Notes |
|---|---|---|
| `item_id` | string | the `key_ref` claims cite |
| `term` | string | |
| `accepted_synonyms` | list of string | valid phrasings (e.g. an abbreviation) |
| `rank` | int | ranked_item only |
| `must_not_miss` | bool | ranked_item only |

## image

| Field | Type | Notes |
|---|---|---|
| `image_id` | string | |
| `path` | string | inside the pack directory, under `images/`; unique; no symlinks; carries no key term |
| `sha256` | 64 hex | of the file's bytes |
| `license` | string | must be on `templates/license-allowlist.txt` |
| `attribution` | string | required non-empty when `license` is `CC-BY-4.0` or `LicenseRef-SCIN-Data-Use`; optional otherwise; carries no key term or key id; shown to the learner with the image |
| `exam_target` | string or null | optional; the site the image is shown at — must equal (whitespace/case-normalized) an exam finding's `exam_target` in every case that uses the image (`IMAGE_EXAM_TARGET_UNRESOLVED`); null or absent: shown on the case's first exam reveal |
| `source_url` | https URL | fetched at import by `tools/fetch_images.py`; carries no key term |
| `diagnosis_ref` | differential `item_id` | curated and verified, never AI-guessed |
| `morphology_ref` | morphology `item_id` | curated and verified, never AI-guessed |
| `deidentified_checked` | bool | must be `true` |

> **Image display.** On an exam turn that reveals an exam finding, the
> learner (never the patient or grader role) is shown each of the
> case's images whose `exam_target` matches that finding's
> `exam_target`, plus, on the case's first exam reveal only, each
> image with no `exam_target`. An exam finding whose site has a bound
> image is image-bound: the learner sees the image and exactly
> `You examine the <site>.`, never the finding's `text` (the
> morphology key, sent to the grader as `exam_observations`). An
> image with no `exam_target` binds no finding: bind an image to its
> site to make that site's findings image-only. The display carries the cached file
> (inside the pack) and its `attribution` only — never `diagnosis_ref`,
> `morphology_ref`, `source_url`, or any key term. `exam_target` is not
> in the case's `validated_sha256` input; it is checked against the
> case's findings instead.

SCIN images (§3(b) of the SCIN Data Use License): never join a SCIN image to
any other data source, and import no SCIN metadata beyond the image itself
and its license. An attempt to re-identify a subject ends all rights.
`tools/fetch_images.py` fetches the image bytes only and keeps no
response metadata.

## persona

| Field | Type | Notes |
|---|---|---|
| `persona_id` | string | |
| `persona_version` | string | |
| `status` | as case | |
| `validated_by` | string | |
| `validated_on` | YYYY-MM-DD | |
| `validated_sha256` | 64 hex | JCS over `{persona_id, persona_version, persona_body}` |
| `persona_body` | persona_body | |

## persona_body

| Field | Type | Notes |
|---|---|---|
| `label` | string | |
| `behavior_rules` | list of string | |
| `difficulty_effect` | string | |
| `no_caricature` | list of string | |
| `example_turns` | list of example_turn | optional; neutral non-case scenarios only |

## example_turn

| Field | Type | Notes |
|---|---|---|
| `learner` | string | a learner line from a neutral, non-case exchange |
| `patient` | string | how this persona answers it |

> **Authoring note — personas carry no answer.** `tools/verify_pack.py`
> scans every string in `persona_body` (`example_turns` included)
> against every case's key terms, synonyms, and item ids and every
> lexicon entry (`KEY_TERM_IN_PERSONA`). Example turns show style on
> a neutral exchange (scheduling, small talk, a vague question), never
> a finding or a diagnosis word.

## lexicon

The distractor/treatment lexicon is clinical content and carries a
case's validation fields — never unvetted ground truth.

| Field | Type | Notes |
|---|---|---|
| `lexicon_id` | string | |
| `status` | as case | |
| `validated_by` | string | |
| `validated_on` | YYYY-MM-DD | |
| `sources` | list of string | non-empty |
| `validated_sha256` | 64 hex | JCS over `{lexicon_id, entries}` |
| `entries` | list of lexicon_entry | |

## lexicon_entry

| Field | Type | Notes |
|---|---|---|
| `term_id` | string | |
| `term` | string | |
| `accepted_synonyms` | list of string | |
| `kind` | `distractor` or `treatment` | |

## validated_sha256

SHA-256 (lowercase hex) of the RFC 8785 (JCS) canonical UTF-8 bytes
of the hash input named in each table; validation metadata
(`status`, `validated_by`, `validated_on`, `sources`,
`validated_sha256`) is excluded, so there is no circularity. A case
binds each referenced image by its `sha256`: swapping an image's
bytes fails the per-image check, and re-hashing the image in the
manifest fails the case's sign-off. `fixtures/jcs-golden-vectors.json`
pins the canonicalization across implementations.

## Review cards (derived, not a pack field)

Review cards are not part of the pack and add no field to it: the
kit derives them from each validated case every time the pack is
loaded for review (no `cards.json`), so the tables above, and every
`validated_sha256`, are unchanged.

- Card id: `{case_id}::{section}`, section one of `morphology`,
  `differential`, `next_step`, `must_not_miss`.
- Key slice: `morphology` → `{morphology}`; `differential` →
  `{differential}`; `next_step` → `{next_step, contraindicated,
  contraindicated_entries}` (the lexicon entries the ids name);
  `must_not_miss` → `{differential}` filtered to items with
  `must_not_miss: true`.
- Source hash: SHA-256 of the JCS bytes of
  `{"key_slice": ..., "image_hashes": [...]}`, `image_hashes` as in
  the case's `validated_sha256` input. A changed hash sends that card
  back to box 0 in the learner's review state.
- Front: the section's prompt and the case's images in `image_refs`
  order, shown as `{path, attribution}` only — never selected by
  `exam_target`, never carrying a key term.
- Edges: a case with empty `image_refs` gives 0 cards; a section
  with no key items (no `must_not_miss` item, for one) gives no card.
  Only `validated` cases give cards (`fixture` in a fixture pack).

The learner's review state (`srs-state.json`) is private learner
data, never in the pack and never in the kit repository:
`{"version": 1, "packs": {pack_id: {"cards": {card_id: {source_hash,
reps, interval, ease, due, last}}, "daily": {date, new}}}}`. A card
in box 0 has `due: null`. `tools/verify_pack.py` never reads it.

## Fixture packs

`pack_kind: fixture` is for the seeded battery only: every status is
`fixture`, `validated_by` is `FIXTURE`, image licenses are the token
`FIXTURE-NOT-AN-IMAGE`, and image source URLs use `fixture://`.
Import and load refuse a fixture pack outright.
