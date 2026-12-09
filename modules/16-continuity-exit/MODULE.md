# Module 16 — Continuity & exit

**Reads:** the memory store (a git repo) with its full history, and the identity and environment
files the backup inventory lists under its declared roots; the inventory and the
credential-adjudications file; module 15's secret patterns.
**Writes:** one dated backup set per run in the destination the inventory names — a git bundle, two
tars, a runtime manifest, a generated RESTORE.md and a sha256 list — built in a staging folder and
renamed into place only after verification; the deletion of dated sets past the rotation depth; and
a one-line JSON health file for the morning brief.
**Network:** none of its own; when the destination is a network mount or a synced folder, the
platform carries the set off-host. **Jobs:** one daily backup job, traced and watched by module 15's
missed-run check; the gap walk runs on demand and after each inventory change.
**Data classes:** personal, third-party — memory and identity files
hold the user's own life and the people in it, copied whole into every
set; the scan reports artifact, path, line and pattern, never a matched
value.
**Action classes:** delete — rotation removes dated sets past the
rotation depth; file — each run writes a full copy of the agent to the
destination, which is meant to be off-host.

## Purpose

An agent's memory, persona, procedures and job definitions live on
one machine. When that machine dies, or the user wants to leave a
platform, the agent goes with it unless something copied it out —
and a copy that was never restored is a hope, not a backup.

This module ships the backup pattern verified live on one
installation: three artifacts a day (the memory store as a git
bundle with full history, an identity tar, an environment tar),
allowlist-only, credentials excluded by construction and then
scanned for inside every artifact, verified by sha256 at the
destination, kept seven deep, with a generated RESTORE.md and a
runtime-state manifest. The restore stays labelled UNTESTED until it
has been rehearsed on the host. This module ships unrehearsed as a
kit module.

## The four tools

All four are Python stdlib, offline, and speak module 15's status
contract: exit 0 clean, 1 failure, 2 the check did not run (a caller
treats 2 as a failed check, never as clean). Output is one JSON
object.

- **`tools/pack.py`** — builds one dated set, in this order: walk
  the inventory; build the artifacts in a private scratch folder;
  copy them to `<dest>/.staging-<date>-<pid>/`; re-read every file
  from the destination and verify its sha256; scan inside the staged
  artifacts; only then rename staging to `<dest>/<date>/` and prune
  sets past the rotation depth — never the set the run just made, so
  a backdated `--date` keeps its set. On any failure, staging is
  removed and every earlier set is left byte-identical; a failed
  `--replace` swap puts the prior set back under its dated name. A
  missing destination fails the run (`destination_missing`) rather
  than being created: it is usually an off-host mount that is down.
  `--create-dest` creates it, for the very first run only. Writes
  the health line on every run — `ok`, `failed` (exit 1) or `error`
  (exit 2, the pack did not run).
- **`tools/gap_walk.py`** — parses the inventory and walks every
  declared root: each file under a root needs a disposition. Zero
  undispositioned is clean. Run it after every inventory change and
  whenever the pack reports `gaps_open`.
- **`tools/runtime_manifest.py`** — the runtime-state manifest
  (platform, Python and git versions, the inventory's hash, each
  root, the rotation depth, the memory artifact's form, every
  reprovision and derived entry, the restore status, each artifact's
  size, hash and member count). Written into every set as
  MANIFEST.json.
- **`tools/restore_doc.py`** — renders RESTORE.md from MANIFEST.json.
  RESTORE.md and the manifest are generated outputs only: change the
  inventory and pack again, never hand-edit a set.

## The inventory

One flat, line-oriented TSV file
(`templates/backup-inventory.template.txt`) — no YAML dependency,
and paths may contain spaces. It is accumulating: it grows with the
setup.

