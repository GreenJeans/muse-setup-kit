# Verify — medical/derm-research

## At install

- [ ] `python3 tools/battery.py` exits 0: every seeded fault fails
      on its seed with its expected code and passes on its solution.
- [ ] The module tests pass: `python3 -m unittest discover -s
      tools/tests -t tools/tests` from the module directory. No test
      touches the network.
- [ ] `python3 tools/research.py init` puts the source list in the
      learner's private research folder (outside the kit
      repository), and `python3 tools/research.py validate` exits 0
      on it.
- [ ] `python3 tools/research.py validate --check-live` reaches
      PubMed for every enabled source (a count, or a one-line
      unreachable note).
- [ ] The weekly routine exists and is **paused**; its day, time,
      and timezone match what the learner chose.
- [ ] One "run now" with the learner present: the digest exists in
      her folder, its header shows the window, sources OK / skipped,
      and the disclaimer from `templates/disclaimer.md` verbatim; the
      chat message shows the top 5 and the digest path; and
      `python3 tools/research.py audit RUN_FILE DIGEST` prints
      `audit: clean`.
- [ ] A second "run now" the same week is labelled in its header and
      lists no PMID the first digest listed.

## Deferred

- [ ] **First scheduled digest** (due: the first week after the
      learner enables the routine): it ran unattended, the audit is
      clean, and the learner reports whether the ranking matched
      what she wanted to see first.
- [ ] **Rate and window check** (due: install + 30 days): no NCBI
      rate-limit errors in the run files, and items near the window
      edges land in exactly one weekly digest.
