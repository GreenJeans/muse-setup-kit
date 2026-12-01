#!/usr/bin/env python3
"""routing_score.py — deterministic routing scorer for module 08 (Full).

Scores a labeled-prompt suite (templates/routing-suite.template.md,
filled in as the module home's routing-suite.md) against results the
installer's own adapter produced: for each prompt, which skill fired.
This script never calls a model and never fetches anything — the
"which skill fired" call is platform-specific and stays with the
installer. Stdlib only, no network, read-only: it writes nothing but
its report on stdout.

Inputs:
  --suite     the suite file (markdown). The rows are the first table
              under the `## Suite` heading (or --section), with the
              columns: id | prompt | expected | near_neighbors | holdout.
              `expected` is a skill name or `none` (no skill should
              fire); near_neighbors is comma-separated (or `-`);
              holdout is yes or no. A literal `|` in a cell is `\\|`.
  --results   JSON Lines, one object per prompt run:
              {"id": "<row id>", "fired": "<skill name>" | null}
              (`"none"` reads as null). Blank lines and lines starting
              with `#` are skipped.
  --baseline  optional: an earlier results file for the same suite.
              The rerun report lists rows fixed and rows regressed
              (a row that hit in the baseline and misses now).

Report: hits per split (tuning, holdout) with whole-percent figures;
each miss classed as near-neighbor, wrong-skill, no-fire, false-fire,
or no-result; overlap clusters (skills joined by a misfire, as
connected groups); the holdout digest (sha256 of the holdout rows'
canonical form, first 12 hex characters) so a changed holdout is
visible from one run to the next; and, with --baseline, the rerun
comparison.

Usage:
  routing_score.py --suite routing-suite.md --results run.jsonl
                   [--baseline earlier.jsonl] [--section Suite] [--json]

Exit code: 0 = scored, nothing regressed; 1 = a row regressed against
the baseline, or the results miss a suite row or name an unknown one;
2 = bad arguments or an unparseable suite or results file.
"""
import argparse
import hashlib
import json
import re
import sys

COLUMNS = ["id", "prompt", "expected", "near_neighbors", "holdout"]
NONE_WORDS = ("none", "")
EMPTY_CELL = ("", "-", "—")


class ScoreError(Exception):
    pass


def section_lines(text, section):
    """The lines under the heading `## <section>` (any level 2-4),
    up to the next heading of the same or a higher level."""
    lines = text.splitlines()
    head = re.compile(r"^(#{2,4})\s+" + re.escape(section) + r"\s*$")
    for i, line in enumerate(lines):
        m = head.match(line.strip())
        if not m:
            continue
        level = len(m.group(1))
        out = []
        for nxt in lines[i + 1:]:
            hm = re.match(r"^(#{1,6})\s", nxt)
            if hm and len(hm.group(1)) <= level:
                break
            out.append(nxt)
        return out
    raise ScoreError(f"no '{section}' heading found")


def split_row(line):
    body = line.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|") and not body.endswith("\\|"):
        body = body[:-1]
    cells = re.split(r"(?<!\\)\|", body)
    return [c.strip().replace("\\|", "|") for c in cells]


