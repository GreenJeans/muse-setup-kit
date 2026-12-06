"""Source list: schema, strict unknown keys, refusals, the schema
doc kept in step with the code. Offline; synthetic entries only."""
import contextlib
import io
import json
import os
import re
import socket
import sys
import tempfile
import unittest
from unittest import mock

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODULE = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import research as r  # noqa: E402


def setUpModule():
    global _net
    _net = mock.patch.object(socket.socket, "connect",
                             side_effect=AssertionError("network in a test"))
    _net.start()


def tearDownModule():
    _net.stop()


def starter():
    with open(r.STARTER, encoding="utf-8") as fh:
        return json.load(fh)


def query(q, **kw):
    e = {"id": "fixture-q", "kind": "pubmed-query", "label": "FIXTURE q",
         "enabled": True, "added_by": "learner", "query": q}
    e.update(kw)
    return {"version": 1, "sources": [e]}


def journal(**kw):
    e = {"id": "fixture-j", "kind": "journal", "label": "FIXTURE j",
         "enabled": True, "added_by": "learner", "issn": "0000-0019"}
    e.update(kw)
    return {"version": 1, "sources": [e]}


def codes(doc):
    return r.codes(r.validate_doc(doc))


class StarterTest(unittest.TestCase):
    def test_starter_is_valid(self):
        self.assertEqual(r.validate_doc(starter()), [])

    def test_starter_is_synthetic(self):
        doc = starter()
        self.assertIn("FIXTURE", doc["about"])
        self.assertLessEqual(len(doc["sources"]), r.STARTER_BUDGET)
        for s in doc["sources"]:
            self.assertTrue(s["id"].startswith("fixture-"))
            self.assertTrue(s["label"].startswith("FIXTURE"))
            self.assertEqual(s["added_by"], "milton-starter")
            if s["kind"] == "journal":
                self.assertTrue(s["issn"].startswith("0000-"))
            else:
                self.assertIn("fixture", s["query"])
        for t in doc["must_not_miss"] + doc["demote_terms"]:
            self.assertTrue(t.startswith("fixture "), t)

    def test_minimal_file_gets_defaults(self):
        cfg = r.config_of(journal())
        self.assertEqual(cfg["sources"][0]["weight"], 2)
        self.assertEqual(cfg["weights"], r.DEFAULT_WEIGHTS)
        self.assertEqual(cfg["why_top_n"], 25)
        self.assertEqual(cfg["timezone"], "UTC")


class UnknownKeyTest(unittest.TestCase):
    def test_unknown_key_at_every_level(self):
        cases = []
        d = starter(); d["extra"] = 1; cases.append(d)
        d = starter(); d["sources"][0]["note"] = "x"; cases.append(d)
        d = starter(); d["weights"]["recency"] = 1; cases.append(d)
        d = starter(); d["weights"]["pub_type"]["case_report"] = 1
        cases.append(d)
        for d in cases:
            with self.subTest(d=d):
                self.assertIn("SOURCES_UNKNOWN_KEY", codes(d))

    def test_kind_key_belongs_to_its_kind(self):
        self.assertIn("SOURCES_UNKNOWN_KEY",
                      codes(journal(query="fixture topic[tiab]")))
        self.assertIn("SOURCES_UNKNOWN_KEY",
                      codes(query("fixture topic", issn="0000-0019")))

    def test_api_key_field_is_refused(self):
        c = codes(journal(api_key="x"))
        self.assertIn("SOURCES_UNKNOWN_KEY", c)
        self.assertIn("SOURCE_CREDENTIAL", c)


class DateFilterTest(unittest.TestCase):
    def test_every_named_tag_refused_in_a_query(self):
        for tag in ("dp", "pdat", "edat", "crdt", "mhda", "DP", "Date - "
                    "Publication", "Entrez Date"):
            q = f'"fixture topic"[tiab] AND 2026/01/01[{tag}]'
            with self.subTest(tag=tag):
                self.assertEqual(codes(query(q)), ["QUERY_DATE_FILTER"])

    def test_bare_range_refused(self):
        self.assertIn("QUERY_DATE_FILTER",
                      codes(query("fixture topic AND 2026/01/01:2026/02/01")))

    def test_date_only_query(self):
        for q in ('"2026/11/01"[dp] : "2026/12/01"[dp]',
                  '"last 7 days"[edat]', "2026/01/01:2026/02/01",
                  '("2026"[pdat])'):
            with self.subTest(q=q):
                self.assertEqual(codes(query(q)), ["QUERY_DATE_ONLY"])

    def test_date_filter_in_a_journal_label(self):
        self.assertIn("QUERY_DATE_FILTER",
                      codes(journal(label="FIXTURE j 2026[dp]")))


class TopicTest(unittest.TestCase):
    def test_no_topic_refused(self):
        for q in ("", "   ", "english[la]", "review[pt] AND humans[sb]",
                  "AND OR NOT", "( )", "2026", "*"):
            with self.subTest(q=q):
                self.assertEqual(codes(query(q)), ["QUERY_NO_TOPIC"])

    def test_topic_queries_pass(self):
        for q in ('"fixture topic alpha"[tiab]', "fixture*",
                  "fixture topic[mh] AND english[la]", "fixturetopic"):
            with self.subTest(q=q):
                self.assertEqual(codes(query(q)), [])

    def test_journal_needs_no_topic(self):
        self.assertEqual(codes(journal()), [])


