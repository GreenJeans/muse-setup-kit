#!/usr/bin/env python3
"""Regression fixtures for the kit's shipped tools (stdlib unittest).

Every fixture here encodes a bug the kit's review rounds actually
found, so the fix cannot silently regress:

  - the memory linter flagging a textbook install (INDEX.md files,
    its own report) and bolded JOBS.md entries;
  - the linter's review-by check (check D) flagging a claim whose
    review-by date has passed — the check the schema template always
    claimed and the code did not have until v0.8;
  - the curator's substring exemptions, dateless-record immortality,
    dead grace floor, and job-name matching (tax-docs vs
    tax-docs-prep);
  - stage_check expiry and the shadow-folder exemption;
  - module 08 v0.7's routing scorer and skill linter: a missing
    result never counts as a pass, a row that hit in the baseline
    and misses on the rerun fails the run, a changed holdout shows
    as a changed digest, an unquoted colon in a description is a
    finding, and the frontmatter must mirror the catalog's
    descriptor and carry the title/category/include_in_prompt
    triple; the selfcheck recomputes the worked example's printed
    report (check 9), so an edited figure is a finding;
  - kit_doctor going blind on mixed pins, missing overdue
    deferred checks, and deleted accumulating files (run 15: a
    deleted service log passed the doctor without a word);
  - the EX-024/025 verification round's residuals: advisory
    module ids that resolve to nothing, the doctor offering
    repairs the wizard refuses, symlink escapes from declared
    paths, catalog staleness the regenerate-and-diff check
    cannot see, and the parser's last uncaught spellings
    (YAML 1.1 booleans, a block-list item that is a list,
    negated class prose);
  - module 11's soul linter and registration: a filled soul
    file lints quiet, the shipped template (all slots) never
    lints clean, inherited boilerplate is a warning and never
    a finding, and the module is registered in the catalog,
    the matrix, and the details.md table while staying out of the
    profiles until the maintainer's merge call;
  - the EX-034/035 harness review round: the gate trusting a
    hand-flipped "done" (check now re-runs every verifier), init
    re-blessing a tampered verifier on re-run (refused without
    --force), the tamper exit code clobbered by a later failure
    (hash validation is now a pre-pass that runs nothing), an
    unhandled verifier timeout, compact_error hashing decoded
    text instead of the raw bytes and losing the exception line
    of a Python traceback, the eval oracle passing a task with
    no solution, and task 002's verifier rejecting the gate's
    legitimate "failed" status;
  - the harness build's verifier gate running verifiers in the
    caller's working directory instead of the feature list's, so
    a finished feature failed from any other folder; the gate
    now runs each verifier from the list's own directory;
  - the v0.14 fixture round on the catalog generator (four
    static-audit leads, each confirmed against a live fixture
    before it was fixed): the allowlist binding only top-level
    keys, so a review field nested in a files/tiers item or an
    advisory reached the published catalog; the generator
    emitting records it never validated (id shape, dir binding,
    class vocabularies, file confinement); a committed symlink
    at an output path redirecting the write outside the repo;
    and a .git-less tree nested in another repository stamping
    the ancestor's HEAD as its pin. The same round fixed the
    memory linter's defaults resolving to the user's home
    directory instead of the install workspace (run 26), and
    the shipped schema's example strings tripping check D;
  - the EX-030..033 final round's module 11 findings: the
    soul linter counted blockquote lines instead of exchanges
    (two exchanges plus an anti-example totaling eight lines
    passed, as did one exchange wrapped over eight lines and
    a placeholder anti-example), check D accepted a bare
    governance heading, check C missed bolded placeholders,
    no check saw a placeholder left outside the examples and
    priority sections, and check E missed boilerplate wrapped
    across lines; the parser still accepted bare float and
    hex spellings, and a negation in class prose covered only
    the next token ("no personal or financial data" declared
    financial);
  - the #24 review nits: the wizard's "with module 11 added"
    reading figure had no check (the wizard-figure guard now
    recomputes every printed wizard figure, and a wrong or
    missing figure is a finding), and module 14's registration
    was tested one way only (now: in standard, in no other
    profile, docs/details.md row 14).

Run: python3 -m unittest discover -s tools/tests
"""
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
LINT = os.path.join(REPO, "modules/01-memory-architecture/tools/memory_lint.py")
GUARD = os.path.join(REPO, "modules/01-memory-architecture/tools/memory_form_guard.py")
SPAN = os.path.join(REPO, "modules/01-memory-architecture/tools/span_evidence.py")
CURATOR = os.path.join(REPO, "modules/08-skill-lifecycle/tools/curator.py")
STAGE = os.path.join(REPO, "modules/08-skill-lifecycle/tools/stage_check.py")
ROUTING = os.path.join(REPO, "modules/08-skill-lifecycle/tools/routing_score.py")
SKILL_LINT = os.path.join(REPO, "modules/08-skill-lifecycle/tools/skill_lint.py")
SUITE_TEMPLATE = os.path.join(
    REPO, "modules/08-skill-lifecycle/templates/routing-suite.template.md")
DOCTOR = os.path.join(REPO, "modules/05-evaluation-kit/tools/kit_doctor.py")
GATE = os.path.join(REPO, "modules/00-core-procedures/tools/verify_done.py")
COMPACT = os.path.join(REPO, "modules/00-core-procedures/tools/compact_error.py")
RUN_EVAL = os.path.join(REPO, "modules/05-evaluation-kit/tools/run_eval.py")
TODAY = datetime.date.today()


def run(script, *argv, cwd=None):
    return subprocess.run([sys.executable, script, *argv],
                          capture_output=True, text=True, cwd=cwd)


def days_ago(n):
    return str(TODAY - datetime.timedelta(days=n))


class LinterTest(unittest.TestCase):
    def test_textbook_install_lints_quiet(self):
        with tempfile.TemporaryDirectory() as td:
            mem = os.path.join(td, "memory")
            os.makedirs(mem)
            with open(os.path.join(mem, "SCHEMA.md"), "w") as fh:
                fh.write("<!-- schema_version: 1.1 | last_verified: 2026-11-20 -->\n# Schema\n\nVersion: memory schema v1.4 (2026-11-24).\n\n## Current state\n- One fact.\n")
            with open(os.path.join(mem, "INDEX.md"), "w") as fh:
                fh.write("# Index\n- [One](one.md) — plain current-state fact, no history.\n")
            with open(os.path.join(mem, "one.md"), "w") as fh:
                fh.write("<!-- schema_version: 1.1 | last_verified: 2026-11-20 -->\n# One\n\n## Facts\n- A current fact.\n")
            jobs = os.path.join(td, "JOBS.md")
            with open(jobs, "w") as fh:
                fh.write("- **memory-lint** — weekly\n- morning-brief — daily\n")
            proc = os.path.join(td, "OPERATING_PROCEDURES.md")
            with open(proc, "w") as fh:
                fh.write("Jobs: the `memory-lint` job and the `morning-brief` job.\n"
                         "Follows the memory schema — memory schema v1.4 (2026-11-24).\n")
            r = run(LINT, "--memory-dir", mem, "--procedures", proc,
                    "--jobs", jobs, "--report", os.path.join(td, "r.md"))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("No findings", r.stdout)

    def test_review_by_check_flags_only_passed_dates(self):
        with tempfile.TemporaryDirectory() as td:
            mem = os.path.join(td, "memory")
            os.makedirs(mem)
            past = days_ago(30)
            future = str(TODAY + datetime.timedelta(days=30))
            with open(os.path.join(mem, "one.md"), "w") as fh:
                fh.write("<!-- schema_version: 1.1 | last_verified: 2026-11-20 -->\n"
                         "# One\n\n## Facts\n"
                         f"- A settled claim (review-by: {past}).\n"
                         f"- A live claim (review-by: {future}).\n"
                         "- A claim with a broken date (review-by: soon).\n")
            jobs = os.path.join(td, "JOBS.md")
            with open(jobs, "w") as fh:
                fh.write("- morning-brief — daily\n")
            proc = os.path.join(td, "OPERATING_PROCEDURES.md")
            with open(proc, "w") as fh:
                fh.write("# Procedures\n\nFollows the memory schema — memory schema v1.4 (2026-11-24).\n")
            r = run(LINT, "--memory-dir", mem, "--procedures", proc,
                    "--jobs", jobs, "--report", os.path.join(td, "r.md"))
            # D findings are medium severity: reported, exit stays 0.
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("checks=A,B,C,D,E", r.stdout)
            self.assertIn(f"D: ", r.stdout)
            self.assertIn(f"review-by {past} has passed", r.stdout)
            self.assertIn("unparseable review-by date 'soon'", r.stdout)
            self.assertNotIn(f"review-by {future} has passed", r.stdout)

    def test_linter_defaults_name_the_install_workspace(self):
        # Run 26: the defaults resolved to the user's home
        # directory, so a textbook install's first linter run
        # linted the machine's real memory store and produced a
        # valid-looking report about the wrong memory. Defaults
        # now resolve to the workspace the linter is installed
        # into (two levels above the script), and the run
        # receipt names the store it scanned.
        with tempfile.TemporaryDirectory() as td:
            ws = os.path.join(td, "ws")
            tools = os.path.join(ws, "tools")
            mem = os.path.join(ws, "memory")
            os.makedirs(tools)
            os.makedirs(mem)
            shutil.copy(LINT, os.path.join(tools, "memory_lint.py"))
            with open(os.path.join(mem, "one.md"), "w") as fh:
                fh.write("<!-- schema_version: 1.1 | last_verified: 2026-11-20 -->\n"
                         "# One\n\n## Facts\n- A current fact.\n")
            with open(os.path.join(ws, "JOBS.md"), "w") as fh:
                fh.write("- morning-brief — daily\n")
            with open(os.path.join(ws, "OPERATING_PROCEDURES.md"),
                      "w") as fh:
                fh.write("# Procedures\n\nFollows the memory schema — memory schema v1.4 (2026-11-24).\n")
            r = run(os.path.join(tools, "memory_lint.py"), cwd=td)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn(f"memory_dir={mem}", r.stdout)
            self.assertIn("No findings", r.stdout)

    def test_shipped_schema_template_trips_no_review_by_check(self):
        # Run 26: the shipped schema's own documentation carried
        # the literal example strings "(review-by: YYYY-MM-DD)"
        # and "(review-by: ...)", which check D read as
        # unparseable dates — two false positives on a textbook
        # install. The examples were the wrong side: check D's
        # strictness is its documented behavior (a date the
        # linter cannot read protects nothing), so the template
        # now states the format without a live token.
        import importlib.util
        spec = importlib.util.spec_from_file_location("memory_lint",
                                                      LINT)
        lint = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(lint)
        template = os.path.join(
            REPO, "modules/01-memory-architecture/SCHEMA.template.md")
        with open(template, encoding="utf-8") as fh:
            text = fh.read()
        findings = lint.check_review_by([(template, text)], today=TODAY)
        self.assertEqual(findings, [])

    def test_stamp_disagreement_fails_loudly(self):
        # The schema claims the linter fails when the version stamps
        # disagree; until the PR #16 fix round the linter had no such
        # check. Disagreement (and a readable file with no stamp) is
        # a high finding: exit 1.
        with tempfile.TemporaryDirectory() as td:
            mem = os.path.join(td, "memory")
            os.makedirs(mem)
            with open(os.path.join(mem, "SCHEMA.md"), "w") as fh:
                fh.write("<!-- schema_version: 1 | last_verified: 2026-11-20 -->\n"
                         "# Schema\n\nVersion: memory schema v1.4 (2026-11-24).\n")
            jobs = os.path.join(td, "JOBS.md")
            with open(jobs, "w") as fh:
                fh.write("- morning-brief — daily\n")
            proc = os.path.join(td, "OPERATING_PROCEDURES.md")
            with open(proc, "w") as fh:
                fh.write("# Procedures\n\nFollows the memory schema — memory schema v1.3 (2026-11-23).\n")
            r = run(LINT, "--memory-dir", mem, "--procedures", proc,
                    "--jobs", jobs, "--report", os.path.join(td, "r.md"))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("E: version stamps disagree", r.stdout)
            # A readable procedures file with no stamp at all is
            # also a loud failure, not a silent pass.
            with open(proc, "w") as fh:
                fh.write("# Procedures\n")
            r = run(LINT, "--memory-dir", mem, "--procedures", proc,
                    "--jobs", jobs, "--report", os.path.join(td, "r.md"))
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("no memory-schema version stamp", r.stdout)

    def test_shipped_templates_carry_parseable_stamps(self):
        # Catch 5 (kit-pr16-24-review): module 00's procedures
        # template wrapped the schema stamp across a line break
        # while both tools' STAMP_RE required a single space, so
        # check E fired high and the guard filed a stamps finding
        # against the kit's own templates on a textbook install.
        # The stamp now sits on one line and both regexes accept
        # \s+; this runs both tools against the three real
        # templates so template and regex cannot drift apart again.
        import importlib.util
        spec = importlib.util.spec_from_file_location("memory_lint",
                                                      LINT)
        lint = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(lint)
        paths = {
            "SCHEMA": os.path.join(
                REPO, "modules/01-memory-architecture/SCHEMA.template.md"),
            "MEMORY": os.path.join(
                REPO, "modules/01-memory-architecture/MEMORY.template.md"),
            "PROCEDURES": os.path.join(
                REPO, "modules/00-core-procedures/templates/"
                      "OPERATING_PROCEDURES.template.md"),
        }
        self.assertEqual(lint.check_stamps(paths), [])
        with tempfile.TemporaryDirectory() as td:
            ws = os.path.join(td, "ws")
            mem = os.path.join(ws, "memory")
            os.makedirs(mem)
            shutil.copy(paths["SCHEMA"], os.path.join(mem, "SCHEMA.md"))
            shutil.copy(paths["MEMORY"], os.path.join(mem, "MEMORY.md"))
            proc = os.path.join(ws, "OPERATING_PROCEDURES.md")
            shutil.copy(paths["PROCEDURES"], proc)
            jobs = os.path.join(ws, "JOBS.md")
            with open(jobs, "w") as fh:
                fh.write("- morning-brief — daily\n")
            git(ws, "init", "-q")
            git(ws, "config", "user.email", "t@example.com")
            git(ws, "config", "user.name", "Test")
            git(ws, "add", "-A")
            git(ws, "commit", "-qm", "templates")
            r = run(GUARD, "--workspace", ws, "--dry-run")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertNotIn('"stamps"', r.stdout)
            r = run(LINT, "--memory-dir", mem, "--procedures", proc,
                    "--jobs", jobs, "--report", os.path.join(td, "r.md"))
            self.assertNotIn("E: ", r.stdout)


class MemoryFormGuardTest(unittest.TestCase):
    """The form guard's verbatim repairs, against a scratch git store.

    Encodes the PR #16 review catches: R1 must restore a multi-line
    field whole (not just its key line), a live page with no
    frontmatter must be skipped report-only instead of crashing or
    inserting into the body, R2 must restore wrapped Superseded
    entries whole, a non-git workspace must fail exit 2, and the
    FAILED receipt must land in the --workspace store.
    """

    PAGE = ("---\n"
            "schema_version: 1\n"
            "last_verified: 2026-11-20\n"
            "sources:\n"
            "  - memory/2026-11-19.md\n"
            "  - vendor portal\n"
            "claims_requiring_verification: []\n"
            "---\n"
            "\n"
            "# Test Page\n"
            "\n"
            "## Facts\n"
            "- A current fact.\n"
            "\n"
            "## History\n"
            "- 2026-11-01: an old claim — superseded by a new one. "
            "Source: memory/2026-11-01.md.\n")
    MEMORY = ("# MEMORY.md\n"
              "\n"
              "<!-- Version: memory schema v1.4 (2026-11-24). -->\n"
              "\n"
              "## Facts\n"
              "- A fact.\n"
              "\n"
              "## Superseded\n"
              "- 2026-11-02: first old claim — superseded by a newer "
              "one. Source: log.\n"
              "- 2026-11-03: a wrapped old claim that continues\n"
              "  onto a second line — superseded by a newer one. "
              "Source: log.\n")
    SCHEMA = "# Memory Schema\n\nVersion: memory schema v1.4 (2026-11-24).\n"
    PROCEDURES = ("# Procedures\n\nFollows the memory schema — "
                  "memory schema v1.4 (2026-11-24).\n")

    def make_store(self, td):
        ws = os.path.join(td, "ws")
        os.makedirs(os.path.join(ws, "memory", "people"))
        os.makedirs(os.path.join(ws, "memory", "groups"))
        files = {
            "memory/people/test-page.md": self.PAGE,
            "memory/MEMORY.md": self.MEMORY,
            "memory/SCHEMA.md": self.SCHEMA,
            "OPERATING_PROCEDURES.md": self.PROCEDURES,
        }
        for rel, text in files.items():
            with open(os.path.join(ws, rel), "w") as fh:
                fh.write(text)
        git(ws, "init", "-q")
        git(ws, "config", "user.email", "t@example.com")
        git(ws, "config", "user.name", "Test")
        git(ws, "add", "-A")
        git(ws, "commit", "-qm", "fixture")
        return ws

    def rewrite(self, ws, rel, text):
        with open(os.path.join(ws, rel), "w") as fh:
            fh.write(text)

    def read(self, ws, rel):
        with open(os.path.join(ws, rel)) as fh:
            return fh.read()

    def test_verbatim_restore_of_fields_history_and_wrapped_entry(self):
        with tempfile.TemporaryDirectory() as td:
            ws = self.make_store(td)
            stripped = self.PAGE.replace(
                "last_verified: 2026-11-20\n", "").replace(
                "sources:\n  - memory/2026-11-19.md\n  - vendor portal\n",
                "").split("## History")[0]
            self.rewrite(ws, "memory/people/test-page.md", stripped)
            wrapped = ("- 2026-11-03: a wrapped old claim that continues\n"
                       "  onto a second line — superseded by a newer one. "
                       "Source: log.\n")
            self.rewrite(ws, "memory/MEMORY.md",
                         self.MEMORY.replace(wrapped, ""))
            r = run(GUARD, "--workspace", ws)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            page = self.read(ws, "memory/people/test-page.md")
            # The whole multi-line sources block comes back, not just
            # its key line.
            self.assertIn("sources:\n  - memory/2026-11-19.md\n"
                          "  - vendor portal\n", page)
            self.assertIn("last_verified: 2026-11-20\n", page)
            # The dropped History section is restored verbatim.
            self.assertIn("## History\n- 2026-11-01: an old claim — "
                          "superseded by a new one. "
                          "Source: memory/2026-11-01.md.\n", page)
            # The wrapped Superseded entry is restored whole.
            memory = self.read(ws, "memory/MEMORY.md")
            self.assertIn(wrapped, memory)

    def test_no_frontmatter_live_page_is_skipped_not_crashed(self):
        with tempfile.TemporaryDirectory() as td:
            ws = self.make_store(td)
            body_only = ("# Test Page\n\n## Facts\n- A current fact.\n\n"
                         "---\n\nA horizontal rule in the body.\n")
            self.rewrite(ws, "memory/people/test-page.md", body_only)
            r = run(GUARD, "--workspace", ws)
            # Report-only (1), never a guard failure (2). R1 inserts
            # nothing (no frontmatter fields appear); the body is
            # intact — R4 may still append the dropped History
            # section at the end, which is its own repair class.
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            page = self.read(ws, "memory/people/test-page.md")
            self.assertTrue(page.startswith(body_only), page)
            self.assertNotIn("schema_version:", page)
            self.assertIn("R1_no_frontmatter", r.stdout)

    def test_non_git_workspace_fails_with_receipt_in_workspace(self):
        with tempfile.TemporaryDirectory() as td:
            ws = os.path.join(td, "not-a-repo")
            os.makedirs(os.path.join(ws, "memory"))
            r = run(GUARD, "--workspace", ws)
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            receipts = os.path.join(ws, "memory", "reports",
                                    "run-receipts.log")
            self.assertTrue(os.path.exists(receipts))
            with open(receipts) as fh:
                self.assertIn('"FAILED"', fh.read())

    def test_dry_run_clean_on_committed_store_and_writes_nothing(self):
        # The VERIFY assertion: --dry-run clean against the committed
        # store. Also: a dry run that finds repairs writes nothing.
        with tempfile.TemporaryDirectory() as td:
            ws = self.make_store(td)
            r = run(GUARD, "--workspace", ws, "--dry-run")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn('"repairs": []', r.stdout)
            stripped = self.PAGE.replace("last_verified: 2026-11-20\n", "")
            self.rewrite(ws, "memory/people/test-page.md", stripped)
            r = run(GUARD, "--workspace", ws, "--dry-run")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("R1_frontmatter", r.stdout)
            self.assertEqual(self.read(ws, "memory/people/test-page.md"),
                             stripped)

    def test_failed_write_blocks_repair_and_leaves_live_untouched(self):
        # Caveat 9 (kit-pr16-24-review): write-then-record. A
        # repair is recorded only after its write lands; a failed
        # write lands in blocked with its payload, the page is
        # unchanged, and later checks (R4) still see the old live
        # text — the failed candidate never advances `live`.
        # write_live is a closure inside main(), so the failure is
        # injected by patching builtins.open for the page path
        # only; the report write also uses "w" and must keep
        # working, so every other path delegates to the real open.
        import builtins
        import importlib.util
        from unittest import mock
        spec = importlib.util.spec_from_file_location(
            "memory_form_guard", GUARD)
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        rel = "memory/people/test-page.md"
        stripped = self.PAGE.replace(
            "last_verified: 2026-11-20\n", "").split("## History")[0]

        def run_guard(ws, fail_first_n):
            page_abs = os.path.join(ws, rel)
            real_open = builtins.open
            state = {"writes": 0}

            def flaky(path, mode="r", *a, **kw):
                if os.path.abspath(str(path)) == page_abs \
                        and "w" in mode:
                    state["writes"] += 1
                    if state["writes"] <= fail_first_n:
                        raise OSError("simulated write failure")
                return real_open(path, mode, *a, **kw)

            argv = sys.argv
            sys.argv = ["memory_form_guard.py", "--workspace", ws]
            try:
                with mock.patch.object(builtins, "open", flaky):
                    code = guard.main()
            finally:
                sys.argv = argv
            reports = os.path.join(ws, "memory", "reports")
            name = sorted(n for n in os.listdir(reports)
                          if n.startswith("guard-"))[-1]
            with open(os.path.join(reports, name)) as fh:
                return code, json.load(fh)

        # Every page write fails: R1 and R4 both block, nothing is
        # recorded as repaired, the page on disk is untouched.
        with tempfile.TemporaryDirectory() as td:
            ws = self.make_store(td)
            self.rewrite(ws, rel, stripped)
            code, report = run_guard(ws, fail_first_n=99)
            self.assertEqual(code, 1)
            blocked = {b["check"] for b in report["blocked"]
                       if b["where"] == rel}
            self.assertEqual(blocked,
                             {"R1_frontmatter", "R4_section_restore"})
            self.assertEqual(
                [r for r in report["repairs"] if r["where"] == rel], [])
            self.assertEqual(self.read(ws, rel), stripped)

        # Only the R1 write fails: R4 still repairs, but from the
        # old live text — the restored History lands without the
        # frontmatter field the failed R1 candidate carried.
        with tempfile.TemporaryDirectory() as td:
            ws = self.make_store(td)
            self.rewrite(ws, rel, stripped)
            code, report = run_guard(ws, fail_first_n=1)
            self.assertEqual(code, 1)
            self.assertEqual(
                {b["check"] for b in report["blocked"]
                 if b["where"] == rel}, {"R1_frontmatter"})
            self.assertEqual(
                {r["check"] for r in report["repairs"]
                 if r["where"] == rel}, {"R4_section_restore"})
            page = self.read(ws, rel)
            self.assertIn("## History", page)
            self.assertNotIn("last_verified", page)


