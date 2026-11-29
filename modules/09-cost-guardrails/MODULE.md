# Module 09 — Cost & Billing Guardrails

**Reads:** your model/provider usage and billing pages (with you
present), the bucket register, run logs' turn counts and the
platform's poll records. **Writes:** a bucket register in the
procedures; a coordination-cost ledger in the workspace;
decision-queue items when a cap or a poll budget is approached.
**Network:** your providers' billing pages only, with you present.
**Jobs:** one monthly spend check, which also closes the month's
coordination-cost ledger (rides the brief if installed).
**Data classes:** financial. **Action classes:** none.

## Purpose

Agent work can draw on several billing buckets that look identical
from the chat window: a subscription's included usage, an API key
billing per token, a third-party router with its own balance, a
per-seat tool. The surfaces do not tell you which bucket a run hits.
The user finds out from the bill.

The failure this module exists for is specific and common: a premium
model offered inside a subscription product turns out to draw on an
API organization instead. The user runs it hard, believing the work
is covered; the API meter runs until a spend limit stops it — and
because the limit stops it mid-task, the in-progress work is lost
too. Nobody acted in bad faith. The bucket was simply never checked.

## The rules

1. **Keep a bucket register.** A small table, maintained in the
   procedures, listing every model/provider surface the agent can
   use: which bucket it draws on (subscription / which API key or
   org / which router), the hard cap in place, and where usage is
   checked. When a connection or key changes, the register changes in
   the same edit.
2. **Declare the bucket before heavy work.** Before a long or
   expensive run — batch jobs, multi-agent swarms, premium models,
   bulk API work — the agent states, in the plan or the kickoff
   message, which bucket it draws on and the expected order of
   magnitude. If the agent cannot tell which bucket a surface draws
   on, that is a stop condition: it asks, or checks the provider's
   usage page, before the run — never after.
3. **Offers and trials are buckets too.** A model, feature, or
   "included" window offered inside a product may still bill to an
   API org or a separate balance. Verify from the provider's usage or
   billing page — not from the offer surface — before sustained use.
4. **Caps before convenience.** Every API key or org the agent can
   spend from gets a hard spend cap when it is created, set by the
   user, recorded in the register. A cap that stops a run mid-task is
   the system working, not a malfunction to route around; raising a
   cap is the user's call, made deliberately, never mid-incident.
5. **Separate keys per surface where the provider allows.** A shared
   key makes a burn unattributable — nobody can say which agent,
   project, or experiment spent it. One key per surface or agent
   keeps the register honest.
6. **Monthly spend check.** Once a month, read each bucket's usage
   (billing pages are read with the user present), compare against
   the register and the caps, and put surprises — a new bucket, a cap
   approached, spend with no matching work — in the decision queue.
   The check rides the morning brief's monthly pass if one is
   installed; without scheduling it is a manual chore with a named
   owner. Its sibling is the usage audit (module 05) — jobs ranked
   by load, no figures invented; money here, load there.
7. **Metered lanes log one cost line per run.** A dispatch lane
   that bills per use (an API lane, a router lane) appends a
   single line to its run log for every run: the model, tokens in
   and out, and the cost the provider reports for that run. Never
   an estimate, and never a figure reconstructed afterward from
   memory. A subscription lane exposes no per-run metering and
   logs nothing; a missing line is honest, an invented one is a
   false record. The monthly spend check (rule 6) reads the run
   logs, so its comparisons rest on recorded runs rather than
   recall. This is the small form of 2026 production practice:
   cost derived per run and aggregated per agent, because a
   single retry-looping lane can spend heavily before a human
   notices, and per-attempt totals hide it — what a deployment
   can act on is cost per successful outcome, which only
   per-run records can produce.