class FieldTest(unittest.TestCase):
    def test_issn(self):
        self.assertTrue(r.issn_ok("0000-0019"))
        self.assertTrue(r.issn_ok("0000-0027"))
        for bad in ("0000-0018", "00000019", "0000-001x", "", None, 19):
            with self.subTest(bad=bad):
                self.assertFalse(r.issn_ok(bad))
        self.assertEqual(codes(journal(issn="0000-0018")),
                         ["SOURCE_BAD_ISSN"])

    def test_field_shapes(self):
        bad = [journal(weight=4), journal(weight=0), journal(weight=True),
               journal(enabled="yes"), journal(added_by="someone"),
               journal(id="Fixture J"), journal(label=""),
               journal(kind="rss")]
        for d in bad:
            with self.subTest(d=d["sources"][0]):
                self.assertIn("SOURCES_SCHEMA", codes(d))

    def test_missing_required(self):
        d = journal(); del d["sources"][0]["issn"]
        self.assertIn("SOURCES_SCHEMA", codes(d))
        self.assertIn("SOURCES_SCHEMA", codes({"version": 1}))
        self.assertIn("SOURCES_SCHEMA", codes({"version": 2, "sources": []}))

    def test_top_level_shapes(self):
        for k, v in (("timezone", "Mars/Olympus"), ("why_top_n", 26),
                     ("why_top_n", -1), ("per_query_cap", 0),
                     ("must_not_miss", ["a", "A"]), ("demote_terms", [""]),
                     ("weights", {"demote": 11})):
            d = journal(); d[k] = v
            with self.subTest(k=k, v=v):
                self.assertIn("SOURCES_SCHEMA", codes(d))

    def test_duplicate_id(self):
        d = journal(); d["sources"].append(dict(d["sources"][0]))
        self.assertIn("SOURCE_DUPLICATE_ID", codes(d))

    def test_starter_budget(self):
        d = starter()
        base = d["sources"][0]
        d["sources"] = [dict(base, id=f"fixture-j{i}") for i in range(9)]
        self.assertIn("STARTER_BUDGET", codes(d))
        d["sources"] = d["sources"][:8]
        self.assertNotIn("STARTER_BUDGET", codes(d))

    def test_credentials_refused_anywhere(self):
        for d in (query("fixture topic api_key=abc"),
                  journal(label="FIXTURE token: abc"),
                  dict(journal(), about="key " + "a1" * 18)):
            with self.subTest(d=d):
                self.assertIn("SOURCE_CREDENTIAL", codes(d))

    def test_load_sources_refuses(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "s.json")
            with open(p, "w") as fh:
                json.dump(query("english[la]"), fh)
            with self.assertRaises(r.Refused) as cm:
                r.load_sources(p)
            self.assertEqual(cm.exception.code, "QUERY_NO_TOPIC")
            with open(p, "w") as fh:
                fh.write("{not json")
            with self.assertRaises(r.Refused) as cm:
                r.load_sources(p)
            self.assertEqual(cm.exception.code, "SOURCES_UNREADABLE")


class CliTest(unittest.TestCase):
    def cli(self, *argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = r.main(list(argv))
        return rc, buf.getvalue()

    def test_validate_offline(self):
        rc, out = self.cli("validate", "--sources", r.STARTER)
        self.assertEqual(rc, 0)
        self.assertIn("valid: 6 source(s), 5 enabled", out)
        self.assertNotIn("live:", out)

    def test_validate_refusal_exit_1(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "s.json")
            d = starter(); d["sources"][3]["query"] = "x[dp]"
            with open(p, "w") as fh:
                json.dump(d, fh)
            rc, out = self.cli("validate", "--sources", p)
        self.assertEqual(rc, 1)
        self.assertIn("QUERY_DATE_ONLY", out)

    def test_check_live_on_recordings(self):
        with mock.patch.object(r.time, "sleep") as sl:
            rc, out = self.cli("validate", "--sources", r.STARTER,
                               "--check-live", "--fixtures",
                               r.FIXTURE_EUTILS, "--fixture-down",
                               "fixture-journal-c")
        self.assertEqual(rc, 0)
        self.assertIn("live: fixture-query-alpha: 7 in the last window", out)
        self.assertIn("live: fixture-journal-c: unreachable", out)
        self.assertEqual(sl.call_count, 4)


class SchemaDocTest(unittest.TestCase):
    def doc(self):
        with open(os.path.join(MODULE, "templates",
                               "research-sources-schema.md"),
                  encoding="utf-8") as fh:
            return fh.read()

    def table(self, title):
        text = self.doc()
        sec = text.split(f"## {title}\n", 1)[1].split("\n## ", 1)[0]
        return set(re.findall(r"^\| `([a-z_]+)` \|", sec, re.M))

    def test_tables_match_code(self):
        self.assertEqual(self.table("file"), r.TOP_KEYS)
        self.assertEqual(self.table("weights"), r.WEIGHT_KEYS)
        self.assertEqual(self.table("pub_type"), set(r.PUB_TYPE_KEYS))
        self.assertEqual(self.table("source"),
                         r.ENTRY_COMMON | set(r.ENTRY_KIND_KEY.values()))

    def test_every_code_documented(self):
        with open(os.path.join(TOOLS, "research.py"),
                  encoding="utf-8") as fh:
            src = fh.read()
        found = set(re.findall(r'\(\s*"([A-Z]+(?:_[A-Z]+)+)"', src)) - \
            {"XDG_STATE_HOME"}
        doc = self.doc()
        for c in sorted(found):
            with self.subTest(code=c):
                self.assertIn(f"`{c}`", doc)


if __name__ == "__main__":
    unittest.main()
