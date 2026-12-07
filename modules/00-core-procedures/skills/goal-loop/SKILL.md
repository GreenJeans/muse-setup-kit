---
name: goal-loop
description: Draft a goal contract for a persistent agent loop (/goal or "Ralph" loop) and set it up, monitor it and recover it when it drifts. Use when the user asks to write a /goal prompt, set up an autonomous run with a verifiable stop condition, or troubleshoot a goal loop that won't start, stop or resume.
disable-model-invocation: true
license: MIT (adapted from davidondrej/skills, commit 0199ba9; see notice at the end)
---


# Goal loop


## What a goal loop is


A goal makes an agent persist through plan, act, test, review, iterate. If a
turn ends before the goal is met, it continues instead of waiting for input.
The loop ends at its stop condition, a user pause, or the budget limit.


Before giving runtime instructions, check goal support in the installed agent
and interface (its help, exposed tools, or current official docs). Verify
feature flags, authentication and limits; do not carry one agent's
requirements over to another. Lifecycle states, budgets and pause/resume
differ by runtime.


A goal enforces a contract through verification. It is not a budget command,
a safety boundary, "run forever", or a replacement for planning.


## When to use it


Use for repeated autonomous work with a verifiable stop condition: passing
tests, a coverage target, an eval score at or above a threshold, a green
build. For code work, get a working build and relevant checks in place first.


Fits: migrations, coverage lifts, TDD feature builds, refactors with contract
tests, prompt or eval optimisation, deploy retry loops, bug-repro-then-fix.


Bad fits: exploratory work, vague "improve this", anything without a "done"
definition, production credentials, destructive operations on shared infra.


## The contract (every goal needs this)


1. **Objective:** one sentence, one concrete outcome.
2. **Constraints:** what must not change (public API, files, libraries,
   conventions).
3. **Validation command:** the exact command that proves progress.
4. **Stop condition:** verifiable. "Stop when X passes", or "when further
   changes need human or product input".


Also give what to read first, checkpoints, and a short progress log.


### Default stop condition


If the user gives no stop condition, do not launch an open-ended run. Add
this default to the contract and tell the user you added it:


- Stop after **10 rounds** (a round is one plan, act, validate cycle), OR
- after **60 minutes** of wall-clock time,
- whichever comes first, OR when further changes need human or product input.


At the default stop, report: rounds used, time used, last validation result,
and what is left. The user can raise the caps explicitly; never raise them
yourself.


## Writing a goal (the core deliverable)


When asked for a goal prompt, return only the contract body as a Markdown
block, one item per line. Do not prefix it with the goal command; the user
adds that in the composer.


    **Objective:** <one-sentence objective>
    **Read first:** <files, PLAN.md, issue>
    **Constraints:** <what not to change, libraries, conventions>
    **Validate:** <checks during work, and the final acceptance command>
    **Checkpoints:** work in checkpoints; log progress briefly
    **Stop when:** <verifiable condition>, OR when further changes require human/product input (default if none given: 10 rounds or 60 minutes, whichever first)


### Example (migration)


    **Objective:** Migrate this project from Pydantic v1 to v2.
    **Read first:** pyproject.toml, src/, tests/
    **Constraints:** no public API changes; keep imports backwards-compatible via shims if needed; no new dependencies
    **Validate:** run relevant tests during the migration; run `pytest -q` before declaring done
    **Checkpoints:** work in checkpoints; log progress briefly
    **Stop when:** full suite passes with zero deprecation warnings, OR when a change requires architecture decisions


### Example (coverage lift)


    **Objective:** Raise coverage in src/auth/ from ~38% to at least 75%.
    **Read first:** src/auth/, tests/auth/, AGENTS.md
    **Constraints:** no new deps; mirror existing test style; do not modify production code unless strictly required for testability
    **Validate:** `pytest --cov=src/auth --cov-report=term-missing`
    **Checkpoints:** work in checkpoints; log the coverage delta at each one
    **Stop when:** coverage is at least 75% AND all tests pass, OR when uncovered code needs design changes


### Writing rules


- One objective, one stop condition. Not a backlog.
- Update docs when behaviour, setup or usage needs explaining, or the task
  requires it.
- Match checks to the change and to the final acceptance criteria; do not
  require the full suite after every edit.
- Never instruct the agent to create new ADRs. ADRs need the user's explicit
  approval, so a goal prompt must not pre-approve or encourage them.
- Forbid reward hacking: "Do not delete, skip, weaken, or narrow tests to make
  the goal pass."
- Respect the runtime's length limit. Put longer detail in PLAN.md or
  GOAL_BRIEF.md and link it.
- Use exact paths, commands and issue numbers.
- Forbid scope creep explicitly: "Do not refactor unrelated code. Do not add
  dependencies."
- Say when to pause: "If <condition>, pause and ask before proceeding."


### Draft with another agent


Give a second session read access to the codebase. Ask it to inspect the
code, surface assumptions, constraints and edge cases, and produce the
contract. Paste that contract into the goal agent.


### Self-goal setting


Use a goal-creation tool only when the user explicitly asks to set a goal.
They can give high-level intent ("inspect this repo, then write yourself a
goal with a verifiable stop condition and pursue it"). Supply files to read,
constraints and the validation command. If intent is underspecified, ask
before setting the goal.


## Launching and controlling a goal


1. Identify the agent, version, interface and intended working directory or
   session.
2. Check its supported goal commands or tools and any setup or
   authentication requirements.
3. Start the goal through that runtime's supported interface with the agreed
   contract.
4. Verify it is active, and know how to inspect, pause or stop, and resume it.


Before resuming across sessions, verify where the runtime stores goal state
and which session must be reopened. Do not assume server-side persistence,
automatic pause on user input, replacement semantics, or resumption after a
budget refresh.


## When a goal drifts


- **Minor drift:** send a correction and check the agent takes it in.
- **Loose objective:** pause or stop through the runtime's control, inspect
  status, tighten the objective, then resume.
- **Bad mess:** stop the goal, review the diff, and undo only the changes that
  belong to that run. Preserve the user's and other agents' work; never use a
  blanket reset or stash. Rewrite the goal before restarting.


Correct or stop drift promptly.


## Operational tips


- Inspect status periodically with the runtime's supported command or tool.
  Every monitoring check includes a one-line update to the user: what the
  agent is doing and whether it is on track.
- Always review the diff before merging.
- Keep approvals and sandboxing tight; the default permissions are correct.
- Start with a small task to learn how the runtime stops before an overnight
  run. An overnight run needs a machine that stays awake.
- Put recurring policy in AGENTS.md so every goal inherits it: adversarial
  self-review before declaring done, an extra QA pass even when tests pass,
  and the standard validation command.


## Troubleshooting


- **Missing goal command:** check support and setup for the installed agent
  and interface before suggesting updates or configuration changes.
- **Will not start or continue:** read the actual error, goal status,
  authentication and limits, and use that runtime's documented recovery.
- **No saved goal:** verify the session and persistence behaviour before
  creating a replacement.


---


Adapted from davidondrej/skills (skills/goal-loop/SKILL.md, commit 0199ba9).


MIT License. Copyright (c) 2026 David Ondrej.


Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:


The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.


THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

