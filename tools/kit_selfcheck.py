#!/usr/bin/env python3
"""kit_selfcheck.py — the kit lints itself. Structural checks only.

Deterministic, stdlib only, report-only: it writes nothing but its
report (stdout, or a file with --report). It checks the class of
defect the kit's review rounds kept finding by hand:

  1. Every module folder on disk carries a module.yaml that parses
     under the strict flat subset (tools/module_yaml.py — anything
     outside the subset is a loud parse error, named by file and
     line), carries every required field, and points back at its
     own folder. Module ids are unique. Review fields
     (reviewed_at / reviewed_by) are forbidden in a package: a
     module's review record lives in the core index or the
     installer's vetting log, never in the module's own files
     (decision, 2026-11-21). wizard/manifest.yaml — read with the
     same strict parser — holds library-level data and profiles
     only: a per-module field there is a duplication defect, and
     every profile entry must reference existing qualified
     module ids. Each module's kit_compat must name the core
     interface version the manifest declares.
  2. MODULE.md header parity: each module's module.yaml
     reads/writes/network/jobs agree with its MODULE.md header
     block, and the header's Data classes / Action classes lines
     name the same class sets the module.yaml declares — the
     header is the human-readable form of the same claims, and
     the two may not drift apart.
  3. Every module has MODULE.md (with the Reads/Writes/Network/Jobs
     header and an Install section) and VERIFY.md (with At install
     and Deferred sections); files a MODULE.md references
     (templates/, tools/, *.template.md, *.py in backticks) exist;
     every file module.yaml declares exists, with a valid class,
     at a path confined to the module directory — lexically and
     by resolution: a declared path that is a symlink pointing
     outside the module directory is an escape, not a file; and
     the check
     runs both ways — a file shipped under templates/ or tools/
     (or as a top-level *.template.md) that module.yaml never
     declares is a finding, because the audit counter counts it
     while the catalog would not disclose it.
  4. The module table matches the module folders on disk. The
     table lives in docs/details.md (its home since PR #94 moved
     it out of the README); that file is the one canonical source.
  5. Profile audit word counts in the manifest are within 10% of
     the counts recomputed from the tree. Audit cost counts every
     installed file: the wizard, the manifest, and each module's
     MODULE.md, VERIFY.md, module.yaml, and every file declared
     in its module.yaml files list (templates, tools, evals, …).
     A platform profile (one carrying `platform:`) also declares
     its overlay files in `platform_files` — paths under
     platforms/ — and those files count toward its audit cost:
     the overlay is read on that platform, so leaving it out
     would understate the figure the wizard prints. Each declared
     file must exist inside platforms/; a platform profile with no
     declared overlay, or overlay files on a profile with no
     platform, is a finding.
  6. The printed audit figures match the manifest's
     (Starter, Standard, Grok Bot, OpenBot, Gemini Tasks) and the
     recomputed all-modules figure (Everything, table and prose)
     exactly — the profile table is read from docs/details.md
     (its home since PR #94), the "on the order of N words" prose
     from README.md —
     the numbers a stranger reads are the numbers the manifest
     carries.
  7. The generated catalog is fresh: directory.json equals what
     tools/build_directory.py regenerates from the tree's current
     records (generated_from aside — the pin names the commit the
     records were read at, and the catalog commit follows it), and
     advisories.json exists exactly when advisories.yaml does,
     with entries that validate. A stale catalog is a finding:
     the listing verbs speak from it. Two depth checks ride with
     it: in core mode a missing directory.json is itself a
     finding (the catalog is generated, not optional), and when
     the checkout is a git work tree, module records changed
     after the catalog's generated_from pin are a finding even
     when the edit is invisible to the catalog's payload — the
     pin must name the records the catalog was built from.
  8. The wizard's printed reading figures (wizard/SKILL.md: the
     Starter, Standard, "with module NN added", and everything
     figures in the billing-bucket question) equal the recomputed
     audit cost rounded to the nearest 100. A figure the check
     cannot find is a finding, so a reworded sentence cannot
     silently disable it (#24 review nit: the module-11 figure
     had no check).
  9. Worked examples are recomputed, not trusted: module 08's
     routing-suite template prints a fictional scorer report, and
     the check reruns the module's own tools/routing_score.py over
     the example's tables and compares the printed block line for
     line. A figure in an example is a selfcheck recomputation, per
     the kit's scrub rule; a printed block the scorer no longer
     produces is a finding. Core mode only: the check imports the
     core repo's own scorer, and a field checkout's code is never
     run by the selfcheck.
 10. Labeled audit figures in CONTRIBUTING.md and docs/*.md
     match the recomputed figures (docs/skill-harbor-listing.md
     exempt by name — a parked submission draft).
 11. Twin skills shipped by two platform packs keep the same
     structure (frontmatter name, H1, numbered-step count);
     platform wording may differ, structure may not drift.
 12. A module in a default profile (Starter or Standard)
     carries a rehearsal pin in rehearsed_at — changed since
     its pin is disclosed, never rehearsed is a finding.
 13. The procedures template names the three effect classes
     (read, idempotent_write, non_retryable_external) — the
     declaration surface for module 15's effect ledger.
 14. Vendoring guard: a module that fetches licensed images at
     import time (medical/derm-rehearsal, staged at that path in
     core and at its dir in a field library) has no image bytes in
     git. Any tracked file under its images/ other than
     images/.gitignore, or any tracked file with an image extension
     anywhere in the module, is a finding. Git work trees only.
 15. Learner-state guard: a module whose tool writes the learner's
     private files (medical/derm-research: her source list, run
     files, digests and their score sidecars, the seen-PMIDs
     ledger, the saved list) has none of them tracked in git.
     The kit ships only the synthetic starter list under
     templates/. Git work trees only.

A field library (no manifest, no module table, no profiles) is
checked with `--field <library-id>`: the same package checks —
schema, qualified ids, classes, file existence both ways, parity
— without the core repo's own furniture. The wizard's inspect
and add library verbs run this mode on a fetched field checkout
and paste the receipt into the vetting entry.

It also prints per-module word counts (the kit's word-budget
discipline: every release should know what it weighs) and an
informational rehearsal-staleness report: for each module, whether
files in its directory changed after the pin its rehearsed_at
names. Staleness is printed, never counted in findings — the
release gate is the findings count — and the check skips silently
when the checkout is not a git work tree. When git cannot read a
work tree (a folder owned by another user, say), the report says so
in one line rather than printing nothing; git runs with a
per-command safe.directory for the resolved checkout and no config
is written.

Usage:
    python3 tools/kit_selfcheck.py [--repo .] [--report PATH]
                                   [--field LIBRARY-ID]

Exit code: 0 = no findings, 1 = findings, 2 = bad arguments.
"""
import argparse
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import module_yaml  # noqa: E402

