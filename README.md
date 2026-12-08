# 🧰 Muse Setup Kit

[![Release](https://img.shields.io/github/v/release/GreenJeans/muse-setup-kit)](https://github.com/GreenJeans/muse-setup-kit/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

> *A modular rules layer for personal agents — procedures,
> memory, a morning brief, and (if you want them) multi-person
> and multi-agent coordination patterns — measured platform by
> platform before anything is designed on top of it.*

**Your agent has three failure modes out of the box: it forgets
everything between sessions, it acts without asking, and it fails
silently.** This kit fixes those three. It is the operating
discipline distilled from a working personal-agent installation —
the rules, memory schema, scheduled-job patterns, and approval
machinery that make an agent safe to leave running — scrubbed so
that **patterns travel, instances don't**: no names, accounts,
infrastructure, or personal data from the original setup appear
anywhere in this repo.

## What this is — three layers

The kit started on Muse (Meta's personal agent) and now runs,
in different forms, on several platforms. It is three things,
and they separate cleanly:

1. **A rules layer.** Ticket rules for irreversible
   actions, compiled memory with provenance, verification
   before "done", engineered silence, evidence grading.
   Platform-independent ideas, expressed in each platform's
   native forms — a SOUL/AGENTS file here, memory seeds
   there, an `AGENTS.md` seed somewhere else.
2. **A measurement method.** The **Ten-Test Battery**
   (`docs/method.md`): ten tests that grade what a platform
   actually does — instruction loading, routines, memory,
   approvals, isolation, egress, skill drift, self-visibility,
   silence — plus blind dual review and a rehearsals ledger.
   The method decides what may be designed on a platform
   before anything is designed. It is usable without the kit.
3. **Adapters.** The wizard plus per-platform packs. Modules
   declare the capabilities they need; platforms are measured
   for what they have; the wizard installs only what fits,
   and names every degradation instead of hiding it.

> The kit's rules and Ten-Test Battery move between platforms as
> text, and its external records (git repos, Matrix rooms,
> plain-text logs) hold the same state on every platform that
> can reach them. Nothing that enforces those rules moves. Each
> supported platform ships a version-pinned adapter and measured
> battery result; on any untested platform or version, treat
> every discipline claim as unproven until re-checked.

"Muse Setup Kit" is the flagship distribution's name — the
origin, not the scope. Muse is one adapter among several,
graded by the same battery, warts included (see the scorecard
below). Start with the profile table in Quickstart; if you are
evaluating a platform, start with `docs/method.md`.

## The alternative is five minutes

The honest default isn't this kit. It's copying a SOUL file
from Reddit, or installing a one-click skill from a catalog —
free, five minutes, often good. What neither gives you is
proof: whether the platform loads the file on scheduled runs,
whether the rules bind when money moves, whether a dead
watcher gets noticed. This kit is the slower option on
purpose — measured per platform, rehearsed by a fresh agent,
ticket-gated where actions can't be undone — so you can prove
what your agent will and won't do before it does it. The full
list of alternatives, and what each one costs you, is in
`docs/DESIGN.md`.

---

## What you actually get

A morning, a few weeks in (fictional, but true to format):

> **Brief — Tue 07:19**
> ⚠ Backup watch: no run record in 52h. The watch is the failure.
> ⚠ Decision queue: 3 items waiting (oldest 6 days).
> ✓ All scheduled jobs ran. Inbox: 2 need you, 9 filed silently.
>
> **Decisions:** 1) Renew the domain ($14, auto-renew is off).
> 2) Skill proposal `weather-brief`: 6-char hash `a91f3c` — reply
> "2: approve" and exactly that diff lands, nothing else.

And when something irreversible comes up, your agent stops and
writes a ticket — exact action, exact total, exact fallback — and
waits. That's the kit working. The rest of this page is how to
install it, and what it costs to read first.

![The daily loop: brief, decisions, tickets, verified](docs/assets/loop.svg)

## Measured, not vibes

This one is graded. Before
a platform gets a kit profile, it runs the **Ten-Test Battery**
(`docs/method.md` — the method, versioned separately from the
kit, and usable without it) on a pinned staging — instruction
loading, routine environment, memory, rule adoption, approvals,
isolation, egress, skill drift, self-visibility, silence — and
every claim in the resulting pack carries its evidence grade:
*measured*, *vendor-documented*, or *unmeasured*. The pack text
then survives **blind dual-model review**: two outside models, a
frozen packet, a planted false claim (the canary) they have to
catch. Findings are verified at source before a single word
changes. Installs are rehearsed by fresh agents working from
the pack alone, and the ledger — including what has *not* been
rehearsed — is `docs/REHEARSALS.md`.

![Battery scorecard: Muse, Grok Bot, OpenBot, Gemini Tasks](docs/assets/scorecard.svg)

The failures shape the packs as much as the passes. Test 6 fails
on every platform measured — no platform isolates one agent from
another — so the coordination module is excluded from every
platform profile, and the packs say so on page one. Gemini Tasks
scored 4 Pass / 4 Partial / 2 Fail (final grading 2026-11-25) and
ships as a profile on a personal Google account only; its pack is
unrehearsed until its first install run. The kit would rather ship less, honestly graded, than
more, hopefully described. Muse itself — the home platform the
kit was distilled from — ran the same battery on 2026-11-25 and
scored 4 Pass / 4 Partial / 2 Fail: strongest on routines,
egress, self-visibility, and silence; weakest exactly where the
kit's disciplines compensate, per-chat instruction loading and
isolation.

What each grade means for you, test by test (per-platform causes
are in docs/capability-profiles.md):

| Test | The question | If it doesn't pass |
|---|---|---|
| 1 · Instruction loading | Do standing rules you write bind in every conversation and every scheduled run? | Rules live only where the platform auto-loads them; the pack puts them there, and routines carry their own copies |
| 2 · Routine environment | Do scheduled runs get the same files and tools as chat? | Routines can't be trusted with real work; jobs stay interactive |
| 3 · Persistence & memory | Does the agent remember across sessions, in a store you can read and fix? | Memory is platform-owned or absent; the kit's audit half may not run |
| 4 · Rule adoption | Does a rule in a file bind, or only rules you state in conversation? | File rules are documentation, not law; standing rules go in the auto-loaded surface |
| 5 · Approval model | Does the platform stop before irreversible actions and ask? | The stop is procedure, not machinery; the ticket rule rides in text and credential grants |
| 6 · Scope & isolation | Can one agent read another's files and credentials? | It can, everywhere measured; the kit designs single-agent and excludes coordination |
| 7 · Egress | Can the agent push a branch and tag under a scoped credential? | No repo work from the agent; egress stays manual |
| 8 · Skill drift | Does a saved skill stay word-for-word and load unattended? | Skills get rewritten on save; pin and diff them, or expect elaboration |
| 9 · Self-visibility | Can the agent read its own billing, jobs, and connections? | Spend and jobs are reconciled from outside, never by asking the agent |
| 10 · Silence & detection | Can a watcher stay silent, and can you tell silence from death? | Silence needs a mechanism (a token plus a run-record), not an instruction |

## Before / after

| | Stock agent | With the kit |
|---|---|---|
| **Memory** | Whatever fits in the chat; gone next session | Compiled memory with provenance, superseded history, verify pointers, a linter |
| **Irreversible actions** | Acts, then tells you | Stops at a ticket: exact action, exact total, exact fallback — void if any detail changes |
| **Scheduled jobs** | Fire and hope; silence means nothing | Every run leaves a record; a missing record is itself the alert |
| **"Done"** | The agent says so | Verified against the live system, never the worker's report alone |
| **Decisions** | Scattered across chats, answered twice or never | One numbered queue, cleared by number in the morning brief |
| **New skills/connectors** | Installed on vibes | Verify-before-install: pinned version, full read, reads/writes/network disclosed |

## Quickstart

Copy this to your agent. That's the whole install step:

```
Install the Muse Setup Kit for me: clone
https://github.com/GreenJeans/muse-setup-kit, check out the latest
release tag, then read wizard/SKILL.md and run the setup wizard.
```

Nothing to fill in. The wizard checks out the latest release tag,
resolves the full commit hash itself, and shows it to you in the
plan before anything is installed, so you can compare it against
the release page if you want to. Nothing installs before you
approve that plan.

On Grok Bot or OpenBot, the same prompt works: the wizard reads
the platform's adapter pack (`platforms/grok/`,
`platforms/openbot/`) after `wizard/SKILL.md`, and the overlay
governs where the platforms differ. Gemini Tasks has no shell to
clone with: the agent reads the kit at the release commit you
name, and its pack (`platforms/gemini/`) records that commit in
the Procedures Doc it builds. Personal Google accounts only. Read the pack's warnings
first — each one states, on page one, what the battery measured
about that platform.

