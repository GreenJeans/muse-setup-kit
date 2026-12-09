# Staged Proposal Template

Staged: <YYYY-MM-DD — the staging date, in this exact form; the expiry check reads this line (the stage_check runner at Full, the agent's filing-time check at Lite)>

Staged by the reviewer as `staged/draft-<skill-name>-<date>/`;
renamed to `staged/<queue-number>-<skill-name>/` when filed:
containing the three files below. Copy this template for
`proposal.md`; `diff.patch` and `base.json` follow the shapes given.

A proposal without a matching base hash (the sha256 of each live file
as the reviewer read it, kept in `base.json`) is invalid and is not staged.
Before staging, check the staging folder and the decision queue for an
open item on the same skill and the same lesson — a hit means append
evidence to the existing proposal, never a second queue item.

## proposal.md

In the template, a rubric signal is one of the review rubric's
triggers for a proposal (MODULE.md, The rubric), and an umbrella is
an existing broad skill that covers a whole class of tasks.

```markdown
# Proposal — <patch | support file | create> `<skill-name>`

## Signal
<Which rubric signal fired, in one line: user correction (style /
workflow), verified fix, a loaded skill that was wrong or stale, or a
recurring scheduled-job shape (same steps, 3+ runs in 30 days).>

## Evidence
<Verbatim: the user's correction quoted exactly, with chat and date —
or the verified fix, what was tried, and how it was verified working.
For a recurring scheduled-job shape: the job's name, the dates of the
matching runs (at least 3 in 30 days, each one succeeded and was not
later corrected), and the repeated steps written out once.
No paraphrase where a quote exists. Dead ends and unverified attempts
do not belong here.>

## Preference-order justification
<Why this target: (1) the skill in play, (2) an existing umbrella,
(3) a support file under an umbrella, (4) a new class-level skill.
Name the earlier options and why each did not fit. For a create, the
name is class-level: no dates, error strings, codenames, or numbers.>

## Change summary
<What the diff does, in plain lines: +N/−M in <file>, the rule or step
added/changed, and the effect on the skill's behavior.>

## Description / routing check
<Required when the diff touches a frontmatter `name` or `description`,
and for every third-party install (Pattern 4); otherwise "n/a".
Staged here, before approval — never written after the apply.
- Labeled prompts (2–3), verbatim: "<prompt>" → <skill expected to fire>
- Near-neighbors: <the installed skills most likely to fire instead>,
  with one prompt each that should go to them and not to this skill
- Hygiene, checked by hand: values with colons quoted; the frontmatter
  description mirrors the catalog descriptor; title, category, and
  include_in_prompt all set (where the platform keeps a catalog)
- Check at apply: Lite — spot-check these prompts by hand; Full —
  rerun the suite (`routing-suite.md`) and score it against the last
  run. The outcome goes on the queue item's resolution, not here.
- Intake (third-party only): the pinned version; the intake record
  procedures §10 asks for — a pointer to its Module 06 vetting-log
  entry when Module 06 is installed, otherwise the record itself,
  here; the license tier and its outcome (MODULE.md, Pattern 4)>

## Risk if wrong
<The worst plausible outcome of applying, and how it is reversed
(reject a later patch, restore from version control, un-archive).>

## Routing note
<Anything from the same signal that belongs in memory instead of the
skill, and where it went — or "none".>
```

## diff.patch

A unified diff against the live skill for a patch or support-file
proposal. For a create: the complete proposed `SKILL.md` plus a list
of every file the create would add.

## base.json

```json
{
  "targets": ["<path to each live file the diff touches>"],
  "sha256": {"<path>": "<sha256 of the live file at review time>"},
  "diff_sha256": "<sha256 of diff.patch itself>",
  "reviewer": "<in-session | nightly-sweep | platform-loop>",
  "session": "<chat or session reference + date; for a recurring scheduled-job shape, the job name + the matching run dates>"
}
```

The hashes are the read-before-write attestation: the reviewer read
exactly these bytes. At apply time the live files are re-hashed; any
mismatch aborts the apply (see MODULE.md, Pattern 2).
