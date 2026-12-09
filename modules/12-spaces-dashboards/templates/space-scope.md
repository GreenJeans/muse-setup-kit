# Space scope — one per living page (module 12)

The page's SCOPE.md (a short file saying what the page is for). A page without this file is not a living
page (one that updates itself); it is a document that will rot.

- **Page:**
- **Owns:** (the questions this page answers at a glance)
- **Must never:** (what it must not show or claim — e.g. content
 the user did not opt into, a global graph, a value without a
 freshness timestamp)
- **Sources of truth:** (per section: the tracked state,
 register, or system the section renders — status comes from
 there, never re-typed)
- **Status enum (the fixed list of status words) it may use:** done / needs-you / blocked /
 watching / held (trim to the page's set; never prose status)
- **Freshness budget per section:** (section — budget; past
 budget the section renders greyed and badged stale)
- **Refresh machinery:** (schedule, action, source; snapshot
 refresh preferred over edit-based refresh)
- **Reader:** (who opens it; where opens are recorded, or
 "declared-not-observable"; readership detector file that checks whether anyone opens the page, or the
 two thresholds checked at each audit: stale last-opened after
 ___, seen-rate floor ___ over ___)
- **Content opt-in:** structure only / content extended for
 ___ (the user's explicit choice, per page)
- **Lineage:** (pages folded into this one: page — what was
 carried — verified date; or "none")
- **Composition anchors (named spots where other modules add content):** (anchor name — feeding module —
 single recorded owner, per module 00; or "none")
- **Cross-check record:** (value — page — source — date; at
 least one per page, from the build, refreshed at each audit)