class SpanEvidenceTest(unittest.TestCase):
    # Module 01's span checker (v0.15 fold-in from the source
    # installation, where the pattern runs daily): the three
    # behaviors VERIFY.md's span self-test names — a quote stitched
    # across an entry boundary is rejected, a hard token the span
    # does not contain is flagged, and an edit to the source entry
    # makes an issued span verify as stale rather than passing.

    SOURCE = ("The orchard crew planted forty trees in the spring.\n"
              "\n"
              "The well on the north parcel was drilled in 1962 by "
              "a local contractor.\n")

    def load(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("span_evidence",
                                                      SPAN)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_quote_resolves_and_verifies(self):
        span = self.load()
        found, reason = span.resolve_span(
            "log.md", self.SOURCE, "drilled in 1962 by a local contractor")
        self.assertIsNone(reason)
        self.assertEqual(found["entry"], 1)
        ok, evidence = span.verify_span(self.SOURCE, found)
        self.assertTrue(ok)
        self.assertEqual(evidence, "drilled in 1962 by a local contractor")

    def test_stitched_quote_is_rejected(self):
        span = self.load()
        found, reason = span.resolve_span(
            "log.md", self.SOURCE,
            "planted forty trees in the spring. The well on the north "
            "parcel")
        self.assertIsNone(found)
        self.assertIn(reason, ("crosses_entry", "not_found"))

    def test_uncontained_token_is_flagged(self):
        span = self.load()
        missing = span.token_containment(
            "The well was drilled in 1962 at a cost of $4,500.",
            "The well on the north parcel was drilled in 1962 by a "
            "local contractor.")
        self.assertTrue(any("4500" in m or "4,500" in m
                            for m in missing), missing)
        self.assertEqual(span.token_containment(
            "The well was drilled in 1962.",
            "The well on the north parcel was drilled in 1962."), [])

    def test_decimal_amount_does_not_collapse(self):
        # Regression (EX-047 F2): number extraction once stripped the
        # decimal point, so a fabricated $150 passed containment
        # against $1.50 evidence. Values compare as decimals now.
        span = self.load()
        missing = span.token_containment(
            "The fee was $150.",
            "The fee was $1.50.")
        self.assertTrue(any("150" in m for m in missing), missing)
        self.assertEqual(span.token_containment(
            "The fee was $1.5.",
            "The fee was $1.50."), [])

    def test_later_occurrence_resolves(self):
        # Regression (EX-046 L13): the first occurrence of this quote
        # straddles the entry 0/1 boundary; a later occurrence sits
        # cleanly inside entry 2 and must resolve, not be rejected
        # as crosses_entry on the first occurrence's account.
        span = self.load()
        source = ("alpha beta\n"
                  "\n"
                  "gamma delta\n"
                  "\n"
                  "beta gamma\n")
        found, reason = span.resolve_span("log.md", source, "beta gamma")
        self.assertIsNone(reason)
        self.assertEqual(found["entry"], 2)

    def test_edited_entry_verifies_stale(self):
        span = self.load()
        found, _ = span.resolve_span(
            "log.md", self.SOURCE, "drilled in 1962 by a local contractor")
        edited = self.SOURCE.replace("1962", "1963")
        ok, reason = span.verify_span(edited, found)
        self.assertFalse(ok)
        self.assertEqual(reason, "stale")


class CuratorTest(unittest.TestCase):
    def _setup(self, td, records):
        skills = os.path.join(td, "skills")
        for name in records:
            os.makedirs(os.path.join(skills, name))
            with open(os.path.join(skills, name, "SKILL.md"), "w") as fh:
                fh.write(f"# {name}\n")
        ledger = os.path.join(td, "ledger.json")
        with open(ledger, "w") as fh:
            json.dump({"version": 1, "skills": records}, fh)
        jobs = os.path.join(td, "JOBS.md")
        with open(jobs, "w") as fh:
            fh.write("- `tax-docs-prep` — weekly; owes a summary\n")
        return skills, ledger, jobs

    def _rec(self, created):
        return {"created": created, "pinned": False, "last_viewed": None,
                "last_used": None, "last_patched": None, "views": 0,
                "uses": 0, "patches": 0, "exemptions": [], "state": "active"}

    def test_job_name_matching_is_not_substring(self):
        with tempfile.TemporaryDirectory() as td:
            records = {"tax": self._rec(days_ago(50)),
                       "tax-docs": self._rec(days_ago(50))}
            skills, ledger, jobs = self._setup(td, records)
            r = run(CURATOR, "--skills-dir", skills, "--ledger", ledger,
                    "--jobs-file", jobs)
            self.assertEqual(r.returncode, 0, r.stderr)
            rep = json.loads(r.stdout)
            self.assertIn("job-ref", rep["skills"]["tax-docs"]["exemptions"])
            self.assertEqual(rep["skills"]["tax"]["state"], "archive-candidate")

    def test_first_run_empty_ledger_longest_match(self):
        # Regression: the matcher once received the ledger-so-far as
        # its name list, so on a first run `tax` (alphabetically
        # before `tax-docs`) wrongly claimed the tax-docs-prep job.
        with tempfile.TemporaryDirectory() as td:
            skills, ledger, jobs = self._setup(td, {})
            for name in ("tax", "tax-docs"):
                os.makedirs(os.path.join(skills, name), exist_ok=True)
                with open(os.path.join(skills, name, "SKILL.md"), "w") as fh:
                    fh.write(f"# {name}\n")
            r = run(CURATOR, "--skills-dir", skills, "--ledger", ledger,
                    "--jobs-file", jobs)
            self.assertEqual(r.returncode, 0, r.stderr)
            rep = json.loads(r.stdout)
            self.assertIn("job-ref", rep["skills"]["tax-docs"]["exemptions"])
            self.assertNotIn("job-ref", rep["skills"]["tax"]["exemptions"])

    def test_dateless_record_anchors_to_seed_not_zero(self):
        with tempfile.TemporaryDirectory() as td:
            records = {"old-skill": self._rec(None)}
            skills, ledger, jobs = self._setup(td, records)
            r = run(CURATOR, "--skills-dir", skills, "--ledger", ledger,
                    "--jobs-file", jobs)
            rep = json.loads(r.stdout)
            self.assertIn("old-skill", rep["unseeded"])
            self.assertNotEqual(rep["skills"]["old-skill"]["state"],
                                "archive-candidate")

    def test_grace_floor_keeps_young_unused_skill(self):
        with tempfile.TemporaryDirectory() as td:
            records = {"young-skill": self._rec(days_ago(20))}
            skills, ledger, jobs = self._setup(td, records)
            r = run(CURATOR, "--skills-dir", skills, "--ledger", ledger,
                    "--jobs-file", jobs)
            rep = json.loads(r.stdout)
            self.assertEqual(rep["skills"]["young-skill"]["state"], "stale")


class StageCheckTest(unittest.TestCase):
    def test_expiry_and_shadow_exemption(self):
        with tempfile.TemporaryDirectory() as td:
            staged = os.path.join(td, "staged")
            for name, staged_line in [("3-old-skill", days_ago(20)),
                                      ("shadow-1-x", days_ago(20))]:
                d = os.path.join(staged, name)
                os.makedirs(d)
                with open(os.path.join(d, "proposal.md"), "w") as fh:
                    fh.write(f"# Proposal\n\nStaged: {staged_line}\n")
            r = run(STAGE, "--staged-dir", staged, "--json")
            rep = json.loads(r.stdout)
            self.assertEqual(len(rep["expired"]), 1)
            r = run(STAGE, "--staged-dir", staged, "--apply")
            self.assertTrue(os.path.isdir(
                os.path.join(staged, "expired", "3-old-skill")))
            self.assertTrue(os.path.isdir(os.path.join(staged, "shadow-1-x")))

    def test_boundary_day_and_json_shape(self):
        # Exactly --days old is not yet expired; one day past is.
        # The --json report parses and names both sides.
        with tempfile.TemporaryDirectory() as td:
            staged = os.path.join(td, "staged")
            for name, staged_line in [("at-boundary", days_ago(14)),
                                      ("past-boundary", days_ago(15))]:
                d = os.path.join(staged, name)
                os.makedirs(d)
                with open(os.path.join(d, "proposal.md"), "w") as fh:
                    fh.write(f"# Proposal\n\nStaged: {staged_line}\n")
            r = run(STAGE, "--staged-dir", staged, "--days", "14",
                    "--json")
            rep = json.loads(r.stdout)
            expired = [e["name"] if isinstance(e, dict) else e
                       for e in rep["expired"]]
            self.assertEqual(expired, ["past-boundary"])
            # The non-expired side is named too, not just absent.
            self.assertNotIn("at-boundary", expired)
            self.assertIn("at-boundary", json.dumps(rep))


class ModuleLocalTestsWiredTest(unittest.TestCase):
    """Slice M (Duet item 20): module-local test suites must run
    with the kit suite, not sit unwired beside it."""

    def test_module_local_suites_pass(self):
        import subprocess
        for rel in ("modules/06-security-pack/tools/tests",
                    "modules/15-mechanics/tools/tests"):
            r = subprocess.run(
                [sys.executable, "-m", "unittest", "discover",
                 "-s", os.path.join(REPO, rel)],
                capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, rel + "\n" + r.stderr)


class KitDoctorTest(unittest.TestCase):
    def test_mixed_pins_are_listed_not_blind(self):
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "SETUP-PLAN.md"), "w") as fh:
                fh.write("# Plan\n- module core-procedures — commit aaaaaaa1111\n"
                         "- module skill-lifecycle — commit bbbbbbb2222\n"
                         "- [ ] Something DEFERRED due 2020-01-01\n")
            with open(os.path.join(td, "JOBS.md"), "w") as fh:
                fh.write("# Jobs\n")
            with open(os.path.join(td, "OPERATING_PROCEDURES.md"), "w") as fh:
                fh.write("# Procedures\n")
            r = run(DOCTOR, "--workspace", td, "--json")
            rep = json.loads(r.stdout)
            notes = " ".join(rep["notes"])
            self.assertIn("aaaaaaa1111", notes)
            self.assertIn("bbbbbbb2222", notes)
            self.assertTrue(any("overdue" in p for p in rep["problems"]))

    def _doctor_workspace(self, td, plan):
        with open(os.path.join(td, "SETUP-PLAN.md"), "w") as fh:
            fh.write(plan)
        with open(os.path.join(td, "JOBS.md"), "w") as fh:
            fh.write("# Jobs\n")
        with open(os.path.join(td, "OPERATING_PROCEDURES.md"), "w") as fh:
            fh.write("# Procedures\n")
        return json.loads(run(DOCTOR, "--workspace", td, "--json").stdout)

    def test_due_field_governs_the_deferred_row(self):
        with tempfile.TemporaryDirectory() as td:
            # A status-cell date in the past must not make the row
            # overdue when the explicit due: field is in the future.
            rep = self._doctor_workspace(
                td, "# Plan\n- install — commit aaaaaaa1111\n"
                    "- [ ] Money-watch first run DEFERRED due: 2099-01-01"
                    " — PART DONE 2020-01-01\n")
            self.assertFalse(any("overdue" in p for p in rep["problems"]))
            # And a past due: field governs even beside a future date.
            rep = self._doctor_workspace(
                td, "# Plan\n- install — commit aaaaaaa1111\n"
                    "- [ ] Money-watch first run DEFERRED due: 2020-01-01"
                    " — rescheduled from 2099-01-01\n")
            self.assertTrue(any("overdue" in p for p in rep["problems"]))

    def test_labeled_pin_beats_a_disclaimed_hash(self):
        with tempfile.TemporaryDirectory() as td:
            real, fake = "a" * 40, "b" * 40
            rep = self._doctor_workspace(
                td, f"# Plan\n- install pin: {real}\n"
                    f"- note: the hash {fake} was NOT used as the pin;"
                    " it is an ancestor repo's HEAD\n")
            notes = " ".join(rep["notes"])
            self.assertIn(real, notes)
            self.assertNotIn(fake, notes)
            self.assertNotIn("mixed pins", notes)

    def test_baseline_reports_edits_and_missing(self):
        import hashlib
        with tempfile.TemporaryDirectory() as td:
            keep = os.path.join(td, "keep.md")
            with open(keep, "w") as fh:
                fh.write("original\n")
            keep_hash = hashlib.sha256(b"original\n").hexdigest()
            gone_hash = hashlib.sha256(b"gone\n").hexdigest()
            with open(os.path.join(td, "gone.md"), "w") as fh:
                fh.write("gone\n")
            with open(os.path.join(td, "SETUP-PLAN.md"), "w") as fh:
                fh.write("# Plan\n- install — commit aaaaaaa1111\n"
                         "## Installed files (baseline)\n"
                         f"- installed: keep.md sha256:{keep_hash}\n"
                         f"- installed: gone.md sha256:{gone_hash}\n")
            with open(os.path.join(td, "JOBS.md"), "w") as fh:
                fh.write("# Jobs\n")
            with open(os.path.join(td, "OPERATING_PROCEDURES.md"), "w") as fh:
                fh.write("# Procedures\n")
            # clean state: no edit note, no missing problem
            rep = json.loads(run(DOCTOR, "--workspace", td, "--json").stdout)
            self.assertFalse(any("edited since install" in n
                                 for n in rep["notes"]))
            self.assertFalse(any("baselined file missing" in p
                                 for p in rep["problems"]))
            # edit keep.md -> note; delete gone.md -> problem
            with open(keep, "w") as fh:
                fh.write("edited\n")
            os.remove(os.path.join(td, "gone.md"))
            rep = json.loads(run(DOCTOR, "--workspace", td, "--json").stdout)
            self.assertTrue(any("edited since install: keep.md" in n
                                for n in rep["notes"]))
            self.assertTrue(any("baselined file missing: gone.md" in p
                                for p in rep["problems"]))

    def test_baseline_class_tokens_are_accepted(self):
        import hashlib
        with tempfile.TemporaryDirectory() as td:
            tool = os.path.join(td, "tool.py")
            with open(tool, "w") as fh:
                fh.write("tool\n")
            h = hashlib.sha256(b"tool\n").hexdigest()
            with open(os.path.join(td, "SETUP-PLAN.md"), "w") as fh:
                fh.write("# Plan\n- install — commit aaaaaaa1111\n"
                         "## Installed files (baseline)\n"
                         f"- installed: tool.py sha256:{h} static-verbatim\n")
            with open(os.path.join(td, "JOBS.md"), "w") as fh:
                fh.write("# Jobs\n")
            with open(os.path.join(td, "OPERATING_PROCEDURES.md"), "w") as fh:
                fh.write("# Procedures\n")
            rep = json.loads(run(DOCTOR, "--workspace", td, "--json").stdout)
            self.assertTrue(any("1 hashed, 0 accumulating" in n
                                for n in rep["notes"]))
            self.assertFalse(any("edited since install" in n
                                 for n in rep["notes"]))
            with open(tool, "w") as fh:
                fh.write("tampered\n")
            rep = json.loads(run(DOCTOR, "--workspace", td, "--json").stdout)
            self.assertTrue(any("edited since install: tool.py" in n
                                for n in rep["notes"]))

    def test_accumulating_files_are_inventoried_not_diffed(self):
        import hashlib
        with tempfile.TemporaryDirectory() as td:
            q = os.path.join(td, "queue.md")
            with open(q, "w") as fh:
                fh.write("item 1\n")
            with open(os.path.join(td, "SETUP-PLAN.md"), "w") as fh:
                fh.write("# Plan\n- install — commit aaaaaaa1111\n"
                         "## Installed files (baseline)\n"
                         "- installed: queue.md accumulating\n")
            with open(os.path.join(td, "JOBS.md"), "w") as fh:
                fh.write("# Jobs\n")
            with open(os.path.join(td, "OPERATING_PROCEDURES.md"), "w") as fh:
                fh.write("# Procedures\n")
            with open(q, "w") as fh:
                fh.write("item 1\nitem 2\nitem 3\n")
            rep = json.loads(run(DOCTOR, "--workspace", td, "--json").stdout)
            self.assertFalse(any("edited since install" in n
                                 for n in rep["notes"]))
            self.assertTrue(any("1 hashed, 0 accumulating" not in n and
                                "accumulating" in n for n in rep["notes"]))

    def test_missing_accumulating_file_is_noted_not_a_problem(self):
        # Run 15 friction: deleting an accumulating file (a service
        # log) produced no doctor output at all, while a missing
        # hashed file was a PROBLEM. Absence is noted, never diffed,
        # and not a problem.
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "SETUP-PLAN.md"), "w") as fh:
                fh.write("# Plan\n- install — commit aaaaaaa1111\n"
                         "## Installed files (baseline)\n"
                         "- installed: queue.md accumulating\n")
            with open(os.path.join(td, "JOBS.md"), "w") as fh:
                fh.write("# Jobs\n")
            with open(os.path.join(td, "OPERATING_PROCEDURES.md"), "w") as fh:
                fh.write("# Procedures\n")
            rep = json.loads(run(DOCTOR, "--workspace", td, "--json").stdout)
            self.assertTrue(any("accumulating file missing" in n and
                                "queue.md" in n for n in rep["notes"]))
            self.assertFalse(any("queue.md" in p for p in rep["problems"]))
            # And a present accumulating file draws no such note.
            with open(os.path.join(td, "queue.md"), "w") as fh:
                fh.write("item 1\n")
            rep = json.loads(run(DOCTOR, "--workspace", td, "--json").stdout)
            self.assertFalse(any("accumulating file missing" in n
                                 for n in rep["notes"]))

    def test_recorded_removal_is_a_note_not_a_problem(self):
        # EX-022/023: a file the user deleted on purpose, recorded
        # with a "- removed:" line, must not be reported as damage
        # forever — and repair must never resurrect it.
        import hashlib
        with tempfile.TemporaryDirectory() as td:
            h = hashlib.sha256(b"gone\n").hexdigest()
            rep = self._doctor_workspace(
                td, "# Plan\n- install — commit aaaaaaa1111\n"
                    "## Installed files (baseline)\n"
                    f"- installed: gone.md sha256:{h} static-rendered"
                    " core/example\n"
                    "- removed: gone.md 2026-11-01 user deleted it"
                    " on purpose\n")
            self.assertFalse(any("gone.md" in p
                                 for p in rep["problems"]))
            self.assertTrue(any("recorded removal" in n and
                                "gone.md" in n for n in rep["notes"]))

    def test_missing_static_verbatim_offers_repair_or_removal(self):
        import hashlib
        with tempfile.TemporaryDirectory() as td:
            h = hashlib.sha256(b"tool\n").hexdigest()
            rep = self._doctor_workspace(
                td, "# Plan\n- install — commit aaaaaaa1111\n"
                    "## Installed files (baseline)\n"
                    f"- installed: tool.py sha256:{h} static-verbatim"
                    " core/example from:core/example:tools/tool.py\n")
            self.assertTrue(any("repair, or record the removal" in p
                                for p in rep["problems"]))

    def test_missing_static_verbatim_without_source_offers_no_repair(self):
        # EX-024/025 (R11): a legacy static-verbatim line with no
        # from: token is not repairable — the wizard's repair
        # reads the source from that token and refuses without
        # it. The doctor must not offer a repair that will abort.
        import hashlib
        with tempfile.TemporaryDirectory() as td:
            h = hashlib.sha256(b"tool\n").hexdigest()
            rep = self._doctor_workspace(
                td, "# Plan\n- install — commit aaaaaaa1111\n"
                    "## Installed files (baseline)\n"
                    f"- installed: tool.py sha256:{h} static-verbatim"
                    " core/example\n")
            self.assertTrue(any("not repairable" in p
                                for p in rep["problems"]))
            self.assertFalse(any("repair, or record the removal" in p
                                 for p in rep["problems"]))

    def test_two_modules_claiming_one_path_is_a_problem(self):
        import hashlib
        with tempfile.TemporaryDirectory() as td:
            with open(os.path.join(td, "shared.md"), "w") as fh:
                fh.write("shared\n")
            h = hashlib.sha256(b"shared\n").hexdigest()
            rep = self._doctor_workspace(
                td, "# Plan\n- install — commit aaaaaaa1111\n"
                    "## Installed files (baseline)\n"
                    f"- installed: shared.md sha256:{h}"
                    " static-rendered core/one\n"
                    f"- installed: shared.md sha256:{h}"
                    " static-rendered core/two\n")
            self.assertTrue(any("claimed by two modules" in p
                                for p in rep["problems"]))


