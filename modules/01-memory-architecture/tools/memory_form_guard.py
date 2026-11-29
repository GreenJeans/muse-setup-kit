#!/usr/bin/env python3
"""Reference form guard for the Muse Setup Kit (module 01).

Background write paths (consolidation passes, briefs, other jobs that
touch the store) are trusted for content, never for form. This guard
compares the working tree against git HEAD and repairs FORM ONLY,
verbatim from HEAD, reversing uncommitted edits that strip schema form:

  R1  a page that is schema_version 1 in HEAD keeps all four rule-4
      frontmatter fields live (schema_version, last_verified, sources,
      claims_requiring_verification) — missing fields are re-inserted
      verbatim from HEAD's frontmatter lines.
  R2  the long-term file's ## Superseded: every entry in HEAD is
      present live — missing entries are re-appended verbatim, in HEAD
      order, at the end of the section.
  R4  a ## History / ## Superseded section present in HEAD but absent
      live — on a schema_version 1 page, or the long-term file's
      ## Superseded — is restored verbatim (whole block, heading
      included) at the end of the live file.

Report-only (never auto-repaired):
  - R3: a person/group page whose frontmatter lacks schema_version 1 —
    a newly created legacy page. Detection only; conversion is a
    separate, deliberate pass.
  - version-stamp disagreement across the schema file, the procedures
    summary, and the long-term file's header.

The guard never adds, removes, or rewords content. A repair that
cannot be written (a read-only mount, a file tool that owns the file)
is recorded as blocked with the exact verbatim payload in the JSON
report, for the operator or the owning tool to apply.

Every run writes a JSON report and one receipt line. Exit 0 = clean
or repaired; 1 = blocked or report-only findings need attention;
2 = the guard itself failed (and a FAILED receipt is written).

Usage:
  memory_form_guard.py [--workspace DIR] [--dry-run]
The default workspace is the folder two levels above this script
(it installs at <workspace>/tools/), never the home directory — the
same convention as the linter, for the same reason. The store is
<workspace>/memory; the long-term file is <workspace>/memory/MEMORY.md;
reports land in <workspace>/memory/reports/.
This is a starting point — adapt paths to your store.
"""
import argparse, datetime, json, os, re, subprocess, sys

FIELDS = ["schema_version", "last_verified", "sources",
          "claims_requiring_verification"]
STAMP_RE = re.compile(r"memory\s+schema\s+(v[\d.]+)\s+\((\d{4}-\d{2}-\d{2})\)")


def install_workspace():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def cli_workspace():
    """The --workspace value from the command line, for the FAILED
    receipt path: a failure receipt belongs to the store the run was
    pointed at, not the install default."""
    argv = sys.argv[1:]
    for i, a in enumerate(argv):
        if a == "--workspace" and i + 1 < len(argv):
            return argv[i + 1]
        if a.startswith("--workspace="):
            return a.split("=", 1)[1]
    return install_workspace()


