"""Fetch: E-utilities only, the window, the URL allowlist, failures
skipped with a note, the visible cap, batched efetch, the rate
delay, the API key kept out of every file. Recorded synthetic
responses only; a socket guard fails any test that reaches out."""
import json
import os
import socket
import sys
import unittest
import urllib.parse
from unittest import mock

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)
import research as r  # noqa: E402

NOW = "2026-12-05T08:00"


def setUpModule():
    global _net
    _net = mock.patch.object(socket.socket, "connect",
                             side_effect=AssertionError("network in a test"))
    _net.start()


def tearDownModule():
    _net.stop()


def cfg(**kw):
    c = r.load_sources(r.STARTER)
    c.update(kw)
    return c


def do_fetch(c=None, down=(), efetch_down=False, now=NOW, tz="UTC",
             **kw):
    c = c or cfg()
    tr = r.FixtureTransport(c, down=down, efetch_down=efetch_down)
    sleeps = []
    run = r.fetch(c, r.run_time(now, tz), tr, sleep=sleeps.append, **kw)
    return run, tr, sleeps


def params(url):
    return {k: v[0] for k, v in urllib.parse.parse_qs(
        urllib.parse.urlsplit(url).query).items()}


class WindowTest(unittest.TestCase):
    def test_seven_whole_days_before_the_run(self):
        w = r.window_for(r.run_time("2026-12-05T08:00", "America/New_York"))
        self.assertEqual((w["start"], w["end"]), ("2026-11-28", "2026-12-04"))
        self.assertEqual(w["timezone"], "America/New_York")

    def test_learner_timezone_decides_the_date(self):
        # 23:30 UTC on Dec 5 is already Dec 6 in Tokyo.
        t = r.run_time("2026-12-05T23:30+00:00", "Asia/Tokyo")
        w = r.window_for(t)
        self.assertEqual((w["start"], w["end"]), ("2026-11-29", "2026-12-05"))

    def test_esearch_url_carries_the_window(self):
        run, tr, _ = do_fetch()
        p = params(tr.calls[0])
        self.assertEqual(p["db"], "pubmed")
        self.assertEqual(p["datetype"], "edat")
        self.assertEqual((p["mindate"], p["maxdate"]),
                         ("2026/11/28", "2026/12/04"))
        self.assertEqual(p["retmax"], "200")
        self.assertNotIn("api_key", p)
        self.assertEqual(run["window"]["start"], "2026-11-28")

    def test_resume_after_away_covers_only_trailing_week(self):
        run, tr, _ = do_fetch(now="2026-12-26T08:00")
        p = params(tr.calls[0])
        self.assertEqual((p["mindate"], p["maxdate"]),
                         ("2026/12/19", "2026/12/25"))


