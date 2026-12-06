# Install gates — medical/derm-rehearsal

The record of the three install gates in `MODULE.md` ("Install"),
with dates and evidence. Each entry says what the gate required,
when it cleared, and how to check it. Evidence that is not in this
repository is marked as such; this file does not reproduce it.

Record date: 2026-12-05. A hash below is a merge or commit on `main`;
check one with `git show -s --format='%H %ad %s' <hash>`, and confirm
it is in this checkout's history with
`git merge-base --is-ancestor <hash> HEAD`.

## Gate 1 — pre-drafting gates

**Required:** SCOPE image wording applied in the maintainer's words;
image library and license allowlist chosen and recorded by a reviewed
change; the first slice merged; the learner's identity and training
year confirmed.

**Cleared:** 2026-12-05.

| Item | Date | Evidence in this checkout |
|---|---|---|
| SCOPE image wording applied verbatim, at the maintainer's approval | 2026-12-03 | The wording lives in the install's `SCOPE.md` (from `modules/00-core-procedures/templates/SCOPE.template.md`), not in this module. The approval is the maintainer's, recorded 2026-12-03 in the Medical Pro Kit room. |
| Learner identity and training year confirmed by the maintainer | 2026-12-03 / 2026-12-05 | Not recorded in this public file. The confirmations are the maintainer's (Medical Pro Kit room, 2026-12-03 and 2026-12-05). |
| Image library: CC0 and CC-BY, with ISIC as the primary source (approved 2026-12-03; recorded by reviewed change) | 2026-12-04 | `templates/license-allowlist.txt` lists `CC0-1.0` and `CC-BY-4.0`; PR #64, `a3f28da0`. |
| SCIN amendment | 2026-12-04 | `templates/license-allowlist.txt` lists `LicenseRef-SCIN-Data-Use`; PR #65, `b5dea6cc`. |
| Slice 1 merged | 2026-12-03 | PR #62, `cadcd63e`. |

## Gate 2 — Gate 4 rehearsals

**Required:** two install rehearsals on a non-learner agent, one
including a module-03-style leak and boundary check (the
`VERIFY.md` "Gate 4 leak and boundary check" item).

**Cleared:** 2026-12-04 (rehearsals), 2026-12-05 (learner install check).

| Run | Date | Agent | Result |
|---|---|---|---|
| Rehearsal #1, persona `P-FIX-PLAIN` | 2026-12-04 | Non-learner agent; the maintainer played the learner, in the Medical room | Leak check PASS; unlisted-site check PASS; PHI guard PASS; grader PASS |
| Rehearsal #2, persona `P-FIX-GUARDED` | 2026-12-04 | Same | Same four checks, all PASS |
| Leak and boundary check in code, on the learner's install | 2026-12-05 | The learner's own install (the learner's agent ran the check) | PASS |

The PHI guard result was verified live against `tools/phi_guard.py`
by the maintainer during rehearsal #1 (2026-12-04): the guard
flagged, the forward text was withheld, and the placeholder was
persisted with a fixed audit record.

**Verify from this checkout:**

- The fixture personas exist: `fixtures/fixture-pack/manifest.json`
  (`P-FIX-PLAIN`, `P-FIX-GUARDED`).
- The checks the rehearsals exercised are enforced in code and
  tests: `python3 -m unittest discover -s tools/tests -t tools/tests`
  from this directory (`test_derm_phi_guard.py`,
  `test_derm_roles.py`, `test_derm_image_exam.py`), and
  `python3 tools/battery.py`. These pointers show what the
  rehearsals checked, not that they ran; the dated run rows above
  carry that.
- The session transcripts are **not in this repository**. They sit
  with the maintainer and the learner's install; this record states
  their results only.

## Gate 3 — validated content pack

**Required:** at least one clinician-validated content pack exists.

**Cleared:** 2026-12-05.

- Pack: `derm-pilot-v1`, version 0.2.0.
- Validated by the learner (a clinician) on 2026-12-05; the
  validator's identity is confirmed by the maintainer and is not
  recorded in this public file.
- `tools/verify_pack.py` load mode: PASS.

**Verify:** the pack is **not in this repository**, and this file
records only that it exists and was validated, not its contents. It
lives with the learner's install. To check it, run
`python3 tools/verify_pack.py PACK_DIR --mode load --case CASE_ID
--persona PERSONA_ID` on that install (see `VERIFY.md`).

## Slice merges

Each is a merge commit on `main`.

| PR | Merge commit |
|---|---|
| #62 (Slice 1) | `cadcd63e` |
| #63 | `7a52c829` |
| #64 | `a3f28da0` |
| #65 | `b5dea6cc` |
| #66 | `f264dd2a` |
| #67 | `26f3c53c` |
| #68 | `9b663288` |
| #69 | `1b443058` |
| #70 | `d669bbe8` |
| #71 | `ab9de454` |

## Not recorded here

- The first validated case rehearsal and the license allowlist
  review are deferred items in `VERIFY.md`, not install gates.