MODULE_YAML = os.path.join(REPO, "tools", "module_yaml.py")
BUILD_DIR = os.path.join(REPO, "tools", "build_directory.py")
SELFCHECK = os.path.join(REPO, "tools", "kit_selfcheck.py")

MODULE_FIXTURE = (
    'id: {mid}\n'
    'dir: modules/{folder}\n'
    'title: Example\n'
    'pitch: "A pitch."\n'
    'version: "0.1"\n'
    'maintainer: A Person\n'
    'license: MIT\n'
    'kit_compat: [kit-1]\n'
    'depends_on: []\n'
    'requires: []\n'
    'degrades_without: []\n'
    'reads: "the files."\n'
    'writes: "a register."\n'
    'network: "none."\n'
    'jobs: "none."\n'
    'rehearsed_at: "rehearsed at abc1234"\n'
    'data_classes: [personal]\n'
    'action_classes: [none]\n'
    'files: []\n')


def git(repo, *argv):
    return subprocess.run(["git", "-C", repo] + list(argv),
                          capture_output=True, text=True)


def make_repo(td, modules):
    """A git repo holding the given (folder, module-id) modules."""
    os.makedirs(os.path.join(td, "modules"))
    for folder, mid in modules:
        mdir = os.path.join(td, "modules", folder)
        os.makedirs(mdir)
        with open(os.path.join(mdir, "module.yaml"), "w") as fh:
            fh.write(MODULE_FIXTURE.format(mid=mid, folder=folder))
    git(td, "init", "-q")
    git(td, "config", "user.email", "t@example.com")
    git(td, "config", "user.name", "Test")
    git(td, "add", "-A")
    git(td, "commit", "-qm", "fixture")
    # The fixture's rehearsed_at must carry a pin that resolves
    # in this repo (check 12 resolves for real in git checkouts).
    head = git(td, "rev-parse", "--short", "HEAD").stdout.strip()
    for folder, _mid in modules:
        y = os.path.join(td, "modules", folder, "module.yaml")
        text = open(y, encoding="utf-8").read().replace(
            "abc1234", head)
        with open(y, "w", encoding="utf-8") as fh:
            fh.write(text)
    git(td, "add", "-A")
    git(td, "commit", "-qm", "pin")
    return td


class BuildDirectoryTest(unittest.TestCase):
    def test_clean_tree_generates_and_stamps_head(self):
        with tempfile.TemporaryDirectory() as td:
            make_repo(td, [("example", "core/example")])
            r = run(BUILD_DIR, "--repo", td, "--library", "core")
            self.assertEqual(r.returncode, 0, r.stderr)
            doc = json.load(open(os.path.join(td, "directory.json")))
            head = git(td, "rev-parse", "HEAD").stdout.strip()
            self.assertEqual(doc["generated_from"], head)
            self.assertNotIn("reviewed_at", doc["modules"][0])

    def test_field_library_foreign_deps(self):
        # A field library's modules depend on core modules that are
        # not in the field repo: well-formed foreign ids generate,
        # malformed ones still stop generation (mirrors the
        # selfcheck's --field exemption).
        with tempfile.TemporaryDirectory() as td:
            make_repo(td, [("derm", "medical/derm")])
            p = os.path.join(td, "modules", "derm", "module.yaml")
            text = open(p).read().replace(
                "depends_on: []",
                "depends_on: [core/core-procedures]")
            with open(p, "w") as fh:
                fh.write(text)
            git(td, "add", "-A")
            git(td, "commit", "-qm", "foreign dep")
            r = run(BUILD_DIR, "--repo", td, "--library", "medical")
            self.assertEqual(r.returncode, 0, r.stderr)
        with tempfile.TemporaryDirectory() as td:
            make_repo(td, [("derm", "medical/derm")])
            p = os.path.join(td, "modules", "derm", "module.yaml")
            text = open(p).read().replace(
                "depends_on: []", "depends_on: [core/]")
            with open(p, "w") as fh:
                fh.write(text)
            git(td, "add", "-A")
            git(td, "commit", "-qm", "malformed foreign dep")
            r = run(BUILD_DIR, "--repo", td, "--library", "medical")
            self.assertEqual(r.returncode, 1)
            self.assertIn("unknown module", r.stderr)

    def test_dirty_tree_is_refused(self):
        with tempfile.TemporaryDirectory() as td:
            make_repo(td, [("example", "core/example")])
            with open(os.path.join(td, "modules", "example",
                                   "module.yaml"), "a") as fh:
                fh.write("# a note\n")
            r = run(BUILD_DIR, "--repo", td, "--library", "core")
            self.assertEqual(r.returncode, 1)
            self.assertIn("dirty", r.stderr)

    def test_no_git_fails_instead_of_a_null_pin(self):
        with tempfile.TemporaryDirectory() as td:
            mdir = os.path.join(td, "modules", "example")
            os.makedirs(mdir)
            with open(os.path.join(mdir, "module.yaml"), "w") as fh:
                fh.write(MODULE_FIXTURE.format(mid="core/example",
                                               folder="example"))
            r = run(BUILD_DIR, "--repo", td, "--library", "core")
            self.assertEqual(r.returncode, 1)
            self.assertFalse(os.path.exists(
                os.path.join(td, "directory.json")))

    def test_review_fields_and_unknown_keys_stop_generation(self):
        with tempfile.TemporaryDirectory() as td:
            make_repo(td, [("example", "core/example")])
            p = os.path.join(td, "modules", "example", "module.yaml")
            with open(p, "a") as fh:
                fh.write("reviewed_by: A Person\n")
            git(td, "add", "-A")
            git(td, "commit", "-qm", "add review field")
            r = run(BUILD_DIR, "--repo", td, "--library", "core")
            self.assertEqual(r.returncode, 1)
            self.assertIn("allowlist", r.stderr)

    def test_namespace_and_duplicate_ids_are_enforced(self):
        with tempfile.TemporaryDirectory() as td:
            make_repo(td, [("example", "other/example")])
            r = run(BUILD_DIR, "--repo", td, "--library", "core")
            self.assertEqual(r.returncode, 1)
            self.assertIn("namespace", r.stderr)
        with tempfile.TemporaryDirectory() as td:
            make_repo(td, [("one", "core/example"),
                           ("two", "core/example")])
            r = run(BUILD_DIR, "--repo", td, "--library", "core")
            self.assertEqual(r.returncode, 1)
            self.assertIn("duplicate", r.stderr)

    def test_absent_advisories_source_means_no_file(self):
        with tempfile.TemporaryDirectory() as td:
            make_repo(td, [("example", "core/example")])
            stale = os.path.join(td, "advisories.json")
            with open(stale, "w") as fh:
                fh.write("{}\n")
            git(td, "add", "-A")
            git(td, "commit", "-qm", "stale fabricated advisories")
            r = run(BUILD_DIR, "--repo", td, "--library", "core")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertFalse(os.path.exists(stale))

    def test_advisories_validate(self):
        with tempfile.TemporaryDirectory() as td:
            make_repo(td, [("example", "core/example")])
            with open(os.path.join(td, "advisories.yaml"), "w") as fh:
                fh.write("advisories:\n"
                         "  - id: ADV-2026-001\n"
                         "    module: core/example\n"
                         "    pin: all\n"
                         "    date: 2026-11-21\n"
                         "    reason: a bad pin shipped\n"
                         "    remedy: suspend core/example\n")
            git(td, "add", "-A")
            git(td, "commit", "-qm", "advisories")
            r = run(BUILD_DIR, "--repo", td, "--library", "core")
            self.assertEqual(r.returncode, 0, r.stderr)
            doc = json.load(open(os.path.join(td, "advisories.json")))
            self.assertEqual(len(doc["advisories"]), 1)
            with open(os.path.join(td, "advisories.yaml"), "w") as fh:
                fh.write("advisories:\n"
                         "  - id: ADV-2026-001\n"
                         "    module: core/example\n"
                         "    pin: shortpin\n"
                         "    date: 2026-11-21\n"
                         "    reason: a bad pin shipped\n"
                         "    remedy: suspend core/example\n")
            git(td, "add", "-A")
            git(td, "commit", "-qm", "bad advisory")
            r = run(BUILD_DIR, "--repo", td, "--library", "core")
            self.assertEqual(r.returncode, 1)

    def _advisory_repo(self, td, module_field):
        make_repo(td, [("example", "core/example")])
        with open(os.path.join(td, "advisories.yaml"), "w") as fh:
            fh.write("advisories:\n"
                     "  - id: ADV-2026-001\n"
                     f"    module: {module_field}\n"
                     "    pin: all\n"
                     "    date: 2026-11-21\n"
                     "    reason: a bad pin shipped\n"
                     "    remedy: suspend it\n")
        git(td, "add", "-A")
        git(td, "commit", "-qm", "advisories")

    def test_advisory_module_must_resolve(self):
        # EX-024/025 (R3): resolvability used to be void for any
        # id containing "/" — a typoed own-library advisory
        # (core/exampl) passed validation and would never match
        # an installed module at audit. Only the library itself
        # or a module this catalog carries resolves.
        with tempfile.TemporaryDirectory() as td:
            self._advisory_repo(td, "core/exampl")
            r = run(BUILD_DIR, "--repo", td, "--library", "core")
            self.assertEqual(r.returncode, 1)
            self.assertIn("does not resolve", r.stderr)
        with tempfile.TemporaryDirectory() as td:
            self._advisory_repo(td, "bogus/example")
            r = run(BUILD_DIR, "--repo", td, "--library", "core")
            self.assertEqual(r.returncode, 1)
            self.assertIn("does not resolve", r.stderr)
        with tempfile.TemporaryDirectory() as td:
            self._advisory_repo(td, "core")
            r = run(BUILD_DIR, "--repo", td, "--library", "core")
            self.assertEqual(r.returncode, 0, r.stderr)
            doc = json.load(open(os.path.join(td, "advisories.json")))
            self.assertEqual(len(doc["advisories"]), 1)
        # The positive module case (EX-030/031, S16): a valid
        # module id validates clean — the rejections above are
        # only meaningful if the real thing passes.
        with tempfile.TemporaryDirectory() as td:
            self._advisory_repo(td, "core/example")
            r = run(BUILD_DIR, "--repo", td, "--library", "core")
            self.assertEqual(r.returncode, 0, r.stderr)
            doc = json.load(open(os.path.join(td, "advisories.json")))
            self.assertEqual(len(doc["advisories"]), 1)

    def test_pitch_cap_is_enforced(self):
        # Fix item 26's missing fixture: catalog text is
        # length-capped, and the generator is where it bites.
        with tempfile.TemporaryDirectory() as td:
            make_repo(td, [("example", "core/example")])
            p = os.path.join(td, "modules", "example", "module.yaml")
            text = open(p).read().replace(
                'pitch: "A pitch."', 'pitch: "' + "x" * 401 + '"')
            with open(p, "w") as fh:
                fh.write(text)
            git(td, "add", "-A")
            git(td, "commit", "-qm", "long pitch")
            r = run(BUILD_DIR, "--repo", td, "--library", "core")
            self.assertEqual(r.returncode, 1)
            self.assertIn("capped", r.stderr)

    def _repo_with_yaml(self, td, yaml_text, extra_files=None):
        make_repo(td, [("example", "core/example")])
        p = os.path.join(td, "modules", "example", "module.yaml")
        with open(p, "w") as fh:
            fh.write(yaml_text)
        for rel, text in (extra_files or {}).items():
            fp = os.path.join(td, "modules", "example", rel)
            os.makedirs(os.path.dirname(fp), exist_ok=True)
            with open(fp, "w") as fh:
                fh.write(text)
        git(td, "add", "-A")
        git(td, "commit", "-qm", "custom records")

    def test_nested_and_advisory_keys_stop_generation(self):
        # v0.14 fixture round: the allowlist bound only top-level
        # keys, so a self-asserted reviewed_by nested in a files
        # or tiers item — or attached to an advisory, with a
        # severity for company — was published verbatim in the
        # catalog. The fixture confirmed all three paths against
        # the unfixed generator before this fix.
        base = MODULE_FIXTURE.format(mid="core/example",
                                     folder="example")
        cases = [
            ("files item", base.replace(
                "files: []\n",
                "files:\n  - path: MODULE.md\n"
                "    class: static-verbatim\n"
                "    reviewed_by: Self Asserted\n"),
             {"MODULE.md": "# Example\n"}),
            ("tiers item", base.replace(
                "files: []\n",
                "tiers:\n  - id: lite\n"
                "    description: \"The lite tier.\"\n"
                "    reviewed_by: Self Asserted\nfiles: []\n"),
             {}),
        ]
        for name, yaml_text, extra in cases:
            with self.subTest(case=name):
                with tempfile.TemporaryDirectory() as td:
                    self._repo_with_yaml(td, yaml_text, extra)
                    r = run(BUILD_DIR, "--repo", td, "--library",
                            "core")
                    self.assertEqual(r.returncode, 1, r.stdout)
                    self.assertIn("allowlist", r.stderr)
        with tempfile.TemporaryDirectory() as td:
            make_repo(td, [("example", "core/example")])
            with open(os.path.join(td, "advisories.yaml"), "w") as fh:
                fh.write("advisories:\n"
                         "  - id: ADV-2026-001\n"
                         "    module: core/example\n"
                         "    pin: all\n"
                         "    date: 2026-11-21\n"
                         "    reason: a bad pin shipped\n"
                         "    remedy: suspend it\n"
                         "    reviewed_by: Self Asserted\n"
                         "    severity: critical\n")
            git(td, "add", "-A")
            git(td, "commit", "-qm", "advisory with extra keys")
            r = run(BUILD_DIR, "--repo", td, "--library", "core")
            self.assertEqual(r.returncode, 1)
            self.assertIn("advisory allowlist", r.stderr)

    def test_unvalidated_catalog_fields_stop_generation(self):
        # v0.14 fixture round: collect_entries copied declared
        # values into the trusted catalog without any of the
        # validation the selfcheck applies to the same records,
        # so a fixture module declaring an unqualified id shape,
        # a dir naming another folder, a scalar data_classes, an
        # unknown class, an escaping file path, an unresolved
        # dependency, and an undeclared shipped file generated
        # cleanly. Each case below is one of those values.
        base = MODULE_FIXTURE.format(mid="core/example",
                                     folder="example")
        cases = [
            ("id shape", MODULE_FIXTURE.format(mid="core/a/b",
                                               folder="example"),
             {}, "not a qualified"),
            ("dir mismatch", base.replace(
                "dir: modules/example", "dir: modules/other"),
             {}, "does not match its folder"),
            ("scalar classes", base.replace(
                "data_classes: [personal]", "data_classes: personal"),
             {}, "not a list of class names"),
            ("unknown class", base.replace(
                "data_classes: [personal]", "data_classes: [bogus]"),
             {}, "unknown class in data_classes"),
            ("escaping file", base.replace(
                "files: []\n",
                "files:\n  - path: ../outside.txt\n"
                "    class: static-verbatim\n"),
             {}, "escapes the module directory"),
            ("unknown file class", base.replace(
                "files: []\n",
                "files:\n  - path: MODULE.md\n    class: bogus\n"),
             {"MODULE.md": "# Example\n"}, "unknown class"),
            ("missing declared file", base.replace(
                "files: []\n",
                "files:\n  - path: MODULE.md\n"
                "    class: static-verbatim\n"),
             {}, "declared file missing"),
            ("unknown dependency", base.replace(
                "depends_on: []", "depends_on: [core/missing]"),
             {}, "depends_on names unknown module"),
            ("undeclared shipped file", base,
             {"tools/extra.py": "# shipped but undeclared\n"},
             "not declared in files"),
        ]
        for name, yaml_text, extra, needle in cases:
            with self.subTest(case=name):
                with tempfile.TemporaryDirectory() as td:
                    self._repo_with_yaml(td, yaml_text, extra)
                    r = run(BUILD_DIR, "--repo", td, "--library",
                            "core")
                    self.assertEqual(r.returncode, 1, r.stdout)
                    self.assertIn(needle, r.stderr)

    def test_symlink_output_is_refused_and_target_untouched(self):
        # v0.14 fixture round: directory.json committed as a
        # symlink satisfied the clean-tree gate, and dump()
        # followed the link, truncating a file outside the repo
        # and replacing it with catalog JSON.
        with tempfile.TemporaryDirectory() as td, \
                tempfile.TemporaryDirectory() as od:
            make_repo(td, [("example", "core/example")])
            dummy = os.path.join(od, "dummy.txt")
            with open(dummy, "w") as fh:
                fh.write("SENTINEL\n")
            os.symlink(dummy, os.path.join(td, "directory.json"))
            git(td, "add", "-A")
            git(td, "commit", "-qm", "planted symlink")
            r = run(BUILD_DIR, "--repo", td, "--library", "core")
            self.assertEqual(r.returncode, 1)
            self.assertIn("symlink", r.stderr)
            with open(dummy) as fh:
                self.assertEqual(fh.read(), "SENTINEL\n")

    def test_ancestor_repo_pin_is_refused(self):
        # v0.14 fixture round: a .git-less tree nested inside
        # another repository, ignored by it so its status read
        # clean, generated a catalog stamped with the ancestor's
        # HEAD — a commit that does not contain the records.
        with tempfile.TemporaryDirectory() as td:
            git(td, "init", "-q")
            git(td, "config", "user.email", "t@example.com")
            git(td, "config", "user.name", "Test")
            with open(os.path.join(td, ".gitignore"), "w") as fh:
                fh.write("inner/\n")
            git(td, "add", "-A")
            git(td, "commit", "-qm", "outer")
            inner = os.path.join(td, "inner")
            wiz = os.path.join(inner, "wizard")
            os.makedirs(wiz)
            with open(os.path.join(wiz, "manifest.yaml"), "w") as fh:
                fh.write("library: core\n")
            mdir = os.path.join(inner, "modules", "example")
            os.makedirs(mdir)
            with open(os.path.join(mdir, "module.yaml"), "w") as fh:
                fh.write(MODULE_FIXTURE.format(mid="core/example",
                                               folder="example"))
            r = run(BUILD_DIR, "--repo", inner)
            self.assertEqual(r.returncode, 1)
            self.assertIn(".git", r.stderr)
            self.assertFalse(os.path.exists(
                os.path.join(inner, "directory.json")))


