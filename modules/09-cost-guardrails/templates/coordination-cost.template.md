# Coordination-cost ledger (template — module 09, rule 8)

Copy this file into the workspace (not the procedures) and keep
one ledger (a running log) per month. One row per multi-agent run (a job split across several AI agents): anything that
fans out to more than one agent, or runs a coordinator (an agent that directs others) over
workers. Prompts are in parentheses so a copied row has no
angle-bracket tokens for module 00's placeholder check (the kit's scan for unfilled blanks) to trip on.

**Order matters.** Fill the grade half of a row and date it
*before* you pull the turn count (the number of AI responses the run used). If you saw the cost first, tick
"graded after cost": the row still counts in the totals and is
left out of the class comparison.

- **Month:** (YYYY-MM)
- **No-op poll budget:** (no-op polls, checks that find nothing to do, per day the user accepts,
 in their words — or "no poll record on this platform", which
 is itself the finding)

## Runs — grade half (fill first)

| run id | class | outputs | used | partial | unused | what the used outputs changed | graded on |
|---|---|---|---|---|---|---|---|
| (short id) | verification / implementation / deliberation / mixed | (count) | (count) | (count) | (count) | (decision, merge, or adoption, one line) | (YYYY-MM-DD HH:MM) |

Class: **verification** = independent review, blind dual arms (two reviewers working separately, unseen by each other),
adversarial check. **implementation** = building a design that is
already settled. **deliberation** = deciding what to build.
**mixed** = a run with phases of more than one class: split the
turn count by phase in the cost half if the record allows it, and
note it if it doesn't.

## Runs — cost half (fill after the grade is dated)

| run id | turns pulled on | total turns | coordinator turns | retry / failed-run turns | turns per used output | graded after cost? |
|---|---|---|---|---|---|---|
| (same id) | (YYYY-MM-DD HH:MM — later than "graded on") | (all turns of the run) | (hand-offs and coordination messages) | (retries and failed runs) | (total ÷ used; "no used output" if used = 0) | yes / no |

Every turn of the run is in "total turns", coordinator and failed
turns included. Turns on partial and unused outputs stay in the
numerator. Where a metered lane (pay-per-use AI access) also logs a cost line (rule 7),
the money figure may be copied alongside from that log — never
estimated.

## No-op polls (one line per hook over a tenth of the budget)

| hook | polls per day | wakes per day | no-op polls per day | source |
|---|---|---|---|---|
| (hook id) | (count) | (count) | (polls − wakes) | (census report date, or the platform's poll record) |

**Total no-op polls per day:** (sum) against budget (budget) —
over budget: decision-queue item (an entry in the list of choices waiting on the user) listing the hooks (scheduled checks that can wake an agent) above, most
no-ops first, each with its options (slow the cadence (how often it runs), switch to
an event trigger, retire).

## Month close (with the spend check)

| class | runs | used outputs | total turns | turns per used output | last month | rows left out (graded after cost) |
|---|---|---|---|---|---|---|
| verification |  |  |  |  |  |  |
| implementation |  |  |  |  |  |  |
| deliberation |  |  |  |  |  |  |
| mixed |  |  |  |  |  |  |

Findings for the decision queue — write "none" if none:
- (a class whose turns per used output rose against last month)
- (implementation runs that carried deliberation overhead)
- (runs with no used output at all)
- (no-op polls over budget)
- (rows graded after cost — how many, and why the order slipped)