**Header lines** declare the boundaries: `root <artifact> <dir>`
for each of `memory`, `identity`, `environment`; `dest <path>`;
`rotate <n>` (default 7); and optionally `health`, `adjudications`,
`mechanics` (the folder holding module 15's `upload_guard`), and
`restore_rehearsed_at`.

**Entry lines** are exactly four tab-separated columns:
`<artifact>\t<path-or-glob>\t<disposition>\t<note>`. A wrong column
count stops every tool, naming the line — a silently skipped line
would be an unbacked file. A path is relative to its artifact's
root; a glob also matches parent folders, so a folder entry covers
its tree; the last matching line wins. A folder whose last
matching line is `exclude`, `derived` or `reprovision` is not walked
— unless a later `include` or `binary-ok` line could match something
inside it, so a later exception always takes effect. Dispositions:

- `include` — packed.
- `binary-ok` — packed, and accepted by the content scan as an
  opaque binary. Only for files the user has looked at.
- `exclude` — never packed.
- `reprovision` — never packed; the note names the module 06
  `CREDENTIAL-INVENTORY.md` row by name, never restating it.
  RESTORE.md lists these as the things to re-issue.
- `derived` — regenerable trees (node_modules, .venv, caches);
  never packed; the note is the rebuild step RESTORE.md lists.

**Allowlist-only.** An unlisted file is never packed. The gap walk
flags every undispositioned file under the declared roots, so
"never packed" is visible rather than silent.

**The memory store must be a git repo.** Tracked files travel in
the bundle with all history; untracked files are gaps until
committed or dispositioned — hard-glob names excepted: they are
excluded by construction, tracked or not, and the walk counts
them `hard_excluded`. Because the bundle carries everything
tracked, a hard-glob name tracked in the memory repo fails the walk
and the pack (`hard_glob_tracked`), and the pack also checks every
path in the bundle's history across all refs
(`hard_glob_in_history`): a `.env` committed once and deleted later
still fails it, whatever it held. Untrack it and rewrite history
under a separate ticket. A store that is not a git repo fails
with `memory_not_git`. The tar fallback exists only as an explicit
installer election (`memory-fallback tar`), default off, and the
manifest and RESTORE.md flag it as non-bundle: history is lost.

**Symlinks.** A symlink inside its root is packed as a link. A
symlink that leaves its declared root is never followed unless the
link's own path has an explicit entry — otherwise `symlink_escape`
fails the walk and the pack. An explicitly included escaping link
to a file is packed dereferenced, unless its whole resolved target
path — folders included — hits a hard glob (a link into an outside
`vault/` is never packed). One to a folder is refused even when
included: each artifact has exactly one root, so move that folder
under the root or disposition the link `exclude`. Each refusal's
`rule` field names which of these fired.

## Credentials

**Excluded by construction.** Hard globs are absolute — `.env`,
`.env.*`, `*.pem`, `*.key`, `*.p12`, `*.pfx`, `id_*`, `*.kdbx` and
vault folders are never packed, whatever the inventory says, even
behind an included symlink. Names containing token, key, secret,
credential or password are softer: a folder-level include does not
cover them, so each needs an entry of its own, and its content is
scanned like everything else. (A Standard install's own
`CREDENTIAL-INVENTORY.md` trips that rule on day one: give it an
`include` line — it holds names and locations, never values.)

**Scanned inside the artifacts.** The pack imports module 15's
`upload_guard.PATTERNS` and `scan_text` and never shells out to the
guard's file scan: that scan skips any file with a NUL byte in its
first 8 KiB, and any file over 5 MB, with a warning and exit 0 — a
tar or a bundle would pass unread. Instead the pack reopens each
finished tar and streams every member line by line, with no size
limit; it unbundles the memory bundle into a scratch bare repo and
scans every blob and commit message in its history, because a
secret committed once and deleted later is still in the bundle. An
opaque binary member fails loud (`opaque_binary`) unless its entry
is `binary-ok`. A finding names artifact, path, line, pattern and the
sha256 of the line; the matched value is never printed.

**Adjudications.** A finding the user has checked and decided is
not a live secret (a revoked sample in documentation) is waived by
one line in its own accumulating file
(`templates/credential-adjudications.template.txt`):
`<artifact>:<relpath>\t<pattern>\t<sha256-of-line>\t<date>\t<reason>`.
The key is the line's content hash, with no line number: the waiver
survives the line moving and re-fires the moment the line changes.
A live credential is never adjudicated — remove it, rotate it, and
record it in the credential inventory.

## Restore

Each set carries RESTORE.md: verify the set against SHA256SUMS,
`git clone` the bundle, extract the tars, re-issue each reprovision
item from its credential-inventory row, rebuild each derived tree.
Until the inventory carries `restore_rehearsed_at` with a real
`YYYY-MM-DD` date — written only after a real restore rehearsal on
this host — RESTORE.md opens with an UNTESTED banner. Any other
value (`null`, a word, a typo) is reported as
`restore_rehearsed_invalid` and treated as unset, and the health
line says `"restore":
"untested"`.

**The rehearsal** restores a set into a second scratch root and
diffs it against the live trees: memory files and history, identity
and environment files, with credentials and derived trees accounted
for by RESTORE.md rather than by the diff. The module's own tests
run the same rehearsal on fixtures.

## Forgetting

When the user has the agent forget something (module 01's forget
flow), the live store is cleaned but older dated sets still hold it.
This module accepts bounded natural aging: a forgotten item survives
in backups for up to `rotate` days (default 7), then rotates out.
There is no automated purge — rewriting historical bundles risks
every restore point at once. The manual escape hatch, for a user who
cannot wait: after a fresh post-forget backup is verified, the user
deletes the older dated sets under a separate module 00 ticket.
Module 01's Honest limits names this bound.

## Boundaries

This module does not re-teach its neighbours:

- **Module 01** owns the memory schema and the forget flow; this
  module only bounds how long a forgotten item survives in backups.
- **Module 02** owns the brief's Systems / backup health line. This
  module emits the one-line JSON health file
  (`status` — `ok`, `failed` or `error` — `date`, `latest_set`,
  `sets`, `gaps`, `restore`, `reason`) on every run, including one
  that did not run; the brief reads it. A health file older than a day is a
  failed backup, whatever its status says.
- **Module 06** owns the credential inventory; reprovision entries
  point at its rows by name only.
- **Module 14** censuses the daily backup job like any other.
- **Module 15** owns `upload_guard.PATTERNS`, `missed_runs` and
  `trace`; this module imports and calls them, never copies them.

## Placement

Per-module opt-in only, never in a default profile. The data it
copies can include personal and third-party data (the evidence bar:
two install rehearsals, one with a leak check), and its rotation
deletes and off-host writes trip the profile bar. With
`rehearsed_at` empty, Starter and Standard are barred regardless.

## Install

Requires a shell with Python 3 and git, and module 15 installed.

1. Copy the module's `tools/` folder (scripts and tests) into the
   workspace — beside module 15's folder, for example
   `<workspace>/tools/continuity` next to
   `<workspace>/tools/mechanics` — and the three templates into the
   workspace's templates folder.
2. From the installed `tools/` folder, run the module's tests:
   `python3 -m unittest discover -s tests -t tests`. All green before
   anything is wired. If module 15 is not side by side, set
   `CONTINUITY_MECHANICS` to its folder first.
3. Make the memory store a git repo if it is not one. Elect the tar
   fallback only if it cannot be, and tell the user what that loses.
4. Fill `backup-inventory.txt` from the template: the three roots, a
   destination (off-host if at all possible), `rotate 7`, the
   `health`, `adjudications` and `mechanics` lines. Leave
   `restore_rehearsed_at` out.
5. Run `tools/gap_walk.py` on it and add dispositions until it exits
   0. Every reprovision note names a module 06 credential-inventory
   row.
6. Run `tools/pack.py` once by hand, with `--create-dest` only if
   the destination does not exist yet (never in the scheduled job —
   there a missing destination must fail). Exit 1 means fix (or, for
   a non-live sample, adjudicate) and run again; nothing was
   promoted.
7. Schedule the daily job from `templates/backup-job.template.md`,
   with its own check declaration, `trace` lines, and
   `missed_runs --expect continuity-backup:24h` watching it. Point
   module 02's Systems line at the health file.
8. Ledger the deferred checks (VERIFY.md), including the first live
   restore rehearsal and its date.

## Degraded mode (without scheduling)

Without scheduling there is no daily job: the user runs
`tools/pack.py` by hand (weekly at least), the health line goes stale
between runs and the brief says so, and the missed-run check is N/A.
Everything else — the walk, the scan, staging, rotation, RESTORE.md —
works the same.