class FetchTest(unittest.TestCase):
    def test_all_sources_ok_and_dedup_across_sources(self):
        run, tr, _ = do_fetch()
        self.assertEqual([s["status"] for s in run["sources"]], ["ok"] * 5)
        pmids = [it["pmid"] for it in run["items"]]
        self.assertEqual(len(pmids), len(set(pmids)))
        self.assertEqual(len(pmids), 14)
        one = next(it for it in run["items"] if it["pmid"] == "990000001")
        self.assertEqual(one["sources"],
                         ["fixture-journal-a", "fixture-query-alpha"])

    def test_disabled_source_not_fetched(self):
        run, tr, _ = do_fetch()
        self.assertNotIn("fixture-query-off",
                         [s["id"] for s in run["sources"]])
        self.assertFalse(any("omega" in c for c in tr.calls))

    def test_no_enabled_source_refused(self):
        c = cfg()
        for s in c["sources"]:
            s["enabled"] = False
        with self.assertRaises(r.Refused) as cm:
            do_fetch(c)
        self.assertEqual(cm.exception.code, "SOURCES_NONE_ENABLED")

    def test_source_down_is_skipped_with_one_line_note(self):
        run, _, _ = do_fetch(down=["fixture-journal-c"])
        c = next(s for s in run["sources"] if s["id"] == "fixture-journal-c")
        self.assertEqual(c["status"], "skipped")
        self.assertIn("TimeoutError", c["note"])
        self.assertNotIn("\n", c["note"])
        self.assertEqual(sum(s["status"] == "ok" for s in run["sources"]), 4)
        self.assertNotIn("990000005", [i["pmid"] for i in run["items"]])

    def test_every_source_down_fails_the_run(self):
        ids = [s["id"] for s in cfg()["sources"]]
        with self.assertRaises(r.Refused) as cm:
            do_fetch(down=ids)
        self.assertEqual(cm.exception.code, "DIGEST_ALL_SOURCES_FAILED")

    def test_malformed_esearch_is_a_skip(self):
        c = cfg()
        tr = r.FixtureTransport(c)

        def bad(url):
            if "esearch" in url and "0000-0019" in urllib.parse.unquote(url):
                return b'{"esearchresult": {"ERROR": "FIXTURE bad"}}'
            return tr(url)
        run = r.fetch(c, r.run_time(NOW, "UTC"), bad, sleep=lambda s: 0)
        a = run["sources"][0]
        self.assertEqual(a["status"], "skipped")
        self.assertIn("FIXTURE bad", a["note"])

    def test_cap_is_visible(self):
        run, _, _ = do_fetch(cfg(per_query_cap=5))
        a = next(s for s in run["sources"] if s["id"] == "fixture-query-alpha")
        self.assertEqual((a["count"], a["returned"], a["truncated_more"]),
                         (7, 5, 2))
        u = urllib.parse.urlsplit(a["search_url"])
        self.assertEqual(u.netloc, "pubmed.ncbi.nlm.nih.gov")
        term = urllib.parse.parse_qs(u.query)["term"][0]
        self.assertIn('"fixture topic alpha"[tiab]', term)
        self.assertIn('"2026/11/28"[edat] : "2026/12/04"[edat]', term)
        b = next(s for s in run["sources"] if s["id"] == "fixture-journal-a")
        self.assertEqual(b["truncated_more"], 0)

    def test_efetch_is_batched(self):
        with mock.patch.object(r, "EFETCH_BATCH", 5):
            run, tr, _ = do_fetch()
        ef = [c for c in tr.calls if "efetch" in c]
        self.assertEqual(len(ef), 3)  # 14 PMIDs in 5s
        self.assertEqual(sum(len(params(c)["id"].split(",")) for c in ef), 14)
        self.assertTrue(all(it["metadata"] for it in run["items"]))

    def test_efetch_failure_lists_by_pmid(self):
        run, _, _ = do_fetch(efetch_down=True)
        self.assertEqual(len(run["items"]), 14)
        self.assertFalse(any(it["metadata"] for it in run["items"]))
        self.assertIn("listed by PMID only", run["notes"][0])

    def test_fixed_delay_between_requests(self):
        run, tr, sleeps = do_fetch()
        self.assertEqual(len(sleeps), len(tr.calls) - 1)
        self.assertEqual(set(sleeps), {r.DELAY_NO_KEY})
        self.assertLess(1 / r.DELAY_NO_KEY, 3)
        _, tr, sleeps = do_fetch(api_key="FIXTUREKEY")
        self.assertEqual(set(sleeps), {r.DELAY_KEY})
        self.assertLess(1 / r.DELAY_KEY, 10)

    def test_api_key_sent_but_never_recorded(self):
        run, tr, _ = do_fetch(api_key="FIXTUREKEY")
        self.assertTrue(all(params(c)["api_key"] == "FIXTUREKEY"
                            for c in tr.calls))
        self.assertNotIn("FIXTUREKEY", json.dumps(run))
        self.assertTrue(all("api_key=REDACTED" in u for u in run["requests"]))
        self.assertEqual(r.audit_requests(run, "FIXTUREKEY"), [])

    def test_api_key_comes_from_the_environment_only(self):
        with mock.patch.dict(os.environ, {r.API_KEY_ENV: "K"}):
            self.assertEqual(r._api_key(), "K")
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(r._api_key())

    def test_refused_url_is_never_swallowed(self):
        c = cfg()

        def sneaky(url):
            raise r.Refused("FETCH_NOT_ALLOWED", "FIXTURE")
        with self.assertRaises(r.Refused):
            r.fetch(c, r.run_time(NOW, "UTC"), sneaky, sleep=lambda s: 0)


