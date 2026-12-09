# Caps file (template — module 09, rule 9)

The breaker wrapper (code every paid call passes through; it stops spending at the cap) reads this file before every metered call (a call billed per use). Copy
the YAML block (a simple settings format) below into a file of its own in the workspace (for
example `caps.yaml`) — **not** into the procedures — and fill it in
with the user. The user sets every amount; nothing here is a
suggested figure. The bucket register cites this file for cap
figures instead of copying them, and the at-install check (a test run during setup) confirms
the two agree.

This file is a financial record (procedures §13): workspace-local,
never on a shared surface (a place other people or agents can read), never in compiled memory. It holds alert
target *names*, never tokens, keys, or webhook secrets (secret web addresses that receive alerts) — the wrapper
resolves a name to its secret from wherever the install keeps
secrets.

Fill-ins are the quoted `FILL:` strings. A file that still contains
one is unfilled, and the wrapper must refuse to run on it.

What is deliberately **not** in this file: the per-run cap. Each
heavy run (a long or expensive job) declares its own run cap at launch, in its heavy-run
declaration (`bucket-register.template.md`). A run cap read from a
file would be a default, and a default is a cap nobody chose.

```yaml
# Caps file — module 09 rule 9. Financial record; workspace-local.
version: 1

price_table:
  # Where per-token prices come from, and the date they were read.
  # A model missing from the table fails closed (never priced at zero).
  # Update trigger: a provider price change, a new model added to a
  # lane, or the pinned date older than the user's chosen staleness
  # window — whichever comes first. Re-pin the date on every update.
  ref: "FILL: path or URL of the pinned price table"
  pinned_on: "FILL: YYYY-MM-DD the prices were read"

loop_kill:
  identical_call_limit: 3        # same tool + same canonical args
  declared_poll_limit: 5         # for tools listed under poll_tools
  poll_tools: []                 # tool names that poll by design, or leave empty

lanes:
  - lane: "FILL: lane name, as the bucket register names it"
    kind: metered                # metered | subscription
    lane_cap:
      amount: "FILL: user-set amount, in the billing currency"
      period: monthly            # v1 supports monthly only
    provider_limit:
      # BACKSTOP ONLY — the hard cap set at the provider (key or org
      # limit). Kept separate from lane_cap: one number doing both
      # jobs is how a lane cap gets mistaken for a key limit. Set it
      # above lane_cap, so the breaker trips first and the provider
      # cap catches only what the breaker missed.
      amount: "FILL: the limit as set on the provider's page"
      where_set: "FILL: the provider page or setting that holds it"
    warn_at: 0.70                # single-shot warning, fraction of either cap
    min_call_tokens: "FILL: floor below which a clamped call is refused"
    alerts:
      # Target names only — never a token, key, or webhook URL.
      - "FILL: alert target name"

  - lane: "FILL: subscription lane name"
    kind: subscription           # no per-call metering; no breaker caps
    # A subscription lane carries no lane_cap. It is listed so the
    # no-spill rule can name it: work never moves from here onto a
    # metered lane when this lane is rate-limited or exhausted.
```

Fields, briefly:

- **lane / kind** — one entry per lane (a route by which the agent pays for AI use) in the bucket register that
 can spend. `metered` lanes get the breaker; `subscription` lanes (flat-fee plans)
 are listed for the no-spill rule (the rule that keeps work from moving to a paid lane) only.
- **lane_cap + period** — what the breaker enforces across all runs
 on the lane in the period. `spent` accumulates from
 provider-reported usage and never resets inside the period.
- **provider_limit** — the provider-side hard cap, recorded as a
 backstop. The breaker does not enforce it; the provider does.
- **warn_at** — fraction of the run cap or lane cap at which one
 warning fires (once per run, not on every call).
- **price_table** — the pinned source of per-token prices (a token is a small chunk of text; AI use is billed by them) and the
 date pinned. Stale or missing prices are a finding.
- **min_call_tokens** — the floor below which a clamped call (one cut down to fit the cap) is
 refused outright (fail closed) instead of dispatched truncated.
- **loop_kill** — identical-call limits (they stop an agent repeating the same call); argument comparison is a
 SHA-256 (a fingerprint of the text) of canonical JSON (sorted keys).
- **alerts** — names the wrapper resolves at trip time; secrets live
 elsewhere.
