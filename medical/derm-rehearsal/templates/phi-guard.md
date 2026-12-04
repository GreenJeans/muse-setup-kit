# PHI guard (skeleton) — decision #154: warn + redact

> Educational rehearsal only — synthetic patients only.

Scope: what this kit writes and forwards. Every learner-originated
string — interview turns, exam targets, and the committed answer —
passes `tools/phi_guard.py` before the kit hands it to the patient
role or the grader, or writes it to a kit transcript, memory, an
audit log, or any file. The guard cannot reach the platform itself:
on a chat platform the learner's message is already in the chat's
history and the model's context before the guard runs. The guard
keeps it out of everything the kit writes; it cannot erase it from
the platform's history. When the guard fires:

1. **Warn immediately.** Show the fixed warning at once. It says:
   "Nothing from it is saved by this rehearsal or used. Your message
   may still be in this chat's history. Delete it there, or start a
   new chat."
2. **Never store the original text.** Not in the kit transcript,
   not in memory, not in a log, not in a scratch file.
3. **Redact before any kit persistence.** The only thing the kit
   writes for that turn is the fixed placeholder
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
