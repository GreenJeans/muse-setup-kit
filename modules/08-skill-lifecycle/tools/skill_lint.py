#!/usr/bin/env python3
"""skill_lint.py — read-only frontmatter/descriptor linter for module 08 (Full).

Pattern 5's description hygiene, checked mechanically over a skills
folder (one `<name>/SKILL.md` per skill; dot-folders such as
`.archive/` are skipped). Stdlib only, no network, read-only: it
writes nothing but its report on stdout. It is deliberately separate
from stage_check.py, which moves expired staged proposals and reads
only their `Staged:` dates.

Checks, per skill:
  - frontmatter present (a `---` block opening the file), with a
    non-empty `name` and `description`, no key given twice, and no
    malformed quoted value (an unclosed quote, an unescaped inner
    quote, or text after the closing quote);
  - `name` equals the skill's folder name;
  - colons quoted: a plain (unquoted, non-block) value containing
    `: ` or ` #`, or ending in `:`, is a finding — YAML reads it as
    a mapping or a comment, and the description silently changes;
    so is a plain value opening with a YAML indicator character;
  - no two skills carry the same description (whitespace and case
    folded) — an exact duplicate is an overlap no rerun can fix.

With --catalog, the platform's skill catalog as exported by the
installer (JSON, shape below), also:
  - every skill on disk has a catalog entry, and every entry a skill;
  - the frontmatter description mirrors the catalog descriptor
    (compared with whitespace folded);
  - the title + category + include_in_prompt triple is complete:
    title and category non-empty strings, include_in_prompt a
    boolean; where the frontmatter carries any of the three, it
    matches the catalog.

  {"skills": {"<name>": {"descriptor": "...", "title": "...",
                         "category": "...", "include_in_prompt": true}}}

Usage:
  skill_lint.py --skills-dir <dir> [--catalog catalog.json] [--json]

Exit code: 0 = no findings, 1 = findings, 2 = bad arguments.
"""
import argparse
import json
import os
import re
import sys

KEY_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*):(?:\s+(.*))?$")
DQ_RE = re.compile(r'^"(?:[^"\\]|\\.)*"$')
SQ_RE = re.compile(r"^'(?:[^']|'')*'$")
INDICATORS = ",[]{}#&*!|>%@`"
TRIPLE = ("title", "category", "include_in_prompt")


def fold(s):
    return " ".join(str(s).split()).casefold()


def unquote(value):
    """Return (text, quoted) for a single-line scalar."""
    if len(value) >= 2 and value[0] == value[-1] == '"':
        try:
            return json.loads(value), True
        except ValueError:
            return value[1:-1], True
    if len(value) >= 2 and value[0] == value[-1] == "'":
        return value[1:-1].replace("''", "'"), True
    return value, False


