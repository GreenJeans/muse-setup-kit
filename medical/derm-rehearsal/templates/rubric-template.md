# Rubric (skeleton) — computed by code, from cited claims

> Educational rehearsal only — not medical advice, not clinical
> decision support.

**Core Gate — leads the full rehearsal's score.** `core_pass` is
true only when must-not-miss coverage is complete (covered = flagged
items), next-step credit is complete (credited = key items), and
there are no errors. A case with no must-not-miss item passes on
next-step credit and no errors. A pass or not — no weights.

Secondary completeness, reported beneath the gate: morphology and
differential. They inform the attending's feedback; they never gate
`core_pass` and never rescue a failed core.

| Area | What counts | Computed as |
|---|---|---|
| Morphology accuracy | `credit` claims on `key.morphology` items | credited / key items |
| Differential completeness | `credit` claims on `key.differential` items | credited / key items |
| Must-not-miss coverage | `credit` claims on differential items with `must_not_miss: true` | covered / flagged items |
| Next-step appropriateness | `credit` claims on `key.next_step` items | credited / key items |
| Errors | `error` claims (contraindicated id or ranked differential item) | listed by key_ref |

Review cards (`section` set) carry no Core Gate. They are scored per section: credit and
errors in that section only, then a verdict — an error in the area
is a miss; `must_not_miss` needs every flagged item; otherwise all
credited is a pass, some a partial, none a miss.

Not scored: notes on learner terms that are not in the key ("not in
key — discuss with your attending"), and prose warnings on
unvetted terms in the grader's free text. The grader never states
a number; `tools/derm_rehearsal.py` (`score`) computes every figure.
