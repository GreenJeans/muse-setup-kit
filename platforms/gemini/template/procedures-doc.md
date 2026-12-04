# Template contents — the Procedures Doc skeleton

The Procedures Doc is one Google Doc in the user's own Drive,
shared with no one. Everything a task follows lives here; a
task's saved text only points at a section of it (the overlay's
module 00 section). The skeleton below is the Doc's complete
starting shape: headings fixed, `<PLACEHOLDERS>` filled at
install. The shape is what the tasks, the skills, and the
overlay's Verify step read; content is the install's.

Two rules bind the whole Doc:

- **No secrets.** No password, key, token, one-time code, or
  account number, anywhere in it.
- **No Doc links or IDs in the kit.** The install fills the Doc's
  title into seeds and task pointers. A link or file ID is never
  copied into the kit repo, an issue, or a rehearsal report.

---BEGIN DOC---
# Procedures — <AGENT NAME>

Kit commit: <FULL KIT COMMIT HASH>
Profile: gemini. Installed: <DATE>. Billing bucket: <BUCKET,
user-stated>. Account: personal (confirmed by the user, <DATE>).

This header changes last on any upgrade. Content that does not
match the kit commit above is a finding.

## 1. Procedures

<The module 00 procedures, carried from the kit at the commit
above, adapted only where the Gemini overlay says. Carry every
section that is not about files, shell, or git — those have no
form here. The ticket rule, the decision queue, the effect
classes (read, idempotent_write, non_retryable_external), and
reporting are required. Any section left out is named in §5
with the reason.>

Approvals: Allow once, never Always allow. Tasks carry no
ticket-class actions; a task that reaches one writes it to the
decision queue and stops.

## 2. Decision queue

Cleared by the user, by number. Numbers are never reused. Silence
is never approval for an irreversible action.

### Open

<!-- 1. <the decision, in one line> — raised <DATE> -->

### Cleared

<!-- 1. <the decision> — <disposition>, <DATE> -->

## 3. Task instructions

One subsection per task. Each task's saved text is one line
pointing here: it names this Doc's title, section 3, and the
task's subsection heading, and nothing else. The instruction
is here.

### kit-memory-audit

<The instruction text from template/brief-detector.md's audit
entry, verbatim.>

### kit-morning-brief (only if module 02 is installed)

<The brief instruction, verbatim.>

### kit-offset-detector (only if module 02 is installed)

<The detector instruction, verbatim, with the cutoff filled.>

## 4. Skills

The twin skills, each body copied verbatim from the pack's
template/skills/ folder: kit-bootstrap, then memory-audit.

## 5. Setup

### Seed log

<!-- One entry per seed, from the agent's quote-back: the fact
as stated, the date. -->

### Unexercised forms

<!-- The platform's call-placing, payment, and any other action
form the battery did not exercise, each labeled unexercised. -->

### Deferred checks

<!-- One line per check: what is verified, `due: YYYY-MM-DD`,
its owner, and the task that surfaces it. -->

## 6. History

<!-- Dated entries, appended only. Corrections are new entries;
nothing above is rewritten. -->
---END DOC---