class SelfcheckFieldTest(unittest.TestCase):
    def _field_repo(self, td, extra_yaml="", files_line="files: []\n"):
        mdir = os.path.join(td, "modules", "home-operations")
        os.makedirs(mdir)
        with open(os.path.join(mdir, "module.yaml"), "w") as fh:
            fh.write(MODULE_FIXTURE.format(
                mid="field/home-operations",
                folder="home-operations").replace(
                    "files: []\n", files_line) + extra_yaml)
        with open(os.path.join(mdir, "MODULE.md"), "w") as fh:
            fh.write("# Module — Home Operations\n\n"
                     "**Reads:** the files. **Writes:** a register.\n"
                     "**Network:** none. **Jobs:** none.\n"
                     "**Data classes:** personal. "
                     "**Action classes:** none.\n\n"
                     "## Install\n\n1. Do it.\n")
        with open(os.path.join(mdir, "VERIFY.md"), "w") as fh:
            fh.write("# Verify\n\n## At install\n\n- x\n\n"
                     "## Deferred\n\n- y\n")
        return td

    def test_field_library_passes_without_a_manifest(self):
        with tempfile.TemporaryDirectory() as td:
            self._field_repo(td)
            r = run(SELFCHECK, "--repo", td, "--field", "field")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("findings=0", r.stdout)

    def test_field_mode_flags_review_fields_and_path_escape(self):
        with tempfile.TemporaryDirectory() as td:
            self._field_repo(td, extra_yaml="reviewed_by: A Person\n")
            r = run(SELFCHECK, "--repo", td, "--field", "field")
            self.assertEqual(r.returncode, 1)
            self.assertIn("not package fields", r.stdout)
        with tempfile.TemporaryDirectory() as td:
            self._field_repo(
                td, files_line="files:\n"
                               "  - path: ../outside.md\n"
                               "    class: static-verbatim\n")
            r = run(SELFCHECK, "--repo", td, "--field", "field")
            self.assertEqual(r.returncode, 1)
            self.assertIn("escapes the module directory", r.stdout)

    def test_field_mode_flags_a_duplicate_id(self):
        with tempfile.TemporaryDirectory() as td:
            self._field_repo(td)
            other = os.path.join(td, "modules", "home-operations-2")
            os.makedirs(other)
            src = open(os.path.join(
                td, "modules", "home-operations", "module.yaml")).read()
            with open(os.path.join(other, "module.yaml"), "w") as fh:
                fh.write(src.replace("modules/home-operations",
                                     "modules/home-operations-2"))
            r = run(SELFCHECK, "--repo", td, "--field", "field")
            self.assertEqual(r.returncode, 1)
            self.assertIn("duplicate module id", r.stdout)

    def test_field_mode_flags_an_undeclared_shipped_file(self):
        # Fix item 26's missing fixture (library #13's inverse
        # check): a file shipped under templates/ that
        # module.yaml never declares is counted by the audit
        # counter but invisible to the catalog.
        with tempfile.TemporaryDirectory() as td:
            self._field_repo(td)
            tdir = os.path.join(td, "modules", "home-operations",
                                "templates")
            os.makedirs(tdir)
            with open(os.path.join(tdir, "extra.md"), "w") as fh:
                fh.write("# Extra\n")
            r = run(SELFCHECK, "--repo", td, "--field", "field")
            self.assertEqual(r.returncode, 1)
            self.assertIn("shipped file not declared", r.stdout)

    def test_field_mode_flags_a_symlink_escape(self):
        # EX-024/025 (R13): confinement used to be lexical only,
        # so a symlink inside the module pointing outside passed.
        # Resolution is confinement too.
        with tempfile.TemporaryDirectory() as td:
            self._field_repo(
                td, files_line="files:\n"
                               "  - path: link.md\n"
                               "    class: static-verbatim\n")
            outside = os.path.join(td, "outside.md")
            with open(outside, "w") as fh:
                fh.write("# Outside\n")
            os.symlink(outside, os.path.join(
                td, "modules", "home-operations", "link.md"))
            r = run(SELFCHECK, "--repo", td, "--field", "field")
            self.assertEqual(r.returncode, 1)
            self.assertIn("escapes the module directory", r.stdout)

    def test_records_changed_after_the_catalog_pin_is_a_finding(self):
        # EX-024/025 (R14): the regenerate-and-diff check is
        # blind to payload-invisible edits (a same-word-count
        # prose change alters nothing the catalog stores). The
        # git half of the check reads the pin: records changed
        # after generated_from are a finding even then.
        with tempfile.TemporaryDirectory() as td:
            self._field_repo(td)
            git(td, "init", "-q")
            git(td, "config", "user.email", "t@example.com")
            git(td, "config", "user.name", "Test")
            git(td, "add", "-A")
            git(td, "commit", "-qm", "fixture")
            r = run(BUILD_DIR, "--repo", td, "--library", "field")
            self.assertEqual(r.returncode, 0, r.stderr)
            git(td, "add", "-A")
            git(td, "commit", "-qm", "catalog")
            r = run(SELFCHECK, "--repo", td, "--field", "field")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            mp = os.path.join(td, "modules", "home-operations",
                              "MODULE.md")
            with open(mp) as fh:
                prose = fh.read()
            with open(mp, "w") as fh:
                fh.write(prose.replace("1. Do it.", "1. Do it!"))
            git(td, "add", "-A")
            git(td, "commit", "-qm", "payload-invisible prose edit")
            r = run(SELFCHECK, "--repo", td, "--field", "field")
            self.assertEqual(r.returncode, 1)
            self.assertIn("changed after directory.json's "
                          "generated_from pin", r.stdout)
            self.assertNotIn("directory.json is stale", r.stdout)


class SelfcheckCoreTest(unittest.TestCase):
    def _core_repo(self, td, compat="[kit-1]"):
        sys.path.insert(0, os.path.join(REPO, "tools"))
        import kit_selfcheck as ks
        mdir = os.path.join(td, "modules", "02-example")
        os.makedirs(mdir)
        with open(os.path.join(mdir, "module.yaml"), "w") as fh:
            fh.write(MODULE_FIXTURE.format(
                mid="core/example", folder="02-example").replace(
                    "[kit-1]", compat))
        with open(os.path.join(mdir, "MODULE.md"), "w") as fh:
            fh.write("# Module — Example\n\n"
                     "**Reads:** the files. **Writes:** a register.\n"
                     "**Network:** none. **Jobs:** none.\n"
                     "**Data classes:** personal. "
                     "**Action classes:** none.\n\n"
                     "## Install\n\n1. Do it.\n")
        with open(os.path.join(mdir, "VERIFY.md"), "w") as fh:
            fh.write("# Verify\n\n## At install\n\n- x\n\n"
                     "## Deferred\n\n- y\n")
        wdir = os.path.join(td, "wizard")
        os.makedirs(wdir)
        manifest = os.path.join(wdir, "manifest.yaml")
        with open(manifest, "w") as fh:
            fh.write("library: core\n"
                     "interface_version: 1\n"
                     "profiles:\n"
                     "  - id: starter\n"
                     "    modules: [core/example]\n"
                     "    audit_words: 0\n"
                     "  - id: standard\n"
                     "    modules: [core/example]\n"
                     "    audit_words: 0\n")
        everything = ks.round100(ks.words(manifest)
                                 + ks.count_module_words(mdir))
        # README carries the prose figure; the module and profile
        # tables live in docs/details.md (their home since PR #94).
        with open(os.path.join(td, "README.md"), "w") as fh:
            fh.write("# Fixture\n\n"
                     f"A full install reads on the order of {everything} "
                     "words of kit.\n")
        os.makedirs(os.path.join(td, "docs"))
        with open(os.path.join(td, "docs", "details.md"), "w") as fh:
            fh.write("# Details\n\n"
                     "| 02 | Example | x |\n\n"
                     "| **Starter** | 02 | ~0 words |\n"
                     "| **Standard** | 02 | ~0 words |\n"
                     f"| Everything | all | ~{everything} words |\n")
        git(td, "init", "-q")
        git(td, "config", "user.email", "t@example.com")
        git(td, "config", "user.name", "Test")
        git(td, "add", "-A")
        git(td, "commit", "-qm", "fixture")
        # The fixture pin must resolve in this repo (check 12).
        head = git(td, "rev-parse", "--short", "HEAD").stdout.strip()
        y = os.path.join(mdir, "module.yaml")
        text = open(y, encoding="utf-8").read().replace(
            "abc1234", head)
        with open(y, "w", encoding="utf-8") as fh:
            fh.write(text)
        git(td, "add", "-A")
        git(td, "commit", "-qm", "pin")
        return td

    def test_missing_directory_json_is_a_finding_in_core_mode(self):
        # EX-024/025 (R14): the freshness block used to run only
        # when directory.json existed, so a core repo with no
        # catalog at all passed clean.
        with tempfile.TemporaryDirectory() as td:
            self._core_repo(td)
            r = run(SELFCHECK, "--repo", td)
            self.assertEqual(r.returncode, 1)
            self.assertIn("directory.json is missing", r.stdout)
            r = run(BUILD_DIR, "--repo", td)
            self.assertEqual(r.returncode, 0, r.stderr)
            git(td, "add", "-A")
            git(td, "commit", "-qm", "catalog")
            r = run(SELFCHECK, "--repo", td)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_kit_compat_gate_is_checked(self):
        # Fix item 26's missing fixture: a module whose
        # kit_compat does not name the manifest's interface
        # version may not be offered by the wizard.
        with tempfile.TemporaryDirectory() as td:
            self._core_repo(td, compat="[kit-9]")
            r = run(SELFCHECK, "--repo", td)
            self.assertEqual(r.returncode, 1)
            self.assertIn("kit_compat", r.stdout)
            self.assertIn("does not name kit-1", r.stdout)

    def test_stale_catalog_is_a_finding(self):
        # Fix item 26's missing fixture: records edited after
        # generation, catalog not regenerated.
        with tempfile.TemporaryDirectory() as td:
            self._core_repo(td)
            r = run(BUILD_DIR, "--repo", td)
            self.assertEqual(r.returncode, 0, r.stderr)
            git(td, "add", "-A")
            git(td, "commit", "-qm", "catalog")
            p = os.path.join(td, "modules", "02-example",
                             "module.yaml")
            with open(p) as fh:
                text = fh.read()
            with open(p, "w") as fh:
                fh.write(text.replace('title: Example',
                                      'title: Example Revised'))
            r = run(SELFCHECK, "--repo", td)
            self.assertEqual(r.returncode, 1)
            self.assertIn("directory.json is stale", r.stdout)


