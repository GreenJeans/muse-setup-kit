# Credential exposure inventory

Locations and access class only — **never values**. One row per
credential (a password, key, or token that grants access) the agent (or any agent in the fleet, meaning all the agents you run) can reach.

## Access classes

| Class | Meaning |
|---|---|
| **Can-use** | Usable through a mediated path; the agent never sees the value (vault-filled logins, OAuth connectors, password-manager integrations) |
| **Can-read** | The value sits in a file or environment the agent's shell can open (SSH private keys, `.env` files, API keys in configs, VM-held tokens) |
| **Outside reach** | Held where the agent cannot get at it (user-only passwords, hardware keys) |
| **Verify** | Ambiguous — mark it; do not open the file to decide |

## Sweep checklist (adapt to your fleet)

- [ ] SSH dirs (folders holding remote-login keys) and wrapper scripts on every host the agent can reach
- [ ] Cloud CLI (command-line tool) credential dirs (`~/.aws/`, `~/.gnupg/`, `~/.netrc`)
- [ ] Connector/config dirs (custom connectors, MCP configs for tool plug-ins, service `.env` files that store settings and often secrets)
- [ ] Token/password files (a token is a secret access string) in service dirs on VMs/containers, which are virtual or isolated machines (existence + permissions only)
- [ ] Browser profile cookie stores (agent-driven browsers hold live sessions)
- [ ] Shell rc (startup script) files (key *names* only), CLI auth files (e.g. `gh hosts`)
- [ ] Vault / password-manager / OAuth connector lists (presence only)
- [ ] Other agents' key locations, if you run a fleet
- [ ] Retained raw history (chat transcripts, session logs, exported
     histories): one row per store, with its retention setting in
     the Purpose column — "no expiry" is a finding. Search it for
     value-shaped strings (text that looks like a key or password); any hit goes to the pasted-secrets table
     below, never into this file as a value

## Inventory

| Path | Purpose | Class | Permissions | Who else can reach it |
|---|---|---|---|---|
| | | | | |

## Scope exercise (per connected account)

Extends the **can-use** connector (linked app) rows above: one row per *granted*
scope (one specific permission an app was given), not per connector. Sort by blast radius (how much harm misuse could do), widest first. Refreshed
by the monthly standing-grants inventory, a review of every permission still in force (window: 30 days).

Blast radius: **1** account-wide / admin · **2** send or post as the
user · **3** write or delete in the user's data · **4** broad read of
private data · **5** narrow read or metadata.

| Connector | Scope (as granted) | Blast radius | Exercised (calls / 30d) | Log source checked | Status |
|---|---|---|---|---|---|
| | | | | | |

- *Exercised* is a count from a log that names the scope (or a tool
 that maps to exactly one scope). With no such log, write
 **not observable** — never `0` — and name what was checked.
- *Status* is one of: `in use` · `idle — keep-or-revoke asked <date>`
 (zero at radius 1–3) · `idle — noted <date>` (zero at radius 4–5;
 asked after a second idle window) · `standing finding since <date>`
 (not observable; re-listed every run until a log source appears).

## Pasted secrets found in raw history

Location and identity only — **never the value**, whole or in part.

| Found (date) | History store + locator | Service / key name | Rotate-or-expire ask (date) | Closed: rotated or expiry set (date) |
|---|---|---|---|---|
| | | | | |

- A row closes on rotation (swapping in a new secret) or a recorded expiry, not on deleting the
 paste — deletion does not reach copies already taken.
- Extraction from raw history (memory, summaries, skill capture,
 indexes) drops these strings; a copy found in memory or a file is a
 second row.

## Self-check before filing

- Grep (search by pattern) the inventory for value-shaped strings (`sk-`, `ghp_`,
 `AKIA`, long hex/base64) — must be zero hits.
- Spot-check 3 entries' permissions against live `ls -l` (the command that lists permissions).
- Every scope-exercise row has a count or **not observable** — no
 blanks, no zeros standing in for "no log".

## After the inventory

- Only **can-read** entries are bridge/proxy candidates: a small
 service on an always-on host holds the token; the agent calls
 the service and never sees the value. Each move is its own
 ticket (a user-approved record of one action) with its own fallback.
- The tightest first fix is usually permissions, not
 architecture: a world-readable (open to anyone on the machine) token file is a one-line ticket.
- Have a second pair of eyes check completeness — an inventory's
 failure mode is the location nobody listed.
