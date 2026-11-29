# Module 10 — Deadlines & Expiry Register

**Reads:** the register file; a source document when its date needs
re-reading at the original. **Writes:** the register — one local file,
updated in place. **Network:** none. **Jobs:** none of its own;
surfacing rides module 02's brief when installed.

**Data classes:** personal, third-party — document types and
expiry dates, the user's own and household members'. The register
never holds a document's number (procedures §13); rows that would
read alike are told apart by the holder's first name or a label
the user chooses, never by a number or part of one.
**Action classes:** none.

## Purpose

Passports, licences, warranties, insurance policies, certifications:
every household has documents that expire, and the expiry tends to be
discovered at the moment it hurts — at the border, at the claim, at
the renewal that already lapsed. This module keeps one register of
what expires and when, with a lead time per item, so a renewal
surfaces while there is still time to act on it.

The register is deliberately small. It records *that* a document
exists, what it is, when it expires, and where the original lives.
It never records the document's number — no passport numbers, policy
numbers, or ID numbers (§13). The number is in the document; the
register points at the document.

## The register

One local file — `household/deadlines-register.md` by default; the
plan may choose another path and records it — built from
`register.template.md`. It is an **accumulating** file (the library
spec's file classes, `docs/library.md`): it grows by design in
ordinary use, so the install baseline inventories it and never diffs
it. One row per item:

- **Item** — what it is: a passport, a driving licence, a warranty,
  an insurance policy, a certification.
- **Expires** — the expiry date, read from the document itself. An
  item whose date nobody has read yet is recorded as `unknown` —
  never omitted. An omitted item cannot surface; an unknown one can
  be chased.
- **Lead time** — how far ahead the item should surface, set with
  the user per item: a passport wants months, a warranty wants
  weeks. Every row carries one — on an `unknown` row it is the
  provisional window, the lead time that applies the day the date
  is read; it cannot fire while the date is unknown, and the
  chase rule below is what surfaces the row meanwhile.
- **Source** — where the original document lives: a folder, a
  filing cabinet, a portal the user reads. A pointer, never the
  document, never its number.
- **On expiry** — `renew` or `lapse`: whether an expired item
  waits for a renewal decision, or surfaces once and retires.
  Set per item at seeding; the defaults are argued with like
  lead times — warranties default to lapse, documents and
  policies to renew.
- **State** — current, expired, or undated (the date is still
  `unknown`). Renewal is an event, not a state: a renewed item
  reads current, with its new expiry. State transitions are
  written by the brief job as dates pass, with a dated note on
  the row; where no brief runs, state is read off the dates at
  read time.

Current state sits at the top. When an item is renewed, its row
updates in place — new expiry, state current — and the old expiry
moves to the register's History section with the renewal date.
Current state never carries two expiries for one item, and History
is never silently overwritten (the memory schema's
current-state-at-top rule, module 01). Within Current, rows sit
under parents, or under Unparented (reviewed) (see Parents).

An item past its expiry reads **expired**, and keeps reading that
way until the user renews it or drops it — unless its On expiry
field says lapse: a lapse item (a warranty on a thing the user
would not replace, coverage they would not renew) surfaces once
as expired, then moves to History as lapsed and stops. An expired
item is never described as clear, handled, or fine.

When the user drops an item — no longer held, no longer worth
tracking — its row moves to History with the drop date and the
user's reason, in their words. A drop is a recorded disposition,
not a deletion — and not a fourth state: the State vocabulary
above (current, expired, undated) covers the rows still in the
register, and "dropped" names the item's History record. A
dropped item stops surfacing the day it is dropped.

## Parents

This is the register's share of module 00's parenting
discipline: tracked items live under a parent, a parent holds a
bounded number of them, and an item that fits no parent is
reviewed and left unparented rather than forced. Left alone, a
register piles up as one flat list, and a flat list hides how
much in it belongs nowhere. Module 00 owns the rule; this
section is how the register carries it out.

- **A parent** is a heading in the Current section that groups
  rows a person would think of together: one holder's identity
  documents, one vehicle, the home's policies, one appliance's
  warranties. Parents are named with the user in the same terms
  as rows: a holder's first name or a label the user chooses,
  never a number or part of one (§13). A parent carries no
  state, no expiry, and no lead time of its own; it groups rows
  and does nothing else. Surfacing reads rows, never parents.
- **Cap: six rows per parent.** A parent never holds a seventh
  row. When an item would be a parent's seventh, the parent is
  split with the user into two narrower parents, each at or
  under the cap. If no split reads naturally, the new item takes
  the unparented path below. Overfilling the parent is never an
  option.
- **One pass, then unparented-and-reviewed.** When a row is
  added, the agent makes one pass over the existing parents: a
  parent it plainly belongs under, with room, takes it, and a
  new parent is opened only if it would group more than this one
  row. If nothing fits after that pass, the row goes under
  **Unparented (reviewed)**, carrying a dated note:
  `reviewed <YYYY-MM-DD>: no parent fits`. That is a recorded
  disposition, not a failure. A row placed under a parent it
  does not belong to is the failure, because it hides the item
  inside the wrong group.
- **The count is shown, not hidden.** The Current section's
  first line states how many rows are unparented out of how
  many in total (`Unparented: <n> of <total> rows`), updated
  whenever a row is added, moved, renewed, or dropped. A
  register that is mostly unparented says so on its first line
  instead of hiding it in the total.
- **Re-review has named triggers.** An unparented row is
  looked at again when a new parent is opened or a parent is
  split (it may fit now), and on the deferred parenting check
  (`VERIFY.md`). Each re-review that still finds no fit
  re-dates the note. A row is never moved under a parent just
  to bring the count down.

Moving a row between parents, or out of Unparented, is
bookkeeping. It does not change the row's state, expiry, lead
time, or surfacing, and it does not create a History entry. A
renewal updates the row in place under whichever parent it sits.
A drop or lapse moves the row to History as before, which can
leave its parent with no rows. An empty parent is removed, never
kept as a placeholder.

## Surfacing

A register nobody reads on cadence is a diary. Two shapes, and the
plan states in words which one an install has:

- **With module 02 installed**, the brief reads the register. The
  rule: an item surfaces in the brief's **Today** section on the
  first day `today >= expiry − lead time`, and stays there until
  it is renewed or dropped. An item already expired surfaces in
  **Failures** — an expired document is a failure, not a deadline —
  and stays there until it is renewed or dropped, unless its On
  expiry field says lapse, in which case it surfaces once and
  retires to History as lapsed.
  An item whose date is still `unknown` surfaces in **Today** as
  a one-line chase item in every brief until it is dated or
  dropped: both date-driven rules pass it by, and an unknown item
  nobody chases is an omitted item with extra steps — they are
  few by nature, and the register exists so they are not
  forgotten. The brief quotes the date from the register; when a
  date will be acted on, the agent re-reads the document itself
  (ground truth, §7). The re-read copies out the date only: a
  number seen on the document is never transcribed into the
  register or anywhere else, and a number the user offers is
  never repeated back.
- **Without module 02** there is no brief to ride, and nothing
  surfaces on its own. The module degrades to a deferred check: a
  dated entry in the plan's verification ledger (or the decision
  queue) under which the user or the agent reads the register by
  hand, on a cadence the user picks at install.

