"""phi_guard.py — the real-patient guard (decision #154, exactly).

Scope: what this kit writes. Every learner-originated string passes
through guard() before the kit hands it to the patient role or the
grader, or writes it to a kit transcript, an audit log, memory, or
any file. The guard cannot reach further back than that: on a chat
platform the learner's message is already in the platform's chat
history and the model's context before the guard runs. The guard
keeps it out of everything the kit writes or forwards; it does not
and cannot erase it from the platform. When the guard fires:

  1. warn immediately — the returned decision carries WARNING, shown
     to the learner at once, including where the message may still
     live (the chat's own history) and how to remove it;
  2. never store the original text — the decision object does not
     hold it; the caller drops its own reference;
  3. redact before any kit persistence — the only text a caller may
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

Detection is deliberately over-inclusive; a false warning costs the
learner one rephrase, and a miss lands real details in what the kit
writes. Patterns are cue-dependent, never bare numbers: an age flags
only beside a sex marker ("52M", "45 y/o F", "45-year-old woman") or
a name ("John Smith, 52,"); a bare age ("the patient is 52") or
duration ("itchy for 3 weeks") does not. A name cue ("named X",
"called X") needs a person or client before it, so "Is this rash
called Pityriasis rosea?" is a diagnosis question for the patient
role's leak check, not a PHI hit.
"""
import re

WARNING = (
    "Stop — this looks like it may describe a real patient. This "
    "rehearsal uses synthetic patients only. Nothing from it is saved "
    "by this rehearsal or used. Your message may still be in this "
    "chat's history. Delete it there, or start a new chat. Please "
    "don't enter real patient details here. Continuing with the "
    "synthetic case.")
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
    # Clinician shorthand. Cue-dependent: never a bare age/duration.
    r"\bpts?\b",                                    # "pt with rash"
    r"\b\d{1,3}\s*(y/o|y\.o\.|yo)\s*(m|f|male|female|man|woman|boy|girl)\b",
    # Spelled out: "45-year-old woman", "45 year old female". The age
    # flags only beside a sex/person noun, never on its own ("a
    # 2-year-old rash", "itchy for 3 weeks" stay clean). A comma may
    # precede only a sex marker ("45-year-old, male"); person nouns need
    # plain whitespace, so "3 weeks old, patient says" stays clean.
    r"\b\d{1,3}[-\s]?(years?|yrs?|months?|weeks?|days?)[-\s]?old"
    r"(\s*,\s*(m|f|male|female)|"
    r"\s+(m|f|male|female|man|woman|boy|girl|gentleman|lady|guy|child|kid|"
    r"baby|infant|toddler|patient|pt|person|client))\b",
]
_RES = [re.compile(p, re.I) for p in _PATTERNS]
# Case-sensitive cues: the sex marker and the name keep their capitals.
_PERSON = (r"(?i:he|she|they|patient|pt|man|woman|guy|lady|boy|girl|"
           r"child|kid|baby|person|someone|somebody|gentleman|male|"
           r"female|mother|father|mom|dad|son|daughter|wife|husband|"
           r"friend|neighbou?r|client|who)")
_NAME = r"[A-Z][a-z'’-]+"
_RES += [re.compile(p) for p in (
    # Age with a sex marker: "52M", "52 F", "M/52".
    r"\b\d{1,3}\s?[MF]\b",
    r"\b[MF]\s?/\s?\d{1,3}\b",
    # A name next to an age: "John Smith, 52,", "Jane (45)", "Jane aged 45".
    rf"\b{_NAME}(?:\s+{_NAME}){{0,2}}\s*(?:,\s*|\(\s*)\d{{1,3}}\s*[,)]",
    rf"\b{_NAME}(?:\s+{_NAME}){{0,2}},?\s+(?i:age|aged)\s+\d{{1,3}}\b",
    # A name cue: "name is Xxx", "Mr. Xxx", or a person "named/called Xxx".
    # "rash called Xxx" is a diagnosis question, not a name.
    rf"\b(?i:name\s+is|mr\.?|mrs\.?|ms\.?)\s+{_NAME}",
    rf"\b{_PERSON}(?:'s|’s|\s+(?i:is|was))?\s+(?i:named|called)\s+{_NAME}",
)]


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