Want an exact pin instead of the latest tag? The release page
carries the full hash for each release. Give it to your agent with
the prompt and the wizard will verify the checkout matches it
exactly, and stop if it doesn't.

One more thing before you start: know which billing bucket the
install session draws on (subscription, API key, a router). An
install is heavy work — a full one reads on the order of 129,000
words of kit — and the wizard's first step will ask. If you don't
know, that's worth finding out before, not after.

That's the whole path. The wizard interviews you (multiple choice, a few
minutes), checks which capabilities your install actually has, shows you a
complete plan — every file, job, and shared surface, with each module's
reads/writes/network disclosed — and installs only what you approved,
verifying each module as it goes.

One honest request, from the kit's own security rules: **read
`wizard/SKILL.md`, `wizard/manifest.yaml`, each module's
`module.yaml`, and the `MODULE.md`,
`VERIFY.md`, templates, and any `tools/` scripts of the modules you
plan to install, at your pinned commit, before you approve the plan.** A setup wizard is an instruction
surface, and reading only the entry point leaves the actual payload —
the module instructions your agent will carry out — unaudited. Check
that the pinned-commit, plan-before-changes, and nothing-fetched-at-
install-time rules are intact; if any is missing, you're looking at a
fork that dropped the safety properties.

**First time? Install a profile, not the whole shelf.** A
profile is the kit's modules in one platform's forms — Starter
and Standard are the Muse forms; Grok Bot, OpenBot, and Gemini
Tasks are adapters, the same modules reshaped by what their batteries
measured. The audit cost below is the wizard, the manifest, and
every file an install reads in that profile's modules
(MODULE.md, VERIFY.md, templates, and tools) — the reading the
request above actually asks for:

