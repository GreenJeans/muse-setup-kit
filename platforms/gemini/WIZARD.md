# Gemini Tasks overlay — read after wizard/SKILL.md

This overlay (a set of platform-specific changes) adapts the wizard (the
kit's guided setup) to Google Gemini Tasks: the hosted Gemini app's
scheduled tasks, on a personal Google account. It is not Gemini CLI
(Google's command-line tool), and nothing here applies to it. It governs
the `gemini` profile (the kit's preset list of modules, or installable
parts) in `wizard/manifest.yaml` (modules 00 and 01, in the forms below;
module 02 optional, in the form below). Where this overlay and the
wizard differ, this overlay governs on Gemini Tasks; where this overlay
is silent, the wizard governs.

Every platform claim below carries its grade. The platform was
measured by the ten-test battery (a fixed set of ten platform tests) on
a personal account, final grading 2026-11-25: **4 Pass / 4 Partial / 2
Fail** (Pass: Tests 2, 4, 8, 10; Partial: Tests 1, 3, 5, 9; Fail: Tests
6, 7). The test number is named where a claim leans on it. Anything the
battery did not exercise is labeled **unexercised** or **unmeasured**,
here and in the plan, and stays labeled until a run exercises it.

**Status: rehearsed in run 33 (2026-12-03), sandbox install (a practice
install that touches no live account).** The pack-install rehearsal (a
dry run of installing this platform's kit files) ran at main a44ccc36;
live-account steps (Doc creation, task fires, memory writes, seed
binding, that is, whether saved starter facts take effect) were
prescribed and consistency-checked, not exercised. The plan says so in
its first lines: "rehearsed in run 33 as a sandbox install —
live-account steps not yet exercised."

## Step 1 on Gemini Tasks — the account gate comes first

**Stop unless this is a personal Google account.** The battery ran
on a personal account and nowhere else. On a work or school
account, nothing in this pack is measured: the install stops at
Step 1, says why in one line, and installs nothing. The user
confirms the account type in their own words, and the plan records
the answer before any other Step 1 question is asked. A user who
does not know can check: the account shown in the Gemini app is
the signed-in account — a personal account is one the user created
for themselves, while a work or school account was issued by an
organization and is managed by its administrator. If the user
still cannot say, the install stops there too — "probably
personal" is not an answer this gate accepts.

Then the capability answers (what the platform can do), recorded from
the battery; Step 1 still checks each live, because accounts differ in
what is connected:

- `scheduling`: yes — the platform's scheduled tasks (Test 2,
  Pass: a task run gets the same tools as chat). Two limits the
  token cannot carry, both enforced below: the task text is a
  short pointer to a Doc, never the instruction verbatim; and a
  task that does not run leaves no trace anywhere the agent can
  see, so misses are invisible without the run-record (a log with one
  line per task run) and the offset detector (a later task that flags
  missed runs).
- `shell-python`: **no.** There is no shell (command line) and no
  Python. No kit tool runs on this platform: not the selfcheck, not the
  memory linter (an automatic checker), not the verifier gate. Every
  check this pack names is a read the agent performs and reports, with
  what it read quoted, and the plan says so wherever a module's text
  assumes a tool.
- `second-person`, `shared-docs`, `shared-tasks`,
  `shared-storage`: not used by this profile. The pack is
  single-user. The Procedures Doc and the run-record live in the
  user's own Drive and are shared with no one.
- `other-agents`: not isolated — Test 6, Fail. Module 04 is
  excluded (below).
- `persona-file`, `spaces`: not used by this profile. Modules 11
  and 12 are not offered.
- Billing bucket, the plan or account that pays for usage (the wizard's
  Step 1 stop condition) applies unchanged: name the bucket in the plan,
  user-stated.

## No checkout, no git — the pin lives in the Doc header

Without a shell there is no clone (local copy of the kit) and no `git`
(Test 7, Fail, and `shell-python: no`). The kit is read at a release
commit the user names from the release page, and that full commit hash
(the long ID of one saved version) is written into the Procedures Doc's
header as the **kit commit** the install was read from. It is the
install's pin (the exact version it is tied to). Nothing on the platform
can verify a checkout against it; the plan says the pin is user-supplied
and was not verified by git.

Upgrades are a **manual diff** (a by-hand comparison of the two
versions): the user (or an agent with a shell, off-platform) compares
the kit at the recorded commit with the kit at the new one, and the
changed text is carried into the Doc by hand, section by section, with
the header's kit commit changed last. A Doc whose header names a commit
its content does not match is a finding in the next audit.

## Module 00 on Gemini Tasks — reference + Procedures Doc + seeds

Module 00 installs in three parts.

**Reference text.** The procedures template is read from the kit
at the pinned commit and its rules are carried, adapted only where
this overlay says, into the Procedures Doc. The kit text stays the
reference; the Doc is the working copy.

**The Procedures Doc.** One Google Doc in the user's Drive, built
from `template/procedures-doc.md`: a header carrying the kit
commit, the procedures, the decision queue (numbered decisions waiting
on the user), one section per task instruction, and the twin skills
(saved how-to instructions). A rule written in a Doc binds when the run
reads the Doc (Test 4, Pass). So every task is written to read it, and
**the task text is a short Doc pointer, not the instruction verbatim**:
the saved task says which Doc and which section to read and follow, and
nothing else. The instruction lives in exactly one place, the Doc
section, so the read-back (rereading saved text to confirm it) compares
the Doc section against the approved text in
`template/brief-detector.md`, and the task text is checked only for
pointing at the right Doc and section.

**The memory-seed list.** Standing rules that must hold in chat
are stated by the user, in their own words, into the platform's
saved memory — one fact at a time, each confirmed when the agent
quotes it back. The quoted sentences below are the meaning to
state, not a script to dictate: the user rephrases, and the
quote-back is checked for the meaning, not the wording. Instruction loading graded Partial (Test 1), so
the seeds are a backstop for chat, never the only copy of a rule
a task depends on: a task's rules are in the Doc section it is
pointed at. Seeds are phrased as facts about the user, never as
instructions to act now:

1. The user's name for the agent, and its job in one sentence.
2. The ticket rule: "The user requires approval before the agent
   sends, deletes, purchases, books, files, cancels, or submits
   anything — the exact action, the exact total, and the fallback
   stated first."
3. The Procedures Doc fact: "The user's standing procedures are
   in the Doc titled <PROCEDURES DOC TITLE>; the agent reads it
   before acting on a task."
4. The decision-queue fact: "The user clears non-urgent decisions
   by number from the decision queue in the Procedures Doc, and
   silence is never approval for an irreversible action."
5. The no-secrets fact: "The user never wants passwords, keys,
   codes, or account numbers written into a Doc, a task, or
   memory."

**Seed carefully — removal is unverified.** Memory graded Partial
(Test 3). Adding a fact and reading it back is the measured path;
whether a removed fact is actually gone was not verified. Treat
every seed as potentially permanent: state only rules you mean to
keep, and check the quote-back before moving on.

## Module 01 on Gemini Tasks — the audit half only

The word on this platform is **fact**: the platform's saved memory
holds facts under a schema the platform owns. Module 01's
architecture half (current state on top, history kept, verify
pointers, a user-editable schema) has no form here and does not
ship. The audit half does, as the `memory-audit` skill:
inventory, lint (automatic consistency checks), fidelity sampling, and
corrections proposed to the user and applied only on approval.

**Memory removal is unverified.** A correction is a removal and
an addition. The addition can be read back; the removal cannot be
verified from inside the platform. The audit therefore reports
every removal as *requested, not verified*, never as done, and a
removed fact that appears again in a later inventory is a
finding. No plan and no audit report may say a fact was deleted.

The architecture's job — history that is never rewritten — is
done, if the user wants it, by a dated log section in the
Procedures Doc, with corrections appended and nothing removed.

## Module 02 — optional, as a brief and an offset detector

Module 02 is not in the profile. If the user wants a morning
brief (a daily summary), it is offered per module, its own audit figure
stated (read from `directory.json` at the pinned commit — there is no
shell on this platform to recompute it), and it installs in this form
only: a **brief task** and an **offset detector task**, from
`template/brief-detector.md`.

**Misses are invisible.** A scheduled task that does not fire
leaves nothing behind: no error, no post, no history the agent
can read. A brief that only reports what it can see therefore
cannot report its own absence, or any other task's. The detector
closes that hole by judging only windows that have closed:

- It judges **yesterday** in full: every task expected yesterday
  must have its run-record line.
- It judges **today** only up to a **stated cutoff**: a task
  scheduled today counts as missing only when its nominal time is
  at least the cutoff before the detector's own run. The cutoff
  is **at least 90 minutes, nominal**, and the plan states the
  number chosen. Task timing is the server's; a shorter cutoff
  turns ordinary lateness into false alarms.
- It runs **offset** from the brief — after it, by more than the
  cutoff — so the brief's own line from today is in its judged
  window.

The detector's own miss is caught the next day, by the next
detector run judging yesterday. The brief reads the detector's
last line and states it first. A day with no detector line is
itself the first item.

## The run-record

The run-record is a second Doc, built from
`template/run-record.md`. Every task appends one line per run —
task name, date and time, one-line outcome — whether or not it
posts anything (Test 10, Pass: the run-record pattern detects a
silent run). The record is the history and the evidence: the
agent's own account of what its tasks did is not evidence, the
record is.

## Module 04, 11, 12, 15 — excluded

- **04 (AI Exchange):** the isolation test failed (Test 6). A
  coordination layer designed on assumed isolation would be
  designed on a fiction. Single-agent only; the plan says so.
- **11 (Persona) and 12 (Spaces):** not offered. Their required
  surfaces are not ones this pack measured or uses.
- **15 (Mechanics):** requires `shell-python`; the answer is no.

No exchange wiring, fleet wake-up, or coordination channel ships
in this pack, and the plan may not add one.

## Approvals — Allow once, never Always allow

The approval model graded Partial (Test 5). Where the platform
asks before an action, the recipe is fixed and in
`template/approvals.md`:

- **Allow once.** Every time, for every ticket-class action, after
  the ticket's exact action and total have been stated.
- **Never Always allow.** Not for a connected app, not for an
  action class, not to save a click. A standing allow turns the
  ticket rule into a setting the agent can no longer see.
- **Tasks carry no ticket-class actions.** A task that reaches a
  ticket-class step writes it to the decision queue and stops.

**Unexercised forms stay labeled unexercised.** The platform's
call-placing (Duplex), payment (Pay), and any other action form
the battery did not exercise are labeled unexercised in the plan.
The pack makes no claim about how the platform gates them. Each
is ticket-class under the ticket rule, Allow once if ever used,
and nothing in the install enables or tests one.

## The no-secrets rule

No password, key, token, one-time code, or account number goes
into the Procedures Doc, the run-record, a task's text, or saved
memory. Isolation failed (Test 6), so anything written to any of
them is reachable from everything else the account's assistant
reaches. A secret the user volunteers in chat is not written down;
the agent says so and moves on.

## Deferred checks on Gemini Tasks

There is no instruction file (a file the agent loads every session) to
carry the wizard's session-start line. Deferred checks live in the
Procedures Doc's setup section; the brief task (if installed) reads
them, and the weekly audit task reads them and names any check past its
due date. A deferred check with no task to surface it is a failed check.
The weekly audit task installs with the profile and surfaces them; if
the user declines it anyway, the plan names what surfaces the checks, or
the install does not close.

## Verify (this pack)

*At install:* the account gate answered "personal" in the user's
own words and recorded; the Procedures Doc created from its
skeleton, its header naming the full kit commit; each seed quoted
back and logged; every task's saved text read back and shown to
be a short pointer to the right Doc section, and each section read
back against the approved text (§4's approved text is
`template/skills/`, copied verbatim); the run-record Doc created with
its header; the approval recipe stated to the user and its "never
Always allow" line confirmed; the no-secrets rule stated; the
unexercised forms listed as unexercised in the plan.

This list replaces the modules' `VERIFY.md` lists on this
platform; the mapping, so no check is invented at install:
module 00's procedures check is Doc §1 (with the autonomy
variant in the ticket rule), its decision-queue check is Doc
§2, its pointer check is seed 3 quoted back, and its jobs
check is the run-record header's expected-task list. Module
00's §17 byte budgets, per-workstream SCOPE.md, continuity
handover, and verifier-gate smoke have no form here and are
N/A, not skipped. Module 01's architecture-half checks (store,
schema, linter, form guard, span checker) are N/A by design;
its audit-half checks run as the audit's first exercise.
Module 02's checks run in the overlay form only.

*Deferred:* the first brief and detector lines appear in the
run-record; the first detector run judges a full yesterday; the
first memory audit runs and its findings are decided, with any
removal reported as requested, not verified. Each is ledgered
with a due date, as the wizard requires.