def parse_suite(text, section="Suite"):
    lines = section_lines(text, section)
    rows, header_seen, seen = [], False, set()
    for n, line in enumerate(lines):
        if not line.strip().startswith("|"):
            if header_seen and rows:
                break
            continue
        cells = split_row(line)
        if not header_seen:
            if [c.lower() for c in cells] != COLUMNS:
                raise ScoreError(f"'{section}' table header must be: "
                                 + " | ".join(COLUMNS))
            header_seen = True
            continue
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
            continue
        if len(cells) != len(COLUMNS):
            raise ScoreError(f"row {line.strip()!r}: expected "
                             f"{len(COLUMNS)} cells, got {len(cells)}")
        rid, prompt, expected, neighbors, holdout = cells
        if not rid:
            raise ScoreError(f"row {line.strip()!r}: empty id")
        if rid in seen:
            raise ScoreError(f"duplicate row id: {rid}")
        seen.add(rid)
        if not prompt:
            raise ScoreError(f"row {rid}: empty prompt")
        if holdout.lower() not in ("yes", "no"):
            raise ScoreError(f"row {rid}: holdout must be yes or no, "
                             f"got {holdout!r}")
        exp = None if expected.lower() in NONE_WORDS else expected
        nbrs = [] if neighbors in EMPTY_CELL else sorted(
            {x.strip() for x in neighbors.split(",") if x.strip()})
        if exp is not None and exp in nbrs:
            raise ScoreError(f"row {rid}: the expected skill is also "
                             f"listed as its own near-neighbor")
        rows.append({"id": rid, "prompt": prompt, "expected": exp,
                     "near_neighbors": nbrs,
                     "holdout": holdout.lower() == "yes"})
    if not header_seen:
        raise ScoreError(f"no suite table under '{section}'")
    if not rows:
        raise ScoreError(f"the '{section}' table has no rows")
    return rows


def parse_results(text, label="results"):
    out = {}
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        try:
            obj = json.loads(s)
        except ValueError as exc:
            raise ScoreError(f"{label} line {n}: not JSON ({exc})")
        if not isinstance(obj, dict) or "id" not in obj \
                or "fired" not in obj:
            raise ScoreError(f"{label} line {n}: needs \"id\" and "
                             f"\"fired\"")
        rid, fired = str(obj["id"]), obj["fired"]
        if fired is not None and not isinstance(fired, str):
            raise ScoreError(f"{label} line {n}: \"fired\" must be a "
                             f"skill name or null")
        if isinstance(fired, str) and fired.strip().lower() in NONE_WORDS:
            fired = None
        if rid in out:
            raise ScoreError(f"{label} line {n}: duplicate id {rid}")
        out[rid] = fired.strip() if isinstance(fired, str) else None
    return out


def classify(row, results):
    if row["id"] not in results:
        return "no-result", None
    fired, exp = results[row["id"]], row["expected"]
    if fired == exp:
        return "hit", fired
    if exp is None:
        return "false-fire", fired
    if fired is None:
        return "no-fire", None
    if fired in row["near_neighbors"]:
        return "near-neighbor", fired
    return "wrong-skill", fired


def holdout_digest(rows):
    canon = "\n".join(
        "\t".join([r["id"], r["prompt"], r["expected"] or "none",
                   ",".join(r["near_neighbors"])])
        for r in sorted((r for r in rows if r["holdout"]),
                        key=lambda r: r["id"]))
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()[:12]


def clusters(misses):
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for m in misses:
        if m["expected"] and m["fired"]:
            a, b = find(m["expected"]), find(m["fired"])
            if a != b:
                parent[max(a, b)] = min(a, b)
    groups = {}
    for x in list(parent):
        groups.setdefault(find(x), set()).add(x)
    return sorted(sorted(g) for g in groups.values() if len(g) > 1)


def pct(hits, total):
    if not total:
        return "n/a"
    return f"{(hits * 200 + total) // (2 * total)}%"


def score(rows, results, baseline=None):
    report = {"rows": len(rows), "splits": {}, "misses": [],
              "unknown_ids": sorted(set(results) - {r["id"] for r in rows}),
              "no_result": [], "holdout_digest": holdout_digest(rows)}
    outcome = {}
    for split, flag in (("tuning", False), ("holdout", True)):
        part = [r for r in rows if r["holdout"] == flag]
        hits = 0
        for r in part:
            kind, fired = classify(r, results)
            outcome[r["id"]] = kind
            if kind == "hit":
                hits += 1
                continue
            if kind == "no-result":
                report["no_result"].append(r["id"])
            report["misses"].append({"id": r["id"], "split": split,
                                     "expected": r["expected"],
                                     "fired": fired, "kind": kind})
        report["splits"][split] = {"hits": hits, "total": len(part)}
    report["clusters"] = clusters(report["misses"])
    if baseline is not None:
        fixed, regressed = [], []
        for r in rows:
            before = classify(r, baseline)[0] == "hit"
            now = outcome[r["id"]] == "hit"
            if before and not now:
                regressed.append(r["id"])
            elif now and not before:
                fixed.append(r["id"])
        report["rerun"] = {"fixed": fixed, "regressed": regressed}
    return report


