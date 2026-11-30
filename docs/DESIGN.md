# Design

## Why this kit exists

A personal agent accumulates power quietly: it reads your mail, knows your
family, can send, buy, book, and file. The techniques in this kit are the
control surfaces that make that power safe to use — procedures that separate
reversible work from irreversible action, a memory discipline that keeps the
agent honest about what it knows and how it knows it, and evaluation habits
that catch drift before it costs money or trust.

They were refined over weeks of daily use in one real installation. This repo
distills the *transferable* parts.

## What you'd do instead

Positioning, honestly: what would our best users do if this kit didn't
exist? Five real answers, each with what it gives and what it doesn't.

1. **Do nothing.** Run the stock agent and accept the three failure
   modes — it forgets, it acts without asking, it fails silently.
   What it gives: zero setup, zero audit cost. What it doesn't: any
   control surface between the agent's power and your accounts. The
   kit's answer is the whole repo: ticket rules for irreversible
   action, memory discipline, and evaluation habits, measured before
   they're trusted.
2. **Copy a SOUL.md or procedures file from Reddit or awesome-muse.**
   Free, five minutes, and often genuinely good — this is the real
   default. What it gives: a voice and a handful of rules. What it
   doesn't: any way to know whether the rules bind (does the platform
   even load the file on scheduled runs?), what the file costs to
   read, or whether it survives the next platform update. The kit's
   difference: every claim is measured per platform (the Ten-Test
   Battery); each module's rehearsal status is published in its
   manifest.
3. **Install one-click skills from a catalog (Skill Harbor and
   friends).** The ecosystem's default distribution path, and a
   reasonable one for single-purpose skills. This kit's own stance:
   Skill Harbor's catalog was mined for patterns, never installed
   from. What it gives: breadth, fast. What it doesn't: a discipline
   layer — skills add capabilities; nothing in a catalog decides when
   the agent must stop and ask, keeps its memory honest, or notices
   when a scheduled job dies quietly. The kit is the layer underneath
   the skills, and it vets third-party material like a dependency
   (module 06) instead of installing it on sight.
4. **Self-improving skills with the gates off (Hermes-style).** Let
   the agent rewrite its own skills from experience. What it gives:
   real adaptation, cheaply. What it doesn't: a checkpoint — a bad
   lesson learned at 3 a.m. is live at 3:01, and nothing records what
   changed or why. The kit runs the same learning loop (module 08)
   with the gates on: proposals are staged, diffed, and approved
   before they land, and every change carries its evidence.
5. **Wait for the platform to ship it.** Reasonable — platforms keep
   absorbing these patterns. What it gives: eventually, native
   support with no audit cost. What it doesn't: anything today, and
   platform features arrive on the platform's schedule, shaped for
   the median user. The kit's formats are open standards, two of three
   foundation-stewarded, so an install written against them isn't
   stranded when the platform catches up — it becomes the migration
   path.

The audit cost is the point, not the price of admission: the words
are what let you prove, before install, what your agent will and
won't do. Every cheaper alternative trades that proof for speed.

## Pattern vs. instance

Every working setup has two layers:

- **Patterns** — procedures, schemas, protocols, templates, checklists.
  These generalize. They are what this repo contains.
- **Instance data** — the user's name, family, accounts, infrastructure,
  finances, history. These never generalize and never leave the installation.

Rule for contributors and adapters: if a file would embarrass or endanger the
original user when published, it is instance data, whatever its format.
Templates ship with `<PLACEHOLDERS>`, never with filled-in examples drawn
from a real life. Where worked examples are included, they are invented
and obviously so.

## The formats are not ours

The kit's file layers — plain-Markdown project instructions
(AGENTS.md) and procedural skills (SKILL.md folders) — are open
standards, two of three foundation-stewarded: AGENTS.md was donated
to the Linux Foundation's Agentic AI Foundation (AAIF) in Dec
2025, and Agent Skills followed in Oct 2026. (MCP, the
protocol the kit's tooling relies on, was donated alongside
AGENTS.md in Dec 2025; it is a protocol, not a file layer.)
The third format the kit travels in, manifest-bundled
plugins, follows the cross-vendor Agent Plugins 1.0 spec
(Aug 2026) and has no foundation steward. That matters to a
kit built entirely out of those files: the formats will outlive
any one vendor's product decisions, the stewarded ones are
governed in the open, and an install written against them is not stranded when
a platform changes its mind. It is also why the kit pins and
vets third-party material in these formats like dependencies
(module 06): a shared standard is a shared supply chain.

## The defensive-wizard principle

A setup wizard is an instruction surface: someone else's agent will read it
and act. That is exactly the shape of a supply-chain attack, so the kit is
written to the standard it teaches (see module 06):

- Every module declares, in its header, what it **reads**, what it
  **writes**, what **network** access it uses, and what **scheduled jobs**
  it creates.
- The wizard presents a complete plan and waits for explicit approval before
  applying anything. Approval covers exactly what was shown.
- Modules are installed from this repo's files, pinned to the commit the
  user reviewed. Nothing is fetched from a third-party URL at install time.
- The wizard never asks for credentials in chat. Account connections use the
  platform's own secure flows.

If you fork this kit, keep those properties. A fork that drops them is a
different, lesser product.

## Opinions baked in

The kit is not neutral scaffolding; it encodes positions that were earned:

1. **Done means verified.** A task is complete when its deliverable checks
   out against the live system or original record — not when a worker,
   subagent, or scheduled job reports success.
2. **One home per topic.** Every workstream gets one home (a chat, a
   workspace, a doc) with a scope note: what it owns, what it must never do,
   what done looks like, and its source of truth.
3. **Batch the non-urgent.** Decisions that can wait go into a numbered
   queue the user clears in one pass. Interrupts are reserved for the
   time-sensitive, the security-relevant, and the people who matter most.
4. **Lint proposes, never resolves.** Automated checks on memory and
   procedures surface candidate problems; a mind decides.
5. **Audit on a cadence.** The procedures themselves get reviewed — blind,
   by a second model where possible — monthly while they churn, quarterly
   once stable, and out-of-cycle whenever a new failure class appears.

## What this kit is not

- Not a backup of anyone's installation. Nothing here restores a real setup.
- Not autonomous. The wizard proposes; the user disposes.
- Not a promise of parity. Modules assume different subsets of Muse's
  capabilities; the wizard gates on what an install actually has.
