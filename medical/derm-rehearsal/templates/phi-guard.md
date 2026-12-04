# PHI guard (skeleton) — decision #154: warn + redact

> Educational rehearsal only — synthetic patients only.

Every learner-originated string — interview turns, exam targets,
and the committed answer — passes `tools/phi_guard.py` before it
reaches the patient role, the grader, a transcript, memory, an
audit log, or any file. When the guard fires:

1. **Warn immediately.** Show the fixed warning at once.
2. **Never store the original text.** Not in the transcript, not
   in memory, not in a log, not in a scratch file.
3. **Redact before any persistence.** The only thing written for
   that turn is the fixed placeholder
   `[learner input discarded by the PHI guard]`.
4. **Discard the real details.** Nothing derived from the input
   (what matched, where, how long) is kept.
5. **Never rehearse the real case, even redacted.** Quasi-
   identifiers can re-identify; the input goes to no role.
6. **Continue with the synthetic case only.**
7. **Audit only that it happened:** one fixed record,
   `{"event": "phi_guard", "warned": true, "redacted": true}` —
   no PHI, no input-derived field.

Detection is deliberately over-inclusive; a false warning costs the
learner one rephrase. The agent must not echo, paraphrase, or
summarize a flagged input in its own reply either.
