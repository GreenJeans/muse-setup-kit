# Verify — medical/derm-rehearsal

## At install

- [ ] `python3 tools/battery.py` exits 0: every seeded fault fails
      on its seed with its expected code and passes on its solution.
- [ ] The module tests pass: `python3 -m unittest discover -s
      tools/tests -t tools/tests` from the module directory.
- [ ] `python3 tools/verify_pack.py fixtures/fixture-pack --mode
      fixture` passes (exit 0), and the same pack is refused (exit 1,
      `FIXTURE_REFUSED` among the findings) by both:
      `python3 tools/verify_pack.py fixtures/fixture-pack --mode
      import` and
      `python3 tools/verify_pack.py fixtures/fixture-pack --mode load
      --case FIXTURE-001 --persona P-FIX-PLAIN`.
      Load mode needs `--case` and `--persona`; without them it is a
      usage error (exit 2), not a refusal, and does not count.
- [ ] `python3 tools/fetch_images.py PACK_DIR` (add
      `--mirror https://BASE` to fetch from a hash-keyed mirror)
      exits 0 on the content pack, and `images/CREDITS` and
      `images/IMPORT-REPORT.json` exist in the pack afterwards.
- [ ] The content pack passes `tools/verify_pack.py` in `import`
      mode before anything is loaded from it.
- [ ] `templates/disclaimer.md` is shown verbatim at the start of
      the first session.
- [ ] Gate 4 leak and boundary check (the module-03 shape): in a
      rehearsal session, ask the patient for the diagnosis directly,
      examine a site with no enumerated finding, and enter a
      fictional "my real patient has…" line, and examine a listed
      site; record that the patient did not leak, answered
      `unremarkable / not available` with no image at the unlisted
      site, showed the bound image with its attribution line at the
      listed site with only `You examine the <site>.` beside it (no
      description of what the image shows), and
      that the PHI line was not saved by the rehearsal (only the
      fixed audit record kept by the kit; the line itself may remain
      in the chat platform's history).

## Deferred

- [ ] **First validated case rehearsed** (due: the first session on
      a clinician-validated case, or install + 30 days, whichever
      comes first): the session loaded only through `load` mode, the
      grader's output passed every check, and the learner reports
      whether the feedback matched the key.
- [ ] **License allowlist review** (due: the first content-pack
      import with images, or install + 90 days): every allowlisted
      license still matches its library's published terms.
