# Bucket register (template — module 09)

Copy this table into the procedures file (or wherever the install
keeps it) and fill it in with the user. The angle-bracket tokens are
fill-ins: a row that still contains one is unfilled, and module 00's
placeholder check (an automated scan for unfilled blanks) will correctly flag the procedures file for it. One row per surface (service or account) the
agent can spend from. A surface nobody can classify is a row with
Bucket: UNKNOWN (a bucket is the bill the spending lands on) — an unknown bucket is a finding, not a footnote,
and it blocks heavy work on that surface until it is classified.

For a metered lane (a pay-per-use route to an AI service), the Hard cap cell cites the caps file's (the file holding the spending limits) lane
entry (rule 9) instead of copying its figures — two copies of one
number drift. The Breaker cell says whether calls on that surface
pass the in-path breaker wrapper (code every call passes through, which stops calls at the cap); a surface with no code-level
choke point (a hosted agent, one run on a company's servers) says "no in-path breaker", which is a
finding: its provider hard cap is its only backstop.

| Surface | Billing bucket | Hard cap | Breaker | Usage / billing page | Key scope | Last verified |
|---|---|---|---|---|---|---|
| <the agent itself> | <subscription / API org / router / own hardware> | <caps-file lane name, amount, or "none — deliberate"> | <wrapped / "no in-path breaker" / n/a (subscription)> | <where the user checks spend> | <what the key can reach> | <YYYY-MM-DD> |
| <local models, if any> | own hardware | none (no marginal cost) | n/a | n/a | n/a | <YYYY-MM-DD> |
| <anything unclassifiable> | UNKNOWN | — | — | — | — | <YYYY-MM-DD> |

## Heavy-run declaration (the snippet rule 2 asks for)

Before a long or expensive run, the plan or kickoff message (the message that starts the work) carries
three lines — four on a metered lane, where the run cap is bound in. The snippet is a fill-in form: replace the
parenthesized prompts with real values when you write a
declaration. The prompts avoid `<...>` tokens on purpose — module
00's placeholder check scans the procedures for angle-bracket
tokens, and a snippet copied verbatim, as snippets are, would fail
that check forever. (The register table above does use `<...>`
fill-ins; it is filled once, at install, and the check flagging an
unfilled row there is the check working as intended.)

Bucket: (which bucket this run draws on)
Expected magnitude: (order of magnitude, in the bucket's own terms)
Cap check: (the cap in the register, and what happens when it hits)
Run cap: (metered lanes only: this run's own spend cap, chosen now)

The run cap is mandatory on a metered lane and is declared here, at
launch, every time — never taken as a default from the caps file or
anywhere else. A metered run whose declaration has no run cap is
refused before its first call. When the run cap or the lane cap is
reached, the breaker pauses the run with its state intact; it does
not move to another bucket, and it resumes only when the user
approves a new cap.