BACKTICK = re.compile(r"`([^`]+)`")
REQUIRED_FIELDS = ("id", "dir", "title", "pitch", "version",
                   "maintainer", "license", "kit_compat", "depends_on",
                   "requires", "degrades_without", "reads", "writes",
                   "network", "jobs", "rehearsed_at", "data_classes",
                   "action_classes", "files")
FORBIDDEN_FIELDS = ("reviewed_at", "reviewed_by")
FILE_CLASSES = ("static-verbatim", "static-rendered", "accumulating")
DATA_CLASSES = module_yaml.DATA_CLASSES
ACTION_CLASSES = module_yaml.ACTION_CLASSES


def words(path):
    try:
        return len(open(path, encoding="utf-8", errors="replace").read().split())
    except OSError:
        return 0


def tree_words(root):
    """Words in every text file under root (skips caches/binaries)."""
    total = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for f in filenames:
            if f.endswith((".pyc", ".png", ".jpg", ".gif")):
                continue
            total += words(os.path.join(dirpath, f))
    return total


def count_module_words(mdir):
    """Audit words for one module: every file an install reads —
    MODULE.md, VERIFY.md, module.yaml, and every file declared
    in module.yaml's files list (templates, tools, and any other
    shipped subtree such as module 05's evals/). Counting the
    declared set keeps the counter and the shipped-vs-declared
    check over the same files; a subtree outside templates/ and
    tools/ used to be installed but uncounted (2026-12-02)."""
    w = words(os.path.join(mdir, "MODULE.md"))
    w += words(os.path.join(mdir, "VERIFY.md"))
    w += words(os.path.join(mdir, "module.yaml"))
    try:
        meta = module_yaml.parse_file(os.path.join(mdir, "module.yaml"))
    except Exception:
        meta = {}
    declared = [e["path"] for e in meta.get("files") or []
                if isinstance(e, dict) and "path" in e]
    if declared:
        for rel in declared:
            if rel.endswith((".pyc", ".png", ".jpg", ".gif")):
                continue
            w += words(os.path.join(mdir, rel))
        return w
    # No declared set (legacy or fixture module): fall back to
    # the tree walk over the conventional subtrees.
    tdir = os.path.join(mdir, "templates")
    if os.path.isdir(tdir):
        w += tree_words(tdir)
    for f in os.listdir(mdir):
        if f.endswith(".template.md"):
            w += words(os.path.join(mdir, f))
    tools_dir = os.path.join(mdir, "tools")
    if os.path.isdir(tools_dir):
        w += tree_words(tools_dir)
    return w


def round100(n):
    return int(round(n / 100.0)) * 100


def platform_file_words(repo, prof):
    """Audit words in a platform profile's overlay files, plus the
    findings its platform/platform_files fields raise. Returns
    (words, findings). A profile with neither field returns
    (0, [])."""
    pid = prof.get("id")
    platform = prof.get("platform")
    files = prof.get("platform_files")
    out = []
    if files is None:
        files = []
    if not isinstance(files, list):
        return 0, [f"profile {pid}: platform_files is not a list"]
    if files and not platform:
        out.append(f"profile {pid}: platform_files without a "
                   f"platform: field — overlay files belong to a "
                   f"platform profile")
    if platform and not files:
        out.append(f"profile {pid}: platform {platform!r} declares "
                   f"no platform_files — a platform profile's "
                   f"overlay must be declared so its reading cost "
                   f"is counted")
    total = 0
    root = os.path.realpath(os.path.join(repo, "platforms"))
    for rel in files:
        if not isinstance(rel, str) or os.path.isabs(rel) \
                or ".." in rel.split("/") \
                or not rel.startswith("platforms/"):
            out.append(f"profile {pid}: platform file {rel!r} is not "
                       f"a path under platforms/")
            continue
        target = os.path.realpath(os.path.join(repo, rel))
        if not target.startswith(root + os.sep):
            out.append(f"profile {pid}: platform file {rel} resolves "
                       f"outside platforms/")
            continue
        if not os.path.isfile(target):
            out.append(f"profile {pid}: platform file missing: {rel}")
            continue
        total += words(target)
    return total, out


WIZARD_FIGURES = (
    ("starter", r"about\s+([\d,]+)\s+words\s+for\s+a\s+Starter\s+install"),
    ("standard", r"about\s+([\d,]+)\s+for\s+Standard\b"),
    ("standard+module",
     r"\(about\s+([\d,]+)\s+with\s+module\s+(\d{2})\s+added\)"),
    ("everything", r"about\s+([\d,]+)\s+for\s+everything\b"),
)