def render_text(report):
    s = report["splits"]
    lines = [f"routing_score: rows={report['rows']} "
             f"tuning={s['tuning']['total']} "
             f"holdout={s['holdout']['total']}"]
    for split in ("tuning", "holdout"):
        h, t = s[split]["hits"], s[split]["total"]
        lines.append(f"{split}: {h}/{t} hit ({pct(h, t)})")
    if report["misses"]:
        lines.append("misses:")
        for m in report["misses"]:
            lines.append(f"- {m['id']} [{m['split']}] "
                         f"expected={m['expected'] or 'none'} "
                         f"fired={m['fired'] or 'none'} ({m['kind']})")
    else:
        lines.append("misses: none")
    if report["clusters"]:
        lines.append("overlap clusters:")
        lines += [f"- {', '.join(c)}" for c in report["clusters"]]
    else:
        lines.append("overlap clusters: none")
    if report["unknown_ids"]:
        lines.append("unknown result ids: "
                     + ", ".join(report["unknown_ids"]))
    lines.append(f"holdout_digest: {report['holdout_digest']}")
    if "rerun" in report:
        rr = report["rerun"]
        lines.append(f"rerun vs baseline: {len(rr['fixed'])} fixed, "
                     f"{len(rr['regressed'])} regressed")
        lines += [f"- fixed: {x}" for x in rr["fixed"]]
        lines += [f"- regressed: {x}" for x in rr["regressed"]]
    return "\n".join(lines)


def fenced(lines, info):
    """The body of the first ``` fence whose info string is `info`."""
    out, inside = None, False
    for line in lines:
        s = line.strip()
        if not inside and s.startswith("```") and s[3:].strip() == info:
            out, inside = [], True
        elif inside and s == "```":
            return "\n".join(out)
        elif inside:
            out.append(line)
    raise ScoreError(f"no ```{info} block found")


def worked_example(text, section="Worked example"):
    """Recompute a worked example: the section's suite table plus its
    ```jsonl baseline / ```jsonl results blocks. Returns (printed,
    recomputed) — the ```text score block as written, and the report
    the scorer produces from the example's own tables."""
    lines = section_lines(text, section)
    rows = parse_suite(text, section)
    results = parse_results(fenced(lines, "jsonl results"), "results")
    try:
        base_text = fenced(lines, "jsonl baseline")
    except ScoreError:
        base_text = None
    baseline = None if base_text is None \
        else parse_results(base_text, "baseline")
    printed = fenced(lines, "text score")
    return printed.strip(), render_text(score(rows, results, baseline))


def failed(report):
    return bool(report["no_result"] or report["unknown_ids"]
                or report.get("rerun", {}).get("regressed"))


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def main():
    ap = argparse.ArgumentParser(
        description="Deterministic routing scorer (module 08, Full).")
    ap.add_argument("--suite", required=True)
    ap.add_argument("--results", required=True)
    ap.add_argument("--baseline")
    ap.add_argument("--section", default="Suite")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    try:
        rows = parse_suite(read(args.suite), args.section)
        results = parse_results(read(args.results), "results")
        baseline = parse_results(read(args.baseline), "baseline") \
            if args.baseline else None
    except (OSError, ScoreError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = score(rows, results, baseline)
    print(json.dumps(report, indent=2, sort_keys=True) if args.json
          else render_text(report))
    return 1 if failed(report) else 0


if __name__ == "__main__":
    sys.exit(main())
