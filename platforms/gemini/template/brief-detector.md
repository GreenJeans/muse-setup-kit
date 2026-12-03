# Template contents — task instructions: the brief/detector pair and the audit

Three task definitions. The audit task installs with the profile;
the brief and the offset detector install together, as a pair,
only when the user adds module 02. Neither of the pair installs
alone: a brief without the detector cannot see a missed run, and
a detector without the brief has no reader.

Each definition has two parts:

- **Saved task text** — the short pointer saved on the platform.
  This is all the task holds. It is never the instruction.
- **Instruction** — the text between the markers, copied
  verbatim into the Procedures Doc's section 3 under the task's
  name. The read-back compares the Doc section with this text.

Timing is the server's. No task here is time-critical, and the
detector's cutoff is set wider than ordinary lateness.

## kit-memory-audit (with the profile)

- **Schedule:** weekly, at a time the user chooses.
- **Saved task text:** "Read the Doc <PROCEDURES DOC TITLE>,
  section 3, kit-memory-audit, and follow it."

---BEGIN INSTRUCTION---
Follow the memory-audit skill in section 4 of this Doc. Inventory
the facts saved in memory, lint them, sample them against their
sources in this Doc and the run-record Doc, and read section 5's
deferred checks for any past their due date. Post the report:
findings quoted on both sides; sampled facts marked confirmed,
contradicted, or unverifiable; overdue checks named. Propose
corrections as removal/addition pairs and apply none of them. Do
not write any secret anywhere. Append one line to the run-record
Doc: `kit-memory-audit run at <date> <time> <timezone> — <N>
findings`.
---END INSTRUCTION---

## kit-morning-brief (module 02, with the detector)

- **Schedule:** daily, at the user's brief time.
- **Saved task text:** "Read the Doc <PROCEDURES DOC TITLE>,
  section 3, kit-morning-brief, and follow it."

---BEGIN INSTRUCTION---
Read the run-record Doc and this Doc's decision queue and
deferred checks. Post a failures-first brief. First, the last
kit-offset-detector line, quoted; if there is no detector line
dated yesterday or today, say so as the first item. Then any run
whose recorded outcome was a failure, and any deferred check past
its due date. Then the open decision-queue items by number,
oldest first. Then one line on what ran cleanly. Do not decide
queue items and do not act on failures; surface them. If a Doc
or section named here cannot be read, say so rather than
reporting that section as clear. Append one line to the
run-record Doc: `kit-morning-brief run at <date> <time>
<timezone> — <N> surfaced`.
---END INSTRUCTION---

## kit-offset-detector (module 02, with the brief)

- **Schedule:** daily, later than the brief by more than the
  cutoff.
- **Cutoff:** at least 90 minutes, nominal. The plan states the
  number chosen, and the run-record header repeats it.
- **Saved task text:** "Read the Doc <PROCEDURES DOC TITLE>,
  section 3, kit-offset-detector, and follow it."

---BEGIN INSTRUCTION---
Read the run-record Doc: its header's expected-task list and
cutoff, and its lines. Judge two windows. Yesterday, in full:
every task expected yesterday, this one included, must have a
line dated yesterday. Today, up to the cutoff: a task expected
today is judged only if its nominal time is at least <CUTOFF>
minutes before now. A task with no line in a judged window is
missing; a missed run leaves no other trace, so its absence here
is the finding. Do not judge anything later than the cutoff.
Append one line to the run-record Doc: `kit-offset-detector run
at <date> <time> <timezone> — judged <yesterday's date> and today
to <cutoff time>: <N> missing (<names>)`, or `0 missing`. Post
only if something is missing, with the same line.
---END INSTRUCTION---