def parse_frontmatter(text):
    """Return (fields, problems). fields maps key -> (value, style);
    style is 'quoted', 'block', or 'plain'."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, ["no frontmatter: the file does not open with ---"]
    try:
        end = next(i for i in range(1, len(lines))
                   if lines[i].strip() == "---")
    except StopIteration:
        return None, ["frontmatter is not closed with ---"]
    fields, problems, i = {}, [], 1
    while i < end:
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        m = KEY_RE.match(line)
        if not m or line[0].isspace():
            problems.append(f"frontmatter line {i + 1} is not a "
                            f"top-level key: {line.strip()!r}")
            i += 1
            continue
        key, raw = m.group(1), (m.group(2) or "").rstrip()
        if key in fields:
            problems.append(f"frontmatter line {i + 1}: duplicate key "
                            f"{key!r} — YAML keeps one value and the "
                            f"other is silently lost")
        cont = []
        j = i + 1
        while j < end and (lines[j][:1].isspace() or not lines[j].strip()):
            cont.append(lines[j].strip())
            j += 1
        while cont and not cont[-1]:
            cont.pop()
        if raw[:1] in ("|", ">"):
            sep = "\n" if raw[0] == "|" else " "
            fields[key] = (sep.join(cont).strip(), "block")
        elif raw[:1] in ('"', "'"):
            joined = " ".join([raw] + [c for c in cont if c])
            pattern = DQ_RE if raw[0] == '"' else SQ_RE
            if not pattern.match(joined):
                problems.append(f"frontmatter line {i + 1}: {key} is a "
                                f"malformed or unclosed quoted value — "
                                f"close the quote, escape inner quotes, "
                                f"and put nothing after it")
            fields[key] = (unquote(joined)[0], "quoted")
        else:
            joined = " ".join([raw] + [c for c in cont if c]).strip()
            fields[key] = (joined, "plain")
        i = j
    return fields, problems


def plain_hazard(value):
    if ": " in value or value.endswith(":"):
        return "contains an unquoted colon"
    if " #" in value:
        return "contains an unquoted ' #' (YAML reads a comment)"
    if value[:1] in "-?:":
        # A plain scalar may open with these only before a non-space.
        if value[1:2] in ("", " "):
            return f"opens with the YAML indicator {value[0]!r}"
    elif value[:1] in INDICATORS:
        return f"opens with the YAML indicator {value[0]!r}"
    return None


def lint(skills_dir, catalog=None):
    findings, skills = [], {}
    for name in sorted(os.listdir(skills_dir)):
        path = os.path.join(skills_dir, name)
        if name.startswith(".") or not os.path.isdir(path):
            continue
        skill_md = os.path.join(path, "SKILL.md")
        if not os.path.isfile(skill_md):
            findings.append((name, "no-skill-file", "folder has no SKILL.md"))
            continue
        with open(skill_md, encoding="utf-8", errors="replace") as fh:
            fields, problems = parse_frontmatter(fh.read())
        for p in problems:
            findings.append((name, "frontmatter", p))
        if fields is None:
            continue
        skills[name] = fields
        for key in ("name", "description"):
            if key not in fields or not fields[key][0].strip():
                findings.append((name, f"missing-{key}",
                                 f"frontmatter has no non-empty {key}"))
        if "name" in fields and fields["name"][0].strip() \
                and fields["name"][0].strip() != name:
            findings.append((name, "name-mismatch",
                             f"frontmatter name {fields['name'][0]!r} "
                             f"!= folder name {name!r}"))
        for key, (value, style) in sorted(fields.items()):
            if style == "plain":
                hazard = plain_hazard(value)
                if hazard:
                    findings.append((name, "quote-value",
                                     f"{key} {hazard} — quote it"))
    by_desc = {}
    for name, fields in skills.items():
        d = fields.get("description", ("", ""))[0]
        if d.strip():
            by_desc.setdefault(fold(d), []).append(name)
    for names in sorted(by_desc.values()):
        if len(names) > 1:
            for name in names:
                others = ", ".join(n for n in names if n != name)
                findings.append((name, "duplicate-description",
                                 f"same description as {others}"))
    if catalog is not None:
        findings += lint_catalog(skills, catalog)
    findings.sort()
    return {"skills": len(skills),
            "findings": [{"skill": s, "check": c, "detail": d}
                         for s, c, d in findings]}


def lint_catalog(skills, catalog):
    out = []
    entries = catalog.get("skills") if isinstance(catalog, dict) else None
    if not isinstance(entries, dict):
        return [("(catalog)", "catalog-shape",
                 "catalog JSON needs a top-level \"skills\" object")]
    for name in sorted(set(skills) - set(entries)):
        out.append((name, "not-in-catalog", "no catalog entry"))
    for name in sorted(set(entries) - set(skills)):
        out.append((name, "catalog-orphan",
                    "catalog entry with no skill folder on disk"))
    for name in sorted(set(skills) & set(entries)):
        entry, fields = entries[name], skills[name]
        if not isinstance(entry, dict):
            out.append((name, "catalog-shape", "entry is not an object"))
            continue
        desc = fields.get("description", ("", ""))[0]
        if fold(entry.get("descriptor", "")) != fold(desc):
            out.append((name, "descriptor-drift",
                        "frontmatter description does not mirror the "
                        "catalog descriptor"))
        for key in ("title", "category"):
            v = entry.get(key)
            if not isinstance(v, str) or not v.strip():
                out.append((name, "triple-incomplete",
                            f"catalog {key} missing or empty"))
        if not isinstance(entry.get("include_in_prompt"), bool):
            out.append((name, "triple-incomplete",
                        "catalog include_in_prompt is not true/false"))
        for key in TRIPLE:
            if key in fields and key in entry:
                fm = fields[key][0].strip()
                cat = entry[key]
                cat_s = str(cat).lower() if isinstance(cat, bool) \
                    else str(cat).strip()
                if (fm.lower() if isinstance(cat, bool) else fm) != cat_s:
                    out.append((name, "triple-drift",
                                f"frontmatter {key} {fm!r} != catalog "
                                f"{cat!r}"))
    return out


def main():
    ap = argparse.ArgumentParser(
        description="Read-only frontmatter/descriptor linter (module 08, Full).")
    ap.add_argument("--skills-dir", required=True)
    ap.add_argument("--catalog")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    root = os.path.abspath(os.path.expanduser(args.skills_dir))
    if not os.path.isdir(root):
        print(f"error: skills dir not found: {root}", file=sys.stderr)
        return 2
    catalog = None
    if args.catalog:
        try:
            with open(os.path.expanduser(args.catalog),
                      encoding="utf-8") as fh:
                catalog = json.load(fh)
        except (OSError, ValueError) as exc:
            print(f"error: catalog unreadable: {exc}", file=sys.stderr)
            return 2
    report = lint(root, catalog)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"skill_lint: skills={report['skills']} "
              f"findings={len(report['findings'])}")
        for f in report["findings"]:
            print(f"- {f['skill']}: {f['check']}: {f['detail']}")
        if not report["findings"]:
            print("No findings.")
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
