# Rubric (skeleton) — computed by code, from cited claims

> Educational rehearsal only — not medical advice, not clinical
> decision support.

| Area | What counts | Computed as |
|---|---|---|
| Morphology accuracy | `credit` claims on `key.morphology` items | credited / key items |
| Differential completeness | `credit` claims on `key.differential` items | credited / key items |
| Must-not-miss coverage | `credit` claims on differential items with `must_not_miss: true` | covered / flagged items |
| Next-step appropriateness | `credit` claims on `key.next_step` items | credited / key items |
| Errors | `error` claims (contraindicated id or ranked differential item) | listed by key_ref |

Not scored: notes on learner terms that are not in the key ("not in
key — discuss with your attending"), and prose warnings on
unvetted terms in the grader's free text. The grader never states
a number; `tools/derm_rehearsal.py` (`score`) computes every figure.