def wizard_figure_findings(skill_path, actual_by_id, module_words,
                           module_by_num, everything):
    """Check 8: the reading figures wizard/SKILL.md prints for the
    billing-bucket question (Starter, Standard, Standard with one
    named module added, everything) equal the recomputed audit cost
    rounded to the nearest 100. A figure the guard cannot find is a
    finding, so rewording the sentence cannot silently disable it.
    Returns (findings, notes); a checkout with no wizard/SKILL.md
    returns ([], [])."""
    if not os.path.isfile(skill_path):
        return [], []
    text = open(skill_path, encoding="utf-8", errors="replace").read()
    out, seen = [], []
    for label, pat in WIZARD_FIGURES:
        m = re.search(pat, text)
        if not m:
            out.append(f"wizard/SKILL.md: no {label} reading figure "
                       f"found — the wizard-figure guard cannot check "
                       f"what it cannot find")
            continue
        printed = int(m.group(1).replace(",", ""))
        if label == "everything":
            expected = everything
        elif label == "standard+module":
            num = m.group(2)
            mid = module_by_num.get(num)
            if mid is None or "standard" not in actual_by_id:
                out.append(f"wizard/SKILL.md: 'with module {num} "
                           f"added' names no module on disk, or the "
                           f"manifest has no standard profile")
                continue
            label = f"standard + module {num}"
            expected = round100(actual_by_id["standard"]
                                + module_words.get(mid, 0))
        elif label in actual_by_id:
            expected = round100(actual_by_id[label])
        else:
            out.append(f"wizard/SKILL.md: prints a {label} figure but "
                       f"the manifest has no {label} profile")
            continue
        seen.append(f"{label} {printed}")
        if printed != expected:
            out.append(f"wizard/SKILL.md {label} figure {printed} != "
                       f"recomputed {expected} (audit cost rounded to "
                       f"the nearest 100)")
    notes = [f"wizard figures: {', '.join(seen)}"] if seen else []
    return out, notes


WORKED_EXAMPLES = (
    # (module id, scorer path, template path) — module-relative.
    ("core/skill-lifecycle", "tools/routing_score.py",
     "templates/routing-suite.template.md"),
)


def worked_example_findings(repo, by_id):
    """Check 9: each worked example's printed report equals what the
    module's own scorer recomputes from the example's tables."""
    import importlib.util
    out, notes = [], []
    for mid, scorer_rel, template_rel in WORKED_EXAMPLES:
        meta = by_id.get(mid)
        if meta is None:
            continue
        mdir = os.path.join(repo, meta.get("dir", ""))
        scorer = os.path.join(mdir, scorer_rel)
        template = os.path.join(mdir, template_rel)
        if not (os.path.isfile(scorer) and os.path.isfile(template)):
            out.append(f"{mid}: worked example cannot be recomputed — "
                       f"{scorer_rel} or {template_rel} is missing")
            continue
        try:
            spec = importlib.util.spec_from_file_location(
                "_worked_example_scorer", scorer)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            with open(template, encoding="utf-8") as fh:
                printed, recomputed = mod.worked_example(fh.read())
        except Exception as exc:  # ScoreError, or a broken scorer
            out.append(f"{mid}: worked example in {template_rel} "
                       f"cannot be recomputed: {exc}")
            continue
        p_lines = [l.rstrip() for l in printed.splitlines()]
        r_lines = [l.rstrip() for l in recomputed.splitlines()]
        if p_lines != r_lines:
            diff = next((i for i, (a, b) in enumerate(
                zip(p_lines, r_lines)) if a != b),
                min(len(p_lines), len(r_lines)))
            got = p_lines[diff] if diff < len(p_lines) else "(end)"
            want = r_lines[diff] if diff < len(r_lines) else "(end)"
            out.append(f"{mid}: worked example in {template_rel} "
                       f"prints {got!r} where {scorer_rel} recomputes "
                       f"{want!r} (line {diff + 1} of the score block)")
        else:
            notes.append(f"worked example: {mid} {template_rel} "
                         f"recomputed ({len(r_lines)} lines match)")
    return out, notes


def parse_manifest(path):
    """Read the manifest with the strict subset parser — the same
    fail-loud discipline as module.yaml, so malformed manifest
    syntax is a finding, not a silent misread.
    Returns (library_id, profiles, has_module_section,
    interface_version). Raises module_yaml.ModuleYamlError."""
    doc = module_yaml.parse_file(path)
    library = doc.get("library")
    profiles = doc.get("profiles") or []
    has_module_section = "modules" in doc
    interface = doc.get("interface_version")
    return library, profiles, has_module_section, interface


def resolve_pin(repo, rehearsed_at):
    """The rehearsal pin in a rehearsed_at string: the last hex
    token that resolves as a commit in this checkout, or None.
    A hex word that is not a commit ("effaced") is not a pin —
    check 12 and the staleness report share this resolver so
    they cannot disagree."""
    if not os.path.exists(os.path.join(repo, ".git")):
        return None
    real = os.path.realpath(repo)
    for tok in reversed(re.findall(r"\b[0-9a-f]{7,40}\b",
                                   str(rehearsed_at or ""))):
        try:
            r = subprocess.run(
                ["git", "-c", f"safe.directory={real}", "-C", real,
                 "rev-parse", "--verify", "--quiet",
                 tok + "^{commit}"],
                capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            return None
        if r.returncode == 0:
            return tok
    return None


IMAGE_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".tif", ".tiff",
             ".bmp", ".heic", ".dcm", ".svg")
# Modules whose images are fetched at import and must never be
# vendored (check 14). Core stages them at the id path.
VENDOR_GUARDED = ("medical/derm-rehearsal",)