8. **Coordination is priced in turns per used output.** Multi-
   agent work — a review panel, parallel arms, a coordinator
   with workers — costs turns whether or not anyone bills for
   them, so turns are the unit, and they are countable on a
   subscription lane that logs no money. Each run that fans
   out gets one row in the coordination-cost ledger
   (`templates/coordination-cost.template.md`), and the month's
   rows close with the spend check (rule 6). Five parts:
   - **Count what was used, not what was produced.** An output
     is used when it was acted on — adopted, merged, or it
     changed a decision; partial when only part of it was;
     unused otherwise. The figure is total turns divided by
     *used* outputs. Turns spent on partial and unused outputs
     stay in the numerator, which is the point: waste is
     priced into what survived.
   - **Every turn counts.** Coordinator messages, hand-offs,
     retries, and failed runs are turns of the run, not
     overhead to leave out. On one measured setup, coordinator
     traffic was over half of all turns, and partially used
     outputs cost about 1.7 times what used ones did — the
     extra was machinery failing, not work being done.
   - **Grade before cost.** The value grade (used / partial /
     unused, and what the output changed) is written and dated
     before the turn count is pulled. Seeing the price first
     bends the grade — an expensive output gets graded up to
     justify it, a cheap one gets waved through. A row whose
     grade was written after its cost was seen is marked
     *graded after cost* and left out of the class comparison;
     it still counts in the totals.
   - **Class decides whether the turns were earned.** Each row
     names its class. Verification-class work — independent
     review, blind dual arms, an adversarial check — earns its
     turns: independence is the product, and it can't be had
     cheaper. Implementation-class work — building a design
     that is already settled — usually doesn't earn
     deliberation overhead: a multi-agent discussion before
     building a settled thing adds turns the build would not
     have missed. When a class's turns per used output climb
     month over month, or implementation runs carry
     deliberation, that goes in the decision queue as a
     finding, not as an automatic cap.
   - **No-op polls are cost too.** A hook or watch that polls
     and finds nothing spends a turn, a token, or a slot each
     time. The ledger carries one budget line: no-op polls per
     day, against a budget the user sets. No-op polls are polls
     minus wakes, read from the platform's poll record — the
     silent-failure census (module 14) counts both per hook
     when installed, and the ledger reads its figures rather
     than recounting. Over budget, the decision queue gets the
     hooks responsible, ranked by no-op count, with the
     choices: slow the cadence, switch to an event trigger, or
     retire the hook. Where the platform keeps no poll record,
     the line says so, and that gap is the finding.

**Billing data is a financial record (procedures §13).** Usage
figures live in the register and on the providers' pages; a spend
check quotes figures from the source read in that run, and no
billing detail is copied onto shared surfaces or into compiled
memory beyond an existence pointer.

## Install

1. Build the bucket register with the user, from
   `templates/bucket-register.template.md`: every surface the agent
   can currently reach (the subscription itself, each API key/org,
   each router or gateway), its bucket, its cap, its usage page.
   Surfaces nobody can classify are listed as UNKNOWN — an unknown
   bucket is a finding, not a footnote.
2. For each API key or org without a hard cap, set one now (the user
   sets the amount) or record the user's explicit decision to run
   uncapped, in their words, in the register.
3. Add the declare-before-heavy-work rule (rule 2) and the register
   to the operating procedures, as §12, inserted at the procedures
   template's `<!-- ext:billing-buckets -->` anchor (module 00's
   extension-point registry names this module as the anchor's
   owner), replacing the reserved §12 stub the template ships at
   that anchor.
4. Record the monthly spend check in `JOBS.md` as its own bullet,
   marked "(rides morning-brief)" when the brief carries it (the
   brief template's monthly step has the gated spend-check line), or
   as a scheduled job or manual chore per the manifest's degraded
   mode. Detector silence reads cadences from `JOBS.md`, so the
   riding shape must be stated, not implied.
5. Start the coordination-cost ledger (rule 8) in the workspace,
   from `templates/coordination-cost.template.md`, and add one
   line to the procedures' §12: "Multi-agent runs get a
   coordination-cost row: grade before cost (module 09 rule 8)."
   The ledger itself stays out of the procedures — it grows
   every month, and the procedures are read every turn. Ask the
   user for the no-op poll budget and record it in the ledger
   in their words; if the platform keeps no poll record, write
   that in the budget line now. The spend check's `JOBS.md`
   bullet (step 4) names the ledger close as part of the same
   job, not as a second job.

## Verify

See `VERIFY.md` in this module's folder for the checks, split into
at-install and deferred.
