# Verify — Module 14: Silent-Failure Census

## At install

- [ ] The first census exists: one filled census table
      (`templates/census-table.md`) covering every user job
      (enabled and disabled), every hook, and every refreshed
      surface, each row carrying a verdict and an evidence
      line that names what was checked — run record, poll
      count, named reader — not a summary of a summary.
      System jobs are counted as out of scope, not silently
      dropped.
- [ ] The method was pre-registered: the census report names
      its window, dead test, and sample definition, recorded
      before the data pull, with any deviation from the
      registration stated in the report.
- [ ] The counts reconcile: alive + alive-pending + dead +
      unread-output + unverifiable equals the number
      enumerated, for jobs, hooks, and surfaces separately
      and in total. A census that does not add up is redone,
      not explained.
- [ ] Every dead and unread-output item has a disposition:
      remove (as its own approved decision), keep as
      forensic-only with a review date, or pending
      adjudication with the question stated. No item is left
      classified-but-undecided without a named next step.
- [ ] Duplication pairs among survivors are listed, each
      with the guarded copy named and a keep/fold
      recommendation; any state file with two writers is
      flagged.
- [ ] The pair audit ran on every surviving pair that serves
      one surface: each state file lists its actual writers
      from write evidence; every both-writing pair and
      duplicate trigger is either matched to an exception its
      contract records (side, file, field) or listed as a
      finding with a fix proposal. The rule checked is module
      00's (procedures §16); the census report cites it rather
      than restating it.
- [ ] The weigh-in ran: every file injected into every turn
      has a row with its size, its recorded budget, and its
      size at the previous census (or "first census"). Each
      over-budget file and each file with no recorded budget
      is a finding, against module 00's rule (procedures §17;
      module 01 for memory files).
- [ ] Every removal executed from the disposition list is
      verified absent: the job or hook no longer appears in
      the platform's list at all — not merely disabled — and
      the verification is recorded with its date. N/A if none
      executed yet.
- [ ] The recurring census is scheduled at the cadence the
      first run justified (monthly default), or the decision
      to run it on demand is recorded where the next census
      will find it.

## Deferred

- [ ] **Second census** (due: one cadence after the first):
      verdict changes since the first census are listed and
      explained — a job that died between censuses, a pair
      that formed, a forensic-only keep whose review date
      arrived and was re-decided rather than inherited.
- [ ] **First removal wave** (due: the first census after
      removals): every removed item is still absent, and no
      survivor's output broke because a removed item was
      secretly its reader or its writer. If one did, the
      pairing step missed a dependency — record it in the
      census report and widen the pairing evidence next time.
- [ ] **Detector silence spot-check** (due: the first
      silent-by-design watch that has never fired): its query
      is re-run by hand and compared against its known set;
      the census records whether the silence was correct.
      A watch whose silence cannot be checked stays
      unverifiable, with the reason named.
- [ ] **Second weigh-in** (due: the second census): growth
      since the first weigh-in is recorded per injected file;
      a file that was trimmed or reshaped since is checked for
      regrowth, and any file that crossed its budget between
      censuses has its reshaping proposed, not deferred.
