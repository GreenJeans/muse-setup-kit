# Credential exposure inventory

Locations and access class only — **never values**. One row per
credential the agent (or any agent in the fleet) can reach.

## Access classes

| Class | Meaning |
|---|---|
| **Can-use** | Usable through a mediated path; the agent never sees the value (vault-filled logins, OAuth connectors, password-manager integrations) |
| **Can-read** | The value sits in a file or environment the agent's shell can open (SSH private keys, `.env` files, API keys in configs, VM-held tokens) |
| **Outside reach** | Held where the agent cannot get at it (user-only passwords, hardware keys) |
| **Verify** | Ambiguous — mark it; do not open the file to decide |

## Sweep checklist (adapt to your fleet)

- [ ] SSH dirs and wrapper scripts on every host the agent can reach
- [ ] Cloud CLI credential dirs (`~/.aws/`, `~/.gnupg/`, `~/.netrc`)
- [ ] Connector/config dirs (custom connectors, MCP configs, service `.env` files)
- [ ] Token/password files in service dirs on VMs/containers (existence + permissions only)
- [ ] Browser profile cookie stores (agent-driven browsers hold live sessions)
- [ ] Shell rc files (key *names* only), CLI auth files (e.g. `gh hosts`)
- [ ] Vault / password-manager / OAuth connector lists (presence only)
- [ ] Other agents' key locations, if you run a fleet

## Inventory

| Path | Purpose | Class | Permissions | Who else can reach it |
|---|---|---|---|---|
| | | | | |

## Self-check before filing

- Grep the inventory for value-shaped strings (`sk-`, `ghp_`,
  `AKIA`, long hex/base64) — must be zero hits.
- Spot-check 3 entries' permissions against live `ls -l`.

## After the inventory

- Only **can-read** entries are bridge/proxy candidates: a small
  service on an always-on host holds the token; the agent calls
  the service and never sees the value. Each move is its own
  ticket with its own fallback.
- The tightest first fix is usually permissions, not
  architecture: a world-readable token file is a one-line ticket.
- Have a second pair of eyes check completeness — an inventory's
  failure mode is the location nobody listed.
