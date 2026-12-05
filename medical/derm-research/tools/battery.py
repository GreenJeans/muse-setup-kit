#!/usr/bin/env python3
"""battery.py — the seeded-fault battery (FIXTURE only).

Every fault in battery/faults.json must FAIL on its seed with its
expected code and PASS on its solution. A seed that passes is a
fault passing undetected: the battery exits 1 and says so. The
battery runs the real fetch -> rank -> render path over recorded,
synthetic E-utilities responses (fixtures/eutils) — no network, no
medicine — and then audits what was written. A seed's `tamper`
stands in for a faulty renderer or model: it alters the run's
output, and the audit must catch it.

Usage:
    python3 battery.py [--faults FILE]

Exit code: 0 = every seed caught and every solution clean, 1 = not.
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import research  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
MODULE = os.path.dirname(HERE)
DEFAULT_FAULTS = os.path.join(MODULE, "battery", "faults.json")
DEFAULT_NOW = "2026-12-05T08:00"


def _tamper(md, tamper):
    """Apply a seed's simulated fault to a rendered digest."""
    if "drop_lines" in tamper:
        rx = re.compile(tamper["drop_lines"])
        md = "\n".join(ln for ln in md.splitlines() if not rx.search(ln))
    if "swap_items" in tamper:
        a, b = tamper["swap_items"]
        head, _, body = md.partition("## Ranked list\n")
        blocks = re.split(r"(?m)^(?=\d+\. )", body)
        lead, items = blocks[0], blocks[1:]
        items[a - 1], items[b - 1] = items[b - 1], items[a - 1]
        md = head + "## Ranked list\n" + lead + "".join(items)
    return md


def run_pipeline(spec, ctx):
    cfg = research.load_sources(ctx["sources"])
    if "cap" in spec:
        cfg["per_query_cap"] = spec["cap"]
    now = research.run_time(spec.get("now", DEFAULT_NOW), "UTC")
    tr = research.FixtureTransport(cfg, ctx["fixtures"],
                                   down=spec.get("down", ()))
    run = research.fetch(cfg, now, tr, sleep=lambda s: None)
    tamper = spec.get("tamper", {})
    with tempfile.TemporaryDirectory() as td:
        ledger_path = os.path.join(td, "seen-pmids.json")
        ledger = research.empty_ledger()
        earlier = (now.date() - dt.timedelta(days=7)).isoformat()
        for p in spec.get("ledger", []):
            ledger["pmids"][p] = {"first_listed": earlier,
                                  "digest": "digest-earlier.md"}
        research.save_json(ledger_path, ledger)
        before = dict(ledger["pmids"])
        render_ledger = os.path.join(td, "ignored.json") \
            if tamper.get("ignore_ledger") else ledger_path
        path, _, why_findings = research.render(
            run, os.path.join(td, "digests"), render_ledger,
            spec.get("why"))
        with open(path, encoding="utf-8") as fh:
            md = _tamper(fh.read(), tamper)
    return research.codes(why_findings) + \
        research.codes(research.audit(run, md, before))


def run_why_lint(spec, ctx):
    return research.codes(research.lint_why(spec["line"]))


def run_fetch_guard(spec, ctx):
    try:
        research.check_url(spec["url"])
    except research.Refused as exc:
        return [exc.code]
    return []


CHECKS = {"pipeline": run_pipeline, "why_lint": run_why_lint,
          "fetch_guard": run_fetch_guard}


def run(faults_path=DEFAULT_FAULTS):
    """Return (all_ok, rows). Each row: (id, name, expected, seed
    codes, solution codes, ok)."""
    with open(faults_path, encoding="utf-8") as fh:
        doc = json.load(fh)
    ctx = {"sources": os.path.join(MODULE, doc["sources"]),
           "fixtures": os.path.join(MODULE, doc["fixtures"])}
    rows, all_ok = [], True
    for f in doc["faults"]:
        check = CHECKS[f["check"]]
        seed = check(f["seed"], ctx)
        sol = check(f["solution"], ctx)
        ok = f["expected_code"] in seed and not sol
        all_ok = all_ok and ok
        rows.append((f["id"], f["name"], f["expected_code"], seed, sol, ok))
    return all_ok, rows


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--faults", default=DEFAULT_FAULTS)
    args = ap.parse_args(argv)
    all_ok, rows = run(args.faults)
    for fid, name, exp, seed, sol, ok in rows:
        verdict = "ok" if ok else "FAILED"
        seed_s = ",".join(seed) or "PASSED-UNDETECTED"
        sol_s = ",".join(sol) or "pass"
        print(f"fault {fid} [{verdict}] {name}: seed -> {seed_s} "
              f"(expected {exp}); solution -> {sol_s}")
    caught = sum(1 for r in rows if r[5])
    print(f"battery: {caught}/{len(rows)} seeded faults caught on seed "
          f"and clean on solution")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