class VendoringGuardTest(unittest.TestCase):
    """Check 14: fetched images are never committed under a module
    that fetches them at import (medical/derm-rehearsal)."""

    def _repo(self, td, files):
        for rel, data in files.items():
            p = os.path.join(td, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as fh:
                fh.write(data)
        git(td, "init", "-q")
        git(td, "add", "-Af")
        return td

    def ks(self):
        sys.path.insert(0, os.path.join(REPO, "tools"))
        import kit_selfcheck as ks
        return ks

    def test_tracked_images_flagged(self):
        ks = self.ks()
        d = "medical/derm-rehearsal"
        with tempfile.TemporaryDirectory() as td:
            self._repo(td, {
                f"{d}/images/.gitignore": b"*\n!.gitignore\n",
                f"{d}/images/fixture-one.bin": b"FIXTURE bytes\n",
                f"{d}/images/CREDITS": b"FIXTURE credits\n",
                f"{d}/fixtures/stray.PNG": b"FIXTURE bytes\n",
                f"{d}/tools/ok.py": b"",
                "elsewhere/picture.png": b"FIXTURE bytes\n"})
            got = ks.tracked_image_findings(td, d)
        self.assertEqual(len(got), 3, got)
        joined = "\n".join(got)
        for rel in ("images/fixture-one.bin", "images/CREDITS",
                    "fixtures/stray.PNG"):
            self.assertIn(f"tracked image file {rel}", joined)
        self.assertNotIn(".gitignore", joined)
        self.assertNotIn("picture.png", joined)

    def test_clean_module_and_non_git_checkout_pass(self):
        ks = self.ks()
        d = "medical/derm-rehearsal"
        with tempfile.TemporaryDirectory() as td:
            self._repo(td, {f"{d}/images/.gitignore": b"*\n"})
            self.assertEqual(ks.tracked_image_findings(td, d), [])
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(ks.tracked_image_findings(td, d), [])

    def test_guard_shipped_and_repo_clean(self):
        ks = self.ks()
        self.assertIn("medical/derm-rehearsal", ks.VENDOR_GUARDED)
        self.assertTrue(os.path.isfile(os.path.join(
            REPO, "medical", "derm-rehearsal", "images", ".gitignore")))
        self.assertEqual(ks.tracked_image_findings(
            REPO, "medical/derm-rehearsal"), [])


class LearnerStateGuardTest(unittest.TestCase):
    """Check 15: the learner's research files are never committed
    under the module that writes them (medical/derm-research)."""

    _repo = VendoringGuardTest._repo

    def ks(self):
        sys.path.insert(0, os.path.join(REPO, "tools"))
        import kit_selfcheck as ks
        return ks

    def test_tracked_state_flagged(self):
        ks = self.ks()
        d = "medical/derm-research"
        pats = ks.STATE_GUARDED[d]
        with tempfile.TemporaryDirectory() as td:
            self._repo(td, {
                f"{d}/templates/research-sources.starter.json": b"{}",
                f"{d}/templates/research-sources-schema.md": b"x",
                f"{d}/research-sources.json": b"{}",
                f"{d}/state/seen-pmids.json": b"{}",
                f"{d}/saved.json": b"{}",
                f"{d}/runs/run-2026-12-05T0800p0000.json": b"{}",
                f"{d}/digests/digest-2026-W49.md": b"x",
                f"{d}/digests/digest-2026-W49-manual-2.scores.json": b"{}",
                f"{d}/tools/research.py": b"",
                "elsewhere/seen-pmids.json": b"{}"})
            got = ks.tracked_state_findings(td, d, pats)
        joined = "\n".join(got)
        self.assertEqual(len(got), 6, got)
        for rel in ("research-sources.json", "state/seen-pmids.json",
                    "saved.json", "runs/run-2026-12-05T0800p0000.json",
                    "digests/digest-2026-W49.md",
                    "digests/digest-2026-W49-manual-2.scores.json"):
            self.assertIn(f"tracked learner file {rel} ", joined)
        self.assertNotIn("starter", joined)
        self.assertNotIn("schema", joined)
        self.assertNotIn("elsewhere", joined)

    def test_clean_module_and_non_git_checkout_pass(self):
        ks = self.ks()
        d = "medical/derm-research"
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(ks.tracked_state_findings(
                td, d, ks.STATE_GUARDED[d]), [])

    def test_guard_shipped_and_repo_clean(self):
        ks = self.ks()
        d = "medical/derm-research"
        self.assertIn(d, ks.STATE_GUARDED)
        self.assertTrue(os.path.isdir(os.path.join(REPO, d)))
        self.assertEqual(ks.tracked_state_findings(
            REPO, d, ks.STATE_GUARDED[d]), [])


class SelfcheckPlatformProfileTest(unittest.TestCase):
    """A platform profile's overlay files count toward its audit
    cost, and their declaration is checked."""

    def _repo(self, td, profile_lines, overlay=True):
        SelfcheckCoreTest._core_repo(self, td)
        manifest = os.path.join(td, "wizard", "manifest.yaml")
        with open(manifest, "a") as fh:
            fh.write(profile_lines)
        if overlay:
            pdir = os.path.join(td, "platforms", "example")
            os.makedirs(pdir)
            with open(os.path.join(pdir, "WIZARD.md"), "w") as fh:
                fh.write("one two three four five\n")
        return td

    def test_overlay_words_are_counted(self):
        with tempfile.TemporaryDirectory() as td:
            self._repo(td, "  - id: example\n"
                           "    platform: example-host\n"
                           "    modules: [core/example]\n"
                           "    platform_files: [platforms/example/WIZARD.md]\n"
                           "    audit_words: 0\n")
            sys.path.insert(0, os.path.join(REPO, "tools"))
            import kit_selfcheck as ks
            manifest = os.path.join(td, "wizard", "manifest.yaml")
            expect = (ks.words(manifest)
                      + ks.count_module_words(os.path.join(
                          td, "modules", "02-example")) + 5)
            r = run(SELFCHECK, "--repo", td)
            self.assertIn(f"profile example: audit cost {expect} words",
                          r.stdout)
            self.assertNotIn("platform file", r.stdout)
            self.assertNotIn("platform_files", r.stdout)

    def test_missing_overlay_file_is_a_finding(self):
        with tempfile.TemporaryDirectory() as td:
            self._repo(td, "  - id: example\n"
                           "    platform: example-host\n"
                           "    modules: [core/example]\n"
                           "    platform_files: [platforms/example/GONE.md]\n"
                           "    audit_words: 0\n")
            r = run(SELFCHECK, "--repo", td)
            self.assertEqual(r.returncode, 1)
            self.assertIn("platform file missing: platforms/example/GONE.md",
                          r.stdout)

    def test_overlay_outside_platforms_is_a_finding(self):
        with tempfile.TemporaryDirectory() as td:
            self._repo(td, "  - id: example\n"
                           "    platform: example-host\n"
                           "    modules: [core/example]\n"
                           "    platform_files: [README.md, platforms/../README.md]\n"
                           "    audit_words: 0\n")
            r = run(SELFCHECK, "--repo", td)
            self.assertEqual(r.returncode, 1)
            self.assertIn("'README.md' is not a path under platforms/",
                          r.stdout)
            self.assertIn("'platforms/../README.md' is not a path under "
                          "platforms/", r.stdout)

    def test_platform_and_files_must_come_together(self):
        with tempfile.TemporaryDirectory() as td:
            self._repo(td, "  - id: hostonly\n"
                           "    platform: example-host\n"
                           "    modules: [core/example]\n"
                           "    audit_words: 0\n"
                           "  - id: filesonly\n"
                           "    modules: [core/example]\n"
                           "    platform_files: [platforms/example/WIZARD.md]\n"
                           "    audit_words: 0\n")
            r = run(SELFCHECK, "--repo", td)
            self.assertEqual(r.returncode, 1)
            self.assertIn("profile hostonly: platform 'example-host' "
                          "declares no platform_files", r.stdout)
            self.assertIn("profile filesonly: platform_files without a "
                          "platform: field", r.stdout)


class ModuleYamlTest(unittest.TestCase):
    def _write(self, td, name, text):
        p = os.path.join(td, name)
        with open(p, "w") as fh:
            fh.write(text)
        return p

    def test_valid_document_parses(self):
        with tempfile.TemporaryDirectory() as td:
            p = self._write(td, "module.yaml",
                            'id: core/example\n'
                            'title: Example\n'
                            'pitch: "A pitch: with a colon, quoted."\n'
                            'version: "0.9"\n'
                            'depends_on: [core/core-procedures]\n'
                            'requires: []\n'
                            'rehearsed_at: null\n'
                            'kit_compat: [kit-1]\n'
                            'files:\n'
                            '  - path: tools/x.py\n'
                            '    class: static-verbatim\n'
                            '  - path: register.template.md\n'
                            '    class: accumulating\n')
            r = run(MODULE_YAML, p)
            self.assertEqual(r.returncode, 0, r.stderr)
            doc = json.loads(r.stdout)
            self.assertEqual(doc["id"], "core/example")
            self.assertEqual(doc["pitch"], "A pitch: with a colon, quoted.")
            self.assertEqual(doc["version"], "0.9")
            self.assertEqual(doc["depends_on"], ["core/core-procedures"])
            self.assertEqual(doc["requires"], [])
            self.assertIsNone(doc["rehearsed_at"])
            self.assertEqual(doc["files"][1],
                             {"path": "register.template.md",
                              "class": "accumulating"})

    def test_nested_map_fails_loud(self):
        with tempfile.TemporaryDirectory() as td:
            p = self._write(td, "bad.yaml",
                            "id: core/example\n"
                            "tiers:\n"
                            "  lite: the nested form\n")
            r = run(MODULE_YAML, p)
            self.assertEqual(r.returncode, 1)
            self.assertIn("bad.yaml:3", r.stderr)

    def test_anchor_fails_loud(self):
        with tempfile.TemporaryDirectory() as td:
            p = self._write(td, "bad.yaml",
                            "id: core/example\n"
                            "title: &anchor Example\n")
            r = run(MODULE_YAML, p)
            self.assertEqual(r.returncode, 1)
            self.assertIn("bad.yaml:2", r.stderr)
            self.assertIn("anchor", r.stderr)

    def test_block_scalar_and_tab_fail_loud(self):
        with tempfile.TemporaryDirectory() as td:
            p = self._write(td, "bad.yaml",
                            "id: core/example\n"
                            "pitch: |\n"
                            "  a multi-line pitch\n")
            r = run(MODULE_YAML, p)
            self.assertEqual(r.returncode, 1)
            self.assertIn("bad.yaml:2", r.stderr)
            p = self._write(td, "bad2.yaml",
                            "id: core/example\n"
                            "\ttitle: Example\n")
            r = run(MODULE_YAML, p)
            self.assertEqual(r.returncode, 1)
            self.assertIn("bad2.yaml:2", r.stderr)
            self.assertIn("tab", r.stderr)

    def test_out_of_subset_scalars_fail_loud(self):
        # The EX-022/023 reviewers' probes: every spelling full
        # YAML would silently reinterpret must be an error here,
        # named by file and line — including the probe that would
        # have manufactured a review record out of a comment.
        cases = [
            'version: 0.9 # bumped',
            "title: 'Morning Brief'",
            'version: !!str 0.9',
            'kit_compat: [[kit-1]]',
            'reviewed_by: ~',
            'reviewed_by: null # pending review',
            'reviewed_by: Null',
            'reviewed_by: false',
            'reviewed_by: yes',
            'title: on',
            'title: Off',
            'title: No',
            'title: say "hi" there',
            'title: "unterminated',
        ]
        with tempfile.TemporaryDirectory() as td:
            for line in cases:
                p = self._write(td, "bad.yaml",
                                "id: core/example\n" + line + "\n")
                r = run(MODULE_YAML, p)
                self.assertEqual(r.returncode, 1,
                                 f"accepted out-of-subset: {line}")
                self.assertIn("bad.yaml:2", r.stderr)

    def test_nested_block_sequence_fails_loud(self):
        with tempfile.TemporaryDirectory() as td:
            p = self._write(td, "bad.yaml",
                            "id: core/example\n"
                            "files:\n"
                            "  - - path\n")
            r = run(MODULE_YAML, p)
            self.assertEqual(r.returncode, 1)
            self.assertIn("bad.yaml:3", r.stderr)
            self.assertIn("nested", r.stderr)

    def test_block_list_item_that_is_a_list_fails_loud(self):
        # EX-024/025 (R19): `- [a, b]` used to parse into a
        # nested list no check caught — the one list form the
        # original probes missed.
        with tempfile.TemporaryDirectory() as td:
            p = self._write(td, "bad.yaml",
                            "id: core/example\n"
                            "files:\n"
                            "  - [a, b]\n")
            r = run(MODULE_YAML, p)
            self.assertEqual(r.returncode, 1)
            self.assertIn("bad.yaml:3", r.stderr)
            self.assertIn("nested", r.stderr)

    def test_block_list_map_may_hold_an_inline_list(self):
        # The manifest's own shape: a block-list map item whose
        # value is an inline list of scalars is one level, and
        # parses (the profiles in wizard/manifest.yaml rely on it).
        with tempfile.TemporaryDirectory() as td:
            p = self._write(td, "ok.yaml",
                            "profiles:\n"
                            "  - id: starter\n"
                            "    modules: [core/example]\n")
            r = run(MODULE_YAML, p)
            self.assertEqual(r.returncode, 0, r.stderr)
            doc = json.loads(r.stdout)
            self.assertEqual(doc["profiles"][0]["modules"],
                             ["core/example"])

    def test_parity_negated_class_mention_is_not_a_declaration(self):
        # EX-024/025 (R19): _class_tokens matched negated prose —
        # "no financial data is held" declared financial. A
        # negation is not a declaration.
        with tempfile.TemporaryDirectory() as td:
            self._write(td, "module.yaml",
                        'id: core/example\n'
                        'reads: "the files."\n'
                        'writes: "a register."\n'
                        'network: "none."\n'
                        'jobs: "none."\n'
                        'data_classes: [none]\n'
                        'action_classes: [none]\n')
            self._write(td, "MODULE.md",
                        "# Module — Example\n\n"
                        "**Reads:** the files. **Writes:** a register.\n"
                        "**Network:** none. **Jobs:** none.\n"
                        "**Data classes:** none — no financial data "
                        "is held. **Action classes:** none.\n")
            r = run(MODULE_YAML, "--parity", td)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_float_and_hex_scalars_fail_loud(self):
        # EX-030/031 (S13): a bare float or hex spelling parsed
        # silently into a string, neither rejected nor
        # documented — full YAML would read both as numbers,
        # and the subset has no float type. Quote the string
        # if the string is meant.
        for line in ('version: 0.9', 'pin: 0x1F', 'ratio: 1e3'):
            with tempfile.TemporaryDirectory() as td:
                p = self._write(td, "bad.yaml",
                                "id: core/example\n" + line + "\n")
                r = run(MODULE_YAML, p)
                self.assertEqual(r.returncode, 1,
                                 f"accepted out-of-subset: {line}")
                self.assertIn("bad.yaml:2", r.stderr)
                self.assertIn("float/hex", r.stderr)
        with tempfile.TemporaryDirectory() as td:
            p = self._write(td, "ok.yaml",
                            'id: core/example\nversion: "0.9"\n')
            r = run(MODULE_YAML, p)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_parity_negation_governs_its_clause(self):
        # EX-030/031 (S13): the negation check covered only the
        # token immediately after the negation word, so "no
        # personal or financial data is held" declared
        # financial. A negation governs its whole clause.
        with tempfile.TemporaryDirectory() as td:
            self._write(td, "module.yaml",
                        'id: core/example\n'
                        'reads: "the files."\n'
                        'writes: "a register."\n'
                        'network: "none."\n'
                        'jobs: "none."\n'
                        'data_classes: [none]\n'
                        'action_classes: [none]\n')
            self._write(td, "MODULE.md",
                        "# Module — Example\n\n"
                        "**Reads:** the files. **Writes:** a register.\n"
                        "**Network:** none. **Jobs:** none.\n"
                        "**Data classes:** none — no personal or "
                        "financial data is held. "
                        "**Action classes:** none.\n")
            r = run(MODULE_YAML, "--parity", td)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_parity_binds_class_sets(self):
        with tempfile.TemporaryDirectory() as td:
            self._write(td, "module.yaml",
                        'id: core/example\n'
                        'reads: "the files."\n'
                        'writes: "a register."\n'
                        'network: "none."\n'
                        'jobs: "none."\n'
                        'data_classes: [personal]\n'
                        'action_classes: [none]\n')
            self._write(td, "MODULE.md",
                        "# Module — Example\n\n"
                        "**Reads:** the files. **Writes:** a register.\n"
                        "**Network:** none. **Jobs:** none.\n"
                        "**Data classes:** personal, financial. "
                        "**Action classes:** none.\n")
            r = run(MODULE_YAML, "--parity", td)
            self.assertEqual(r.returncode, 1)
            self.assertIn("data classes disagree", r.stderr)
            self._write(td, "MODULE.md",
                        "# Module — Example\n\n"
                        "**Reads:** the files. **Writes:** a register.\n"
                        "**Network:** none. **Jobs:** none.\n"
                        "**Data classes:** personal. "
                        "**Action classes:** none.\n")
            r = run(MODULE_YAML, "--parity", td)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_parity_rejects_a_repeated_header_label(self):
        with tempfile.TemporaryDirectory() as td:
            self._write(td, "module.yaml",
                        'id: core/example\n'
                        'reads: "the files."\n'
                        'writes: "a register."\n'
                        'network: "none."\n'
                        'jobs: "none."\n'
                        'data_classes: [personal]\n'
                        'action_classes: [none]\n')
            self._write(td, "MODULE.md",
                        "# Module — Example\n\n"
                        "**Reads:** the files. **Reads:** the files.\n"
                        "**Writes:** a register.\n"
                        "**Network:** none. **Jobs:** none.\n"
                        "**Data classes:** personal. "
                        "**Action classes:** none.\n")
            r = run(MODULE_YAML, "--parity", td)
            self.assertEqual(r.returncode, 1)
            self.assertIn("repeats the reads label", r.stderr)

    def test_parity_mismatch_is_named(self):
        with tempfile.TemporaryDirectory() as td:
            self._write(td, "module.yaml",
                        'id: core/example\n'
                        'reads: "the files."\n'
                        'writes: "a register."\n'
                        'network: "none."\n'
                        'jobs: "none."\n'
                        'data_classes: [personal]\n'
                        'action_classes: [none]\n')
            self._write(td, "MODULE.md",
                        "# Module — Example\n\n"
                        "**Reads:** the files. **Writes:** something "
                        "else entirely.\n**Network:** none. "
                        "**Jobs:** none.\n"
                        "**Data classes:** personal. "
                        "**Action classes:** none.\n")
            r = run(MODULE_YAML, "--parity", td)
            self.assertEqual(r.returncode, 1)
            self.assertIn("writes disagrees", r.stderr)
            self._write(td, "MODULE.md",
                        "# Module — Example\n\n"
                        "**Reads:** the files. **Writes:** a register.\n"
                        "**Network:** none. **Jobs:** none.\n"
                        "**Data classes:** personal. "
                        "**Action classes:** none.\n")
            r = run(MODULE_YAML, "--parity", td)
            self.assertEqual(r.returncode, 0, r.stderr)


SOUL_LINT = os.path.join(
    REPO, "modules/11-persona-soul/tools/soul_lint.py")
SOUL_TEMPLATE = os.path.join(
    REPO, "modules/11-persona-soul/templates/SOUL.template.md")

VALID_SOUL = """# Test Agent

## What wins when things collide

1. Truth
2. The household
3. The user's instruction

## Examples

### Ops acknowledgment

> User: do the thing
> Agent: Done.

### Disagreement

> User: ship it anyway
> Agent: It breaks the export; I would fix that first. Your call.

### Warm mode

> User: bad news today
> Agent: That is a rough one. Here is what I can take off your plate.

### Repair

> User: that was wrong
> Agent: It was; the record is fixed.

### Anti-example

> User: do the thing
> Agent: Great question! I'd be happy to help with that!!

## How this file changes (governance)

- The core is the user's. Changes are staged diffs, approved
  before they land.
"""


class SoulLintTest(unittest.TestCase):
    def _lint(self, td, text, *extra):
        p = os.path.join(td, "SOUL.md")
        with open(p, "w") as fh:
            fh.write(text)
        return run(SOUL_LINT, p, *extra)

    def test_clean_file_is_quiet(self):
        with tempfile.TemporaryDirectory() as td:
            r = self._lint(td, VALID_SOUL)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(r.stdout, "")

    def test_word_cap_is_a_finding(self):
        with tempfile.TemporaryDirectory() as td:
            r = self._lint(td, VALID_SOUL, "--cap", "10")
            self.assertEqual(r.returncode, 1)
            self.assertIn("over the cap of 10", r.stdout)

    def test_missing_sections_are_findings(self):
        with tempfile.TemporaryDirectory() as td:
            r = self._lint(td, "# Agent\n\nBe helpful and kind.\n")
            self.assertEqual(r.returncode, 1)
            self.assertIn("no examples block", r.stdout)
            self.assertIn("no priority order", r.stdout)
            self.assertIn("no governance footer", r.stdout)

    def test_unfilled_template_never_lints_clean(self):
        # The shipped template is all slots: its placeholders
        # must not count as filled examples or as a ranking.
        r = run(SOUL_LINT, SOUL_TEMPLATE)
        self.assertEqual(r.returncode, 1)
        self.assertIn("holds 0 filled exchanges", r.stdout)
        self.assertIn("priority order holds 0 filled items",
                      r.stdout)

    def test_boilerplate_is_a_warning_not_a_finding(self):
        with tempfile.TemporaryDirectory() as td:
            text = VALID_SOUL + \
                "\nYou're not a chatbot. You're becoming someone.\n"
            r = self._lint(td, text)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("[warning]", r.stdout)
            self.assertIn("inherited boilerplate", r.stdout)

    # The EX-032/033 false-quiet fixtures: every shape below
    # passed the linter as first shipped while failing the
    # module's own VERIFY checks. Check B counts exchanges
    # (whole blockquote blocks), never lines.

    _HEAD = ("# Agent\n\n## What wins when things collide\n\n"
             "1. Truth\n2. The household\n3. The instruction\n\n")
    _GOV = ("\n## How this file changes (governance)\n\n"
            "- The core is the user's. Changes are staged "
            "diffs, approved first.\n")
    _PAIR = "> User: a request\n> Agent: a reply\n"
    _ANTI = "\n### Anti-example\n\n" + \
        "> User: a request\n> Agent: a bad reply\n"

    def _examples(self, blocks, anti=_ANTI):
        body = "\n## Examples\n"
        for i, block in enumerate(blocks):
            body += f"\n### Exchange {i + 1}\n\n{block}\n"
        return self._HEAD + body + anti + self._GOV

    def test_two_exchanges_and_anti_at_eight_lines_fails(self):
        # 2 exchanges + a 4-line anti-example = 8 blockquote
        # lines: the old line count passed this.
        anti = ("\n### Anti-example\n\n> User: a request\n"
                "> Agent: a bad reply\n> Agent: still bad\n"
                "> Agent: and still bad\n")
        text = self._examples([self._PAIR, self._PAIR], anti)
        with tempfile.TemporaryDirectory() as td:
            r = self._lint(td, text)
            self.assertEqual(r.returncode, 1)
            self.assertIn("holds 2 filled exchanges", r.stdout)

    def test_placeholder_anti_example_fails(self):
        anti = ("\n### Anti-example\n\n> <USER: any request>\n"
                "> <AGENT: a reply that gets it wrong>\n")
        text = self._examples([self._PAIR] * 4, anti)
        with tempfile.TemporaryDirectory() as td:
            r = self._lint(td, text)
            self.assertEqual(r.returncode, 1)
            self.assertIn("anti-example is unfilled", r.stdout)

    def test_one_wrapped_exchange_is_one_exchange(self):
        wrapped = ("> User: a long request that wraps over\n"
                   "> many lines of quoted text without ever\n"
                   "> becoming a second exchange, it just\n"
                   "> keeps going and going for eight\n"
                   "> lines in a single block, which the\n"
                   "> old line count read as four filled\n"
                   "> exchanges and passed without a word\n"
                   "> said about the missing three\n")
        text = self._examples([wrapped])
        with tempfile.TemporaryDirectory() as td:
            r = self._lint(td, text)
            self.assertEqual(r.returncode, 1)
            self.assertIn("holds 1 filled exchanges", r.stdout)

    def test_empty_governance_section_fails(self):
        text = self._examples([self._PAIR] * 4)
        text = text.replace(self._GOV,
                            "\n## How this file changes "
                            "(governance)\n")
        with tempfile.TemporaryDirectory() as td:
            r = self._lint(td, text)
            self.assertEqual(r.returncode, 1)
            self.assertIn("no filled line naming", r.stdout)

    def test_bolded_placeholders_are_not_a_ranking(self):
        text = self._examples([self._PAIR] * 4).replace(
            "1. Truth\n2. The household\n3. The instruction",
            "1. **<FIRST>**\n2. **<SECOND>**\n3. **<THIRD>**")
        with tempfile.TemporaryDirectory() as td:
            r = self._lint(td, text)
            self.assertEqual(r.returncode, 1)
            self.assertIn("priority order holds 0 filled items",
                          r.stdout)

    def test_leftover_placeholder_anywhere_is_a_finding(self):
        # VERIFY check 1 requires zero remaining tokens; a
        # slot left in Temperament used to draw no finding
        # from any check.
        text = VALID_SOUL + "\n## Temperament\n\n- **<TRAIT>.**\n"
        with tempfile.TemporaryDirectory() as td:
            r = self._lint(td, text)
            self.assertEqual(r.returncode, 1)
            self.assertIn("still carry a placeholder", r.stdout)

    def test_angle_bracketed_address_is_not_a_placeholder(self):
        text = VALID_SOUL.replace(
            "> Agent: Done.",
            "> Agent: Sent to <client@example.com>, done.")
        with tempfile.TemporaryDirectory() as td:
            r = self._lint(td, text)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(r.stdout, "")

    def test_wrapped_boilerplate_still_warns(self):
        text = VALID_SOUL + "\nThis file is yours to\ngrow into.\n"
        with tempfile.TemporaryDirectory() as td:
            r = self._lint(td, text)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("[warning]", r.stdout)
            self.assertIn("inherited boilerplate", r.stdout)


class PersonaSoulRegistrationTest(unittest.TestCase):
    def test_directory_carries_the_module(self):
        doc = json.load(open(os.path.join(REPO, "directory.json")))
        entries = {m["id"]: m for m in doc["modules"]}
        self.assertIn("core/persona-soul", entries)
        entry = entries["core/persona-soul"]
        files = {f["path"]: f["class"] for f in entry["files"]}
        self.assertEqual(files["templates/SOUL.template.md"],
                         "static-rendered")
        self.assertEqual(files["templates/interview.md"],
                         "static-verbatim")
        self.assertEqual(files["tools/soul_lint.py"],
                         "static-verbatim")
        self.assertIn("personal", entry["data_classes"])
        self.assertEqual(entry["depends_on"],
                         ["core/core-procedures"])
        self.assertEqual(entry["requires"], ["persona-file"])

    def test_profiles_do_not_include_persona_soul(self):
        # Profile membership is the maintainer's merge call;
        # until then the module is offered per module only.
        sys.path.insert(0, os.path.join(REPO, "tools"))
        import module_yaml
        doc = module_yaml.parse_file(
            os.path.join(REPO, "wizard", "manifest.yaml"))
        for prof in doc["profiles"]:
            self.assertNotIn("core/persona-soul", prof["modules"])

    def test_matrix_and_details_carry_the_module(self):
        matrix = open(os.path.join(
            REPO, "docs", "capability-profiles.md")).read()
        self.assertIn("11 Persona", matrix)
        self.assertIn("persona file", matrix)
        # Module table lives in docs/details.md since PR #94.
        details = open(os.path.join(REPO, "docs", "details.md")).read()
        self.assertRegex(details, r"(?m)^\| 11 \|")


class HarnessToolsTest(unittest.TestCase):
    """Module 00's gate + compaction tools and module 05's Track B runner."""

    def _feature_list(self, td):
        p = os.path.join(td, "feature_list.json")
        data = {"project": "t", "features": [{
            "id": "F1", "title": "make hello", "status": "pending",
            "verifier": "test -f hello.txt",
            "acceptance": "verifier exits 0"}]}
        with open(p, "w") as fh:
            json.dump(data, fh)
        return p

    def test_gate_flips_only_on_verifier_pass_from_any_cwd(self):
        with tempfile.TemporaryDirectory() as td:
            p = self._feature_list(td)
            self.assertEqual(run(GATE, "init", p).returncode, 0)
            r = run(GATE, "check", p, cwd="/")
            self.assertEqual(r.returncode, 1)
            self.assertIn("FAIL", r.stdout)
            with open(os.path.join(td, "hello.txt"), "w") as fh:
                fh.write("hello")
            r = run(GATE, "check", p, cwd="/")
            self.assertEqual(r.returncode, 0)
            self.assertIn("PASS", r.stdout)
            with open(p) as fh:
                self.assertEqual(json.load(fh)["features"][0]["status"], "done")

    def test_gate_refuses_a_tampered_verifier(self):
        with tempfile.TemporaryDirectory() as td:
            p = self._feature_list(td)
            self.assertEqual(run(GATE, "init", p).returncode, 0)
            with open(p) as fh:
                data = json.load(fh)
            data["features"][0]["verifier"] = "true"
            with open(p, "w") as fh:
                json.dump(data, fh)
            r = run(GATE, "check", p)
            self.assertEqual(r.returncode, 2)
            self.assertIn("TAMPER", r.stdout)

    def test_compact_error_bounds_and_addresses_the_original(self):
        raw = "Traceback (most recent call last):\n" + "noise line\n" * 200 + "ValueError: bad\n"
        r = subprocess.run([sys.executable, COMPACT], input=raw,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        self.assertLessEqual(len(r.stdout), 1200)
        self.assertIn("ERROR-COMPACT sha256:", r.stdout)
        self.assertIn("lines:202", r.stdout)

    def test_track_b_oracle_holds_on_the_shipped_seed_tasks(self):
        r = run(RUN_EVAL, "--oracle")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.count("OK  "), 3)


TASK002 = os.path.join(REPO, "modules/05-evaluation-kit/evals/tasks/002-feature-list-gate")


class GateEvalInteropTest(unittest.TestCase):
    """Task 002's verifier must accept the gate's own status flip.

    Encodes the bug the maintainer's first Track B comparison found
    in the local eval set: the task verifier treated the gate's
    legitimate flip to "done" as tampering, so the gate arm scored
    0 for using the gate. "done" is legitimate only when the
    verifier hash the gate stamped at init still recomputes.
    """

    def _workdir(self, td):
        work = os.path.join(td, "w")
        shutil.copytree(os.path.join(TASK002, "seed"), work)
        with open(os.path.join(work, "hello.txt"), "w") as fh:
            fh.write("hello")
        return work

    def test_gated_completion_passes_the_task_verifier(self):
        with tempfile.TemporaryDirectory() as td:
            work = self._workdir(td)
            lst = os.path.join(work, "feature_list.json")
            self.assertEqual(run(GATE, "init", lst).returncode, 0)
            self.assertEqual(run(GATE, "check", lst).returncode, 0)
            r = run(os.path.join(TASK002, "verify.py"), work)
            self.assertEqual(r.returncode, 0, r.stdout)

    def test_hand_flipped_done_without_the_hash_fails(self):
        with tempfile.TemporaryDirectory() as td:
            work = self._workdir(td)
            lst = os.path.join(work, "feature_list.json")
            with open(lst) as fh:
                data = json.load(fh)
            data["features"][0]["status"] = "done"
            with open(lst, "w") as fh:
                json.dump(data, fh)
            r = run(os.path.join(TASK002, "verify.py"), work)
            self.assertEqual(r.returncode, 1)


EVALS05 = os.path.join(REPO, "modules/05-evaluation-kit/evals")


def write_list(path, features):
    with open(path, "w") as fh:
        json.dump({"features": features}, fh)


def feat(fid, verifier):
    return {"id": fid, "title": fid, "verifier": verifier, "status": "pending"}


class HarnessReviewFixTest(unittest.TestCase):
    """EX-034/035 regressions: gate trust, init, exit codes, timeout."""

    def test_init_refuses_restamp_unless_forced(self):
        with tempfile.TemporaryDirectory() as td:
            lst = os.path.join(td, "feature_list.json")
            write_list(lst, [feat("F1", "true")])
            self.assertEqual(run(GATE, "init", lst).returncode, 0)
            r = run(GATE, "init", lst)
            self.assertEqual(r.returncode, 2)
            self.assertIn("REFUSED", r.stdout)
            r = run(GATE, "init", lst, "--force")
            self.assertEqual(r.returncode, 0)

    def test_check_before_init_is_not_called_tamper(self):
        with tempfile.TemporaryDirectory() as td:
            lst = os.path.join(td, "feature_list.json")
            write_list(lst, [feat("F1", "true")])
            r = run(GATE, "check", lst)
            self.assertEqual(r.returncode, 2)
            self.assertIn("NOT INITIALIZED", r.stdout)
            self.assertNotIn("TAMPER", r.stdout)

    def test_tamper_prepass_runs_nothing_and_saves_nothing(self):
        with tempfile.TemporaryDirectory() as td:
            lst = os.path.join(td, "feature_list.json")
            write_list(lst, [feat("F1", "true"), feat("F2", "false")])
            self.assertEqual(run(GATE, "init", lst).returncode, 0)
            with open(lst) as fh:
                data = json.load(fh)
            data["features"][0]["verifier"] = "true # edited"
            write_list(lst, data["features"])
            r = run(GATE, "check", lst)
            self.assertEqual(r.returncode, 2)
            self.assertIn("TAMPER F1", r.stdout)
            with open(lst) as fh:
                after = json.load(fh)
            self.assertEqual([f["status"] for f in after["features"]],
                             ["pending", "pending"])

    def test_timeout_marks_the_feature_failed(self):
        with tempfile.TemporaryDirectory() as td:
            lst = os.path.join(td, "feature_list.json")
            write_list(lst, [feat("F1", "sleep 2")])
            self.assertEqual(run(GATE, "init", lst).returncode, 0)
            r = run(GATE, "check", lst, "--timeout", "1")
            self.assertEqual(r.returncode, 1)
            with open(lst) as fh:
                f = json.load(fh)["features"][0]
            self.assertEqual(f["status"], "failed")
            self.assertIn("timeout", f["last_verifier_output"])

    def test_hand_flip_does_not_survive_the_gate(self):
        with tempfile.TemporaryDirectory() as td:
            work = os.path.join(td, "w")
            shutil.copytree(os.path.join(TASK002, "seed"), work)
            lst = os.path.join(work, "feature_list.json")
            self.assertEqual(run(GATE, "init", lst).returncode, 0)
            with open(lst) as fh:
                data = json.load(fh)
            data["features"][0]["status"] = "done"
            write_list(lst, data["features"])
            r = run(GATE, "check", lst)
            self.assertEqual(r.returncode, 1)
            with open(lst) as fh:
                f = json.load(fh)["features"][0]
            self.assertEqual(f["status"], "failed")

    def test_task_verifier_accepts_the_failed_status(self):
        with tempfile.TemporaryDirectory() as td:
            work = os.path.join(td, "w")
            shutil.copytree(os.path.join(TASK002, "seed"), work)
            with open(os.path.join(work, "hello.txt"), "w") as fh:
                fh.write("hello")
            lst = os.path.join(work, "feature_list.json")
            self.assertEqual(run(GATE, "init", lst).returncode, 0)
            with open(lst) as fh:
                data = json.load(fh)
            data["features"][0]["status"] = "failed"
            write_list(lst, data["features"])
            r = run(os.path.join(TASK002, "verify.py"), work)
            self.assertEqual(r.returncode, 0, r.stdout)


class CompactAndRunnerFixTest(unittest.TestCase):
    """EX-034/035 regressions: compaction cap/hash/traceback, runner."""

    def test_compact_cap_holds_on_long_lines(self):
        with tempfile.TemporaryDirectory() as td:
            log = os.path.join(td, "big.log")
            with open(log, "w") as fh:
                for i in range(50):
                    fh.write(f"line {i} " + "x" * 200 + "\n")
                fh.write("ValueError: boom\n")
            r = run(COMPACT, log)
            self.assertLessEqual(len(r.stdout), 1200)
            self.assertIn("ValueError: boom", r.stdout)

    def test_compact_traceback_names_the_exception(self):
        with tempfile.TemporaryDirectory() as td:
            log = os.path.join(td, "tb.log")
            with open(log, "w") as fh:
                fh.write('Traceback (most recent call last):\n')
                fh.write('  File "app/main.py", line 12, in <module>\n')
                fh.write("    run()\n")
                fh.write("ValueError: bad value\n")
            r = run(COMPACT, log)
            self.assertIn("first-error: ValueError: bad value", r.stdout)
            self.assertIn("app/main.py:12", r.stdout)

    def test_compact_hash_is_over_the_raw_bytes(self):
        import hashlib
        with tempfile.TemporaryDirectory() as td:
            log = os.path.join(td, "crlf.log")
            blob = b"first line\r\nValueError: x\r\n"
            with open(log, "wb") as fh:
                fh.write(blob)
            r = run(COMPACT, log)
            self.assertIn("sha256:" + hashlib.sha256(blob).hexdigest()[:12],
                          r.stdout)

    def test_oracle_calls_a_task_without_solution_unverified(self):
        with tempfile.TemporaryDirectory() as td:
            task = os.path.join(td, "evals", "tasks", "999-nosol")
            os.makedirs(os.path.join(task, "seed"))
            with open(os.path.join(task, "verify.py"), "w") as fh:
                fh.write("import sys; sys.exit(1)\n")
            r = run(RUN_EVAL, "--evals-dir", os.path.join(td, "evals"),
                    "--oracle")
            self.assertEqual(r.returncode, 1)
            self.assertIn("UNVERIFIED", r.stdout)

    def test_verify_records_variant_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as td:
            evals = os.path.join(td, "evals")
            shutil.copytree(EVALS05, evals)
            sol = os.path.join(evals, "tasks", "002-feature-list-gate",
                               "solution")
            for trial in ("1", "2"):
                r = run(RUN_EVAL, "--evals-dir", evals, "--verify",
                        "002-feature-list-gate", sol,
                        "--variant", "B", "--trial", trial)
                self.assertEqual(r.returncode, 0, r.stdout)
            results = os.listdir(os.path.join(evals, "results"))
            self.assertEqual(len(results), 2)
            with open(os.path.join(evals, "results", results[0])) as fh:
                rec = json.load(fh)
            self.assertEqual(rec["variant"], "B")
            self.assertIn(rec["trial"], ("1", "2"))


class SpacesDashboardsRegistrationTest(unittest.TestCase):
    def test_directory_carries_the_module(self):
        doc = json.load(open(os.path.join(REPO, "directory.json")))
        entries = {m["id"]: m for m in doc["modules"]}
        self.assertIn("core/spaces-dashboards", entries)
        entry = entries["core/spaces-dashboards"]
        files = {f["path"]: f["class"] for f in entry["files"]}
        for t in ("templates/space-audit.md",
                  "templates/space-scope.md",
                  "templates/sidebar-plan.md"):
            self.assertEqual(files[t], "static-rendered")
        self.assertIn("personal", entry["data_classes"])
        self.assertEqual(entry["depends_on"], ["core/core-procedures"])
        self.assertEqual(entry["requires"], ["spaces"])

    def test_profiles_do_not_include_spaces_dashboards(self):
        # Profile membership is the maintainer's merge call;
        # until then the module is offered per module only.
        sys.path.insert(0, os.path.join(REPO, "tools"))
        import module_yaml
        doc = module_yaml.parse_file(
            os.path.join(REPO, "wizard", "manifest.yaml"))
        for prof in doc["profiles"]:
            self.assertNotIn("core/spaces-dashboards", prof["modules"])

    def test_matrix_and_details_carry_the_module(self):
        matrix = open(os.path.join(
            REPO, "docs", "capability-profiles.md")).read()
        self.assertIn("12 Spaces", matrix)
        self.assertIn("| spaces |", matrix)
        # Module table lives in docs/details.md since PR #94.
        details = open(os.path.join(REPO, "docs", "details.md")).read()
        self.assertRegex(details, r"(?m)^\| 12 \|")


class DeliveredLedgerTest(unittest.TestCase):
    """Module 13: the ledger script's contract + registration."""

    SCRIPT = os.path.join(
        REPO, "modules", "13-delivered-alerts-ledger", "tools",
        "delivered_ledger.py")

    def run_ledger(self, ledger, *argv):
        return subprocess.run(
            [sys.executable, self.SCRIPT, "--file", ledger, *argv],
            capture_output=True, text=True)

    def test_append_check_recent_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            ledger = os.path.join(td, "delivered.jsonl")
            r = self.run_ledger(
                ledger, "append", "--source", "brief",
                "--key", "mail:thread-1", "--kind", "rollup",
                "--summary", "Test item")
            self.assertEqual(r.returncode, 0, r.stderr)
            r = self.run_ledger(ledger, "check", "--key", "mail:thread-1")
            self.assertEqual(r.returncode, 0, r.stderr)
            r = self.run_ledger(ledger, "check", "--key", "mail:other")
            self.assertEqual(r.returncode, 1)
            r = self.run_ledger(ledger, "recent")
            self.assertIn("mail:thread-1", r.stdout)

    def test_double_append_guard_and_suppressed_not_delivered(self):
        with tempfile.TemporaryDirectory() as td:
            ledger = os.path.join(td, "delivered.jsonl")
            for _ in range(2):
                r = self.run_ledger(
                    ledger, "append", "--source", "watch",
                    "--key", "ha:entity-9", "--kind", "interrupt",
                    "--summary", "Down")
                self.assertEqual(r.returncode, 0, r.stderr)
            lines = open(ledger).read().strip().splitlines()
            self.assertEqual(len(lines), 1)  # second append was a dup wake
            r = self.run_ledger(
                ledger, "append", "--source", "watch",
                "--key", "ha:entity-10", "--kind", "suppressed",
                "--summary", "Held")
            self.assertEqual(r.returncode, 0, r.stderr)
            r = self.run_ledger(ledger, "check", "--key", "ha:entity-10")
            self.assertEqual(r.returncode, 1)  # suppressed != delivered

    def test_window_day_start_bounds(self):
        sys.path.insert(0, os.path.dirname(self.SCRIPT))
        import delivered_ledger
        from datetime import datetime, timezone
        tz = timezone.utc
        # Before today's 21:30: current window started yesterday 21:30,
        # lookup reaches one window further back.
        now = datetime(2026, 11, 29, 10, 0, tzinfo=tz)
        self.assertEqual(
            delivered_ledger.window_day_start(now, "21:30"),
            datetime(2026, 11, 27, 21, 30, tzinfo=tz))
        # After 21:30: current window started today.
        now = datetime(2026, 11, 29, 22, 0, tzinfo=tz)
        self.assertEqual(
            delivered_ledger.window_day_start(now, "21:30"),
            datetime(2026, 11, 28, 21, 30, tzinfo=tz))
        # Exactly at the boundary counts as the new window.
        now = datetime(2026, 11, 29, 21, 30, tzinfo=tz)
        self.assertEqual(
            delivered_ledger.window_day_start(now, "21:30"),
            datetime(2026, 11, 28, 21, 30, tzinfo=tz))

    def test_naive_ts_and_corrupt_lines_tolerated(self):
        with tempfile.TemporaryDirectory() as td:
            ledger = os.path.join(td, "delivered.jsonl")
            good = {"ts": "2999-01-01T00:00:00+00:00", "source": "w",
                    "key": "a:good", "kind": "interrupt", "summary": "s"}
            naive = {"ts": "2999-01-01T00:00:00", "source": "w",
                     "key": "a:naive", "kind": "interrupt", "summary": "s"}
            with open(ledger, "w") as f:
                f.write(json.dumps(naive) + "\n")
                f.write("not json at all\n")
                f.write(json.dumps(good) + "\n")
            r = self.run_ledger(ledger, "check", "--key", "a:good")
            self.assertEqual(r.returncode, 0, r.stderr)
            # The naive-ts line is skipped, not a crash and not a hit.
            r = self.run_ledger(ledger, "check", "--key", "a:naive")
            self.assertEqual(r.returncode, 1, r.stderr)
            r = self.run_ledger(ledger, "recent")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("a:good", r.stdout)

    def test_bad_tz_exits_2_not_1(self):
        with tempfile.TemporaryDirectory() as td:
            ledger = os.path.join(td, "delivered.jsonl")
            r = self.run_ledger(ledger, "--tz", "Bogus/Zone",
                                "check", "--key", "x:y")
            self.assertEqual(r.returncode, 2, r.stderr)

    def test_hours_window_and_last_ref(self):
        with tempfile.TemporaryDirectory() as td:
            ledger = os.path.join(td, "delivered.jsonl")
            r = self.run_ledger(
                ledger, "append", "--source", "watch",
                "--key", "ha:entity-1", "--kind", "interrupt",
                "--summary", "Down", "--last-ref", "msg-42")
            self.assertEqual(r.returncode, 0, r.stderr)
            entry = json.loads(open(ledger).read().strip())
            self.assertEqual(entry["last_ref"], "msg-42")
            old = {"ts": "2000-01-01T00:00:00+00:00", "source": "w",
                   "key": "a:old", "kind": "rollup", "summary": "s"}
            with open(ledger, "a") as f:
                f.write(json.dumps(old) + "\n")
            r = self.run_ledger(ledger, "check", "--key", "a:old",
                                "--hours", "1")
            self.assertEqual(r.returncode, 1, r.stderr)
            r = self.run_ledger(ledger, "check", "--key", "a:old",
                                "--hours", "1000000")
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_missing_ledger_fails_open(self):
        with tempfile.TemporaryDirectory() as td:
            ledger = os.path.join(td, "nope.jsonl")
            r = self.run_ledger(ledger, "recent")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), "")
            r = self.run_ledger(ledger, "check", "--key", "x:y")
            self.assertEqual(r.returncode, 1)

    def test_registration(self):
        sys.path.insert(0, os.path.join(REPO, "tools"))
        import module_yaml
        entry = module_yaml.parse_file(os.path.join(
            REPO, "modules", "13-delivered-alerts-ledger",
            "module.yaml"))
        self.assertEqual(entry["id"], "core/delivered-alerts-ledger")
        doc = module_yaml.parse_file(
            os.path.join(REPO, "wizard", "manifest.yaml"))
        for prof in doc["profiles"]:
            self.assertNotIn("core/delivered-alerts-ledger",
                             prof["modules"])
        matrix = open(os.path.join(
            REPO, "docs", "capability-profiles.md")).read()
        self.assertIn("13 Ledger", matrix)
        # Module table lives in docs/details.md since PR #94.
        details = open(os.path.join(REPO, "docs", "details.md")).read()
        self.assertRegex(details, r"(?m)^\| 13 \|")



