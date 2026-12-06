# Field module medical/derm-rehearsal — Dermatology Diagnostic Rehearsal

**Reads:** a validated content pack the learner imports (synthetic cases, persona cards, a validated lexicon, licensed de-identified teaching images), and the learner's own session input after the PHI guard has screened it.
**Writes:** the learner's session transcript, the patient's revealed-finding side channel, computed scores and notes, PHI-guard audit events that record only that a warning and redaction occurred, and the learner's review schedule (srs-state.json, kept outside the content pack and outside the kit repository, never reported), all private to the learner.
**Network:** import time only: tools/fetch_images.py fetches each pack image over https from its source_url (or a --mirror the learner names) and verifies its sha256 before the pack is accepted; sessions are offline, and the patient and grader roles run on the agent's own model. Fetches are capped at 64 MiB per image and ignore proxy environment variables (use --mirror behind a proxy).
**Jobs:** none.
**Data classes:** health. **Action classes:** none.

> **Educational rehearsal only.** Synthetic patients only. Not
> medical advice. Not clinical decision support, and not a medical
> device. Never use it for a real patient. The full disclaimer is
> `templates/disclaimer.md`, shown verbatim at the start of every
> session.

## Purpose

Mock diagnostic encounters for one dermatology learner: a live text
interview with a synthetic patient who reveals history and exam
findings only when asked or examined, then the learner commits
morphology, a ranked differential, and a next step, then gets
attending-style feedback graded against a clinician-validated key.
Diagnostic reasoning is the scored skill; the persona is the
difficulty dial.

This is a field-library module (library id `medical`), not core:
it serves one clinician's specialty (`docs/library.md`). It holds
health-class data, so Gate 4's evidence bar binds before any
install: two install rehearsals, one including a module-03-style
leak and boundary check.

## What ships, and what does not

The module ships the **skeleton** — every file static-verbatim:

- `templates/interview-protocol.md` — the four-phase session.
- `templates/patient-role-prompt.md` — the patient role.
- `templates/grader-prompt.md` — the grader role.
- `templates/rubric-template.md` — what the code scores.
- `templates/phi-guard.md` — the real-patient guard (#154).
- `templates/persona-card-template.md` — persona card shape.
- `templates/content-pack-schema.md` — every content-pack field.
- `templates/license-allowlist.txt` — CC0-1.0 + CC-BY-4.0 + LicenseRef-SCIN-Data-Use (approved 2026-12-03, SCIN 2026-12-04).
- `tools/verify_pack.py`, `tools/jcs.py`, `tools/phi_guard.py`,
  `tools/derm_rehearsal.py`, `tools/textnorm.py`, `tools/battery.py`
  — the verifiers.
- `tools/fetch_images.py` — the import-time image fetch, the
  module's only network step (below).
- `tools/srs.py` — the review scheduler and its state file
  (below, "Review").
- `images/.gitignore` — fetched image bytes are never committed
  (the kit self-check flags any tracked image under the module).

It does **not** ship cases, images, keys, personas, or a lexicon.
Those are clinical content, in a separate versioned content pack
(`templates/content-pack-schema.md`), drafted UNVALIDATED and
validated per item by the clinician. The only case in this package
is a fictional FIXTURE (`fixtures/fixture-pack/manifest.json`,
"fixture dermatosis", `status: fixture`) for the seeded battery;
the session loader refuses it.

## How the safety properties are held

- **No leak by construction.** The patient role's context is case
  facts and persona only (`patient_context`); the key never enters
  it, and `tools/verify_pack.py` refuses a pack whose patient-facing facts,
  or any persona_body string, contain a key term. Each patient output is
  `{text, revealed: [finding_id]}`; `revealed` is a side channel
  the learner never sees. An exam of a site with no enumerated
  finding must answer exactly `unremarkable / not available`.
- **Grader after commit only, against the key only.** Every claim
  cites a `key_ref`; `answer_quote` is null on `miss` and verbatim
  (whitespace/case/smart-quote normalized) on `credit` and `error`;
  `error` only through a `contraindicated[]` id or a ranked
  differential item; a grader term outside the validated lexicon
  rejects the output; scores are computed by code.
- **Core Gate (#192).** The full rehearsal's score leads with
  `core_pass`, computed by code: true only when every must-not-miss
  item is covered, every `key.next_step` item is credited, and no
  error stands (a case with no must-not-miss item passes that leg).
  Morphology and differential completeness are reported beneath
  it; they never gate it and never rescue a failed core. A boolean
  gate, not weights; no pack-schema change. Review cards keep their
  per-section verdict, unchanged.
- **Pack gate.** `tools/verify_pack.py` runs on import and before
  load: schema with no unnamed field, status, validation metadata,
  per-image sha256, license allowlist, source URL,
  de-identification flag, and `validated_sha256` recomputed per
  RFC 8785. No case key term may appear in the attribution,
  source URL, or path of an image the case uses
  (`ATTRIBUTION_KEY_TERM`): a filename can leak the answer.
- **Images are shown to the learner, never to a role.** On an exam
  turn that reveals an exam finding, `display_entries` gives the
  session the case's images bound to that site (`exam_target`,
  matched as exam turns match), plus unbound images on the first
  exam reveal — each exactly `{path, attribution}`: the cached file
  inside the pack and its credit line. `check_display` refuses any
  other field or any key term in it (`DISPLAY_KEY_MATERIAL`). No
  image, path, or attribution enters the patient or grader context;
  the display never decides which findings exist. Files come from the import
  cache only, re-checked by sha256 at display time; a missing file
  refuses at load (`IMAGE_FILE_MISSING`) or fails the turn closed
  mid-session (`IMAGE_CACHE_MISSING`). An unlisted site shows no
  image.
- **Image-bound findings: the image, never the answer.** An exam
  finding whose site has a bound image (`exam_target`, matched as
  exam turns match; `image_bound_ids`) is shown to the learner as
  the image and exactly `You examine the <site>.` (`exam_framing`)
  — no description. Its descriptive text is the clinician's own
  observation to make from the image, the morphology answer key:
  showing it would make the morphology grade circular. The text is
  replaced by the framing line in the patient context, goes to the
  grader as `exam_observations` (full rehearsal and morphology
  section only; claims and scores still come from the key only),
  and any other reply at that site, or the text verbatim in any
  reply, rejects the turn (`EXAM_IMAGE_TEXT_LEAK`). The display
  payload is unchanged — `check_display` still allows exactly
  `{path, attribution}`. A finding with no image bound to its site
  is text-only and revealed as before; an unbound image binds no
  finding. Battery fault 10 seeds the leak.
- **Images arrive at import, verified.** `tools/fetch_images.py`
  checks the manifest before any request, fetches each image over
  https (from its `source_url`, or from a hash-keyed `--mirror`),
  verifies its sha256, and commits the set only when every image
  verifies; any failure refuses the whole import. It writes
  `images/CREDITS` and an import report only after a clean
  import-mode `verify_pack` run. Sessions never fetch.
- **PHI guard (#154).** Warn immediately; never store the original;
  redact before any persistence; discard the real details; never
  rehearse the real case, even redacted; continue synthetic-only;
  the audit records only that a warning and redaction occurred.
  These hold for what the kit writes (patient role, grader, kit
  transcripts, memory, audit, files) only.
- **Platform history is out of reach.** On a chat platform the
  learner's message is already in the platform's chat history and
  the model's context before the PHI guard runs; the kit cannot
  delete it there, so the warning tells the learner to delete it or
  start a new chat.

## Review (spaced repetition)

Between rehearsals the learner can review a validated pack's keys
as cards. Nothing here adds content: cards are a view of signed
content, derived from the pack.

- **Cards are derived, never stored.** At import (`import_reconcile`)
  and at every review load (`load_review`: `verify_pack` in import
  mode first) the kit derives one card per case section —
  `morphology`, `differential`, `next_step`, `must_not_miss` — with
  id `{case_id}::{section}`. There is no `cards.json` and nothing is
  written into the pack; cards stay outside `validated_sha256`. Only
  validated cases give cards. A case with no `image_refs` gives no
  cards; a section with no key items (a case with no must-not-miss
  item, for one) gives no card.
- **The front is images only.** A card shows its section's prompt
  and the case's images, by `image_refs` order and checked by sha256
  from the import cache — never chosen by `exam_target` — each
  exactly `{path, attribution}`, the display step's rules
  (`check_display`). Derived cards pass the verifier's key-term scan
  and lexicon-scope check before any review (`verify_cards`:
  `CARD_KEY_TERM`, `CARD_LEXICON_SCOPE`, `CARD_EMPTY`,
  `CARD_UNRESOLVED`).
- **Per-card source hash.** sha256 of JCS over the card's key slice
  (its section of the key; `next_step` with `contraindicated[]` and
  those lexicon entries) and the case's `image_hashes`. A changed
  hash sends that card, and only that card, back to box 0.
- **Grading is the grader, section-scoped.** The review calls the
  same grader with `section` set: the key and the learner's answer
  are cut to the card's section, only its items must be covered,
  and a claim outside it — credit or error — rejects the output
  (`GRADER_OUT_OF_SECTION`). `score` with a section counts credit
  and errors in that section only. `section` unset is the full
  rehearsal, with its Core Gate; a section score has none.
- **Verdict.** An error in the card's area is a miss. `must_not_miss`
  is full marks or a miss. Otherwise all items credited with no
  error is a pass, some credited a partial, none a miss.
- **Schedule.** `tools/srs.py`, a 3-outcome modified SM-2: pass
  steps 1 day, 3 days, then interval × ease (cap 180 days), ease up
  0.1 to 2.5; partial halves the interval (at least 1 day), ease
  down 0.15 to 1.3, no growth; miss restarts at 1 day.
- **Session.** Disclaimer first; due cards first, then 4–8 new cards
  a day; 5–10 cards a batch; every answer through the PHI guard
  before the grader sees it; the state saved after every graded
  card, and nothing saved on a rejected grading or a PHI warning.
- **State is private.** `srs-state.json` is learner data: it lives
  outside the content pack and outside the kit repository (and the
  git work tree holding the module) — `srs.check_state_path` refuses
  either (`SRS_STATE_IN_PACK`, `SRS_STATE_IN_REPO`); the default is
  `$XDG_STATE_HOME/muse-derm-rehearsal/` (else
  `~/.local/state/muse-derm-rehearsal/`). It is written owner-only,
  never reported, and out of pack verification scope.

## Install

Install gates cleared 2026-12-05 — see `GATES.md` for the dated
record with evidence pointers. Before any install session, all of
these must be true (the brief's gates):

1. Pre-drafting gates cleared: SCOPE.md image wording applied in
   the maintainer's words; image library and license allowlist
   chosen (then `templates/license-allowlist.txt` gets its lines by
   a reviewed change); this slice merged; the learner's identity
   and training year confirmed.
2. Gate 4's two install rehearsals on a non-learner agent, one
   including a module-03-style leak and boundary check.
3. At least one clinician-validated content pack exists.

When those hold, install follows the wizard as for any field
module, with module 06 vetting recorded first: copy the skeleton
verbatim, run the battery (`tools/battery.py`) and the module tests, run
`tools/fetch_images.py` on the content pack (it ends with
`tools/verify_pack.py` in import mode), and walk `VERIFY.md`.

## Verify

See `VERIFY.md`.
