# Job — Standing-grants inventory (monthly)

<!-- Template from the Muse Setup Kit (module 06). Use this as the
job file when the inventory runs as its own job; when it rides the
morning brief's 1st-of-month pass instead, this text is the step's
instructions and JOBS.md says it rides the brief. -->

Run monthly, on the 1st. Deliver to the morning brief's
grants-inventory section (module 02, the agent's daily summary), or to the main chat when no
brief is installed.

1. List every standing permission grant (a permission that stays on until revoked) in force: what was granted,
  to what, and whether it is still in effect. Distinguish the
  user's own grants from product defaults (permissions the product turns on by itself) — the two read very
  differently, and only one of them was ever a decision.
2. Compare against last month's inventory. Flag anything new,
  anything widened, and anything no record explains.
3. Re-check installed MCP servers' manifests (each tool server's list of tools and descriptions): re-capture each
  server's presented manifest, re-hash it (recompute its fingerprint), and compare against
  its vetting record. A hash that differs is a finding — the
  server is not trusted again until the changed descriptions and
  schemas are re-read in full and re-vetted (module 06) — and it
  is reported with this inventory.
4. Refresh the scope-exercise table in `CREDENTIAL-INVENTORY.md`
  (module 06): for every connected account, one row per granted
  scope (one specific permission), the calls that exercised it in the last 30 days, ranked
  by blast radius (how much harm misuse could do). A zero at radius 1–3 goes to the decision
  queue (the numbered list of questions waiting on the user) as keep-or-revoke. Where no retained log names the scope,
  the row reads "not observable" — never zero — and stays listed
  as a standing finding in every run until a log source appears;
  carry each standing finding forward by name, with its
  first-recorded date.
5. Check retained raw history (saved chat transcripts and logs): its retention setting, and any new
  pasted secret (value-shaped strings) since the last run. A find
  is recorded by location and identity only, never the value, and
  goes to the decision queue as a rotate-or-expire ask (a request to replace the secret or set it to lapse); open rows
  from earlier runs are re-listed until rotated or expired.
6. Record the inventory, dated, where the install keeps it (the
  plan names the file — the vetting log's home, `security/`, is
  the default). One line per run in the run record (the job's log of each run): date, grants
  counted, scopes counted (exercised / idle / not observable),
  pasted secrets open, flags raised (or "none").

A grant nobody recorded is a finding, not a footnote: it goes to
the decision queue with a keep-or-revoke ask.
