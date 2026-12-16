Community Edition v0.23, archived Dec 2026 and kept for reference. This repo is no longer maintained. The design ideas live on in my current builds at capngreenjeans.com. Issues and pull requests are closed with the archive.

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

## What it does

- Stops the agent acting without asking: irreversible actions wait for an exact, human-approved ticket.
- Gives it a memory that survives sessions: compiled, with provenance, and a linter to keep it honest.
- Runs a failures-first morning brief, with one numbered decision queue you clear by number.
- Treats silence as a failure: every scheduled job leaves a record, and a missing record is itself the alert.
- Measures each platform before designing on it: the Ten-Test Battery grades what a platform actually does, not what it promises.

![The daily loop: brief, decisions, tickets, verified](docs/assets/loop.svg)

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

One more thing before you start: know which billing bucket the
install session draws on (subscription, API key, a router). An
install is heavy work — a full one reads on the order of 145,200
words of kit — and the wizard's first step will ask. If you don't
know, that's worth finding out before, not after.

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

## Dig deeper

- [docs/details.md](docs/details.md): the three layers in full, the measured battery test by test, the module table, design principles, and where the ideas came from
- [docs/method.md](docs/method.md): the Ten-Test Battery, usable without the kit
- [docs/REHEARSALS.md](docs/REHEARSALS.md): what has been rehearsed, and what has not
- [Releases](https://github.com/GreenJeans/muse-setup-kit/releases)
- [Sponsor on GitHub](https://github.com/sponsors/GreenJeans)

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