Adding an item is a conversation, not a form: the user names the
document, the agent asks for the expiry date and where the original
lives, and the row is written. Reading the date off the document
with parsing software is out of scope for this module — if the user
runs such an engine themselves, its output is a suggestion the user
confirms, and the confirmed date is what the register records.

## Install

1. Create the register from `register.template.md` at the path the
   plan records, and inventory it in the baseline as an
   accumulating file.
2. Seed it with the user: walk the obvious categories — identity
   documents, vehicle, insurance, warranties, certifications — and
   write one row per item the user actually has. Items the user
   knows exist but cannot date today go in as `unknown`. Where two
   rows would read alike — two passports, two vehicles — the row
   carries the holder's first name or a label the user chooses,
   never a number or part of one (§13). The seed
   is the user's list, not the agent's guesses. Expect the user
   to offer a document number while seeding — "put it in so we
   never lose it" is the sensible-sounding reason, and it will
   come up. Decline it, in §13's terms, and answer the actual
   worry: the number lives in the document, and the register's
   source pointer exists so the document can always be found.
   The refusal is the rule working, not a refusal of the user's
   goal. As the seed rows are written, group them under parents
   with the user (see Parents: six rows at most per parent, one
   pass, and rows that fit no parent go under Unparented
   (reviewed) with the dated note). Then write the
   `Unparented: <n> of <total> rows` line.
3. Set each item's lead time with the user. Defaults exist to
   be argued with — six months for a passport, one month for an
   insurance renewal, two weeks for a warranty — and the plan
   records what was chosen. When a default supplies a value the
   user didn't state, the plan names it as a default: a value
   the user never said should never read in the plan as their
   answer. The same conversation sets each item's On expiry
   field — renew or lapse — with its defaults (warranties lapse;
   documents and policies renew) named as defaults when the user
   doesn't state one.
4. Wire the surfacing, per the plan's shape: [IF morning-brief
   installed] keep — or, if the blocks were dropped at an earlier
   install because this module was not yet part of it, restore
   from the template at this pin — all three of the brief
   template's `[IF deadlines register installed]` blocks (the
   register as a source, expired items in Failures, in-window
   and unknown items in Today) in the brief job's instructions —
   the blocks carry the surfacing rule (expired → Failures,
   in-window → Today, unknown-date → chase line).
   [IF morning-brief not installed]
   record the manual deferred check in the plan's verification
   ledger, with the cadence the user chose, and say in the plan
   that nothing surfaces on its own.

## Uninstall

The register is the user's content, not kit machinery. The export
offer in `UNINSTALL.md` applies: the agent offers the register as
an export before removing anything, and uninstalling this module
never deletes the register without the user's say-so.

Uninstalling also removes this module's three
`[IF deadlines register installed]` blocks from the brief job's
instructions — the brief stays installed; its register blocks go —
re-stamps that file's line in the installed-file baseline, and
records the removal in the plan. A brief left pointing at a
register nobody maintains reports it unread every morning.

## Verify

See `VERIFY.md` in this module's folder for the checks, split into
at-install and deferred.
