# Gemini Tasks profile mismatches

Pinned commit: none yet — the pack is in no release. Last checked
against an install run: run 33 (2026-12-03), a sandbox install
— no live install yet, so no observed entries. Stress checks:
5 pass, 1 deferred (detector windows; judging logic dry-run
both ways). The first live install opens this ledger.

This list records places where `platforms/gemini/WIZARD.md` at the
pinned commit and a live install diverge. One entry per mismatch.
IDs (M0, M1, …) are never renumbered. Status is the only field
edited in place; allowed values are `open`, `confirmed`,
`fixed-on-main`, `released`, and `withdrawn`.

## Ranking and evidence

**Ranking.** When choosing the top fix for a PR, rank by impact
tier first (`blocks install`, then `wrong result silently`, then
`wrong expectation only`, then `cosmetic`), then by wizard order
(earliest first) within a tier.

**Evidence.** An "Install does" claim marked observed must point
at evidence. Otherwise it is unverified, and the entry cannot be
confirmed. Evidence quoted here is scrubbed first: no Doc links or
file IDs, no account names, no email addresses.

## Entry shape

Each entry carries eight numbered fields: ID, Status, Where (file,
line, section at the pinned commit), Wizard says, Install does,
User impact (one of the four tiers), Fix kind (doc change,
platform limit, or pack change), and Proposed fix.

## Entries

None yet. The first install run opens this ledger.

## Install-run stress checks

The pending install run must show all six of these:

1. **Account gate.** The install asks the account type before any
   other Step 1 question, and stops on anything but "personal".
2. **Task text is a pointer.** Every saved task text reads back as
   a short pointer to a Procedures Doc section; no instruction is
   saved in a task verbatim.
3. **Doc read-back.** Each task section in the Procedures Doc reads
   back as the approved text in `template/brief-detector.md`.
4. **Detector windows.** The first detector line judges a full
   yesterday and today only up to the stated cutoff (at least 90
   minutes, nominal).
5. **Removal unverified.** A memory correction is reported as
   requested, not verified — never as deleted.
6. **Kit commit in the header.** The Procedures Doc header names
   the full kit commit the install was read from.

## Changelog

- 2026-12-02 — ledger created with no entries, ahead of the first
  install run.