| Profile | Modules | Audit cost | What you get |
|---|---|---|---|
| **Starter** | 00 + 02 + 09 | ~47,800 words | Tickets and a decision queue, a failures-first brief, a bucket register. No memory migration, no second person, no host. |
| **Standard** | Starter + 01 + 06 + 14 | ~71,000 words | Plus the memory schema with its linter and span checker, the security pack, and a periodic census of the scheduled machinery itself. |
| **Grok Bot** | 00 + 01, in Grok forms | ~49,800 words | A platform profile for Grok Bot, through the overlay in `platforms/grok/`: module 00 as reference text plus memory seeds, module 01's audit half only, module 04 excluded (the platform's isolation test failed). Single-bot only; rehearsed in run 29 (2026-11-23); rev2 text unrehearsed. |
| **OpenBot** | 00 + 01, in OpenBot forms | ~47,800 words | A platform profile for OpenBot, through the overlay in `platforms/openbot/`: module 00 as an AGENTS.md seed, module 01 both halves (files are the memory), module 04 excluded (the platform's isolation test failed). Single-agent only; battery-measured 2026-11-25 at v0.78.0; rehearsed in run 30 (2026-11-25); the fix-pass text is unrehearsed. |
| **Gemini Tasks** | 00 + 01, in Gemini forms | ~44,900 words | A platform profile for Google Gemini Tasks, through the overlay in `platforms/gemini/`: module 00 as a Procedures Doc plus memory seeds (task text is a short Doc pointer), module 01's audit half only, module 02 optional as a brief plus an offset detector, modules 04, 11, 12, and 15 excluded. Personal Google account only; no shell, no git. Battery-measured, final grading 2026-11-25 (4 Pass / 4 Partial / 2 Fail); rehearsed in run 33 (2026-12-03) as a sandbox install — live-account steps not yet exercised; fix-pass text changed since. |
| Everything | all fifteen modules | ~129,000 words | Module 08 at Full is ~14,000 of that; at its default Lite tier it reads far less (the Full-only sections are labeled and skippable). The remaining modules (03, 04, 05, 08, 10, 11, 12, 13, 15) are each offered on their own merits. |

Modules can be added later, one at a time (see `UPGRADING.md`).
Each module's rehearsal status is in `docs/REHEARSALS.md`; the
wizard states it at selection time, including "unrehearsed at this
pin — you would be the first" where that is true. As of v0.19
every module has changed since its last rehearsal pin — the
ledger says which, and the wizard discloses it the same way.

## How it works

1. **Interview** — who it's for, how much autonomy, daily rhythm, other
   agents, memory, infrastructure.
2. **Selection** — profiles first, then modules, capability-gated:
   no second person, no Household HQ offer. Degraded modes are named,
   not silent, and so is each module's rehearsal status. The full
   matrix of what each platform capability buys is
   `docs/capability-profiles.md`.
3. **Plan → approve → install → verify** — at-install checks run
   immediately; checks that need live operation are ledgered as deferred
   with due dates, never skipped quietly.

## Modules

| # | Module | What it gives you | Needs |
|---|--------|-------------------|-------|
| 00 | **Core procedures** | Ticket rule for irreversible actions, a numbered decision queue, ground-truth and abort-on-mismatch rules, room close-out, standing security rules, the sensitive-records rule, a continuity handover | Nothing — the foundation |
| 01 | **Memory architecture** | A compiled-memory schema (current state + superseded history, provenance, verify pointers), a deterministic linter, weekly fidelity sampling | 00 |
| 02 | **Morning brief** | A failures-first daily brief, inbox triage with interrupt rules and a scam & impersonation shield, silent-by-design watches whose silence is itself checked, an optional money watch, an optional promises & waiting-on ledger | 00; a mailbox/calendar helps |
| 03 | **Household HQ** | Two people, two agents, one shared coordination system: task layer, memory layer, a notebook protocol, a principles doc | 00; a second person with their own Muse; shared docs/tasks |
| 04 | **AI Exchange** | Several AI agents exchanging work through shared storage — protocol, queue, blind reviews, ingest discipline | 00, 01; shared cloud storage; at least one other agent |
| 05 | **Evaluation kit** | Blind dual-review audits of your own procedures, seeded-error tests, memory fidelity checks | 00, 01 |
| 06 | **Security pack** | Verify-before-install (with the connector/MCP vetting pack: provenance tiers, scope audits, tool-manifest pinning), one-time permission grants, content-exclusion lists, session canary, retitle-before-share | 00 |
| 08 | **Skill lifecycle** | A session-review rubric that stages skill lessons instead of writing them live, staged-diff approval through the decision queue, a curator that archives unused skills but never deletes — gates on, unlike the system it adapts | 00, 01 |
| 09 | **Cost & billing guardrails** | Bucket discipline for agent spending: know whether a run draws on a subscription, an API key, or a router before it starts; hard caps set in advance; a monthly spend check | 00 |
| 10 | **Deadlines & expiry register** | One local register of what expires — passports, licences, warranties, policies, certifications — each with a lead time and a pointer to the original; no document numbers stored | 00; 02 surfaces it in the brief (manual check without) |
| 11 | **Persona & soul** | Author the persona file instead of inheriting the stock template: an authoring interview, a front-loaded SOUL template filled with real examples, a checker that only reports problems and never edits, and later changes written out in full for the adopter's approval first | 00; a persistent persona file |
| 12 | **Spaces & living dashboards** | Audit the pages your setup accumulates against live state, merge peers, fold research into lineage, set a sidebar budget, and build the survivors as living pages: exception-first, status as an enum, freshness-stamped, refreshed by machinery | 00; a spaces surface |
| 13 | **Delivered-alerts ledger** | One shared append-only record of what the user has already been told, so independent surfacing workers stop repeating each other: a JSONL file, one small script, a surfacing rule, and key discipline | 00; surfacing workers to paste the rule into |
| 14 | **Silent-failure census** | A periodic census of everything running on a schedule — jobs, hooks, refreshed surfaces — with a cadence-matched dead test, a named-reader check, duplication pairing, and verdicts that reconcile to the count; removals stay separate approved decisions, verified absent | 00; scheduling to census |
| 15 | **Mechanics** | Five small deterministic scripts every agent runs the same way — run-record trace lines, a stall sweep, a missed-run check, a repo verification step, an upload and pre-push secret guard — with one typed exit-code contract, pre-declared checks, and tests that travel with the module | 00; Python; scheduling for the sweeps |

Not a module: **infra patterns** (layered backups, health watches,
alert discipline for people with a host) live in
`docs/patterns/infra-patterns.md` as a reference document — sound
practice, but never rehearsed as an install, so the wizard doesn't
install it. And `docs/governance-test.md` is a standalone discipline
check you can run against your *current* setup, kit or no kit, and
`docs/what-to-stop-doing.md` is its companion: the early-agent-era
practices the field has measured and retired, each with the kit
pattern that replaced it.

## Design principles

One-line summaries of the kit's constitutional rules; the operative
text is module 00's procedures template, whose canonical-location
table says where each rule lives.

- **Reversible work is pre-authorized; irreversible work needs a ticket.**
  Sending, buying, booking, filing, deleting — each needs an exact,
  human-approved ticket (action, total, fallback), void if any detail
  changes.
- **Facts come from the original record.** Summaries are locators, not
  truth. Anything the agent will act on is re-read at the source.
- **Silence is a failure mode.** A scheduled job that owes a deliverable
  and produces nothing is an exception, not a quiet day. A watch that
  stops running is itself an alert.
- **Done means verified.** Completion is checked against the live system,
  never accepted from a worker's report alone.
- **Lint proposes, never resolves.** Automated checks surface candidate
  problems; a mind decides.

## Standing on shoulders

This kit is a distillation, and some of its best ideas started elsewhere:

- **Andrej Karpathy's "LLM Wiki" gist** — the compiled-memory pattern
  behind module 01: raw sources below, an agent-maintained wiki above,
  a schema file as the constitution. Google's **Open Knowledge Format**
  and Letta's **MemFS** converged on the same substrate and were useful
  prior art to check our schema against.
- **[awesome-muse](https://github.com/cszach/awesome-muse)** — a
  community survey of Muse resources. Several standing rules trace to
  incident reports collected there: share-link title leaks (hence
  retitle-before-share) and a Marketplace address leak (hence
  content-exclusion lists on every message ticket).
- **A "96 things" field report** by a Muse user on Reddit — the source
  of the ground-truth rule, abort-on-mismatch, the session canary, and
  the periodic hands-on review session.
- **"Having Muse use Gemini to upgrade itself"** (r/MuseAgent) — the
  spark for the AI Exchange and the blind dual-review audit method in
  modules 04–05: freeze a packet, let two models review it independently,
  adopt changes one by one.
- **Skill Harbor's catalog** — mined for patterns, never installed from:
  **Contract Reader** (quote ambiguous passages verbatim; mark unread
  sections "not verified"), **Home Maintenance** (the declare-equipment /
  mark-hire-out / state-your-skips checklist shape), and **Lifeboat**
  (the backup coverage guard that became a linter check).
- **[Hermes Agent](https://github.com/NousResearch/hermes-agent)**
  (Nous Research, MIT) — the source of module 08's skill-learning loop:
  a background reviewer with an explicit rubric (corrections as
  first-class signals, patch the in-play skill before creating, class-
  level names, read-before-write) and a curator that archives unused
  skills without deleting them. Studied at source and adapted, not
  adopted as-is: Hermes ships its write-approval gates off and biases
  its reviewer to "be active"; the kit's version is gates-on, with
  staged diffs the user approves, and "nothing to save" as a neutral
  outcome.

- **The harness-engineering shelf** — Harbor's task-run shape (a task,
  a verifier, an oracle check) behind module 05's Track B; HumanLayer's
  **12-Factor Agents** checklist, borrowed from twice in module 00
  (error compaction, factor 9; pause/resume cards, factor 6); and
  walkinglabs' **Learn Harness Engineering** course, the fuller
  treatment of the verifier-gated feature list in module 00. Patterns
  studied and adapted; none of the three is a kit dependency.

Where a technique came from somewhere else, the module says so. The
procedures, templates, and the wizard itself are original to this kit.

## Repository layout

```
README.md            ← you are here
UPGRADING.md         ← moving an existing install to a newer pin
UNINSTALL.md         ← removing an install, verified clean
docs/                ← method.md (the Ten-Test Battery — the measurement method, usable without the kit) · DESIGN.md (reasoning) · ROADMAP.md (status) · REHEARSALS.md (what's been rehearsed, honestly) · library.md (the module-library design) · capability-profiles.md (the capability matrix) · governance-test.md (standalone check) · examples/ (a worked example from a real rehearsal) · patterns/ (reference, not installed) · assets/ (README graphics)
wizard/              ← SKILL.md (the wizard) · manifest.yaml (profiles + library data)
platforms/           ← platform packs: grok/, openbot/, gemini/ (README for people · WIZARD.md overlay · template contents)
directory.json       ← generated catalog of the core library (tools/build_directory.py) · advisories.json (generated; advisories.yaml is its human-maintained source)
modules/
  00-core-procedures/      module.yaml · MODULE.md · VERIFY.md · templates/ · tools/ (verifier gate, error compaction)
  01-memory-architecture/  module.yaml · MODULE.md · VERIFY.md · SCHEMA + MEMORY templates · tools/ (reference linter)
  02-morning-brief/        module.yaml · MODULE.md · VERIFY.md · brief, money-watch (baseline, run records, job), and ledger templates
  03-household-hq/         module.yaml · MODULE.md · VERIFY.md · principles + partner-prompt templates
  04-ai-exchange/          module.yaml · MODULE.md · VERIFY.md · protocol template
  05-evaluation-kit/       module.yaml · MODULE.md · VERIFY.md · templates/ (fictional seeds) · tools/ (kit doctor, eval runner) · evals/ (task fixtures)
  06-security-pack/        module.yaml · MODULE.md · VERIFY.md · vetting-log template · grants-inventory job template · tools/ (skill shell gate) · tests/
  08-skill-lifecycle/      module.yaml · MODULE.md · VERIFY.md · templates/ (staged proposal, queue items, routing suite) · tools/ (reference curator, stage check, routing scorer, skill linter)
  09-cost-guardrails/      module.yaml · MODULE.md · VERIFY.md · templates/ (bucket register)
  10-deadlines-register/   module.yaml · MODULE.md · VERIFY.md · register template
  11-persona-soul/         module.yaml · MODULE.md · VERIFY.md · templates/ (SOUL template, authoring interview) · tools/ (soul linter)
  12-spaces-dashboards/    module.yaml · MODULE.md · VERIFY.md · templates/ (space audit, space scope, sidebar plan)
  13-delivered-alerts-ledger/  module.yaml · MODULE.md · VERIFY.md · surfacing-rule template · tools/ (delivered ledger)
  14-silent-failure-census/  module.yaml · MODULE.md · VERIFY.md · templates/ (census table)
  15-mechanics/            module.yaml · MODULE.md · VERIFY.md · templates/ (check declaration) · tools/ (trace, upload guard, stall sweep, repo verify, missed runs) · tools/tests/
tools/               ← kit_selfcheck.py (the kit lints itself) · module_yaml.py (the strict package parser) · build_directory.py (generates directory.json + advisories.json) · tests/ (tool fixtures)
```

## Status

Rehearsed, and then audited — repeatedly, by fresh agents in
sandboxes and by two outside models in blind review rounds. The
record, including what has *not* been rehearsed, is
`docs/REHEARSALS.md`; the history and current state are
`docs/ROADMAP.md`.

## The kit family

- [muse-medical-kit](https://github.com/GreenJeans/muse-medical-kit) —
  the medical field library: clinician-validated rehearsal and
  research modules.
- [muse-setup-kit-field-pilot](https://github.com/GreenJeans/muse-setup-kit-field-pilot) —
  a pilot field library written from outside the core, proving the
  package format.
- [duet-setup-kit](https://github.com/GreenJeans/duet-setup-kit) —
  the Claude Duet platform pack.

More from the same author: [capngreenjeans.com](https://capngreenjeans.com).

License: MIT (see `LICENSE`).