def git_show(root, path):
    r = subprocess.run(["git", "-C", root, "show", f"HEAD:{path}"],
                       capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def read_live(root, rel):
    p = os.path.join(root, rel)
    return open(p, encoding="utf-8").read() if os.path.exists(p) else None


def frontmatter_lines(text):
    if not text or not text.startswith("---"):
        return []
    end = text.find("\n---", 3)
    return text[3:end].splitlines() if end != -1 else []


def field_line(lines, field):
    for ln in lines:
        if re.match(rf"^{field}:", ln.strip()):
            return ln
    return None


def field_block(lines, field):
    """The field's full verbatim block: its key line plus any indented
    continuation lines (a multi-line `sources:` list, a wrapped flow
    value). A new field starts at column 0; anything indented belongs
    to the field above it."""
    for i, ln in enumerate(lines):
        if re.match(rf"^{field}:", ln.strip()):
            block = [ln]
            for nxt in lines[i + 1:]:
                if nxt[:1] in (" ", "\t"):
                    block.append(nxt)
                else:
                    break
            return block
    return None


def superseded_entries(text):
    """Entries of the ## Superseded section. An entry starts at a
    "- " line and includes any indented continuation lines (a wrapped
    entry restores whole, not just its first line)."""
    if not text:
        return []
    m = re.search(r"^## Superseded\s*\n(.*?)(?=^## |\Z)", text,
                  flags=re.M | re.S)
    if not m:
        return []
    entries, current = [], None
    for ln in m.group(1).splitlines():
        if ln.startswith("- "):
            if current is not None:
                entries.append("\n".join(current))
            current = [ln]
        elif current is not None and ln[:1] in (" ", "\t") and ln.strip():
            current.append(ln)
    if current is not None:
        entries.append("\n".join(current))
    return entries


def section_titles(text):
    return [t.strip().lower()
            for t in re.findall(r"^##\s+(.+)$", text or "", flags=re.M)]


def section_block(text, title):
    """Verbatim `## <title>` block (heading + body to next ## or EOF)."""
    if not text:
        return None
    m = re.search(rf"^##\s+{re.escape(title)}\s*\n(.*?)(?=^## |\Z)", text,
                  flags=re.M | re.S | re.I)
    if not m:
        return None
    heading = re.search(rf"^##\s+{re.escape(title)}\s*$", text,
                        flags=re.M | re.I).group(0)
    return heading + "\n" + m.group(1).rstrip("\n") + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workspace", default=install_workspace())
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    root = args.workspace
    dry = args.dry_run
    out_dir = os.path.join(root, "memory", "reports")
    receipts = os.path.join(out_dir, "run-receipts.log")
    repairs, blocked, report_only = [], [], []

    def write_live(rel, text, check, payload):
        try:
            with open(os.path.join(root, rel), "w", encoding="utf-8") as fh:
                fh.write(text)
            return True
        except OSError as e:
            blocked.append({"check": check, "where": rel,
                            "error": str(e), "payload": payload})
            return False

    # --- discover schema_version 1 pages from HEAD ---
    ls = subprocess.run(
        ["git", "-C", root, "ls-tree", "-r", "--name-only", "HEAD",
         "--", "memory/people", "memory/groups"],
        capture_output=True, text=True)
    if ls.returncode != 0:
        raise RuntimeError(
            f"git ls-tree failed in {root} (not a git workspace?): "
            f"{ls.stderr.strip()}")
    listing = ls.stdout.splitlines()
    v1_pages = []
    for rel in listing:
        if rel.endswith(".md") and "INDEX" not in rel:
            head = git_show(root, rel)
            sv = field_line(frontmatter_lines(head), "schema_version")
            if sv and sv.split(":", 1)[1].strip() == "1":
                v1_pages.append(rel)

    # --- R1: frontmatter fields on v1 pages; R4: dropped sections ---
    for rel in v1_pages:
        head, live = git_show(root, rel), read_live(root, rel)
        if live is None:
            report_only.append({"check": "page_missing", "where": rel,
                                "detail": "v1 page in HEAD missing live"})
            continue
        head_fm, live_fm = frontmatter_lines(head), frontmatter_lines(live)
        missing = [f for f in FIELDS
                   if field_line(head_fm, f) and not field_line(live_fm, f)]
        if missing and not live_fm:
            # No frontmatter block live: there is nowhere safe to
            # re-insert (the first "---" in the file may be body
            # content). Report-only; never insert into the body.
            report_only.append(
                {"check": "R1_no_frontmatter", "where": rel,
                 "detail": "live page has no frontmatter block; R1 "
                           "skipped for fields: " + ", ".join(missing)})
            missing = []
        if missing:
            blocks = {f: field_block(head_fm, f) for f in missing}
            lines = live.split("\n")
            for f in missing:
                if f == "schema_version":
                    lines[1:1] = blocks[f]
                else:
                    close = next((i for i in range(1, len(lines))
                                  if lines[i].strip() == "---"), None)
                    if close is None:
                        break
                    lines[close:close] = blocks[f]
            candidate = "\n".join(lines)
            payload = ["\n".join(blocks[f]) for f in missing]
            if dry or write_live(rel, candidate, "R1_frontmatter", payload):
                # Recorded (and live state advanced) only once the
                # write has actually landed; a failed write leaves
                # `live` untouched for the R4 checks below.
                for f in missing:
                    repairs.append({"check": "R1_frontmatter", "where": rel,
                                    "field": f,
                                    "verbatim": "\n".join(blocks[f])})
                live = candidate
        for sec in ("history", "superseded"):
            if sec in section_titles(head) and sec not in section_titles(live):
                block = section_block(head, sec)
                if block is None:
                    report_only.append(
                        {"check": "section_dropped", "where": rel,
                         "detail": f"## {sec} present in HEAD, absent live "
                                   "— block extraction failed"})
                    continue
                new_live = live.rstrip("\n") + "\n\n" + block
                if dry or write_live(rel, new_live, "R4_section_restore",
                                     [block]):
                    repairs.append({"check": "R4_section_restore",
                                    "where": rel, "section": sec,
                                    "verbatim": block})
                    live = new_live

    # --- R2/R4: long-term file Superseded entries / whole section ---
    rel = "memory/MEMORY.md"
    head, live = git_show(root, rel), read_live(root, rel)
    if head is not None and live is not None:
        if "superseded" in section_titles(head) \
                and "superseded" not in section_titles(live):
            block = section_block(head, "superseded")
            if block is None:
                report_only.append(
                    {"check": "section_dropped", "where": rel,
                     "detail": "## Superseded present in HEAD, absent live "
                               "— block extraction failed"})
            else:
                new_live = live.rstrip("\n") + "\n\n" + block
                if dry or write_live(rel, new_live, "R4_section_restore",
                                     [block]):
                    repairs.append({"check": "R4_section_restore",
                                    "where": rel, "section": "superseded",
                                    "verbatim": block})
                    live = new_live
        else:
            head_entries = superseded_entries(head)
            live_entries = superseded_entries(live)
            missing_entries = [e for e in head_entries
                               if e not in live_entries]
            if missing_entries:
                m = re.search(r"^## Superseded\s*\n(.*?)(?=^## |\Z)", live,
                              flags=re.M | re.S)
                if m:
                    insert_at = m.end(1)
                    new_live = (live[:insert_at].rstrip("\n") + "\n"
                                + "\n".join(missing_entries) + "\n"
                                + live[insert_at:])
                    if dry or write_live(rel, new_live, "R2_superseded",
                                         missing_entries):
                        for e in missing_entries:
                            repairs.append({"check": "R2_superseded",
                                            "where": rel, "verbatim": e})
                        live = new_live

    # --- R3: new legacy pages (report-only) ---
    for base in ("memory/people", "memory/groups"):
        d = os.path.join(root, base)
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.endswith(".md") or "INDEX" in fn:
                continue
            rel = f"{base}/{fn}"
            if rel in v1_pages:
                continue  # a stripped schema_version there is R1's repair
            sv = field_line(frontmatter_lines(read_live(root, rel)),
                            "schema_version")
            if not (sv and sv.split(":", 1)[1].strip() == "1"):
                report_only.append(
                    {"check": "R3_new_legacy_page", "where": rel,
                     "detail": "page lacks schema_version 1 frontmatter "
                               "— input for a conversion pass"})

    # --- stamps (report-only) ---
    stamps = {}
    for name, p in (("SCHEMA", "memory/SCHEMA.md"),
                    ("PROCEDURES", "OPERATING_PROCEDURES.md"),
                    ("MEMORY", "memory/MEMORY.md")):
        mm = STAMP_RE.search(read_live(root, p) or "")
        stamps[name] = mm.group(0) if mm else None
    if len(set(v for v in stamps.values() if v)) > 1 \
            or any(v is None for v in stamps.values()):
        report_only.append({"check": "stamps", "where": "all",
                            "detail": f"stamps: {stamps}"})

    # --- report + receipt ---
    os.makedirs(out_dir, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y-%m-%d-%H%M")
    report = {"run_at": datetime.datetime.now().isoformat(timespec="seconds"),
              "mode": "dry-run" if dry else "live",
              "workspace": root,
              "v1_pages_checked": v1_pages,
              "repairs": repairs, "blocked": blocked,
              "report_only": report_only}
    path = os.path.join(out_dir, f"guard-{stamp}.json")
    with open(path, "w") as fh:
        json.dump(report, fh, indent=2)
    with open(receipts, "a") as fh:
        fh.write(json.dumps(
            {"ts": report["run_at"], "job": "memory-form-guard",
             "status": "ok" if not blocked else "blocked",
             "mode": report["mode"], "repairs": len(repairs),
             "blocked": len(blocked), "report_only": len(report_only),
             "report": path}) + "\n")
    print(json.dumps(report, indent=2))
    print(f"\nReport: {path}")
    return 1 if (blocked or report_only) else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        try:
            ws = cli_workspace()
            rp = os.path.join(ws, "memory", "reports", "run-receipts.log")
            os.makedirs(os.path.dirname(rp), exist_ok=True)
            with open(rp, "a") as fh:
                fh.write(json.dumps(
                    {"ts": datetime.datetime.now().isoformat(
                        timespec="seconds"),
                     "job": "memory-form-guard", "status": "FAILED",
                     "error": str(e)}) + "\n")
        except Exception:
            pass
        print(f"GUARD FAILED: {e}", file=sys.stderr)
        sys.exit(2)