def tracked_image_findings(repo, rel_dir):
    """Check 14 for one module directory (repo-relative). Returns
    findings; [] when the checkout is not a git work tree."""
    if not os.path.exists(os.path.join(repo, ".git")):
        return []
    real = os.path.realpath(repo)
    try:
        r = subprocess.run(["git", "-c", f"safe.directory={real}",
                            "-C", real, "ls-files", "-z", "--", rel_dir],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as exc:
        return [f"{rel_dir}: vendoring guard could not run git ({exc})"]
    if r.returncode != 0:
        return [f"{rel_dir}: vendoring guard could not run git "
                f"({r.stderr.strip()[:200]})"]
    out = []
    prefix = rel_dir.rstrip("/") + "/"
    for path in sorted(p for p in r.stdout.split("\0") if p):
        rel = path[len(prefix):] if path.startswith(prefix) else path
        if (rel.startswith("images/") and rel != "images/.gitignore") \
                or rel.lower().endswith(IMAGE_EXT):
            out.append(f"{rel_dir}: tracked image file {rel} — fetched "
                       f"image bytes are never committed (vendoring "
                       f"guard)")
    return out


# Modules whose tools write learner-private files, and the file
# names those files carry (check 15). Core stages them at the id path.
STATE_GUARDED = {
    "medical/derm-research": (
        r"research-sources\.json", r"seen-pmids\.json", r"saved\.json",
        r"run-[^/]*\.json", r"digest-\d{4}-W\d{2}[^/]*\.(?:md|json)"),
}


def tracked_state_findings(repo, rel_dir, patterns):
    """Check 15 for one module directory (repo-relative). Returns
    findings; [] when the checkout is not a git work tree."""
    if not os.path.exists(os.path.join(repo, ".git")):
        return []
    real = os.path.realpath(repo)
    try:
        r = subprocess.run(["git", "-c", f"safe.directory={real}",
                            "-C", real, "ls-files", "-z", "--", rel_dir],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as exc:
        return [f"{rel_dir}: learner-state guard could not run git "
                f"({exc})"]
    if r.returncode != 0:
        return [f"{rel_dir}: learner-state guard could not run git "
                f"({r.stderr.strip()[:200]})"]
    rx = re.compile(r"(?:^|/)(?:%s)$" % "|".join(patterns))
    prefix = rel_dir.rstrip("/") + "/"
    out = []
    for path in sorted(p for p in r.stdout.split("\0") if p):
        rel = path[len(prefix):] if path.startswith(prefix) else path
        if rx.search(rel):
            out.append(f"{rel_dir}: tracked learner file {rel} — the "
                       f"learner's research state lives in her private "
                       f"folder, never in git (learner-state guard)")
    return out


def staleness_lines(repo, metas):
    """Informational rehearsal-staleness report. Uses git when the
    checkout is a git work tree; returns [] (silence) when it is not.
    A work tree git cannot read returns one line saying so, never
    silence: an empty report would read as "nothing to say".

    Git runs with a per-command safe.directory naming the resolved
    checkout, so a checkout owned by another user (a hosted
    platform's shared folder) is still read. No git config is
    written."""
    if not os.path.exists(os.path.join(repo, ".git")):
        return []
    real = os.path.realpath(repo)
    errors = []

    def git(*argv):
        try:
            r = subprocess.run(["git", "-c", f"safe.directory={real}",
                                "-C", real, *argv],
                               capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.SubprocessError) as exc:
            errors.append(str(exc))
            return None
        if r.returncode != 0 and r.stderr.strip():
            errors.append(r.stderr.strip().splitlines()[0])
        return r.stdout if r.returncode == 0 else None

    if git("rev-parse", "--verify", "HEAD") is None:
        why = errors[-1] if errors else "no HEAD"
        return [f"unavailable: git could not read this checkout ({why})"]
    out = []
    for meta in metas:
        mid, mdir_rel = meta["id"], meta["dir"]
        ra = meta.get("rehearsed_at")
        if not ra:
            out.append(f"{mid}: unrehearsed (no rehearsed_at)")
            continue
        pin = resolve_pin(repo, ra)
        if pin is None:
            out.append(f"{mid}: no pin recorded in rehearsed_at")
            continue
        changed = git("diff", "--name-only", pin, "HEAD", "--", mdir_rel)
        if changed is None:
            continue
        n = len([l for l in changed.splitlines() if l.strip()])
        dirty = git("status", "--porcelain", "--", mdir_rel)
        if dirty:
            n += len([l for l in dirty.splitlines() if l.strip()])
        if n:
            out.append(f"{mid}: changed since rehearsal pin {pin[:7]} "
                       f"({n} file(s)) — 'rehearsed at pin; changed "
                       f"since'")
        else:
            out.append(f"{mid}: current at rehearsal pin {pin[:7]}")
    return out


def main():
    ap = argparse.ArgumentParser(description="Structural self-check for the kit repo.")
    ap.add_argument("--repo", default=".", help="repo root (default: cwd)")
    ap.add_argument("--report", help="also write the report to this path")
    ap.add_argument("--field", metavar="LIBRARY-ID",
                    help="check a field library: package checks only "
                         "(no manifest, README, or profile checks)")
    args = ap.parse_args()
    repo = os.path.abspath(os.path.expanduser(args.repo))
    findings, notes = [], []

    manifest_path = os.path.join(repo, "wizard", "manifest.yaml")
    interface = None
    if args.field:
        library, profiles = args.field, []
    else:
        if not os.path.isfile(manifest_path):
            print(f"error: no manifest at {manifest_path}",
                  file=sys.stderr)
            return 2
        try:
            library, profiles, has_module_section, interface = \
                parse_manifest(manifest_path)
        except module_yaml.ModuleYamlError as exc:
            print(f"run_receipt: manifest unparseable")
            print(f"- [finding] manifest.yaml: {exc}")
            return 1
        if has_module_section:
            findings.append("manifest.yaml carries a modules: section — "
                            "per-module data lives in module.yaml only "
                            "(duplication is a defect)")
        if not library:
            findings.append("manifest.yaml names no library id")

    modules_root = os.path.join(repo, "modules")
    on_disk = sorted(d for d in os.listdir(modules_root)
                     if os.path.isdir(os.path.join(modules_root, d))) \
        if os.path.isdir(modules_root) else []

    metas = []
    by_id = {}
    for d in on_disk:
        mdir = os.path.join(modules_root, d)
        yaml_path = os.path.join(mdir, "module.yaml")
        if not os.path.isfile(yaml_path):
            findings.append(f"modules/{d}: module.yaml missing")
            continue
        try:
            meta = module_yaml.parse_file(yaml_path)
        except module_yaml.ModuleYamlError as exc:
            findings.append(f"module.yaml parse error: {exc}")
            continue
        meta["_folder"] = d
        metas.append(meta)
        mid = meta.get("id")
        if isinstance(mid, str):
            if mid in by_id:
                findings.append(f"{mid}: duplicate module id — "
                                f"modules/{by_id[mid]['_folder']} and "
                                f"modules/{d} both claim it; the "
                                f"catalog would carry both and the "
                                f"index neither unambiguously")
            by_id[mid] = meta

    module_words = {}
    for meta in metas:
        mid = meta.get("id", f"modules/{meta['_folder']}")
        mdir = os.path.join(repo, meta.get("dir", ""))
        for field in REQUIRED_FIELDS:
            if field not in meta:
                findings.append(f"{mid}: module.yaml missing field: {field}")
        for field in FORBIDDEN_FIELDS:
            if field in meta:
                findings.append(f"{mid}: module.yaml carries {field} — "
                                f"review records are not package fields "
                                f"(they live in the core index or the "
                                f"installer's vetting log; decision, "
                                f"2026-11-21)")
        if meta.get("dir") != f"modules/{meta['_folder']}":
            findings.append(f"{mid}: module.yaml dir {meta.get('dir')!r} "
                            f"does not match its folder "
                            f"modules/{meta['_folder']}")
        if not (isinstance(mid, str) and mid.startswith(f"{library}/")
                and mid.count("/") == 1 and len(mid) > len(library) + 1):
            findings.append(f"{mid}: id is not a qualified "
                            f"{library}/<module> id")
        if interface is not None:
            compat = meta.get("kit_compat") or []
            if f"kit-{interface}" not in compat:
                findings.append(f"{mid}: kit_compat {compat} does not "
                                f"name kit-{interface}, the interface "
                                f"version the manifest declares — the "
                                f"wizard may not offer it")
        for dep in meta.get("depends_on") or []:
            if dep not in by_id and (not args.field
                                     or dep.startswith(f"{library}/")):
                findings.append(f"{mid}: depends_on names unknown "
                                f"module: {dep}")
        for deg in meta.get("degrades_without") or []:
            if "/" in deg and deg not in by_id and (not args.field
                    or deg.startswith(f"{library}/")):
                findings.append(f"{mid}: degrades_without names unknown "
                                f"module: {deg}")
        for dc in meta.get("data_classes") or []:
            if dc not in DATA_CLASSES:
                findings.append(f"{mid}: unknown data class: {dc}")
        for ac in meta.get("action_classes") or []:
            if ac not in ACTION_CLASSES:
                findings.append(f"{mid}: unknown action class: {ac}")
        declared = set()
        for entry in meta.get("files") or []:
            if not isinstance(entry, dict) or "path" not in entry \
                    or "class" not in entry:
                findings.append(f"{mid}: files entry is not a "
                                f"path/class pair: {entry!r}")
                continue
            declared.add(entry["path"])
            if entry["class"] not in FILE_CLASSES:
                findings.append(f"{mid}: file {entry['path']} has "
                                f"unknown class: {entry['class']}")
            rel = entry["path"]
            if os.path.isabs(rel) or ".." in rel.split("/"):
                findings.append(f"{mid}: declared file path escapes "
                                f"the module directory: {rel}")
                continue
            root = os.path.realpath(mdir)
            target = os.path.realpath(os.path.join(mdir, rel))
            if target != root and not target.startswith(root + os.sep):
                findings.append(f"{mid}: declared file path escapes "
                                f"the module directory: {rel} "
                                f"(resolves outside it)")
                continue
            if not os.path.isfile(os.path.join(mdir, rel)):
                findings.append(f"{mid}: declared file missing: {rel}")
        # The inverse direction: a file the package ships anywhere
        # in the module folder (the three core docs aside) that
        # module.yaml never declares is counted by the audit
        # counter but invisible to the catalog. The walk covers
        # the whole folder, not just templates/ and tools/, so a
        # shipped subtree like evals/ cannot hide (2026-12-02).
        shipped = set()
        if os.path.isdir(mdir):
            for dirpath, dirnames, filenames in os.walk(mdir):
                dirnames[:] = [x for x in dirnames
                               if x != "__pycache__"]
                for f in filenames:
                    if f.endswith(".pyc"):
                        continue
                    rel = os.path.relpath(os.path.join(dirpath, f), mdir)
                    if rel in ("MODULE.md", "VERIFY.md", "module.yaml"):
                        continue
                    shipped.add(rel)
        for rel in sorted(shipped - declared):
            findings.append(f"{mid}: shipped file not declared in "
                            f"module.yaml files: {rel}")
        for problem in module_yaml.check_parity(mdir):
            findings.append(f"{mid}: {problem}")

        module_md = os.path.join(mdir, "MODULE.md")
        verify_md = os.path.join(mdir, "VERIFY.md")
        text = ""
        if not os.path.isfile(module_md):
            findings.append(f"{mid}: MODULE.md missing")
        else:
            text = open(module_md, encoding="utf-8", errors="replace").read()
            head = "\n".join(text.splitlines()[:12])
            for token in ("Reads:", "Writes:", "Network:", "Jobs:"):
                if token not in head:
                    findings.append(f"{mid}: MODULE.md header missing {token}")
            if "## Install" not in text:
                findings.append(f"{mid}: MODULE.md has no Install section")
            for ref in sorted(set(BACKTICK.findall(text))):
                if ("/" in ref and (ref.startswith(("templates/", "tools/")))
                        or ref.endswith((".template.md", ".py"))):
                    if os.path.exists(os.path.join(mdir, ref)):
                        continue
                    # A bare filename may be a cross-module reference
                    # (e.g. module 03 amending module 02's brief
                    # template): it counts as present if it exists
                    # anywhere in the modules tree.
                    if "/" not in ref and any(
                            os.path.exists(os.path.join(repo, "modules", dd, ref))
                            for dd in on_disk):
                        continue
                    findings.append(f"{mid}: referenced file missing: {ref}")
        if not os.path.isfile(verify_md):
            findings.append(f"{mid}: VERIFY.md missing")
        else:
            vtext = open(verify_md, encoding="utf-8", errors="replace").read()
            if "## At install" not in vtext:
                findings.append(f"{mid}: VERIFY.md has no At install section")
            if "## Deferred" not in vtext:
                findings.append(f"{mid}: VERIFY.md has no Deferred section")
        if isinstance(mid, str):
            module_words[mid] = count_module_words(mdir)

    # Check 14: vendoring guard on modules that fetch images.
    if args.field:
        guarded = [m["dir"] for m in metas
                   if m.get("id") in VENDOR_GUARDED
                   and isinstance(m.get("dir"), str)]
    else:
        guarded = [g for g in VENDOR_GUARDED
                   if os.path.isdir(os.path.join(repo, g))]
    for rel_dir in guarded:
        findings.extend(tracked_image_findings(repo, rel_dir))

    # Check 15: learner-state guard on modules that write it.
    if args.field:
        state_dirs = [(m["dir"], STATE_GUARDED[m["id"]]) for m in metas
                      if m.get("id") in STATE_GUARDED
                      and isinstance(m.get("dir"), str)]
    else:
        state_dirs = [(g, pats) for g, pats in STATE_GUARDED.items()
                      if os.path.isdir(os.path.join(repo, g))]
    for rel_dir, pats in state_dirs:
        findings.extend(tracked_state_findings(repo, rel_dir, pats))

    for prof in profiles:
        for ref in prof.get("modules", []):
            if ref not in by_id:
                findings.append(f"profile {prof['id']}: references "
                                f"unknown module: {ref}")

    if not args.field:
        readme = open(os.path.join(repo, "README.md"),
                      encoding="utf-8").read()
        # The module table and the profile figure table live in
        # docs/details.md since PR #94 (README approachability
        # pass); it is their one canonical home — checks 4 and 6
        # read the tables there and nowhere else.
        details = open(os.path.join(repo, "docs", "details.md"),
                       encoding="utf-8").read()
        table_nums = sorted(set(re.findall(r"^\| (\d{2}) \|", details,
                                           re.M)))
        disk_nums = sorted(d.split("-")[0] for d in on_disk)
        if table_nums != disk_nums:
            findings.append(f"docs/details.md module table {table_nums} != "
                            f"module folders {disk_nums}")

    base_words = words(os.path.join(repo, "wizard", "SKILL.md")) \
        + words(manifest_path)
    actual_by_id = {}
    for prof in profiles:
        stated = int(prof.get("audit_words", 0))
        overlay, overlay_findings = platform_file_words(repo, prof)
        findings.extend(overlay_findings)
        actual = base_words + overlay + sum(module_words.get(m, 0)
                                            for m in prof.get("modules", []))
        actual_by_id[prof.get("id")] = actual
        if stated and abs(actual - stated) > 0.10 * stated:
            findings.append(f"profile {prof['id']}: audit_words {stated} "
                            f"vs recomputed {actual} (>10% drift)")
        notes.append(f"profile {prof['id']}: audit cost {actual} words "
                     f"(manifest says {stated})")

    if not args.field:
        # Check 6: docs/details.md table figures and README prose
        # figure == manifest / recomputed figures.
        table_figs = {}
        for label, pat in (("starter", r"\*\*Starter\*\*"),
                           ("standard", r"\*\*Standard\*\*"),
                           ("grok", r"\*\*Grok Bot\*\*"),
                           ("openbot", r"\*\*OpenBot\*\*"),
                           ("gemini", r"\*\*Gemini Tasks\*\*"),
                           ("everything", r"Everything")):
            m = re.search(pat + r"[^|\n]*\|[^|\n]*\|[^|\n]*~\s*([\d,]+)\s*words",
                          details)
            if m:
                table_figs[label] = int(m.group(1).replace(",", ""))
        stated_by_id = {p["id"]: int(p.get("audit_words", 0))
                        for p in profiles}
        for label in ("starter", "standard", "grok", "openbot",
                      "gemini"):
            if label not in stated_by_id and label not in table_figs:
                continue  # profile not in this manifest; nothing to check
            if label not in stated_by_id:
                findings.append(f"docs/details.md: prints a {label} figure but "
                                f"the manifest has no {label} profile")
                continue
            if label not in table_figs:
                findings.append(f"docs/details.md: no audit figure found for {label}")
            elif table_figs[label] != stated_by_id.get(label):
                findings.append(f"docs/details.md {label} figure {table_figs[label]} "
                                f"!= manifest audit_words {stated_by_id.get(label)}")
        everything = round100(base_words + sum(module_words.values()))
        if "everything" not in table_figs:
            findings.append("docs/details.md: no audit figure found for everything")
        elif table_figs["everything"] != everything:
            findings.append(f"docs/details.md everything figure {table_figs['everything']} "
                            f"!= recomputed {everything}")
        # The everything figure also appears in README prose ("on
        # the order of N words"); prose figures went stale twice
        # before this check covered them (2026-12-01).
        mp = re.search(r"on the order of\s+([\d,]+)\s+words", readme)
        if not mp and "everything" in table_figs:
            findings.append("README: no prose everything figure found "
                            "— the prose-figure guard cannot check it")
        elif mp and int(mp.group(1).replace(",", "")) != everything:
            findings.append(f"README prose everything figure "
                            f"{mp.group(1).replace(',', '')} "
                            f"!= recomputed {everything}")
        notes.append(f"everything: audit cost {everything} words (rounded)")
        # Check 8: the wizard's printed reading figures.
        wf, wn = wizard_figure_findings(
            os.path.join(repo, "wizard", "SKILL.md"), actual_by_id,
            module_words, {m["_folder"][:2]: m.get("id")
                           for m in metas}, everything)
        findings.extend(wf)
        notes.extend(wn)
        # Check 9: worked examples recomputed by the module's scorer.
        ef, en = worked_example_findings(repo, by_id)
        findings.extend(ef)
        notes.extend(en)
        # Check 10: labeled audit figures printed in CONTRIBUTING
        # and docs/ must match the recomputed figures — a figure
        # copied into prose goes stale silently (CONTRIBUTING
        # carried 27,700/35,600 long after the tree moved;
        # 2026-12-02). docs/skill-harbor-listing.md is exempt by
        # name: a parked submission draft whose figures refresh
        # only if the submission revives.
        doc_figs = {"starter": round100(actual_by_id.get("starter", 0)),
                    "standard": round100(actual_by_id.get("standard", 0)),
                    "everything": everything}
        doc_files = [os.path.join(repo, "CONTRIBUTING.md")]
        docs_dir = os.path.join(repo, "docs")
        if os.path.isdir(docs_dir):
            doc_files += [os.path.join(docs_dir, f)
                          for f in sorted(os.listdir(docs_dir))
                          if f.endswith(".md")
                          and f != "skill-harbor-listing.md"]
        # Two shapes only, both comma-grouped (kit-pr55-review):
        # figure-first "35,600 (Standard)" / "27,700 words
        # (Starter)", and label-first "Standard ~57,500 words".
        # Comma-grouping keeps years out; the narrow shapes keep
        # composite figures ("Standard (about 65,000 with module
        # 11 added)") from false-positiving. Bolded table rows
        # ("| **Starter** | … | ~34,900 words |") are not covered
        # here — those table rows are check 6. The docs walk is
        # intentionally non-recursive: docs/ subfolders are
        # examples and patterns, not printed-figure surfaces.
        fig_first = re.compile(
            r"(?i)(\d{1,3}(?:,\d{3})+)(?:\s+words)?\s*"
            r"\((starter|standard|everything)\)")
        label_first = re.compile(
            r"(?i)\b(starter|standard|everything)\b\s*~\s*"
            r"(\d{1,3}(?:,\d{3})+)")
        for path in doc_files:
            if not os.path.isfile(path):
                continue
            text = open(path, encoding="utf-8", errors="replace").read()
            hits = [(m.group(2).lower(),
                     int(m.group(1).replace(",", "")))
                    for m in fig_first.finditer(text)]
            hits += [(m.group(1).lower(),
                      int(m.group(2).replace(",", "")))
                     for m in label_first.finditer(text)]
            for label, got in hits:
                if got != doc_figs[label]:
                    findings.append(
                        f"{os.path.relpath(path, repo)}: {label} "
                        f"figure {got} != recomputed "
                        f"{doc_figs[label]}")
        # Check 11: twin skills across platform packs (the same
        # skill name shipped by two packs) must keep the same
        # structure — frontmatter name, H1, numbered-step count.
        # Wording differs per platform by design; structure
        # drifting silently is the failure (2026-12-02).
        twins = {}
        plat_dir = os.path.join(repo, "platforms")
        if os.path.isdir(plat_dir):
            for pack in sorted(os.listdir(plat_dir)):
                sdir = os.path.join(plat_dir, pack, "template",
                                    "skills")
                if not os.path.isdir(sdir):
                    continue
                for skill in sorted(os.listdir(sdir)):
                    spath = os.path.join(sdir, skill, "SKILL.md")
                    if not os.path.isfile(spath):
                        continue
                    stext = open(spath, encoding="utf-8",
                                 errors="replace").read()
                    name_m = re.search(r"^name:\s*(\S+)", stext, re.M)
                    h1_m = re.search(r"^#\s+(.+)$", stext, re.M)
                    twins.setdefault(skill, []).append((
                        pack,
                        name_m.group(1) if name_m else None,
                        h1_m.group(1).strip() if h1_m else None,
                        len(re.findall(r"^[0-9]+\.\s", stext, re.M))))
        for skill, entries in sorted(twins.items()):
            if len(entries) < 2:
                continue
            shapes = {(n, h, c) for _, n, h, c in entries}
            if len(shapes) > 1:
                detail = "; ".join(
                    f"{p}: name={n} h1={h!r} steps={c}"
                    for p, n, h, c in entries)
                findings.append(
                    f"twin skill {skill}: structure differs across "
                    f"platform packs ({detail})")
        # Check 12: a module in a default profile (Starter or
        # Standard — the profiles a stranger is offered first)
        # must carry a rehearsal pin in rehearsed_at. Module 14
        # shipped in Standard unrehearsed; the staleness report
        # only noted it (2026-12-02). A pin is a hex token the
        # staleness report can resolve; changed-since is fine,
        # never-rehearsed is not.
        default_mods = set()
        for prof in profiles:
            if prof.get("id") in ("starter", "standard"):
                default_mods.update(prof.get("modules") or [])
        has_git = os.path.exists(os.path.join(repo, ".git"))
        for meta in metas:
            if meta.get("id") not in default_mods:
                continue
            ra = str(meta.get("rehearsed_at") or "")
            if has_git:
                pinned = resolve_pin(repo, ra) is not None
            else:
                # No git to resolve against: the bare regex is
                # the fallback (a hex word can false-positive,
                # which is why git checkouts resolve for real).
                pinned = bool(re.findall(r"\b[0-9a-f]{7,40}\b", ra))
            if not pinned:
                findings.append(
                    f"{meta['id']}: in a default profile but "
                    f"rehearsed_at records no rehearsal pin — "
                    f"rehearse it or remove it from the profile")
        # Check 13: the procedures template names the three
        # effect classes (module 00 §2 / module 15's ledger).
        # The classes are the declaration surface for the
        # don't-repeat-irreversible rule; a template that stops
        # naming them silently retires the discipline.
        tpl = os.path.join(
            repo, "modules", "00-core-procedures", "templates",
            "OPERATING_PROCEDURES.template.md")
        if os.path.isdir(os.path.join(
                repo, "modules", "00-core-procedures")) \
                and not os.path.isfile(tpl):
            findings.append(
                "OPERATING_PROCEDURES template: missing — §2 "
                "declares the three effect classes there")
        elif os.path.isfile(tpl):
            ttext = open(tpl, encoding="utf-8",
                         errors="replace").read()
            for cls in ("`read`", "`idempotent_write`",
                        "`non_retryable_external`"):
                if cls not in ttext:
                    findings.append(
                        f"OPERATING_PROCEDURES template: effect "
                        f"class {cls} not named — §2 declares "
                        f"all three")
    for mid in sorted(module_words, key=module_words.get, reverse=True):
        notes.append(f"module words: {mid} {module_words[mid]}")

    # Check 7: the generated catalog is fresh, and the advisories
    # pair is honest (advisories.json exists exactly when its
    # source does, and its entries validate).
    import json as _json
    directory_path = os.path.join(repo, "directory.json")
    advisories_src = os.path.join(repo, "advisories.yaml")
    advisories_path = os.path.join(repo, "advisories.json")
    if os.path.isfile(advisories_src):
        try:
            adv_doc = module_yaml.parse_file(advisories_src)
            import build_directory as _bd
            for problem in _bd.validate_advisories(
                    adv_doc.get("advisories") or [],
                    set(by_id), library):
                findings.append(f"advisories.yaml: {problem}")
        except module_yaml.ModuleYamlError as exc:
            findings.append(f"advisories.yaml: {exc}")
    if not args.field and not os.path.isfile(directory_path):
        findings.append("directory.json is missing — the catalog is "
                        "generated from the module records, not "
                        "optional; regenerate it with "
                        "tools/build_directory.py and commit it")
    if os.path.isfile(directory_path):
        try:
            on_disk_dir = _json.load(open(directory_path,
                                          encoding="utf-8"))
            import build_directory as _bd
            fresh_dir, fresh_adv = _bd.build_payloads(
                repo, library, on_disk_dir.get("generated_from"))
            if _json.dumps(fresh_dir, sort_keys=True) != \
                    _json.dumps(on_disk_dir, sort_keys=True):
                findings.append("directory.json is stale — it differs "
                                "from what tools/build_directory.py "
                                "regenerates from the current records; "
                                "regenerate and commit it")
            gen = on_disk_dir.get("generated_from")
            if isinstance(gen, str) \
                    and re.fullmatch(r"[0-9a-f]{40}", gen) \
                    and os.path.exists(os.path.join(repo, ".git")):
                def _git(*argv):
                    try:
                        r = subprocess.run(["git", "-C", repo, *argv],
                                           capture_output=True,
                                           text=True, timeout=30)
                    except (OSError, subprocess.SubprocessError):
                        return None
                    return r.stdout if r.returncode == 0 else None

                if _git("rev-parse", "--verify", "--quiet",
                        gen + "^{commit}") is not None:
                    changed = _git("diff", "--name-only", gen, "HEAD",
                                   "--", "modules",
                                   "advisories.yaml") or ""
                    dirty = _git("status", "--porcelain", "--",
                                 "modules", "advisories.yaml") or ""
                    # One count per file: a file both changed
                    # since the pin and dirty in the worktree is
                    # still one record file.
                    paths = {l.strip() for l in changed.splitlines()
                             if l.strip()}
                    for l in dirty.splitlines():
                        if not l.strip():
                            continue
                        p = l[3:].strip()
                        if " -> " in p:
                            p = p.split(" -> ", 1)[1]
                        paths.add(p.strip('"'))
                    n = len(paths)
                    if n:
                        findings.append(
                            "module records changed after "
                            "directory.json's generated_from pin "
                            f"({gen[:7]}): {n} record file(s) "
                            "differ from the pinned commit — "
                            "regenerate the catalog so its pin "
                            "names the records it was built from")
            if os.path.isfile(advisories_src):
                if not os.path.isfile(advisories_path):
                    findings.append("advisories.yaml exists but "
                                    "advisories.json is missing — "
                                    "regenerate it")
                elif _json.dumps(fresh_adv, sort_keys=True) != \
                        _json.dumps(_json.load(open(
                            advisories_path, encoding="utf-8")),
                            sort_keys=True):
                    findings.append("advisories.json is stale — "
                                    "regenerate it with "
                                    "tools/build_directory.py")
            elif os.path.isfile(advisories_path):
                findings.append("advisories.json exists but "
                                "advisories.yaml does not — the "
                                "generator never fabricates a channel; "
                                "remove the generated file or add "
                                "the source")
        except Exception as exc:  # BuildError or bad JSON on disk
            findings.append(f"catalog freshness check failed: {exc}")
    elif os.path.isfile(advisories_path) and \
            not os.path.isfile(advisories_src):
        findings.append("advisories.json exists but advisories.yaml "
                        "does not — the generator never fabricates "
                        "a channel")

    stale = staleness_lines(repo, metas)

    lines = [f"run_receipt: modules={len(metas)} profiles={len(profiles)} "
             f"findings={len(findings)}"]
    lines += [f"- [finding] {f}" for f in findings]
    lines += [f"- [note] {n}" for n in notes]
    if stale:
        lines.append("rehearsal staleness (informational, not findings):")
        lines += [f"- [staleness] {s}" for s in stale]
    if not findings:
        lines.append("No findings.")
    out = "\n".join(lines)
    print(out)
    if args.report:
        with open(args.report, "w", encoding="utf-8") as fh:
            fh.write(out + "\n")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
