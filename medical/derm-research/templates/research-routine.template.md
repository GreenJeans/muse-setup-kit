# Routine — Research digest (weekly)

<!-- Template from the Muse Setup Kit (field module
medical/derm-research). Create the routine PAUSED, like every kit
routine: enabling it is the learner's act, never the installer's.
Fill <DAY>, <TIME>, <TIMEZONE>, and <FOLDER>; `research.py routine
--day <DAY> --time <TIME> --tz <TIMEZONE>` prints the same spec as
JSON. Record it in JOBS.md with the same cadence. -->

> Educational briefing only — not medical advice, not clinical
> decision support. Public sources only; no patient data.

Run weekly on <DAY> at <TIME> (<TIMEZONE>). State at creation:
**paused**. "Run now" runs this same routine once, with
`--trigger manual`.

Each run, in the learner's private research folder <FOLDER>:

1. `python3 tools/research.py --dir <FOLDER> fetch [--trigger manual]`
   — prints the run file path. Refused with
   `DIGEST_ALL_SOURCES_FAILED` when every source failed: stop, tell
   the learner in one line, write nothing else.
2. `python3 tools/research.py --dir <FOLDER> why-inputs RUN_FILE` —
   your whole input for the lines. Write them under
   `templates/why-it-matters-prompt.md` to a JSON file in <FOLDER>.
3. `python3 tools/research.py --dir <FOLDER> render RUN_FILE --why
   LINES_FILE` — writes the digest and its sidecar, then the
   seen-PMIDs ledger, and prints the chat message.
4. Send the learner that chat message (top 5 + the digest path),
   unchanged.

Rules:

- The window is always the 7 days before the run, in the learner's
  timezone. A missed week stays missed — no catch-up.
- Away: pause the routine. On resume, the next run covers only its
  own trailing 7 days.
- A run in a week that already has a digest is labelled in the new
  digest's header and skips every PMID an earlier digest listed.
- Save: when the learner asks to save an item, `python3
  tools/research.py --dir <FOLDER> save PMID [--note "…"]`. There is
  no dismiss: nothing is hidden, only ordered.
- No run record for two cadences in a row while the routine is
  enabled means the routine itself is the failure (procedures §4).
