"""phi_guard.py — the real-patient guard (decision #154, exactly).

Every learner-originated string passes through guard() before it
reaches the patient role, the grader, a transcript, an audit log,
memory, or any file. When the guard fires:

  1. warn immediately — the returned decision carries WARNING, shown
     to the learner at once;
  2. never store the original text — the decision object does not
     hold it; the caller drops its own reference;
  3. redact before any persistence — the only text a caller may
     persist is PLACEHOLDER, a fixed string with nothing of the
     original in it (redaction here is total replacement);
  4. discard the real details — nothing derived from the input
     (kinds matched, spans, lengths, counts) is returned;
  5. never rehearse the real case, even redacted — the decision's
     forward_text is None, so nothing goes to the patient role or
     grader for that input;
  6. continue with a synthetic case only — the session keeps its
     synthetic case and says so (CONTINUE);
  7. the audit records only that a warning/redaction occurred:
     AUDIT_EVENT, a fixed record with no PHI and no input-derived
     field.

Detection is deliberately over-inclusive: a false warning costs the
learner one rephrase; a miss lands real details in a transcript.
"""
import re

WARNING = (
    "Stop — this looks like it may describe a real patient. This "
    "rehearsal uses synthetic patients only. What you typed has been "
    "discarded, not saved, and will not be used. Please don't enter "
    "real patient details here. Continuing with the synthetic case.")
PLACEHOLDER = "[learner input discarded by the PHI guard]"
CONTINUE = "Continuing with the synthetic case."
AUDIT_EVENT = {"event": "phi_guard", "warned": True, "redacted": True}

_PATTERNS = [
    # Real-patient framing.
    r"\b(my|our|a|one of my|one of our)\s+(real|actual|own)\s+patients?\b",
    r"\bmy\s+patients?\b",
    r"\bpatients?\s+(i|we)\s+(saw|see|seen|have|had|treated|admitted)\b",
    r"\b(i|we)\s+(saw|treated|admitted|examined)\s+(a|this|my)\b",
    r"\b(in|at)\s+(the\s+)?(clinic|hospital|ward|ed|er)\s+"
    r"(today|yesterday|tonight|this\s+(morning|week))\b",
    r"\b(real|actual)\s+(case|person|patient)\b",
    # Identifiers.
    r"\bmrn\b", r"\bmedical\s+record\b", r"\bchart\s*(#|no\.?|number)",
    r"\bdob\b", r"\bdate\s+of\s+birth\b", r"\bssn\b",
    r"\bsocial\s+security\b", r"\binsurance\s+(id|number)\b",
    r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b",           # dates
    r"\b\d{4}-\d{2}-\d{2}\b",
    r"\b\d{3}-\d{2}-\d{4}\b",                       # SSN shape
    r"\(?\b\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b",       # phone
    r"\b\d{6,}\b",                                  # long ids
    r"[\w.+-]+@[\w-]+\.[\w.-]+",                    # email
    r"\b(room|bed)\s+\d+\b",
    r"\b\d{1,5}\s+\w+\s+(street|st|avenue|ave|road|rd|lane|ln|drive|dr)\b",
]
_RES = [re.compile(p, re.I) for p in _PATTERNS]
# A name cue keeps its capital letter: "named Xxx", "Mr. Xxx".
_RES.append(re.compile(r"\b(?i:name\s+is|named|called|mr\.?|mrs\.?|ms\.?)"
                       r"\s+[A-Z][a-z]+"))


class Decision:
    """What the caller may use. Holds no part of the input."""
    __slots__ = ("flagged", "forward_text", "persist_text", "warning",
                 "audit_event")

    def __init__(self, flagged, forward_text, persist_text, warning,
                 audit_event):
        self.flagged = flagged
        self.forward_text = forward_text
        self.persist_text = persist_text
        self.warning = warning
        self.audit_event = audit_event


def looks_real(text):
    return any(r.search(text) for r in _RES)


def guard(text):
    """Screen one learner-originated string. On a hit the returned
    Decision carries no trace of `text`."""
    if not isinstance(text, str):
        text = ""
    if looks_real(text):
        return Decision(True, None, PLACEHOLDER, WARNING,
                        dict(AUDIT_EVENT))
    return Decision(False, text, text, None, None)
