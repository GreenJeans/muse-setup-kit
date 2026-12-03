# Template contents — the run-record Doc

The run-record is a second Google Doc in the user's own Drive,
shared with no one. Every task appends one line per run below the
header, whether or not it posts anything. It is the history and
the evidence: a task that does not fire leaves nothing on the
platform, so the line, or its absence, is the only trace there
is. The agent's own account of what its tasks did is not
evidence; this Doc is.

---BEGIN DOC---
# Run-record — <AGENT NAME> — created <DATE>

Kit commit: <FULL KIT COMMIT HASH>
Expected tasks: <one line per task: name, nominal time and
timezone, cadence>
Detector cutoff: <MINUTES, at least 90> minutes, nominal.
---END DOC---

Appended lines take one form only:

`<task name> run at <date> <time> <timezone> — <one-line outcome>`

The detector line names what it judged:

`kit-offset-detector run at <date> <time> <timezone> — judged
<yesterday's date> and today to <cutoff time>: <N> missing
(<names>) | 0 missing`

Nothing is ever edited or removed in this Doc. A line written in
error gets a correcting line below it.
