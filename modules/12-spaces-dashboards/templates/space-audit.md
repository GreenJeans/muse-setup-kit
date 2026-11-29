# Space audit — one worksheet per space (module 12)

Fill from the source, not from summaries: open the space, read
its actions and snapshot, check whether its refresh machinery
actually runs.

- **Space:**
- **Slug / id:**
- **Placement now:** sidebar (position ___) / library
- **Kind:** living dashboard / tracker / research (one-shot) /
  briefing letter / board / reference / other
- **State:** live / frozen (machinery broken or source
  unreachable) / static (no machinery by design)
- **Source of truth:** (the tracked state, register, or system
  this page claims to reflect — or "none")
- **Actions:** (the actions the space exposes, read from the
  space itself)
- **Refresh machinery:** (schedule + action + source, or "none —
  static by construction"; mode: snapshot / edit-based — flag
  it if edit-based)
- **Last refresh, verified:** (timestamp, and how you verified
  it: snapshot time, version history, job run record)
- **Freshness budget it should carry:**
- **Cross-check (machinery):** (the refresh path itself: did
  the last refresh fire when expected, and does the page render
  from its machinery rather than a stale snapshot — how
  checked ___ / agree?)
- **Cross-check (values):** (one rendered value checked against
  its live source: value on page ___ / value at source ___ /
  agree?)
- **Freshness, sampled:** (three fields sampled from the page
  and checked against their source; the timestamp is not
  evidence. Fields ___ / agree? A stamp that advanced while a
  sampled field disagrees with its source = hollow freshness:
  state is frozen, whatever the badge says)
- **Reader and read telemetry:** (who opens it; last opened ___;
  seen-rate ___ of ___ over ___, or "declared-not-observable".
  Read from the platform's record, not recalled)
- **Verdict:** keep (sidebar) / merge into ___ / move to
  library (reference / briefing) / freeze in library
  (machinery broken) / delete (substance carried by ___)
- **Evidence line:** (the one line that justifies the verdict,
  naming what was checked)
