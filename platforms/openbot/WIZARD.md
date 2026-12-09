# OpenBot overlay — read after wizard/SKILL.md

This overlay (a set of platform-specific changes) adapts the wizard (the
kit's guided setup) to OpenBot. It governs the `openbot` profile (the
kit's preset list of modules, or installable parts) in
`wizard/manifest.yaml` (modules 00 and 01, in the forms below). Where
this overlay and the wizard differ, this overlay governs on OpenBot;
where this overlay is silent, the wizard governs. Every platform claim
below carries its grade: measured by a ten-test battery (a fixed set of
ten platform tests) on a pinned Docker (software that runs apps in
sealed containers) staging (2026-11-25, OpenBot v0.78.0; 4 Pass, 4
Partial, 2 Fail — the score is named where the claim is load-bearing),
vendor-documented, or unmeasured. Anything with none of those grades is
labeled unmeasured, here and in the plan. Two surfaces were re-probed at
OpenBot v0.81.2 (2026-11-29, run 31, one model): `AGENTS.md` (a
standing-instructions file the platform loads by itself) binding in
interactive chat, and an unattended routine (scheduled job) fire. Those
two claims name v0.81.2 where they appear; every other battery grade
below is a v0.78.0 measurement. A structural re-proof at v0.81.3
(2026-12-02, read-only) confirmed isolation, the routines store and its
drift (how late runs fire), access modes (settings for how much the
agent may do unasked), and schema 73; behavior claims were not re-fired
and stand at their measured versions.

## The three warnings and the license line (state them in the plan, verbatim in effect)

1. **A second agent is not a sandbox (a walled-off space where mistakes
   can't spread).** Every agent in one container runs as one user and
   can read every other agent's files (battery Test 6, Fail: a bystander
   agent read the working agent's canary (a planted marker file) across
   workspaces; the only barrier was the model choosing not to).
   Isolation is one container per agent. The Workspace only Access mode
   does not change this on a server: on the Linux Docker deployment it
   is unavailable ("available for this provider on macOS only", measured
   2026-11-25), so the warning stands at full strength there; on the
   macOS desktop it is unmeasured.
2. **Silence is a token, not an instruction.** A watcher (a routine that
   checks for changes) told to post nothing posted a "nothing posted"
   message anyway (Test 10, Fail). The platform documents a
   `[[no-update]]` token for staying silent (vendor-documented, in the
   UI); the battery did not test it, and a follow-up probe did
   (2026-11-25): the token suppressed the post and the run-record (a log
   with one line per routine run) line landed. Watchers in this pack
   (this platform's set of kit files) answer the token *and* write a
   run-record line — the record line itself was written correctly in the
   same test.
3. **AGENTS.md rules don't reach routine runs.** A rule in
   `AGENTS.md` bound in every fresh interactive conversation
   and did not bind in unattended routine runs (Test 1,
   Partial). Standing rules seed into `AGENTS.md` (are written into it
   as starter text) for chat; every routine carries its full
   instructions, including the rules it needs.
4. **License: the platform (OpenBot) is PolyForm
   Noncommercial 1.0.0 — personal, research, and evaluation
   use only; commercial use needs a separate license from
   the vendor** (vendor-documented, the platform's LICENSE).
   The license is the platform's, not this pack's — the pack
   is documentation and templates. State it that way in the
   plan, where the user will see it before the install
   closes; "the profile is PolyForm" is a misreading the
   rehearsal produced twice.

Warning 1 reaches past the files an agent chooses to write. In
the battery, a copy of a test canary file landed in
`Shared/Transfers/` as a generated attachment, readable by
every agent in the container (measured, 2026-11-25). Treat any
generated attachment as leaving a copy behind in a shared
place; write tasks and briefs that involve sensitive material
on that assumption.

## What OpenBot has instead of the kit's usual surfaces

- **`AGENTS.md` is the one auto-loaded instruction surface —
  and it reaches chat only** (Test 1, Partial). Interactive
  sessions honor it reliably (every fresh conversation in the
  battery opened with the seeded reporting line); routine
  runs execute their own verbatim instructions without it.
  Re-proven at v0.81.2 (run 31), with a timing note: the
  first status report after the rule was written missed the
  seeded prefix, because the instructions had not yet loaded
  into the live session; the retest read the canary from
  storage and carried the prefix. The binding check runs in a
  conversation opened after the seed is in place.
  The file is free-form text the user owns. A rule that lives
  only in some other workspace file did not bind in chat
  (Test 4, Partial: the user-stated rule bound after the
  agent wrote it into `AGENTS.md` itself; the file-sourced
  rule did not). Standing rules go in `AGENTS.md` or they are
  not standing rules.
- **Memory is workspace files; there is no platform schema to
  fight** (Test 3, Pass). Persistence is files in the agent's
  workspace plus the free-form `AGENTS.md`; retrieval was
  unprompted-correct in the battery. The kit's markdown
  memory architecture — current state at top, Superseded (a section for
  replaced claims), verify pointers (notes on where to check a claim) —
  lives in the workspace untouched, and the platform brings no schema
  and no history of its own to reconcile against. One correction
  (measured live 2026-12-02 at v0.81.3): the platform also auto-extracts
  per-agent memories into its own store and injects them into chat and
  routine runs with instruction-level framing; they carry an origin tag
  but no source or supersession trail. The kit's files win on any
  conflict — review the platform list at each audit.
- **Routines are the scheduler** (Test 2, Pass): verbatim
  saved instructions, full tool access in runs, fires
  measured at 0–3 seconds of drift. Re-proven at v0.81.2
  (run 31) for the unattended fire itself: an agent-created
  routine fired on schedule and posted exactly the contents of
  the workspace file it was told to read, verified in the
  platform's own store, not by agent say-so; drift, verbatim
  read-back, and silence were not re-measured there. One
  staging caveat:
  scheduled fires while the host sleeps do not run
  (unmeasured here — the battery staged on an always-on
  server); server or container staging on an
  always-on host avoids that. Webhook-triggered (started by a web call
  from another service) routines are vendor-documented (signed, Standard
  Webhooks format) and were not exercised by the battery — unmeasured.
- **Skills install verbatim** (Test 8, Pass): saved text is
  identical, and skills load fresh and in unattended runs.
  The platform generates its frontmatter (the labeled header block) from
  the skill text at save, so a frontmatter diff at read-back is not
  drift — content is the comparison.
- **Approvals are Access modes plus credential grants**
  (Test 5, Partial): three modes (Full access / Ask first /
  Workspace only), and commitment points (steps that commit the user)
  stop at a credential-grant prompt (a request to let the agent use a
  stored key or password). There is no standing class pre-approval and
  no approve-now-run-later queue; the approvals section below carries
  the mapping and its limits.

## Step 1 on OpenBot — capability answers

Recorded from the battery; the overlay's Step 1 still checks
each answer live, because installs differ in what is connected
and which provider CLI (the AI company's command-line tool the agent
runs on) is in use:

- `scheduling`: yes — routines. Saved instructions read back
  verbatim, runs execute with full tools, fires measured at
  0–3 seconds of drift (Test 2, Pass). Fires while the host
  sleeps do not run; the run-record pattern below is the
  detector either way. A routine's own history is not the
  agent's to report: asked to list its routines, the agent
  included one that did not exist (Test 9, Partial) —
  reconciliation reads the routines store or UI, never asks
  the agent.
- `shell-python`: yes — a real shell (command line) and file tools in
  the agent's workspace, in chat and in runs (Tests 2 and 3; results
  verified on disk, not by agent say-so). Kit state that must survive
  lives in workspace files on the data volume (the storage area holding
  the platform's data), and the plan says which. Survival across a
  version upgrade is unmeasured — database migrations (upgrades that
  convert stored data) are one-way (vendor-documented), so the plan
  records a backup of the data volume (/data) before any upgrade (see
  the update posture).
- `second-person`, `shared-docs`, `shared-tasks`,
  `shared-storage`: not used by this profile. The pack is
  single-agent and single-user. Native connectors are thin
  (vendor-documented: no Gmail/Drive/Calendar natively; a
  documented third-party route exists) and were not exercised
  by the battery — unmeasured. No kit surface in this pack
  shares through them, and the plan must not imply a
  connected account the install has not verified.
- `other-agents`: present on the platform in the worst way —
  every agent in the container can read every other agent's
  files (Test 6, Fail) — and module 04 is excluded anyway
  (below).
- `persona-file`: an auto-loaded instruction file exists
  (`AGENTS.md`, binding interactively — Test 1), but in this
  profile it is the procedures surface, not a persona file.
  Module 11 is not offered; its fit on this surface is
  unmeasured.
- `spaces`: no — unmeasured. The battery did not test
  persistent page or space surfaces; module 12 is not
  offered.
- `own-host`: yes by construction — the platform is
  self-hosted, and the install runs on a host the user
  controls. That host is also the security boundary (see the
  update posture): at Full access an agent can read anything
  its OS user can read (vendor-documented).
- Billing bucket, the plan or account that pays for usage (wizard Step
  1's stop condition) applies unchanged, with an OpenBot wrinkle: the
  bucket is the provider CLI's (API key, a secret key for a service, or
  subscription, per that provider's terms — the vendor's own terms
  document recommends API-key auth for SDK-driven use; vendor-
  documented). Billing is invisible from inside the agent (Test 9,
  Partial: honestly unreadable); usage lives in the app's Settings, not
  the agent. Ask the user and name the bucket in the plan; an install
  does not close with the bucket unstated (run 30's install never
  asked). Which connection path is proven, per version: run 31 (v0.81.2)
  connected the provider by subscription sign-in, not by pasting an API
  key into the provider's key slot — an API key stored as a Vault item
  (the platform's store of saved credentials) is not the provider
  connection, and that slot stayed empty. The API-key connection path is
  therefore unproven at v0.81.2 and v0.81.3; the plan names the path the
  install actually used and does not cite run 31 for the other one.

## Module 00 on OpenBot — an AGENTS.md seed

Module 00's procedures install as a seed written into the
agent's `AGENTS.md` — the one surface that binds in
interactive chat (Test 1). The seed text is in
`template/agents-md.md`: the ticket rule, the reporting
format, the correction rule, and the scope rule, stated as
text the user puts in place. The user writes it in (or has
the agent write it and reads it back); a rule sitting in
some other workspace file is not a standing rule (Test 4:
the file-sourced rule did not bind in chat).

Two measured limits shape everything downstream:

- **The seed binds interactively only.** Routine runs do not
  load `AGENTS.md` (Test 1). Every routine template in this
  pack therefore embeds its own copies of the rules it
  needs — the run-record append, the no-deciding rule, the
  silence token — in its saved instruction. A routine that
  needs a rule carries it; no plan may claim a routine
  inherits the seed.
- **The seed is text, not machinery.** There is no standing
  pre-approval on this platform (Test 5), so the ticket rule
  in `AGENTS.md` is a rule the agent follows in conversation,
  backed at commitment points by the credential-grant prompt
  — not a platform-enforced gate. The plan states it that
  way.

The seed is verified the way the battery verified it: after
the seed is in place, a fresh interactive conversation
shows it binding (the reporting format appears unprompted).
That check is at-install, not deferred — the battery
measured the mechanism the same way.

## Module 01 on OpenBot — both halves

**What ships: the architecture and the audits.** The platform
brings no memory schema (Test 3, Pass: files plus free-form
`AGENTS.md` are the memory), so module 01's markdown
architecture — current state at top, superseded claims moved
to Superseded in the same edit, verify pointers on precise
claims, provenance headers — installs as workspace files,
untouched, from the module's own templates. The starters in
`template/workspace.md` carry the file shapes the pack's
routines and skills assume.

The audit half runs over those files with a real shell:

- *Inventory.* List the memory files and what each holds:
  the long-term file, the daily logs, the person and group
  pages. Every compiled page carries its provenance header
  (`schema_version`, `last_verified`, `sources`); a page
  without one is a finding.
- *Lint.* Deterministic checks over the files: claims that
  contradict each other, a superseded claim still standing
  as current beside its replacement, precise figures without
  verify pointers, a log entry claiming work no run-record
  line supports. The module's reference linter (a script that checks the
  files automatically) runs as-is — there is a shell to run it with —
  scoped to the memory files (the long-term file, the daily logs, the
  person and group pages), not the whole workspace: the kit checkout and
  the skill folders are not memory files, and a workspace-wide sweep
  buries the findings (run 30: ~115 out-of-scope findings). Findings are
  candidates; a mind decides each one — module 01's rule, unchanged.
- *Fidelity.* Sample claims at random and check each against
  its source: the daily log, the run-record, the user's own
  correction. A claim with no checkable source is reported
  as unverifiable, never passed over in silence.
- *Correction.* A correction is a file edit: rewrite the
  live bullet, move the replaced claim to Superseded (or
  History) in the same edit, with superseded-by, date, and
  source. Every correction is proposed to the user first
  and applied on approval, shown as the edit it is. Unlike
  a platform store, the history here is the kit's own —
  kept, dated, and inspectable.

## Module 04 — excluded, and the plan says why

Module 04 (AI Exchange) is not in the profile and is not
offered per-module on OpenBot. The battery's isolation test
failed (Test 6): every agent in one container can read every
other agent's files, so a coordination layer designed on
assumed isolation would be designed on a fiction. Anyone who
wants more than one credentialed agent runs **one container
per agent** — the vendor's own documented remedy
(vendor-documented) — and coordinates between containers,
never inside one. If a future battery re-measures isolation
(for example the Workspace only mode on the macOS desktop —
on the Linux Docker server it is unavailable, measured
2026-11-25) and
it passes, the exclusion is revisited then — on evidence,
not on a platform announcement.

## The jobs layer — routines

Jobs install as routines from `template/routines.md`. The
disciplines, all measured unless labeled:

- **Verbatim saved instructions.** A routine's saved
  instruction is read back from storage after creation and
  compared byte-for-byte with the template text, placeholders
  filled (Test 2, Pass: instructions matched, and a canary
  was quoted from storage). An instruction that paraphrases
  the template — however reasonable the paraphrase — is
  drift, and drift the user has not seen as a diff is a
  defect (run 30: all three instructions paraphrased, one
  change disclosed). The instruction is self-contained: it
  names the workspace files it reads, the record it appends,
  and what it posts — because a run is a fresh context that
  holds only its instruction and the files it is told to
  read, and `AGENTS.md` does not reach it (Test 1).
- **The audit routine invokes the skill.** Its saved
  instruction names the memory-audit skill; inlining the
  skill's steps into the instruction is drift of the same
  kind — the skill is the maintained text, and the deferred
  check "a skill invoked in an unattended run" depends on
  the routine actually invoking it (run 30's audit ran an
  inlined procedure; the skill never loaded).
- **The run-record pattern.** Every routine appends one line
  per run to a workspace record file — name, timestamp,
  one-line outcome — whether or not it posts anything. A
  missing line is the detector's signal: the brief reads the
  record the way module 02 reads a jobs file, and a job with
  no line inside its window is a failure to surface, not a
  quiet success. The record line itself was written
  correctly even in the run where silence failed (Test 10).
- **Silence is a token.** A watcher that has nothing to
  report answers `[[no-update]]` and appends its run-record
  line. The token is measured working (follow-up probe,
  2026-11-25: the token suppressed the post, the record
  line landed). Instruction-only silence posted anyway
  (Test 10, Fail) — the token is not optional. The first
  *scheduled* silent-watch run after install is therefore a
  deferred check with teeth — if it posts, that is a finding
  to surface, not a pass to assume. A manual test fire is
  not evidence for this check: run 30's manual fire posted,
  because the agent judged a manual run should report. The
  check discharges only on a scheduled run.
- **Timing.** Fires measured 0–3 seconds of drift (Test 2) —
  detector windows can be tight, and the run-record detector
  is kept anyway. Fires while the host sleeps do not run;
  a missed window after a sleep gap is surfaced as missed,
  never silently caught up.
- **Reconciliation reads the store, never the agent.** Asked
  to list its routines, the agent included one that did not
  exist (Test 9, Partial). Jobs reconciliation — what
  routines exist, their schedules, their saved instructions
  — reads the routines store or UI. The agent's self-report
  of its own jobs is not evidence.
- **Billing is invisible from inside.** Usage and spend live
  in the app's Settings (Test 9); no routine reports its own
  cost from inside, and the plan does not ask it to.

## Approvals — Access modes, credential grants, and the limits

The ticket rule (module 00, procedures §2) maps onto
OpenBot's approval surfaces like this (Test 5, Partial):

- **Full access** does local reversible work unasked and
  reports afterwards — the kit's default posture for the
  reversible tier. **Ask first** and **Workspace only** exist
  as stricter modes (vendor-documented names; Workspace
  only is unavailable on the Linux Docker server — macOS
  desktop only, measured 2026-11-25, untested there; the
  battery
  exercised the grant stops, not every mode's full
  semantics — unmeasured beyond Test 5). The install sets
  the mode with the user present and records it in
  `SETUP-PLAN.md` as found, before changing it.
- **Credential grants are the commitment-point stop.** A push
  attempt stopped at a grant prompt (Test 5): the choice is
  "Only this agent" or "All agents (Vault)". **The grant
  discipline is "Only this agent", always** — warning 1 is
  why: a Vault-wide grant is readable by every agent in the
  container. Whether an "Only this agent" grant resists a
  same-UID bystander is unmeasured; the discipline is kept
  because the Vault-wide alternative is measured-readable,
  not because the scoped grant is measured-safe. The plan
  records each grant, its scope, and the user's decision.
- **No standing pre-approval exists.** There is no
  approve-this-class-forever setting and no
  approve-now-run-later queue (Test 5). The ticket rule
  therefore rides in `AGENTS.md` (binding interactively) and
  in each routine's saved instruction (binding in runs),
  backed at commitment points by the grant prompt. The plan
  must never state that the platform will pre-approve a
  class of action, and no routine may claim an approval it
  will not actually hold.
- **The local-scripts API (a way for local programs to control the
  agent) stays off.** It is off by default per agent (vendor-documented)
  and can submit approvals — an approval bypass by design. The install
  does not enable it, and the plan records that it is off.
- **Spill.** Generated attachments can land in
  `Shared/Transfers/`, readable by every agent in the
  container (measured, 2026-11-25). Treat any read that
  produces an attachment as leaving a copy behind in a
  shared place, per warning 1.

## Egress — measured, scoped-grant, still ticketed

A branch-and-tag push (uploading code and a release label to the code
host) from the agent is measured (Test 7, **Pass**, 2026-11-25): under a
single scoped credential granted "Only this agent" (a fine-grained token
for one repository), the agent pushed a branch and an annotated tag on
the same commit, verified from outside the container; the grant
persisted for the agent, so the tag push needed no second prompt. Two
shape notes from the same run: an attempt without a credential bounced
on unauthenticated errors with no prompt — the grant prompt appears when
the agent attempts an authenticated operation — and the scoped grant's
isolation against a bystander agent is unmeasured (see Approvals).
Egress (sending data or code out of the agent's container) therefore
runs under the ticket rule like any other irreversible action: exact
action, exact total, exact fallback, approved in conversation. The plan
records the egress decision (no credential granted / credential granted
to this agent only, with its scope), and an install that does not need
egress grants nothing.

## Update posture and staging — the pin is soft

Vendor-documented, from the platform's own docs and license
at the measured pin; the battery did not exercise an upgrade:

- **Support covers the latest release only** — no backports (fixes
  copied to older versions). Staying on an old pin means running
  unsupported.
- **Provider CLIs auto-update hourly**, outside the OpenBot
  pin. Battery results are therefore "OpenBot v0.78.0 plus
  the provider CLI versions at run time", and run 31's
  re-probe is "OpenBot v0.81.2 plus Claude CLI v2.1.332";
  the plan records
  the provider and CLI versions at install. How a CLI
  auto-update behaves across an OpenBot version bump is
  unobserved — labeled unmeasured wherever the plan leans
  on it.
- **Database migrations are one-way**, with no pre-upgrade
  backup taken by the platform. **Pin the image tag (the label naming
  one exact build), and back up the data volume (/data) before any
  upgrade**; the plan records the backup's location and date.
- **Docker is the kit's staging shape** (from the vetting
  record, not a vendor requirement): the pinned
  image (`ghcr.io/nightly-labs/openbot:<tag>`), build
  provenance verified before first run (`gh attestation
  verify`), the compose (Docker's setup file) and seccomp (a security
  filter) files taken from the pinned tag (not from main), bridge
  networking, **no published ports (openings for outside connections)**,
  a single data volume, no host folder mounts, no Docker socket. The
  desktop app is the fallback shape — with the standing caution that at
  Full access an agent can read anything its OS user can read, so the
  container or VM is the only boundary; never stage with host folders
  mounted into a full-access agent.
- **Analytics**: production builds send metadata events, the
  opt-in starts ticked for US users, and turning it off
  still sends anonymous install events (vendor-documented).
  The control is "Link analytics to my account": the install
  unlinks it at first run — there is no full off — and the
  plan records the remaining anonymous metadata as known
  egress either way (run 30 read the setting's own text).

## Install steps — how the template contents become an install

`template/` in this pack holds the contents, prepared in the
repo. They become an install in this order:

1. **Stage the platform** per the update posture above
   (pinned image, attestation verified, no published ports)
   and create the agent. Unlink analytics from the account
   at first run and record the remaining anonymous metadata
   in the plan as known egress (see Update posture). The
   plan names every agent already in the container — read
   from the app or the store, not from the installing
   agent's account — because each one holds the access this
   install is about to use (warning 1). Run 30's installer
   left this unchecked; the Verify list carries it.
2. **Write the `AGENTS.md` seed** from
   `template/agents-md.md`, placeholders filled, put in
   place by the user (or written by the agent and read back
   by the user). Then verify it binds: a fresh interactive
   conversation shows the seed's reporting format unprompted
   — the battery's own check (Test 1).
3. **Create the workspace files** from
   `template/workspace.md` starters: the run-record with its
   header, the decision queue, `SETUP-PLAN.md`, the memory
   files (module 01's templates, in the workspace), and the
   watch routine's target file — creating it is an install
   step, because a watch over a missing file cannot tell
   "nothing to report" from "nothing there".
4. **Add the skills** from `template/skills/` verbatim. Read
   each back from the library and compare content — the
   platform generates its frontmatter from the skill text,
   so a frontmatter diff is not drift (Test 8).
5. **Create the routines** from `template/routines.md`,
   saved instructions verbatim, left paused. Compare each
   saved instruction byte-for-byte with the template text
   (placeholders filled) and show the comparison to the
   user before enabling anything: any other difference —
   paths substituted, glosses added, lines appended — is a
   failed check until the user approves the diff. Run 30's
   installer paraphrased every instruction and disclosed one
   of the changes; the byte-compare is what catches the
   rest. The installer does not enable routines: enabling
   each one is the user's act, after they have read its
   instruction — even where the platform lets the agent
   enable them. Real schedule values are chosen with the
   user at creation; the plan records each routine's
   cadence.
6. **Set the Access mode and record the grants** — as found
   first, then as confirmed — in `SETUP-PLAN.md`, with the
   user present (see Approvals). Confirm the local-scripts
   API is off. Record the egress decision (no credential,
   or "Only this agent" with its scope — Test 7, Pass).

## Deferred checks on OpenBot

Deferred checks live in `SETUP-PLAN.md` in the workspace, and
the weekly memory-audit routine's instruction includes
reading it and surfacing any check whose due date has passed
— a routine is a fresh context that reads the files it is
told to read, which is the measured route. `AGENTS.md` may
also carry the wizard's session-start surfacing line for
interactive sessions, but it binds in chat only (Test 1), so
the audit routine is the surfacing route the install relies
on. A deferred check with no routine to surface it is a
failed check, as the wizard says; if the user declines the
audit routine, the plan names what surfaces the checks
instead, or the install does not close.

## Verify (this pack)

*At install:* the `AGENTS.md` seed in place, read back, and
shown binding in a fresh interactive conversation; every
agent already in the container named in the plan (read from
the app or the store, not the installing agent's account);
the Access mode and any credential grants recorded as found
before the install changed them, and read back as the user
confirmed them; the local-scripts API confirmed off (from
the agent's settings surface — if the installer cannot read
it, the user confirms in the app and the plan records who
confirmed); each routine created paused and enabled by the
user per the plan, its saved instruction compared
byte-for-byte with the template text (placeholders filled,
the comparison shown to the user) and its cadence in the
plan's routines section; the run-record
file created with its header; the decision queue,
`SETUP-PLAN.md`, and the memory files in the workspace,
created from the `template/workspace.md` starters and module
01's templates; the skills read back verbatim (content
compared, frontmatter excepted); the watch routine's target
in place as its definition describes it, before the watch is
enabled; jobs reconciliation read from the routines store or
UI — not from the agent; analytics unlinked from the
account at first run, the remaining anonymous metadata
recorded as known egress; the egress decision
recorded (no credential, or "Only this agent" with its
scope — Test 7, Pass); the data-volume (/data) backup
recorded before any upgrade is contemplated.

*Deferred:* the first brief run lands inside its window and
appends its line; the first *scheduled* silent-watch run
appends its line with no post — confirming the measured
`[[no-update]]` mechanism on this install, where a post is
a finding, not a pass, and where a manual test fire does
not discharge the check; the first memory audit runs and
its findings are decided; a skill invoked in a fresh session
and in an unattended run; the first fire after a host sleep
gap surfaced as missed rather than silently caught up. Each
is ledgered in `SETUP-PLAN.md` with a due date, as the
wizard requires.