class UrlGuardTest(unittest.TestCase):
    OK_S = r.esearch_url("x[tiab]", {"start": "2026-11-28",
                                     "end": "2026-12-04"}, 5)
    OK_F = r.efetch_url(["990000001", "990000002"])

    def test_built_urls_pass(self):
        self.assertEqual(r.check_url(self.OK_S), "esearch")
        self.assertEqual(r.check_url(self.OK_F), "efetch")
        self.assertEqual(r.check_url(r.efetch_url(["1"], "K")), "efetch")

    def test_everything_else_refused(self):
        base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
        bad = [
            self.OK_F.replace("https://", "http://"),
            self.OK_F.replace("eutils.ncbi.nlm.nih.gov", "fulltext.example"),
            self.OK_F.replace("db=pubmed", "db=pmc"),
            self.OK_F.replace("rettype=abstract", "rettype=full"),
            self.OK_F.replace("retmode=xml", "retmode=text"),
            self.OK_F + "&db=pmc",
            self.OK_F + "&linkname=pubmed_pmc",
            base + "elink.fcgi?db=pubmed&id=1",
            base + "efetch.fcgi?db=pubmed&id=doi.org/x&retmode=xml",
            "https://eutils.ncbi.nlm.nih.gov:8443/entrez/eutils/efetch.fcgi"
            "?db=pubmed&id=1&retmode=xml",
            "https://pubmed.ncbi.nlm.nih.gov/990000001/",
            "https://doi.org/10.0000/fixture.1",
        ]
        for u in bad:
            with self.subTest(u=u):
                with self.assertRaises(r.Refused) as cm:
                    r.check_url(u)
                self.assertEqual(cm.exception.code, "FETCH_NOT_ALLOWED")

    def test_default_transport_checks_before_opening(self):
        with mock.patch.object(r.urllib.request.OpenerDirector,
                               "open") as op:
            with self.assertRaises(r.Refused):
                r.default_transport("https://fulltext.example/paper.pdf")
        op.assert_not_called()

    def test_redirect_held_to_the_allowlist(self):
        h = r.HttpsOnlyRedirect()
        with self.assertRaises(r.Refused):
            h.redirect_request(None, None, 302, "", {},
                               "https://fulltext.example/x")


class ParseTest(unittest.TestCase):
    def xml(self):
        with open(os.path.join(r.FIXTURE_EUTILS, "efetch.xml"), "rb") as fh:
            return fh.read()

    def test_parse_fields(self):
        recs = r.parse_efetch(self.xml())
        a = recs["990000001"]
        self.assertEqual(a["journal"], "FIXTURE Journal A")
        self.assertEqual(a["entrez_date"], "2026-12-01")
        self.assertIn("Practice Guideline", a["pub_types"])
        self.assertTrue(a["abstract"].startswith("FIXTURE: FIXTURE abstract"))
        self.assertEqual(a["doi"], "10.0000/fixture.1")
        self.assertEqual(recs["990000002"]["abstract"], "")

    def test_entities_refused(self):
        evil = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]>' \
            b'<PubmedArticleSet/>'
        with self.assertRaises(ValueError):
            r.parse_efetch(evil)

    def test_esearch_rejects_non_pmids(self):
        with self.assertRaises(ValueError):
            r.parse_esearch(b'{"esearchresult": {"count": "1", '
                            b'"idlist": ["../x"]}}')


if __name__ == "__main__":
    unittest.main()