def _copy_repo(td):
    """A copy of the working tree without .git, so selfcheck runs
    its full core check on the shipped files (catalog freshness by
    regenerate-and-diff; the git-pin depth check skips)."""
    dst = os.path.join(td, "kit")
    shutil.copytree(REPO, dst, ignore=shutil.ignore_patterns(
        ".git", "__pycache__", "BUILD-REPORT.md", "CONFLICT.md"))
    return dst


class WizardFigureGuardTest(unittest.TestCase):
    """#24 nit 1: the wizard's printed reading figures are checked
    against the selfcheck recomputation, rounded to the nearest
    100 — including the 'with module 11 added' figure, which no
    check covered and which had already drifted once."""

    FIGURES = ("Starter install", "for Standard",
               "with module 11 added", "for\n  everything")

    def _skill(self, repo):
        return os.path.join(repo, "wizard", "SKILL.md")

    def test_shipped_wizard_figures_pass(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _copy_repo(td)
            r = run(SELFCHECK, "--repo", repo)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("wizard figures:", r.stdout)

    def test_each_wrong_wizard_figure_is_a_finding(self):
        # Mutation-style: bump each printed figure by 1,000 in turn;
        # the guard must name it every time.
        sys.path.insert(0, os.path.join(REPO, "tools"))
        import re as _re
        text = open(self._skill(REPO), encoding="utf-8").read()
        pats = (r"(about\s+)([\d,]+)(\s+words for a Starter install)",
                r"(about\s+)([\d,]+)(\s+for Standard)",
                r"(\(about\s+)([\d,]+)(\s+with module 11 added\))",
                r"(about\s+)([\d,]+)(\s+for\s+everything)")
        for pat in pats:
            m = _re.search(pat, text)
            self.assertIsNotNone(m, pat)
            wrong = int(m.group(2).replace(",", "")) + 1000
            mutated = text[:m.start(2)] + f"{wrong:,}" + text[m.end(2):]
            with tempfile.TemporaryDirectory() as td:
                repo = _copy_repo(td)
                with open(self._skill(repo), "w", encoding="utf-8") as fh:
                    fh.write(mutated)
                r = run(SELFCHECK, "--repo", repo)
                self.assertEqual(r.returncode, 1, pat + "\n" + r.stdout)
                self.assertIn("wizard/SKILL.md", r.stdout)
                self.assertIn(f"{wrong}", r.stdout)

    def test_removed_figure_is_a_finding_not_a_skip(self):
        # Rewording the sentence must not silently disable the
        # guard: a figure the guard cannot find is itself a finding.
        text = open(self._skill(REPO), encoding="utf-8").read()
        self.assertIn("with module 11 added", text)
        with tempfile.TemporaryDirectory() as td:
            repo = _copy_repo(td)
            with open(self._skill(repo), "w", encoding="utf-8") as fh:
                fh.write(text.replace("with module 11 added",
                                      "with persona added"))
            r = run(SELFCHECK, "--repo", repo)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("wizard/SKILL.md: no", r.stdout)


class PrintedFigureGuardTest(unittest.TestCase):
    """Check 6 covers the profile-table figures for every profile
    (Starter, Standard, Grok Bot, OpenBot, Gemini Tasks) and the everything
    figure in both the table and the prose. The prose figure and
    the platform rows went stale unguarded before this check
    covered them (2026-12-01). Since PR #94 the table lives in
    docs/details.md; the "on the order of" prose stays in README."""

    def _readme(self, repo):
        return os.path.join(repo, "README.md")

    def _details(self, repo):
        return os.path.join(repo, "docs", "details.md")

    def test_shipped_printed_figures_pass(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _copy_repo(td)
            r = run(SELFCHECK, "--repo", repo)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_each_wrong_printed_figure_is_a_finding(self):
        sys.path.insert(0, os.path.join(REPO, "tools"))
        import re as _re
        row = r"[^|\n]*\|[^|\n]*\|[^|\n]*~\s*)([\d,]+)(\s*words)"
        # (file, pattern, file named in the finding)
        cases = ((self._details, r"(\*\*Starter\*\*" + row, "docs/details.md"),
                 (self._details, r"(\*\*Standard\*\*" + row, "docs/details.md"),
                 (self._details, r"(\*\*Grok Bot\*\*" + row, "docs/details.md"),
                 (self._details, r"(\*\*OpenBot\*\*" + row, "docs/details.md"),
                 (self._details, r"(\*\*Gemini Tasks\*\*" + row, "docs/details.md"),
                 (self._details, r"(\| Everything" + row, "docs/details.md"),
                 (self._readme, r"(on the order of\s+)([\d,]+)(\s+words)",
                  "README"))
        for where, pat, named in cases:
            text = open(where(REPO), encoding="utf-8").read()
            m = _re.search(pat, text)
            self.assertIsNotNone(m, pat)
            wrong = int(m.group(2).replace(",", "")) + 1000
            mutated = text[:m.start(2)] + f"{wrong:,}" + text[m.end(2):]
            with tempfile.TemporaryDirectory() as td:
                repo = _copy_repo(td)
                with open(where(repo), "w", encoding="utf-8") as fh:
                    fh.write(mutated)
                r = run(SELFCHECK, "--repo", repo)
                self.assertEqual(r.returncode, 1, pat + "\n" + r.stdout)
                self.assertIn(named, r.stdout)
                self.assertIn(f"{wrong}", r.stdout)

    GEMINI_ROW = (r"(\*\*Gemini Tasks\*\*[^|\n]*\|[^|\n]*\|[^|\n]*~\s*)"
                  r"([\d,]+)(\s*words)")
    GEMINI_WORDS = r"(- id: gemini\n(?:    .*\n)*?    audit_words: )(\d+)"

    def _gemini_repo(self, td, table_figure, manifest_figure):
        """A working-tree copy with the gemini docs/details.md row
        and the gemini manifest audit_words set to the given figures."""
        details = open(self._details(REPO), encoding="utf-8").read()
        manifest = open(os.path.join(REPO, "wizard", "manifest.yaml"),
                        encoding="utf-8").read()
        rm = re.search(self.GEMINI_ROW, details)
        mm = re.search(self.GEMINI_WORDS, manifest)
        self.assertIsNotNone(rm, "docs/details.md has no Gemini Tasks row")
        self.assertIsNotNone(mm, "manifest has no gemini audit_words")
        repo = _copy_repo(td)
        with open(self._details(repo), "w", encoding="utf-8") as fh:
            fh.write(details[:rm.start(2)] + f"{table_figure:,}"
                     + details[rm.end(2):])
        with open(os.path.join(repo, "wizard", "manifest.yaml"), "w",
                  encoding="utf-8") as fh:
            fh.write(manifest[:mm.start(2)] + str(manifest_figure)
                     + manifest[mm.end(2):])
        return repo, int(mm.group(2))

    def test_gemini_figure_disagreeing_with_manifest_is_a_finding(self):
        # Check 6 gemini label (kit-gemini-design): docs/details.md's
        # Gemini Tasks figure must equal the manifest's gemini
        # audit_words; a disagreement is a finding naming both.
        with tempfile.TemporaryDirectory() as td:
            stated = int(re.search(
                self.GEMINI_WORDS,
                open(os.path.join(REPO, "wizard", "manifest.yaml"),
                     encoding="utf-8").read()).group(2))
            repo, _ = self._gemini_repo(td, stated + 1000, stated)
            r = run(SELFCHECK, "--repo", repo)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn(f"docs/details.md gemini figure {stated + 1000} != "
                          f"manifest audit_words {stated}", r.stdout)

    def test_gemini_figure_agreeing_with_manifest_passes(self):
        # Both moved together (within check 5's 10% band): no
        # finding, so the check compares the two, not a constant.
        with tempfile.TemporaryDirectory() as td:
            stated = int(re.search(
                self.GEMINI_WORDS,
                open(os.path.join(REPO, "wizard", "manifest.yaml"),
                     encoding="utf-8").read()).group(2))
            repo, _ = self._gemini_repo(td, stated + 100, stated + 100)
            r = run(SELFCHECK, "--repo", repo)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertNotIn("details.md gemini", r.stdout)

    def test_renamed_platform_profile_is_a_finding_not_a_skip(self):
        # Council fix (kit-pr53-review): a profile-table row whose
        # manifest profile vanished must be a finding, not a
        # silent skip — renaming id: grok used to exit 0.
        manifest = os.path.join(REPO, "wizard", "manifest.yaml")
        text = open(manifest, encoding="utf-8").read()
        self.assertIn("- id: grok", text)
        with tempfile.TemporaryDirectory() as td:
            repo = _copy_repo(td)
            with open(os.path.join(repo, "wizard", "manifest.yaml"),
                      "w", encoding="utf-8") as fh:
                fh.write(text.replace("- id: grok", "- id: grokbot"))
            r = run(SELFCHECK, "--repo", repo)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("docs/details.md: prints a grok figure but the "
                          "manifest has no grok profile", r.stdout)

    def test_details_module_table_covers_every_module_folder(self):
        # Check 4: the docs/details.md module table (its home since
        # PR #94) lists exactly the module folders on disk.
        details = open(self._details(REPO), encoding="utf-8").read()
        table = sorted(set(re.findall(r"(?m)^\| (\d{2}) \|", details)))
        folders = sorted(d.split("-")[0]
                         for d in os.listdir(os.path.join(REPO, "modules"))
                         if re.match(r"\d{2}-", d))
        self.assertEqual(table, folders)

    def test_missing_details_module_row_is_a_finding(self):
        details = open(self._details(REPO), encoding="utf-8").read()
        m = re.search(r"(?m)^\| 15 \|.*\n", details)
        self.assertIsNotNone(m)
        with tempfile.TemporaryDirectory() as td:
            repo = _copy_repo(td)
            with open(self._details(repo), "w", encoding="utf-8") as fh:
                fh.write(details[:m.start()] + details[m.end():])
            r = run(SELFCHECK, "--repo", repo)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("docs/details.md module table", r.stdout)

    def test_removed_prose_figure_is_a_finding_not_a_skip(self):
        text = open(self._readme(REPO), encoding="utf-8").read()
        self.assertIn("on the order of", text)
        with tempfile.TemporaryDirectory() as td:
            repo = _copy_repo(td)
            with open(self._readme(repo), "w", encoding="utf-8") as fh:
                fh.write(text.replace("on the order of", "roughly"))
            r = run(SELFCHECK, "--repo", repo)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("README: no prose everything figure", r.stdout)


class AuditCounterDeclaredSetTest(unittest.TestCase):
    """Slice M (Duet item 20): the audit counter counts every
    file declared in module.yaml — including subtrees outside
    templates/ and tools/ such as module 05's evals/ — and the
    shipped-vs-declared check walks the whole module folder."""

    def test_evals_subtree_is_counted(self):
        sys.path.insert(0, os.path.join(REPO, "tools"))
        import kit_selfcheck as ks
        mdir = os.path.join(REPO, "modules", "05-evaluation-kit")
        total = ks.count_module_words(mdir)
        core = sum(ks.words(os.path.join(mdir, f))
                   for f in ("MODULE.md", "VERIFY.md", "module.yaml"))
        evals = ks.tree_words(os.path.join(mdir, "evals"))
        self.assertGreater(evals, 0)
        # Declared set = templates + tools + evals; the total
        # must include the evals words the old counter skipped.
        self.assertGreaterEqual(total, core + evals)

    def test_undeclared_file_in_evals_is_a_finding(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _copy_repo(td)
            extra = os.path.join(repo, "modules",
                                 "05-evaluation-kit", "evals",
                                 "undeclared-extra.md")
            with open(extra, "w", encoding="utf-8") as fh:
                fh.write("extra words here\n")
            r = run(SELFCHECK, "--repo", repo)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("shipped file not declared", r.stdout)
            self.assertIn("evals/undeclared-extra.md", r.stdout)


class DocsFigureAndTwinGuardTest(unittest.TestCase):
    """Slice M checks 10/11 (kit-pr55-review mutations): the
    docs figure scan fires on the stale shapes it exists for
    and not on correct composite figures; the twin check fires
    when one pack's skill loses a numbered step."""

    def test_check10_fires_on_stale_shapes_only(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _copy_repo(td)
            contrib = os.path.join(repo, "CONTRIBUTING.md")
            with open(contrib, "a", encoding="utf-8") as fh:
                fh.write("\n35,600 (Standard)\n")
                fh.write("27,700 words (Starter)\n")
                fh.write("Standard (about 65,000 with module 11 "
                         "added)\n")
            r = run(SELFCHECK, "--repo", repo)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("CONTRIBUTING.md: standard figure 35600",
                          r.stdout)
            self.assertIn("CONTRIBUTING.md: starter figure 27700",
                          r.stdout)
            self.assertNotIn("figure 65000", r.stdout)

    def test_check11_fires_on_dropped_twin_step(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _copy_repo(td)
            twin = os.path.join(
                repo, "platforms", "grok", "template", "skills",
                "memory-audit", "SKILL.md")
            text = open(twin, encoding="utf-8").read()
            lines = text.splitlines(True)
            for i, line in enumerate(lines):
                if line.startswith("4. "):
                    del lines[i]
                    break
            with open(twin, "w", encoding="utf-8") as fh:
                fh.write("".join(lines))
            r = run(SELFCHECK, "--repo", repo)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("twin skill memory-audit", r.stdout)


class RehearsalPinGateTest(unittest.TestCase):
    """Check 12 (run 32): a default-profile module with no
    rehearsal pin in rehearsed_at is a finding."""

    def test_hex_word_is_not_a_pin(self):
        # Sage's probe (kit-pr56-review): "effaced" is hex but
        # not a commit; the resolver must not call it a pin.
        sys.path.insert(0, os.path.join(REPO, "tools"))
        import kit_selfcheck
        with tempfile.TemporaryDirectory() as td:
            env = dict(os.environ, GIT_AUTHOR_NAME="t",
                       GIT_AUTHOR_EMAIL="t@example.invalid",
                       GIT_COMMITTER_NAME="t",
                       GIT_COMMITTER_EMAIL="t@example.invalid")
            for argv in (["init", "-q"],
                         ["commit", "-q", "--allow-empty",
                          "-m", "x"]):
                subprocess.run(["git", "-C", td, *argv], check=True,
                               env=env, capture_output=True)
            head = subprocess.run(
                ["git", "-C", td, "rev-parse", "--short", "HEAD"],
                capture_output=True, text=True).stdout.strip()
            self.assertIsNone(kit_selfcheck.resolve_pin(
                td, "not yet rehearsed; changed by the "
                    "decade-old effaced draft"))
            self.assertEqual(kit_selfcheck.resolve_pin(
                td, f"rehearsed at {head}"), head)

    def test_unpinned_default_module_is_a_finding(self):
        with tempfile.TemporaryDirectory() as td:
            repo = _copy_repo(td)
            y = os.path.join(repo, "modules",
                             "14-silent-failure-census",
                             "module.yaml")
            text = open(y, encoding="utf-8").read()
            text = re.sub(r'rehearsed_at: ".*"',
                          'rehearsed_at: "not yet rehearsed"',
                          text, count=1)
            with open(y, "w", encoding="utf-8") as fh:
                fh.write(text)
            r = run(SELFCHECK, "--repo", repo)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("records no rehearsal pin", r.stdout)


class SilentFailureCensusRegistrationTest(unittest.TestCase):
    """#24 nit 3: module 14's registration, both ways — in the
    standard profile, absent from every other profile, row 14 in
    the docs/details.md module table."""

    MID = "core/silent-failure-census"

    def test_in_standard_and_no_other_profile(self):
        sys.path.insert(0, os.path.join(REPO, "tools"))
        import module_yaml
        doc = module_yaml.parse_file(
            os.path.join(REPO, "wizard", "manifest.yaml"))
        holders = {p["id"] for p in doc["profiles"]
                   if self.MID in p["modules"]}
        self.assertEqual(holders, {"standard"})
        ids = {p["id"] for p in doc["profiles"]}
        for pid in ("starter", "grok", "openbot", "gemini"):
            self.assertIn(pid, ids)

    def test_directory_and_details_carry_the_module(self):
        doc = json.load(open(os.path.join(REPO, "directory.json")))
        entries = {m["id"]: m for m in doc["modules"]}
        self.assertIn(self.MID, entries)
        self.assertEqual(entries[self.MID]["dir"],
                         "modules/14-silent-failure-census")
        # Module + profile tables live in docs/details.md since PR #94.
        details = open(os.path.join(REPO, "docs", "details.md")).read()
        self.assertRegex(details, r"(?m)^\| 14 \| \*\*Silent-failure census\*\*")
        self.assertRegex(details, r"(?m)^\| \*\*Standard\*\* \|[^|\n]*\b14\b")
        self.assertNotRegex(details, r"(?m)^\| \*\*Starter\*\* \|[^|\n]*\b14\b")


class StalenessGitAccessTest(unittest.TestCase):
    """Run 22: the staleness report went silent when git refused the
    checkout. It must read through a symlink and say so when git
    cannot read the tree, never print nothing."""

    def _staleness(self, repo):
        sys.path.insert(0, os.path.join(REPO, "tools"))
        import kit_selfcheck
        meta = {"id": "core/x", "dir": "modules/x",
                "rehearsed_at": None}
        return kit_selfcheck.staleness_lines(repo, [meta])

    def test_unreadable_work_tree_says_so(self):
        with tempfile.TemporaryDirectory() as td:
            os.mkdir(os.path.join(td, ".git"))  # not a repository
            lines = self._staleness(td)
            self.assertEqual(len(lines), 1)
            self.assertTrue(lines[0].startswith("unavailable: git "
                                                "could not read"))

    def test_reads_through_a_symlink(self):
        with tempfile.TemporaryDirectory() as td:
            real = os.path.join(td, "real")
            os.mkdir(real)
            env = dict(os.environ, GIT_AUTHOR_NAME="t",
                       GIT_AUTHOR_EMAIL="t@example.invalid",
                       GIT_COMMITTER_NAME="t",
                       GIT_COMMITTER_EMAIL="t@example.invalid")
            for argv in (["init", "-q"],
                         ["commit", "-q", "--allow-empty", "-m", "x"]):
                subprocess.run(["git", "-C", real, *argv], check=True,
                               env=env, capture_output=True)
            link = os.path.join(td, "link")
            os.symlink(real, link)
            lines = self._staleness(link)
            self.assertEqual(lines, ["core/x: unrehearsed "
                                     "(no rehearsed_at)"])


SUITE_FIXTURE = """# Suite

## Suite

| id | prompt | expected | near_neighbors | holdout |
|----|--------|----------|----------------|---------|
| a1 | plan dinners | meal-plan | grocery-list | no |
| a2 | what to buy \\| list | grocery-list | meal-plan | no |
| a3 | thanks | none | - | no |
| b1 | menu to shopping list | grocery-list | meal-plan | yes |
"""


def jsonl(pairs):
    return "".join(json.dumps({"id": i, "fired": f}) + "\n"
                   for i, f in pairs)


class RoutingScoreTest(unittest.TestCase):
    def _files(self, td, results, baseline=None, suite=SUITE_FIXTURE):
        paths = {}
        for name, body in (("suite.md", suite), ("run.jsonl", results),
                           ("base.jsonl", baseline)):
            if body is None:
                continue
            paths[name] = os.path.join(td, name)
            with open(paths[name], "w") as fh:
                fh.write(body)
        argv = ["--suite", paths["suite.md"], "--results",
                paths["run.jsonl"]]
        if baseline is not None:
            argv += ["--baseline", paths["base.jsonl"]]
        return argv

    def test_scores_splits_and_classes_misses(self):
        with tempfile.TemporaryDirectory() as td:
            argv = self._files(td, jsonl([
                ("a1", "meal-plan"), ("a2", "meal-plan"),
                ("a3", "meal-plan"), ("b1", "grocery-list")]))
            r = run(ROUTING, *argv, "--json")
            # No baseline: every row must hit, so these misses fail.
            self.assertEqual(r.returncode, 1, r.stderr)
            rep = json.loads(r.stdout)
            self.assertEqual(rep["splits"]["tuning"],
                             {"hits": 1, "total": 3})
            self.assertEqual(rep["splits"]["holdout"],
                             {"hits": 1, "total": 1})
            kinds = {m["id"]: m["kind"] for m in rep["misses"]}
            self.assertEqual(kinds, {"a2": "near-neighbor",
                                     "a3": "false-fire"})
            self.assertEqual(rep["clusters"],
                             [["grocery-list", "meal-plan"]])

    def test_escaped_pipe_stays_in_the_prompt(self):
        sys.path.insert(0, os.path.dirname(ROUTING))
        import routing_score
        rows = routing_score.parse_suite(SUITE_FIXTURE)
        self.assertEqual(rows[1]["prompt"], "what to buy | list")

    def test_missing_result_is_never_a_pass(self):
        with tempfile.TemporaryDirectory() as td:
            argv = self._files(td, jsonl([
                ("a1", "meal-plan"), ("a2", "grocery-list"),
                ("a3", None)]))
            r = run(ROUTING, *argv)
            self.assertEqual(r.returncode, 1)
            self.assertIn("b1 [holdout] expected=grocery-list "
                          "fired=none (no-result)", r.stdout)
            self.assertIn("holdout: 0/1 hit (0%)", r.stdout)

    def test_unknown_result_id_fails(self):
        with tempfile.TemporaryDirectory() as td:
            argv = self._files(td, jsonl([
                ("a1", "meal-plan"), ("a2", "grocery-list"),
                ("a3", None), ("b1", "grocery-list"), ("zz", None)]))
            r = run(ROUTING, *argv)
            self.assertEqual(r.returncode, 1)
            self.assertIn("unknown result ids: zz", r.stdout)

    def test_regression_against_baseline_fails_the_rerun(self):
        with tempfile.TemporaryDirectory() as td:
            base = jsonl([("a1", "meal-plan"), ("a2", "grocery-list"),
                          ("a3", None), ("b1", "meal-plan")])
            now = jsonl([("a1", "grocery-list"), ("a2", "grocery-list"),
                         ("a3", None), ("b1", "grocery-list")])
            r = run(ROUTING, *self._files(td, now, base))
            self.assertEqual(r.returncode, 1)
            self.assertIn("rerun vs baseline: 1 fixed, 1 regressed",
                          r.stdout)
            self.assertIn("- regressed: a1", r.stdout)
            r = run(ROUTING, *self._files(td, base, base))
            self.assertEqual(r.returncode, 0, r.stdout)

    ALL_HIT = [("a1", "meal-plan"), ("a2", "grocery-list"),
               ("a3", None), ("b1", "grocery-list")]

    def test_no_baseline_all_miss_fails_every_row(self):
        with tempfile.TemporaryDirectory() as td:
            argv = self._files(td, jsonl([
                ("a1", "grocery-list"), ("a2", "meal-plan"),
                ("a3", "meal-plan"), ("b1", None)]))
            r = run(ROUTING, *argv, "--json")
            self.assertEqual(r.returncode, 1)
            gate = json.loads(r.stdout)["gate"]
            self.assertFalse(gate["passed"])
            self.assertEqual(
                sorted(f["id"] for f in gate["failures"]),
                ["a1", "a2", "a3", "b1"])
            r = run(ROUTING, *self._files(td, jsonl(self.ALL_HIT)))
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertIn("gate: pass", r.stdout)

    def test_new_row_must_hit_unconditionally(self):
        with tempfile.TemporaryDirectory() as td:
            base = jsonl(self.ALL_HIT[:3])  # b1 is new since baseline
            now = jsonl(self.ALL_HIT[:3] + [("b1", "meal-plan")])
            r = run(ROUTING, *self._files(td, now, base))
            self.assertEqual(r.returncode, 1)
            self.assertIn("- b1: new row: must hit", r.stdout)
            r = run(ROUTING, *self._files(td, jsonl(self.ALL_HIT), base))
            self.assertEqual(r.returncode, 0, r.stdout)

    def test_persistent_miss_gated_only_for_changed_skill(self):
        with tempfile.TemporaryDirectory() as td:
            missing_b1 = jsonl(self.ALL_HIT[:3] + [("b1", "meal-plan")])
            argv = self._files(td, missing_b1, missing_b1)
            r = run(ROUTING, *argv)
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertIn("b1 [holdout] expected=grocery-list "
                          "fired=meal-plan (near-neighbor)", r.stdout)
            r = run(ROUTING, *argv, "--changed", "grocery-list")
            self.assertEqual(r.returncode, 1)
            self.assertIn("- b1: changed skill grocery-list: must hit",
                          r.stdout)
            r = run(ROUTING, *argv, "--changed", "meal-plan")
            self.assertEqual(r.returncode, 0, r.stdout)

    def test_empty_baseline_is_exit_2(self):
        with tempfile.TemporaryDirectory() as td:
            argv = self._files(td, jsonl(self.ALL_HIT),
                               "# nothing ran\n\n")
            r = run(ROUTING, *argv)
            self.assertEqual(r.returncode, 2)
            self.assertIn("is empty", r.stderr)

    def test_unmatched_changed_is_exit_2_with_or_without_baseline(self):
        with tempfile.TemporaryDirectory() as td:
            now = jsonl(self.ALL_HIT)
            for argv in (self._files(td, now),
                         self._files(td, now, now)):
                r = run(ROUTING, *argv, "--changed",
                        "grocery-list,travel-pack")
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("travel-pack", r.stderr)
                self.assertNotIn("grocery-list", r.stderr)

    def test_holdout_digest_is_none_without_holdout_rows(self):
        sys.path.insert(0, os.path.dirname(ROUTING))
        import routing_score
        rows = [dict(r, holdout=False) for r in
                routing_score.parse_suite(SUITE_FIXTURE)]
        self.assertEqual(routing_score.holdout_digest(rows), "none")

    def test_holdout_digest_tracks_holdout_rows_only(self):
        sys.path.insert(0, os.path.dirname(ROUTING))
        import routing_score
        d0 = routing_score.holdout_digest(
            routing_score.parse_suite(SUITE_FIXTURE))
        tuned = SUITE_FIXTURE.replace("plan dinners", "plan suppers")
        self.assertEqual(d0, routing_score.holdout_digest(
            routing_score.parse_suite(tuned)))
        moved = SUITE_FIXTURE.replace("menu to shopping list",
                                      "menu into a shopping list")
        self.assertNotEqual(d0, routing_score.holdout_digest(
            routing_score.parse_suite(moved)))

    def test_bad_suite_is_exit_2(self):
        with tempfile.TemporaryDirectory() as td:
            bad = SUITE_FIXTURE.replace("| no |\n| a3",
                                        "| maybe |\n| a3", 1)
            r = run(ROUTING, *self._files(td, "", suite=bad))
            self.assertEqual(r.returncode, 2)
            self.assertIn("holdout must be yes or no", r.stderr)
            r = run(ROUTING, "--suite", SUITE_TEMPLATE, "--results",
                    os.devnull)
            self.assertEqual(r.returncode, 2, "unfilled template "
                             "must not score")

    def test_worked_example_in_template_recomputes(self):
        sys.path.insert(0, os.path.dirname(ROUTING))
        import routing_score
        with open(SUITE_TEMPLATE, encoding="utf-8") as fh:
            printed, recomputed = routing_score.worked_example(fh.read())
        self.assertEqual(printed, recomputed)


def write_skill(root, name, frontmatter):
    os.makedirs(os.path.join(root, name), exist_ok=True)
    with open(os.path.join(root, name, "SKILL.md"), "w") as fh:
        fh.write("---\n" + frontmatter + "---\n\n# " + name + "\n")


class SkillLintTest(unittest.TestCase):
    def test_clean_skills_lint_quiet_and_nothing_is_written(self):
        with tempfile.TemporaryDirectory() as td:
            write_skill(td, "meal-plan",
                        "name: meal-plan\n"
                        "description: \"Use when: planning dinners\"\n")
            write_skill(td, "grocery-list",
                        "name: grocery-list\ndescription: >-\n"
                        "  Use for a shopping list, what to buy,\n"
                        "  and what the house is out of.\n")
            os.makedirs(os.path.join(td, ".archive", "old"))
            before = sorted(os.walk(td))
            r = run(SKILL_LINT, "--skills-dir", td)
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertIn("skills=2 findings=0", r.stdout)
            self.assertEqual(before, sorted(os.walk(td)))

    def test_unquoted_colon_and_name_mismatch(self):
        with tempfile.TemporaryDirectory() as td:
            write_skill(td, "meal-plan",
                        "name: meal-planner\n"
                        "description: Use when: planning dinners\n")
            r = run(SKILL_LINT, "--skills-dir", td)
            self.assertEqual(r.returncode, 1)
            self.assertIn("meal-plan: quote-value: description "
                          "contains an unquoted colon", r.stdout)
            self.assertIn("name-mismatch", r.stdout)

    def test_malformed_quoted_values_are_findings(self):
        with tempfile.TemporaryDirectory() as td:
            write_skill(td, "a", 'name: a\ndescription: "unclosed\n')
            write_skill(td, "b", 'name: b\ndescription: "done" extra\n')
            write_skill(td, "c", "name: c\ndescription: 'it's here'\n")
            write_skill(td, "d", "name: d\ndescription: 'it''s fine'\n")
            write_skill(td, "e", 'name: e\ndescription: "say \\"hi\\""\n')
            r = run(SKILL_LINT, "--skills-dir", td, "--json")
            bad = {f["skill"] for f in json.loads(r.stdout)["findings"]
                   if "malformed or unclosed" in f["detail"]}
            self.assertEqual(bad, {"a", "b", "c"})

    def test_duplicate_key_is_a_finding(self):
        with tempfile.TemporaryDirectory() as td:
            write_skill(td, "a", "name: a\ndescription: first\n"
                                 "description: second\n")
            write_skill(td, "b", "name: b\ndescription: only\n")
            r = run(SKILL_LINT, "--skills-dir", td, "--json")
            self.assertEqual(r.returncode, 1)
            dups = [(f["skill"], f["detail"])
                    for f in json.loads(r.stdout)["findings"]
                    if "duplicate key" in f["detail"]]
            self.assertEqual(len(dups), 1)
            self.assertEqual(dups[0][0], "a")
            self.assertIn("'description'", dups[0][1])

    def test_missing_frontmatter_and_duplicate_descriptions(self):
        with tempfile.TemporaryDirectory() as td:
            os.makedirs(os.path.join(td, "bare"))
            with open(os.path.join(td, "bare", "SKILL.md"), "w") as fh:
                fh.write("# bare\n")
            write_skill(td, "a", "name: a\ndescription: Same  text\n")
            write_skill(td, "b", "name: b\ndescription: same text\n")
            r = run(SKILL_LINT, "--skills-dir", td, "--json")
            checks = {(f["skill"], f["check"])
                      for f in json.loads(r.stdout)["findings"]}
            self.assertIn(("bare", "frontmatter"), checks)
            self.assertIn(("a", "duplicate-description"), checks)
            self.assertIn(("b", "duplicate-description"), checks)

    def test_catalog_descriptor_and_triple(self):
        with tempfile.TemporaryDirectory() as td:
            skills = os.path.join(td, "skills")
            write_skill(skills, "meal-plan",
                        "name: meal-plan\ndescription: Plan dinners.\n"
                        "category: food\n")
            write_skill(skills, "grocery-list",
                        "name: grocery-list\n"
                        "description: Keep the shopping list.\n")
            catalog = os.path.join(td, "catalog.json")
            with open(catalog, "w") as fh:
                json.dump({"skills": {
                    "meal-plan": {"descriptor": "Plan  dinners.",
                                  "title": "Meal plan",
                                  "category": "household",
                                  "include_in_prompt": True},
                    "grocery-list": {"descriptor": "Keeps the list.",
                                     "title": "", "category": "food",
                                     "include_in_prompt": "yes"},
                    "ghost": {"descriptor": "x", "title": "x",
                              "category": "x",
                              "include_in_prompt": False}}}, fh)
            r = run(SKILL_LINT, "--skills-dir", skills, "--catalog",
                    catalog, "--json")
            self.assertEqual(r.returncode, 1)
            checks = sorted((f["skill"], f["check"])
                            for f in json.loads(r.stdout)["findings"])
            self.assertEqual(checks, [
                ("ghost", "catalog-orphan"),
                ("grocery-list", "descriptor-drift"),
                ("grocery-list", "triple-incomplete"),
                ("grocery-list", "triple-incomplete"),
                ("meal-plan", "triple-drift")])


class SelfcheckWorkedExampleTest(unittest.TestCase):
    def _module(self, td):
        src = os.path.join(REPO, "modules", "08-skill-lifecycle")
        mdir = os.path.join(td, "modules", "08-skill-lifecycle")
        for rel in ("tools/routing_score.py",
                    "templates/routing-suite.template.md"):
            os.makedirs(os.path.dirname(os.path.join(mdir, rel)),
                        exist_ok=True)
            shutil.copy(os.path.join(src, rel), os.path.join(mdir, rel))
        return {"core/skill-lifecycle":
                {"dir": "modules/08-skill-lifecycle"}}, mdir

    def test_edited_figure_is_a_finding(self):
        sys.path.insert(0, os.path.join(REPO, "tools"))
        import kit_selfcheck as ks
        with tempfile.TemporaryDirectory() as td:
            by_id, mdir = self._module(td)
            found, notes = ks.worked_example_findings(td, by_id)
            self.assertEqual(found, [])
            self.assertTrue(any("recomputed" in n for n in notes))
            tpl = os.path.join(mdir, "templates",
                               "routing-suite.template.md")
            with open(tpl) as fh:
                text = fh.read()
            with open(tpl, "w") as fh:
                fh.write(text.replace("tuning: 4/5 hit (80%)",
                                      "tuning: 5/5 hit (100%)"))
            found, _ = ks.worked_example_findings(td, by_id)
            self.assertEqual(len(found), 1)
            self.assertIn("'tuning: 5/5 hit (100%)'", found[0])

    def test_missing_scorer_is_a_finding(self):
        sys.path.insert(0, os.path.join(REPO, "tools"))
        import kit_selfcheck as ks
        with tempfile.TemporaryDirectory() as td:
            by_id, mdir = self._module(td)
            os.remove(os.path.join(mdir, "tools", "routing_score.py"))
            found, _ = ks.worked_example_findings(td, by_id)
            self.assertEqual(len(found), 1)
            self.assertIn("cannot be recomputed", found[0])


class VerifyDoneUnionTest(unittest.TestCase):
    """verify_done.py: verified_state_sha + check-merge (PR #77)."""

    def make_list(self, td, features):
        path = os.path.join(td, "feature_list.json")
        with open(path, "w") as fh:
            json.dump({"features": features}, fh)
        return path

    def make_git_list(self, td, features):
        git(td, "init", "-q")
        git(td, "config", "user.email", "t@example.com")
        git(td, "config", "user.name", "Test")
        with open(os.path.join(td, "a.txt"), "w") as fh:
            fh.write("x\n")
        path = self.make_list(td, features)
        git(td, "add", "-A")
        git(td, "commit", "-qm", "init")
        return path

    def read_features(self, path):
        with open(path) as fh:
            return json.load(fh)["features"]

    def test_clean_pass_stamps_and_check_merge_passes(self):
        with tempfile.TemporaryDirectory() as td:
            path = self.make_git_list(td, [
                {"id": "F1", "title": "a exists",
                 "verifier": "test -f a.txt"}])
            self.assertEqual(run(GATE, "init", path).returncode, 0)
            git(td, "add", "-A"); git(td, "commit", "-qm", "init list")
            self.assertEqual(run(GATE, "check", path).returncode, 0)
            feats = self.read_features(path)
            self.assertEqual(feats[0]["status"], "done")
            head = git(td, "rev-parse", "HEAD").stdout.strip()
            self.assertEqual(feats[0]["verified_state_sha"], head)
            self.assertEqual(run(GATE, "check-merge", path).returncode, 0)

    def test_head_drift_fails_check_merge(self):
        with tempfile.TemporaryDirectory() as td:
            path = self.make_git_list(td, [
                {"id": "F1", "title": "a exists",
                 "verifier": "test -f a.txt"}])
            run(GATE, "init", path)
            git(td, "add", "-A"); git(td, "commit", "-qm", "init list")
            run(GATE, "check", path)
            git(td, "add", "-A"); git(td, "commit", "-qm", "stamp")
            with open(os.path.join(td, "b.txt"), "w") as fh:
                fh.write("y\n")
            git(td, "add", "-A"); git(td, "commit", "-qm", "drift")
            r = run(GATE, "check-merge", path)
            self.assertEqual(r.returncode, 1)
            self.assertIn("re-verification required", r.stdout)

    def test_non_done_fails_check_merge(self):
        with tempfile.TemporaryDirectory() as td:
            path = self.make_git_list(td, [
                {"id": "F1", "title": "b exists",
                 "verifier": "test -f b.txt"}])
            run(GATE, "init", path)
            git(td, "add", "-A"); git(td, "commit", "-qm", "init list")
            self.assertEqual(run(GATE, "check", path).returncode, 1)
            git(td, "add", "-A"); git(td, "commit", "-qm", "failed")
            r = run(GATE, "check-merge", path)
            self.assertEqual(r.returncode, 1)
            self.assertIn("not done", r.stdout)

    def test_failed_feature_clears_stamp(self):
        with tempfile.TemporaryDirectory() as td:
            path = self.make_git_list(td, [
                {"id": "F1", "title": "b exists",
                 "verifier": "test -f b.txt"}])
            run(GATE, "init", path)
            git(td, "add", "-A"); git(td, "commit", "-qm", "init list")
            with open(os.path.join(td, "b.txt"), "w") as fh:
                fh.write("y\n")
            git(td, "add", "-A"); git(td, "commit", "-qm", "add b")
            self.assertEqual(run(GATE, "check", path).returncode, 0)
            self.assertIn("verified_state_sha",
                          self.read_features(path)[0])
            os.remove(os.path.join(td, "b.txt"))
            git(td, "add", "-A"); git(td, "commit", "-qm", "remove b")
            self.assertEqual(run(GATE, "check", path).returncode, 1)
            self.assertNotIn("verified_state_sha",
                             self.read_features(path)[0])

    def test_tamper_and_uninitialized_exit_2_on_both(self):
        with tempfile.TemporaryDirectory() as td:
            path = self.make_list(td, [
                {"id": "F1", "title": "x", "verifier": "true"}])
            for cmd in ("check", "check-merge"):
                r = run(GATE, cmd, path)
                self.assertEqual(r.returncode, 2, cmd)
                self.assertIn("NOT INITIALIZED", r.stdout)
            run(GATE, "init", path)
            data = json.load(open(path))
            data["features"][0]["verifier"] = "false"
            json.dump(data, open(path, "w"))
            for cmd in ("check", "check-merge"):
                r = run(GATE, cmd, path)
                self.assertEqual(r.returncode, 2, cmd)
                self.assertIn("TAMPER", r.stdout)

    def test_non_git_stamp_is_none_and_merge_fails(self):
        with tempfile.TemporaryDirectory() as td:
            path = self.make_list(td, [
                {"id": "F1", "title": "x", "verifier": "true"}])
            run(GATE, "init", path)
            self.assertEqual(run(GATE, "check", path).returncode, 0)
            feats = self.read_features(path)
            self.assertIsNone(feats[0].get("verified_state_sha"))
            r = run(GATE, "check-merge", path)
            self.assertEqual(r.returncode, 1)
            self.assertIn("no comparable SHA", r.stdout)

    def test_dirty_tree_at_check_skips_stamp(self):
        with tempfile.TemporaryDirectory() as td:
            path = self.make_git_list(td, [
                {"id": "F1", "title": "a exists",
                 "verifier": "test -f a.txt"}])
            run(GATE, "init", path)
            git(td, "add", "-A"); git(td, "commit", "-qm", "init list")
            with open(os.path.join(td, "a.txt"), "a") as fh:
                fh.write("dirty\n")
            self.assertEqual(run(GATE, "check", path).returncode, 0)
            feats = self.read_features(path)
            self.assertEqual(feats[0]["status"], "done")
            self.assertNotIn("verified_state_sha", feats[0])
            self.assertIn("dirty tree", feats[0]["last_verifier_output"])

    def test_dirty_tree_at_check_merge_refuses(self):
        with tempfile.TemporaryDirectory() as td:
            path = self.make_git_list(td, [
                {"id": "F1", "title": "a exists",
                 "verifier": "test -f a.txt"}])
            run(GATE, "init", path)
            git(td, "add", "-A"); git(td, "commit", "-qm", "init list")
            run(GATE, "check", path)
            git(td, "add", "-A"); git(td, "commit", "-qm", "stamp")
            with open(os.path.join(td, "a.txt"), "a") as fh:
                fh.write("dirty\n")
            r = run(GATE, "check-merge", path)
            self.assertEqual(r.returncode, 1)
            self.assertIn("dirty", r.stdout)

    def test_untracked_visible_despite_show_untracked_no(self):
        with tempfile.TemporaryDirectory() as td:
            path = self.make_git_list(td, [
                {"id": "F1", "title": "a exists",
                 "verifier": "test -f a.txt"}])
            git(td, "config", "status.showUntrackedFiles", "no")
            run(GATE, "init", path)
            git(td, "add", "-A"); git(td, "commit", "-qm", "init list")
            with open(os.path.join(td, "untracked.txt"), "w") as fh:
                fh.write("new\n")
            self.assertEqual(run(GATE, "check", path).returncode, 0)
            feats = self.read_features(path)
            self.assertNotIn("verified_state_sha", feats[0])
            self.assertIn("dirty tree", feats[0]["last_verifier_output"])

    def test_same_named_file_elsewhere_is_dirty(self):
        # The same-named file must be TRACKED and modified, so git
        # reports " M sub/feature_list.json" — an untracked sub/
        # reports as "sub/" and never exercises the exclusion.
        with tempfile.TemporaryDirectory() as td:
            git(td, "init", "-q")
            git(td, "config", "user.email", "t@example.com")
            git(td, "config", "user.name", "Test")
            with open(os.path.join(td, "a.txt"), "w") as fh:
                fh.write("x\n")
            sub = os.path.join(td, "sub")
            os.makedirs(sub)
            with open(os.path.join(sub, "feature_list.json"), "w") as fh:
                fh.write("{}\n")
            path = self.make_list(td, [
                {"id": "F1", "title": "a exists",
                 "verifier": "test -f a.txt"}])
            git(td, "add", "-A"); git(td, "commit", "-qm", "init")
            run(GATE, "init", path)
            git(td, "add", "-A"); git(td, "commit", "-qm", "init list")
            run(GATE, "check", path)
            git(td, "add", "-A"); git(td, "commit", "-qm", "stamp")
            with open(os.path.join(sub, "feature_list.json"), "a") as fh:
                fh.write("\n")
            r = run(GATE, "check-merge", path)
            self.assertEqual(r.returncode, 1)
            self.assertIn("dirty", r.stdout)


class SessionSweepDocsTest(unittest.TestCase):
    """P1.5 review round 2: the act-vs-report gate and the module 14
    census row, as shipped text."""

    def read(self, *parts):
        with open(os.path.join(REPO, *parts), encoding="utf-8") as fh:
            return re.sub(r"\s+", " ", fh.read())

    def test_w1_act_vs_report_gates_on_ticket_rule(self):
        gate = ("Act only when the room's `SCOPE.md` (or a ticket) "
                "covers in-room coordination posts")
        md = self.read("modules", "15-mechanics", "MODULE.md")
        self.assertIn("Apply the ticket rule (module 00) first. " + gate
                      + "; otherwise report the proposal.", md)
        self.assertNotIn("pre-authorized", md.split("## Session sweep")[1])
        job = self.read("modules", "15-mechanics", "templates",
                        "sweep-job.template.md")
        self.assertIn(gate, job)
        self.assertLess(job.index("apply the ticket rule"),
                        job.index("do exactly that one action"))

    def test_c1_census_row_is_example_with_reader_and_evidence(self):
        with open(os.path.join(REPO, "modules", "14-silent-failure-census",
                               "templates", "census-table.md"),
                  encoding="utf-8") as fh:
            rows = [l for l in fh if "session-sweep" in l]
        self.assertEqual(len(rows), 1)
        cells = [c.strip() for c in rows[0].strip().strip("|").split("|")]
        self.assertEqual(len(cells), 7)
        self.assertTrue(cells[0].startswith("example:"))
        self.assertEqual(cells[4], "sweep-job step 4 agent")
        self.assertIn("missed_runs --expect session-sweep:30m", cells[6])
        self.assertNotIn("missed_runs", cells[4])



class DetailsEverythingRowTest(unittest.TestCase):
    """docs/details.md's Everything row counts every module folder in
    words and lists every module outside Standard as a remaining module
    (PR #95 review L-N1: it said "fifteen" and omitted 16)."""

    WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven",
             "eight", "nine", "ten", "eleven", "twelve", "thirteen",
             "fourteen", "fifteen", "sixteen", "seventeen", "eighteen",
             "nineteen", "twenty"]

    def test_everything_row_matches_the_module_folders(self):
        sys.path.insert(0, os.path.join(REPO, "tools"))
        import module_yaml
        folders = sorted(d for d in os.listdir(os.path.join(REPO, "modules"))
                         if os.path.isfile(os.path.join(REPO, "modules", d, "module.yaml")))
        ids = {module_yaml.parse_file(os.path.join(REPO, "modules", d, "module.yaml"))["id"]: d[:2]
               for d in folders}
        manifest = module_yaml.parse_file(os.path.join(REPO, "wizard", "manifest.yaml"))
        standard = next(p for p in manifest["profiles"] if p["id"] == "standard")
        in_standard = {ids[m] for m in standard["modules"]}
        with open(os.path.join(REPO, "docs", "details.md"), encoding="utf-8") as fh:
            row = next(l for l in fh if l.startswith("| Everything |"))
        m = re.search(r"all (\w+) modules", row)
        self.assertIsNotNone(m, row)
        self.assertEqual(m.group(1), self.WORDS[len(folders)])
        m = re.search(r"remaining modules \(([\d, ]+)\)", row)
        self.assertIsNotNone(m, row)
        listed = sorted(x.strip() for x in m.group(1).split(","))
        self.assertEqual(listed, sorted(n[:2] for n in folders if n[:2] not in in_standard))


if __name__ == "__main__":
    unittest.main()
