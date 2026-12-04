# Gemini Tasks

> **Adapter status:** Google Gemini Tasks (hosted; no pinned
> version available). Battery: measured on a personal account,
> final grading 2026-11-25 — 4 Pass / 4 Partial / 2 Fail.
> Measured run, not docs-read. This result is void after any
> platform upgrade until re-probed. **The pack was rehearsed
> in run 33 (2026-12-03) as a sandbox install;** live-account
> steps not yet exercised.

Platform material for running the kit on Google Gemini Tasks: the
hosted Gemini app's scheduled tasks, with Google Docs as the
kit's working files and the app's saved memory as its standing
rules. This is not Gemini CLI.

**Read this warning before anything else in this pack:**

> **Personal Google account only.** The battery measured a
> personal account and nothing else. On a work or school account
> nothing here is measured, and the install stops at its first
> step. Do not install this pack on an account an employer or a
> school administers.

## What this pack is

A profile (`gemini` in `wizard/manifest.yaml`) plus this folder:

- `WIZARD.md` — the overlay on `wizard/SKILL.md` for the `gemini`
  profile. The installing agent reads it after the wizard. It is
  counted in the profile's audit figure.
- `MISMATCHES.md` — the rehearsal-divergence ledger, empty until
  the first install run. It is counted in the profile's audit
  figure.
- `template/` — the Procedures Doc skeleton, the run-record Doc,
  the brief/detector pair (with the weekly audit task), the
  approval recipes, and the two twin skills. Counted in the
  profile's audit figure.
- This README is for people; the installing agent does not need
  it.

## Skill rehearsal record

The pack's skills carry no rehearsal history in their bodies; it
lives here.

| Skill | Provenance | Rehearsal |
|---|---|---|
| `kit-bootstrap` | Pack-authored for the Gemini profile | Rehearsed in run 33 (sandbox) |
| `memory-audit` | Pack-authored for the Gemini profile | Rehearsed in run 33 (sandbox) |

**Twins.** These two skills have Grok and OpenBot twins
(`platforms/grok/template/skills/`,
`platforms/openbot/template/skills/`). The shared rules — the
run-record is the evidence, a superseded item still standing as
current is a finding, corrections wait for the user's approval,
unverifiable is never a pass — are edited in every copy or none.
The wording differs where the platforms do: this pack says
**fact**, as the Grok pack does, because the platform's saved
memory holds facts under a schema the platform owns. On this
platform the skill bodies live in the Procedures Doc, and the
memory-audit reports a removal as requested, never verified.

## How the kit maps onto Gemini Tasks, as measured

Pass: Tests 2, 4, 8, 10. Partial: Tests 1, 3, 5, 9. Fail: Tests 6
and 7. What that means here:

- **Module 00** ships as reference text, a **Procedures Doc**, and
  a memory-seed list the user states in their own words. A rule
  in a Doc binds when a run reads the Doc (Test 4), so each
  task's saved text is **a short pointer to a Doc section, not
  the instruction verbatim**: the instruction lives in one place.
- **Module 01** ships its audit half only, keyed on **facts**. The
  schema is the platform's. **Memory removal is unverified**: an
  audit reports a removal as requested, never as done.
- **Module 02** is optional, as a **brief and an offset detector**.
  A task that does not fire leaves no trace, so misses are
  invisible; the detector judges yesterday in full and today only
  up to a stated cutoff (at least 90 minutes, nominal).
- **No shell, no git.** `shell-python` is no and egress failed
  (Test 7). No kit tool runs here. The kit commit the install was
  read from is written in the Procedures Doc's header, and
  upgrades are a manual diff.
- **Approvals: Allow once, never Always allow.** Tasks carry no
  ticket-class actions.
- **No secrets** in any Doc, task, or memory fact.
- **Unexercised stays labeled.** Call-placing (Duplex), payment
  (Pay), and any other action form the battery did not exercise
  are labeled unexercised, and the install enables none of them.
- **Excluded:** module 04 (isolation failed, Test 6), modules 11
  and 12 (surfaces not used), module 15 (needs a shell). No
  coordination or fleet wiring ships in this pack.

**Status: rehearsed in run 33 (2026-12-03), sandbox install.**
The platform was measured by the battery; the pack-install
rehearsal ran at main a44ccc36 with live-account steps
prescribed and consistency-checked, not exercised.
docs/REHEARSALS.md row 33 is the record; the live-account
install remains the open proof. The capability answers behind the profile are in
docs/capability-profiles.md (Platform answers: Gemini Tasks).
