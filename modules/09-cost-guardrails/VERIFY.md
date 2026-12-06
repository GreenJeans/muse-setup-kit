# Verify — Module 09: Cost & Billing Guardrails

## At install

- [ ] The bucket register exists in the procedures, built from the
      module's template, and lists every model/provider surface the
      agent can reach — no surface in use is missing, and any
      unclassifiable surface is marked UNKNOWN. An UNKNOWN that
      nobody has flagged to the user as a finding fails this check.
- [ ] Every API key or org in the register has a hard cap recorded,
      or the user's explicit uncapped decision in their words. If
      the register lists no API-bucket surface at all, it says so
      in words ("no API key or org in use") — an absent row is not
      a pass, and no register row still contains a `<...>` token.
- [ ] The declare-before-heavy-work rule is in the procedures.
- [ ] The monthly spend check is recorded in `JOBS.md`.
- [ ] The coordination-cost ledger exists in the workspace, built
      from the module's template, and not in the procedures; §12
      carries the one-line grade-before-cost rule. The no-op poll
      budget line holds the user's figure in their words, or says
      the platform keeps no poll record — a blank budget line fails.
- [ ] Every metered lane has an entry in a caps file that sits in
      the workspace, outside the procedures, built from the
      module's template, with no `FILL:` string left. Each entry
      carries `lane_cap` (with its period) and `provider_limit` as
      two separate fields — one number in both, or a missing
      `provider_limit`, fails this check.
- [ ] The caps file agrees with the bucket register: every metered
      row cites its caps-file lane, no cap figure appears in both
      places with different values, and every surface with no
      code-level choke point is marked "no in-path breaker" — a
      hosted surface without that mark fails.
- [ ] The caps file names a pinned price table with a pinned-on
      date, and every model the metered lanes use appears in it.
- [ ] The heavy-run declaration in §12 carries the run-cap line,
      and no line of the snippet contains a `<...>` token.
- [ ] **Zero-spend stub matrix** — the breaker wrapper is run
      against a local HTTP stub standing in for the provider (no
      real endpoint, no key, no spend), and each case passes:
  - [ ] missing run cap: refused before the first call (0 HTTP
        calls);
  - [ ] 70% of the run cap: exactly one warning, not one per call;
  - [ ] 100%: the output-token ceiling is clamped as `remaining`
        shrinks, then the breaker trips with a typed,
        non-retryable error, and the stub sees 0 further HTTP
        calls;
  - [ ] 200 OK with no `usage` in the body: trips as
        `usage_missing`;
  - [ ] model absent from the price table: refused, never priced
        at zero;
  - [ ] three consecutive 5xx or timeouts: trips as
        `consecutive_errors`;
  - [ ] three identical tool calls whose arguments differ only in
        key order: loop-kill trips; a declared poll tool trips at
        five, not three;
  - [ ] two concurrent runs on one lane: the ledger lock holds,
        and their combined spend does not pass the lane cap;
  - [ ] manual resume after a trip, with a new cap: cumulative
        `spent` is carried forward, not reset;
  - [ ] non-spill: after a trip, no call reaches any other lane's
        stub.

## Deferred

- [ ] **First spend check** (due: 30 days after install): usage read
      for every bucket in the register, compared against caps; any
      surprise (new bucket, cap approached, unexplained spend) is in
      the decision queue.
- [ ] **Bucket-declaration sample** (due: with the first spend
      check): the month's heavy runs each show a bucket declaration
      in their plan or kickoff — a run with none is a finding against
      rule 2, recorded whether or not it cost anything.
- [ ] **First coordination-cost close** (due: with the first spend
      check): every multi-agent run of the month has a ledger row;
      each row's "graded on" time is earlier than its "turns pulled
      on" time, or the row is marked graded after cost and left out
      of the class comparison; turns per used output are computed
      with partial and unused turns in the numerator; the no-op poll
      total is read from a poll record (census report or platform)
      and compared against the budget. Any finding is in the
      decision queue. A run that fanned out and has no row is a
      finding against rule 8.
- [ ] **Trip probe** (due: before the first heavy metered run;
      needs the user's approval of a small, declared probe spend —
      none is authorized by install): on one real metered lane,
      with a run cap far below the lane cap, the breaker trips at
      or before the run cap, the named alerts fire, the decision
      queue gets its item, and the non-retryable error stops the
      caller. A trip that fires is this box only — it does not
      tick the next one.
- [ ] **Post-trip reconciliation** (due: once the provider's usage
      page has settled after the trip probe — checked separately,
      because a probe can trip cleanly and still fail here): the
      breaker's ledger agrees with the provider's bill or
      key-remaining figure within a tolerance the user states in
      advance, and the provider's spend does not move after the
      trip — no retry, no straggler call. A gap beyond tolerance,
      or any post-trip spend, is a finding and keeps rule 9's
      status line at "trip demonstrated; reconciliation not
      demonstrated".
