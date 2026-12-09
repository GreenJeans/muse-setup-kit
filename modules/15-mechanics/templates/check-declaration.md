# Check declaration — <check name>

Fill one of these per scheduled or step-wired check (one run as a step inside a procedure) **before** its
first run. A check whose pass condition (the rule for what counts as passing) is written after its first
result is a story, not a check. Keep it beside the job or procedure
that calls the script.

- **Declared:** <date, time> at snapshot <commit or "no repo">
- **Script:** <tools/... script> <mode and flags, exactly as run>
- **Reads:** <the trace files, repo, paths, or allowlist it is given>
- **Runs:** <schedule, or the procedure step it is wired into>
- **Runs outside the thing it watches:** <yes — how / N/A for inline steps>
- **Checks it may report:** <the check ids the script declares in --help>

## Status contract (typed — the caller acts on these, nothing else)

| Exit | Meaning | Caller does |
|---|---|---|
| 0 | clean (warnings allowed) | <record heartbeat / proceed> |
| 1 | at least one `failure` finding | <stop the step / surface in the brief / open a ticket> |
| 2 | usage error or unreadable input — the check did not run | <treat as a failed check, never as clean> |

Each finding carries `check` (one of the declared ids above) and
`severity` (`failure` or `warning`). A finding with an undeclared
check id, or output that is not the script's JSON (a structured data format), is a broken
mechanic (an automated check): exit-2 (the script's return code 2, per the table) handling applies.

## Reader

- **Who reads the result:** <the brief, a person, another job>
- **Heartbeat freshness checked by:** <reader, and its staleness limit> (a heartbeat is a timestamp a job writes each run to show it ran)
- **Per-run cost recorded:** <yes — `--cost` on the end line / not tracked>

## Changes

<date — what changed in the declaration, and why; a changed pass
condition is a new declaration, dated, not an edit of the old one>
