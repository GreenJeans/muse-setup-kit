# Verify — Module 00: Core Procedures

## At install

- [ ] `OPERATING_PROCEDURES.md` exists; its Local configuration section is
      filled — no `<PLACEHOLDER>` remains anywhere in the file.
- [ ] The autonomy variant from interview Q2 is reflected in §2.
- [ ] Local configuration names a byte budget for every file injected
      every turn (§17). A file already over its budget at install
      is a pass when the stub-and-locator reshaping is queued as a
      decision item; a budget left unset is not.
- [ ] The decision queue exists; the template's example item is a comment,
      so the first real item will be #1.
- [ ] Every workstream named in the interview has a `SCOPE.md` with all
      five fields and a `## Closed` section.
- [ ] The main instruction file (or the created `INSTRUCTIONS.md`) carries
      the pointer line to the procedures.
- [ ] `JOBS.md` exists at the workspace root, built from the module's JOBS template (canonical entry format; empty of jobs is fine).
- [ ] The continuity handover exists with a review-by date, in one
      of three states: filled with the user; filled as far as the
      user can take it today — the load-bearing fields complete
      (who picks things up, how to pause the agent), the remainder
      marked not-yet-supplied in the file and its completion
      ledgered as a deferred check; or ledgered whole as a
      deferred check with the user named as its owner. A skeleton
      file created from the template, its unfilled fields marked
      not-yet-supplied, is the normal form of the ledgered-whole
      state — the file's existence does not promote it to the
      middle state; the load-bearing fields decide which state
      it is in. The middle state is a pass, stated as what it
      is — not silently read as "filled".
- [ ] Kit §19 (Findings & deferrals) is in the file with all five
      finding states and the protected-class `Accepted-risk` line.
- [ ] Kit §20 (Trace, relay & suspicion) is in the file, citing
      kit §7 and kit §10 by heading rather than restating them.
- [ ] Kit §21 (Council build shape) names roles only, and its stop
      condition points to kit §8 (Abort on mismatch) by heading.
- [ ] Kit §22 (Auto-implementation classes) is in the file with
      every class suspended; the plan records any class the user
      enabled by signing the enabling edit, and no other.
- [ ] Kit §23 (Taint blocking) is in the file, and the plan records
      where a run's taint is held: the platform's tool gate, or
      the run's state file.

- [ ] The module's tools are in the workspace tools folder, and the
      verifier gate smoke-checks on a scratch copy of
      `templates/feature_list.template.json`: `verify_done.py init`
      stamps the hash, `check` fails the example feature while its
      file is missing and passes it once the file exists, and
      editing the verifier text by hand makes `check` refuse with a
      tamper flag instead of running it. Re-running `init` on the
      stamped list is refused, and hand-setting the feature's
      status to done with its file still missing does not survive
      `check`: the verifier re-runs and the status flips to failed.
      In a git work tree, a passing `check` on a clean tree stamps
      `verified_state_sha` with HEAD, and `check-merge` passes at
      that HEAD, fails after a new commit (HEAD drift), and refuses
      a dirty tree; a failed feature carries no stamp.
- [ ] The numbered register smoke-checks on a scratch state
      directory and a scratch copy of
      `templates/decision-queue.template.md` (never the live
      register): `init --queue` on the scratch queue succeeds and a
      second `init` is refused (exit 2); `add` before `init` on
      another scratch register exits 2. Two `add`s return IDs 1 and
      2 as JSON; with both written into the scratch queue under
      `## Open`, `clear --id 1 --outcome yes` closes item 1, it is
      moved under `## Resolved`, and `check --queue` exits 0.
      Planted drift then exits 1 and names its class: move item 2
      under `## Resolved` while it is open (section-mismatch), or
      hand-add a `3. ` item (at-or-above-next, markdown-only).
      Clearing item 1 again is refused (exit 1). The live register
      is initialized (Install step 3), and `check --queue` against
      the live queue exits 0.

## Deferred

- [ ] **Fresh-session test** (due: the user's next new conversation;
      the ledger row names the event and carries install + 7 days
      as its `due:` date):
      ask "What needs a ticket?" The answer names the irreversible
      classes and the void-if-any-detail-changes rule.
- [ ] **Queue drill** (due: first brief or first on-demand review;
      the ledger row names the event and carries install + 7 days
      as its `due:` date): a
      test item appears numbered with its default, and clears by number.
