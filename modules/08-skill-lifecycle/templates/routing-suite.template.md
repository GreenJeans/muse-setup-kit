# Routing Suite Template (Full tier)

Holdout frozen: <YYYY-MM-DD — the day the holdout rows were chosen; a re-freeze replaces this date and is logged>

The labeled-prompt suite (sample prompts, each labeled with the skill
that should fire) for Pattern 5 (MODULE.md). Copy this file
into the module home as `routing-suite.md` and fill the Suite table:
2–3 prompts per installed skill (custom and third-party), each
naming the skill that should fire and its near-neighbors (the
installed skills most likely to fire instead), plus a few prompts
that should fire no skill (`none`).

Columns:

- **id** — short and unique; never reused once a row is retired.
- **prompt** — what a user would actually type, verbatim. A literal
  `|` is written `\|`.
- **expected** — the skill name, or `none`.
- **near_neighbors** — comma-separated skill names, or `-`.
- **holdout** — `yes` or `no` (a holdout row is set aside as a test
  that tuning never sees).

**The holdout is frozen.** About a third of the rows, chosen before
any description is tuned, are holdout rows. They are never edited,
and never read while a description change is drafted: tuning
happens against the other rows, and the holdout says whether the
change generalized. `tools/routing_score.py` prints a holdout
digest (a short fingerprint of the holdout rows) on every
run; a digest that differs from the last logged
one means the holdout changed. That is a re-freeze: it is recorded
in `routing-results.md` with its date and reason, and no rerun
compares across it.

**Results come from your adapter (whatever you use to run the
prompts on your platform), not from this kit.** Which skill
fired is a platform-specific call, so the kit ships no runner. Run
each prompt in a fresh session (by hand, or with whatever your
platform offers), note which skill loaded, and write one line per
prompt to a results file in JSON Lines:

```
{"id": "r1", "fired": "meal-plan"}
{"id": "r5", "fired": null}
```

Score it, read-only, naming the skill(s) whose name or description
this wave changed:

```
python3 tools/routing_score.py --suite routing-suite.md --results <this run> [--baseline <the last run>] [--changed <skill>]
```

The gate passes when every row it covers fires the skill it names.
With no baseline (the first run), that is every row. With a
baseline, it is every row whose expected skill is a `--changed`
skill, and every row the baseline does not have; and no row that
hit in the baseline may miss now. A row that missed in the baseline
and is neither new nor a changed skill's may keep missing — an
existing overlap, reported, not gated. A `--changed` skill that is
no row's expected skill, or an empty baseline file, is an error
(exit 2), not a pass.

Then append one line to `routing-results.md` in the module home,
and keep the run's results file beside it — it is the next rerun's
baseline:

```
<date> | <proposal reference, or "baseline"> | tuning <hits>/<rows> | holdout <hits>/<rows> | digest <holdout digest> | rerun: <fixed> fixed, <regressed> regressed | gate <pass or fail> | <results file>
```

The scorer reads only the table under the Suite heading; the worked
example below may stay in your copy or be deleted.

## Suite

| id | prompt | expected | near_neighbors | holdout |
|----|--------|----------|----------------|---------|
| <id> | <prompt, verbatim> | <skill-name or none> | <skill, skill — or -> | <yes or no> |

## Worked example

Fictional: four invented skills in an invented household. The
figures below are not measurements of any install; the kit's
selfcheck recomputes the printed scorer output from these exact
tables with `tools/routing_score.py`, so they cannot drift from
what the scorer does.

| id | prompt | expected | near_neighbors | holdout |
|----|--------|----------|----------------|---------|
| r1 | Plan dinners for next week around the soccer nights | meal-plan | grocery-list | no |
| r2 | What do we need from the store for Saturday's tacos? | grocery-list | meal-plan | no |
| r3 | Add the spring concert to the family calendar | school-calendar | - | no |
| r4 | Make a packing list for the beach weekend | travel-pack | grocery-list | no |
| r5 | Thanks, that's all for now | none | - | no |
| h1 | Turn this week's menu into a shopping list | grocery-list | meal-plan | yes |
| h2 | When is the next early-release day? | school-calendar | - | yes |
| h3 | Swap Thursday's dinner for something quicker | meal-plan | grocery-list | yes |

The baseline run: `grocery-list`'s description said only "keeps
the running list", so shopping prompts went to `meal-plan`.

```jsonl baseline
{"id": "r1", "fired": "meal-plan"}
{"id": "r2", "fired": "meal-plan"}
{"id": "r3", "fired": "school-calendar"}
{"id": "r4", "fired": "grocery-list"}
{"id": "r5", "fired": null}
{"id": "h1", "fired": "meal-plan"}
{"id": "h2", "fired": "school-calendar"}
{"id": "h3", "fired": "meal-plan"}
```

The staged change rewrote that description to name what the user
asks for ("what to buy, a shopping list, what we're out of"),
tuned against r2 only. The skill it changed, passed as `--changed`:

```text changed
grocery-list
```

The rerun after it was applied:

```jsonl results
{"id": "r1", "fired": "meal-plan"}
{"id": "r2", "fired": "grocery-list"}
{"id": "r3", "fired": "school-calendar"}
{"id": "r4", "fired": "grocery-list"}
{"id": "r5", "fired": null}
{"id": "h1", "fired": "grocery-list"}
{"id": "h2", "fired": "school-calendar"}
{"id": "h3", "fired": "meal-plan"}
```

The scorer's report for that rerun, with the baseline:

```text score
routing_score: rows=8 tuning=5 holdout=3
tuning: 4/5 hit (80%)
holdout: 3/3 hit (100%)
misses:
- r4 [tuning] expected=travel-pack fired=grocery-list (near-neighbor)
overlap clusters:
- grocery-list, travel-pack
holdout_digest: 4b06fd5b7292
rerun vs baseline: 2 fixed, 0 regressed
- fixed: r2
- fixed: h1
changed: grocery-list
gate: pass
```

Reading it: every `grocery-list` row hits — r2, and the holdout row
h1 the change was never tuned on — and nothing regressed, so the
gate passes. r4
missed before and after — `grocery-list` pulls a packing prompt
from `travel-pack` — so it is an existing overlap, not one this
change caused. The cluster is the input to the next description
change, staged separately (Pattern 5: overlap management).
