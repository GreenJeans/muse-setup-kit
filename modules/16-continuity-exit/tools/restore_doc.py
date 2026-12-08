#!/usr/bin/env python3
"""RESTORE.md generator — module 16 (Continuity & exit).

Read-only, offline, stdlib only. Renders a backup set's RESTORE.md from
its MANIFEST.json. pack.py calls it for every set; run it by hand to
re-render one. RESTORE.md is a generated output: never edit it — change
the inventory and pack again.

Usage:
  restore_doc.py MANIFEST.json
      Print RESTORE.md for that set on stdout.

Until the manifest's restore_rehearsed_at is set (the inventory's
`restore_rehearsed_at` line, written only after a real restore
rehearsal on this host) with a real YYYY-MM-DD date, the document opens
with an UNTESTED banner; any other value keeps the banner.

Exit 0 ok, 2 usage or unreadable manifest.
"""
import json, os, sys
from datetime import datetime

BANNER = ("> **UNTESTED.** This restore procedure has never been rehearsed on this host. "
          "Until a real restore into a scratch location has been run and diffed against "
          "the live data, treat every step below as a plan, not a proven path.")


def rehearsed(val):
    """Only a real YYYY-MM-DD date drops the banner — never null, a word, or a typo."""
    if not isinstance(val, str) or len(val) != 10:
        return False
    try:
        datetime.strptime(val, "%Y-%m-%d")
    except ValueError:
        return False
    return True


def render(m):
    date = m.get("date") or "<undated>"
    out = [f"# RESTORE — backup set {date}", ""]
    if rehearsed(m.get("restore_rehearsed_at")):
        out += [f"Restore rehearsed on this host: {m['restore_rehearsed_at']}. "
                f"Re-rehearse after any change to the inventory or the tools.", ""]
    else:
        out += [BANNER, ""]
    out += ["Generated from MANIFEST.json by restore_doc.py. Do not edit; change the "
            "inventory and pack again.", ""]
    rt = m.get("runtime", {})
    out += ["## 0. What this set was taken on", "",
            f"- Platform: {rt.get('platform')}",
            f"- Python: {rt.get('python')}",
            f"- git: {rt.get('git')}",
            f"- Inventory sha256: {m.get('inventory_sha256')}", ""]
    out += ["## 1. Verify the set before trusting it", "",
            "From inside this set's directory:", "",
            "```",
            "shasum -a 256 -c SHA256SUMS      # macOS",
            "sha256sum -c SHA256SUMS          # Linux",
            "```", "",
            "Every line must say OK. A mismatch means this set is damaged: use the "
            "previous dated set.", ""]
    arts = {a["artifact"]: a for a in m.get("artifacts", [])}
    roots = m.get("roots", {})
    step = 2
    if "memory" in roots:
        a = arts.get("memory", {})
        out += [f"## {step}. Memory store", "", f"Originally at: `{roots['memory']}`", ""]
        if m.get("non_bundle"):
            out += ["**Non-bundle (tar fallback, elected in the inventory):** history is NOT "
                    "preserved — only the files as they stood on this date.", "",
                    "```", f"mkdir -p <target> && tar -xzf {a.get('name', 'memory.tar.gz')} -C <target>", "```", ""]
        else:
            out += ["```", f"git clone {a.get('name', 'memory.bundle')} <target>",
                    "git -C <target> log --oneline -3     # history is intact", "```", "",
                    "The bundle carries every branch and tag with full history.", ""]
        step += 1
    for art in ("identity", "environment"):
        if art not in roots:
            continue
        a = arts.get(art, {})
        out += [f"## {step}. {art.capitalize()} files", "", f"Originally at: `{roots[art]}`", "",
                "```", f"mkdir -p <target> && tar -xzf {a.get('name', art + '.tar.gz')} -C <target>", "```", "",
                f"Members: {a.get('members', '?')}. Only allowlisted files are here; anything "
                f"not in the inventory was never packed.", ""]
        step += 1
    out += [f"## {step}. Reprovision — never in this set", ""]
    rp = m.get("reprovision", [])
    if rp:
        out += ["Credentials are excluded by construction. Re-issue each from its source, "
                "using the named row of the credential inventory (module 06):", ""]
        out += [f"- `{e['path']}` ({e['artifact']}) — CREDENTIAL-INVENTORY row: {e['note']}" for e in rp]
    else:
        out += ["None declared."]
    out += [""]
    step += 1
    out += [f"## {step}. Rebuild derived trees", ""]
    dv = m.get("derived", [])
    if dv:
        out += [f"- `{e['path']}` ({e['artifact']}) — {e['note'] or 'rebuild step not recorded'}" for e in dv]
    else:
        out += ["None declared."]
    out += [""]
    step += 1
    out += [f"## {step}. What this set cannot promise", "",
            f"- Forgetting is bounded, not instant: something the user asked the agent to "
            f"forget can survive in older sets for up to {m.get('rotate', 7)} days (the rotation "
            f"depth). The manual escape hatch: after a fresh post-forget backup is verified, "
            f"delete older dated sets under a separate ticket.",
            "- Credentials, hard-excluded files, and anything the inventory does not list are "
            "not here.", ""]
    return "\n".join(out)


def main(argv=None):
    a = sys.argv[1:] if argv is None else argv
    if a and a[0] in ("-h", "--help"):
        print(__doc__); return 0
    if len(a) != 1 or a[0].startswith("-"):
        print(json.dumps({"script": "restore_doc.py", "error": "usage: restore_doc.py MANIFEST.json"}))
        return 2
    try:
        with open(a[0], encoding="utf-8") as f:
            m = json.load(f)
    except (OSError, ValueError) as e:
        print(json.dumps({"script": "restore_doc.py", "error": f"manifest unreadable: {a[0]}"}))
        return 2
    sys.stdout.write(render(m))
    return 0


if __name__ == "__main__":
    sys.exit(main())
