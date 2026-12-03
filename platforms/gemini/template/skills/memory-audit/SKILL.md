---
name: memory-audit
description: Use this when the user asks for a memory check, or on the weekly audit task — lint and fidelity over the facts in the platform's saved memory, corrections proposed as removal/addition pairs.
---

# Memory audit

The audit half of the kit's memory module, in skill form. The
platform's saved memory holds facts under a schema the platform
owns, so audit is all there is.

1. **Inventory.** List every fact saved in memory, with its date
   where the platform shows one. Flag any fact that holds a
   password, key, token, code, or account number: the no-secrets
   rule makes it a finding whatever else it says. A fact recorded
   in the Procedures Doc's history as removed and still present
   here is a finding.
2. **Lint.** Check the inventory for: facts that contradict each
   other; a fact superseded by a later fact still standing as
   current beside it; facts the Procedures Doc or the run-record
   Doc contradicts. Findings are candidates, listed with both
   sides quoted. Decide nothing yourself.
3. **Fidelity.** Pick a sample of facts at random and check each
   against its source — the Procedures Doc, the run-record Doc,
   the user's own earlier words. Report each sampled fact as
   confirmed, contradicted, or unverifiable. A fact with no
   checkable source is unverifiable; say so, do not pass over it.
4. **Corrections.** For every finding the user approves, ask for
   the old fact's removal and add the corrected fact, and show
   the pair verbatim in the report. The addition is read back.
   The removal cannot be verified from inside the platform:
   report it as requested, not verified — never as deleted — and
   append it, dated, to the Procedures Doc's history so the next
   inventory can check it.
