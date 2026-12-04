"""fetch_images.py and ATTRIBUTION_KEY_TERM. Every opener is a fake:
no test here touches the network. Fixture vocabulary only."""
import contextlib
import hashlib
import io
import json
import os
import shutil
import socket
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from unittest import mock

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODULE = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import derm_rehearsal as dr  # noqa: E402
import fetch_images as fi  # noqa: E402
import jcs  # noqa: E402
import verify_pack as vp  # noqa: E402

FIXTURE = os.path.join(MODULE, "fixtures", "fixture-pack")
BLOB_A = b"FIXTURE FETCH BLOB A - not an image, fictional bytes\n"
BLOB_B = b"FIXTURE FETCH BLOB B - not an image, fictional bytes\n"
BAD = b"FIXTURE WRONG BYTES - not an image\n"
URL_A = "https://images.example.test/a/fixture-one.bin"
URL_B = "https://images.example.test/b/fixture-two.bin"
MIRROR = "https://mirror.example.test/sha256"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def codes(findings):
    return {f.code for f in findings}


def image(iid, path, blob, url, license="CC-BY-4.0",
          attribution="Fixture Author, CC BY 4.0"):
    im = {"image_id": iid, "path": path, "sha256": sha(blob),
          "license": license, "source_url": url,
          "diagnosis_ref": "K-D1", "morphology_ref": "K-M1",
          "deidentified_checked": True}
    if attribution is not None:
        im["attribution"] = attribution
    return im


def build_content_pack(dst, images, synonyms=()):
    """The FIXTURE pack recast as a content pack (fixture terms, test
    validator token) binding the given images, re-signed. No image
    bytes are written."""
    shutil.copytree(FIXTURE, dst)
    mpath = os.path.join(dst, "manifest.json")
    with open(mpath, encoding="utf-8") as fh:
        m = json.load(fh)
    m["pack_kind"] = "content"
    for obj in m["cases"] + m["personas"] + [m["lexicon"]]:
        obj["status"] = "validated"
        obj["validated_by"] = "TEST-VALIDATOR"
    case = m["cases"][0]
    case["key"]["differential"][0]["accepted_synonyms"].extend(synonyms)
    m["images"] = images
    case["image_refs"] = [im["image_id"] for im in images]
    case["validated_sha256"] = jcs.sha256_hex(jcs.case_hash_input(
        case, {im["image_id"]: im["sha256"] for im in images}))
    with open(mpath, "w", encoding="utf-8") as fh:
        json.dump(m, fh, indent=1)
    return m


class Resp:
    def __init__(self, data, url):
        self._buf, self._url = io.BytesIO(data), url

    def read(self, n=-1):
        return self._buf.read(n)

    def geturl(self):
        return self._url

    def close(self):
        pass


class FakeOpener:
    """routes: url -> bytes | Exception | (bytes, final_url)."""

    def __init__(self, routes):
        self.routes, self.calls = routes, []

    def __call__(self, url):
        self.calls.append(url)
        r = self.routes.get(url)
        if r is None:
            raise urllib.error.URLError(f"404 Not Found: {url}")
        if isinstance(r, Exception):
            raise r
        if isinstance(r, tuple):
            return Resp(*r)
        return Resp(r, url)


class FetchCase(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp()
        self.pack = os.path.join(self.td, "pack")
        self.images = [image("IMG-1", "images/fixture-one.bin", BLOB_A,
                             URL_A),
                       image("IMG-2", "images/fixture-two.bin", BLOB_B,
                             URL_B, license="CC0-1.0", attribution=None)]

    def tearDown(self):
        shutil.rmtree(self.td)

    def build(self, **kw):
        return build_content_pack(self.pack, self.images, **kw)

    def p(self, *rel):
        return os.path.join(self.pack, *rel)

    def run_fetch(self, routes, mirror=None):
        op = FakeOpener(routes)
        try:
            fi.fetch_images(self.pack, op, mirror)
            return set(), op
        except fi.Refused as exc:
            return codes(exc.findings), op

    def image_dir_files(self):
        d = self.p("images")
        return sorted(os.listdir(d)) if os.path.isdir(d) else []

    def assert_no_usable_cache(self):
        names = self.image_dir_files()
        self.assertNotIn(fi.CREDITS, names)
        self.assertNotIn(fi.REPORT, names)
        self.assertFalse([n for n in names
                          if n.startswith(fi.STAGE_PREFIX)], names)
        self.assertNotEqual(vp.verify_pack(self.pack, "import"), [])


class HappyPathTest(FetchCase):
    def test_hash_ok_imports_and_writes_credits(self):
        self.build()
        got, op = self.run_fetch({URL_A: BLOB_A, URL_B: BLOB_B})
        self.assertEqual(got, set())
        self.assertEqual(op.calls, [URL_A, URL_B])
        self.assertEqual(vp.verify_pack(self.pack, "import"), [])
        with open(self.p("images", fi.CREDITS), encoding="utf-8") as fh:
            credits = fh.read()
        self.assertIn("images/fixture-one.bin: Fixture Author, CC BY 4.0 "
                      "[CC-BY-4.0] " + URL_A, credits)
        self.assertNotIn("fixture-two", credits)  # CC0: no line
        with open(self.p("images", fi.REPORT), encoding="utf-8") as fh:
            rep = json.load(fh)
        self.assertEqual([r["action"] for r in rep["images"]],
                         ["fetched", "fetched"])
        self.assertEqual(rep["verify_pack"], "import PASS")

    def test_rerun_keeps_good_files_without_fetching(self):
        self.build()
        self.run_fetch({URL_A: BLOB_A, URL_B: BLOB_B})
        got, op = self.run_fetch({})
        self.assertEqual(got, set())
        self.assertEqual(op.calls, [])

    def test_wrong_hash_existing_file_is_replaced(self):
        self.build()
        os.makedirs(self.p("images"))
        with open(self.p("images", "fixture-one.bin"), "wb") as fh:
            fh.write(BAD)
        got, op = self.run_fetch({URL_A: BLOB_A, URL_B: BLOB_B})
        self.assertEqual(got, set())
        with open(self.p("images", "fixture-one.bin"), "rb") as fh:
            self.assertEqual(fh.read(), BLOB_A)
        with open(self.p("images", fi.REPORT), encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["images"][0]["action"],
                             "replaced")

    def test_cli_exit_codes(self):
        self.build()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = fi.main([self.pack], FakeOpener({URL_A: BLOB_A,
                                                  URL_B: BLOB_B}))
        self.assertEqual(rc, 0)
        self.assertIn("IMPORTED images=2", out.getvalue())
        shutil.rmtree(self.pack)
        self.build()
        with contextlib.redirect_stdout(io.StringIO()):
            rc = fi.main([self.pack], FakeOpener({}))
        self.assertEqual(rc, 1)


class RefusalTest(FetchCase):
    def test_mismatch_refuses(self):
        self.build()
        got, _ = self.run_fetch({URL_A: BAD, URL_B: BLOB_B})
        self.assertEqual(got, {"FETCH_SHA_MISMATCH"})
        self.assert_no_usable_cache()

    def test_unreachable_refuses(self):
        self.build()
        got, _ = self.run_fetch({URL_A: urllib.error.URLError("down"),
                                 URL_B: BLOB_B})
        self.assertEqual(got, {"FETCH_UNREACHABLE"})
        self.assert_no_usable_cache()

    def test_non_https_source_refused_before_any_http(self):
        self.images[0]["source_url"] = "http://images.example.test/a.bin"
        self.build()
        got, op = self.run_fetch({})
        self.assertIn("URL_NOT_HTTPS", got)
        self.assertEqual(op.calls, [])

    def test_redirect_to_http_refuses(self):
        self.build()
        got, _ = self.run_fetch({
            URL_A: (BLOB_A, "http://images.example.test/a.bin"),
            URL_B: BLOB_B})
        self.assertEqual(got, {"REDIRECT_NOT_HTTPS"})
        self.assert_no_usable_cache()

    def test_default_opener_redirect_handler_refuses_http(self):
        h = fi.HttpsOnlyRedirect()
        req = urllib.request.Request(URL_A)
        with self.assertRaises(urllib.error.URLError):
            h.redirect_request(req, None, 302, "Found", {},
                               "http://images.example.test/a.bin")

    def test_duplicate_path_refused_before_any_http(self):
        self.images[1]["path"] = self.images[0]["path"]
        self.build()
        got, op = self.run_fetch({})
        self.assertIn("DUPLICATE_PATH", got)
        self.assertEqual(op.calls, [])

    def test_dot_and_double_slash_paths_collide_as_duplicates(self):
        for variant in ("images/./fixture-one.bin",
                        "images//fixture-one.bin"):
            shutil.rmtree(self.pack, ignore_errors=True)
            self.images[0]["path"] = "images/fixture-one.bin"
            self.images[1]["path"] = variant
            self.build()
            got, op = self.run_fetch({})
            self.assertIn("DUPLICATE_PATH", got, variant)
            self.assertEqual(op.calls, [])

    def test_reserved_marker_paths_refused(self):
        for reserved in ("images/CREDITS", "images/IMPORT-REPORT.json",
                         "images/./CREDITS"):
            shutil.rmtree(self.pack, ignore_errors=True)
            self.images[0]["path"] = reserved
            self.build()
            got, op = self.run_fetch({})
            self.assertIn("RESERVED_PATH", got, reserved)
            self.assertEqual(op.calls, [])

    def test_path_without_images_prefix_refused(self):
        self.images[0]["path"] = "fixture-one.bin"
        self.build()
        got, op = self.run_fetch({})
        self.assertIn("IMAGE_PATH_PREFIX", got)
        self.assertEqual(op.calls, [])

    def test_symlink_target_refused(self):
        self.build()
        os.makedirs(self.p("images"))
        outside = os.path.join(self.td, "outside.bin")
        with open(outside, "wb") as fh:
            fh.write(BLOB_A)
        os.symlink(outside, self.p("images", "fixture-one.bin"))
        got, op = self.run_fetch({URL_A: BLOB_A, URL_B: BLOB_B})
        self.assertIn("SYMLINK_REFUSED", got)
        self.assertEqual(op.calls, [])

    def test_symlinked_images_dir_refused(self):
        self.build()
        elsewhere = os.path.join(self.td, "elsewhere")
        os.makedirs(elsewhere)
        os.symlink(elsewhere, self.p("images"))
        got, op = self.run_fetch({URL_A: BLOB_A, URL_B: BLOB_B})
        self.assertIn("SYMLINK_REFUSED", got)
        self.assertEqual(op.calls, [])
        self.assertEqual(os.listdir(elsewhere), [])

    def test_mid_pack_failure_leaves_no_usable_cache(self):
        self.build()
        got, op = self.run_fetch({URL_A: BLOB_A,
                                  URL_B: urllib.error.URLError("down")})
        self.assertEqual(got, {"FETCH_UNREACHABLE"})
        self.assertEqual(op.calls, [URL_A, URL_B])
        # The first image was staged and verified but never committed.
        self.assertFalse(os.path.exists(self.p("images",
                                               "fixture-one.bin")))
        self.assert_no_usable_cache()

    def test_failed_reimport_removes_old_markers(self):
        self.build()
        self.run_fetch({URL_A: BLOB_A, URL_B: BLOB_B})
        with open(self.p("images", "fixture-two.bin"), "wb") as fh:
            fh.write(BAD)
        got, _ = self.run_fetch({URL_B: BAD})
        self.assertEqual(got, {"FETCH_SHA_MISMATCH"})
        self.assert_no_usable_cache()

    def test_fixture_pack_refused_before_any_http(self):
        shutil.copytree(FIXTURE, self.pack)
        got, op = self.run_fetch({})
        self.assertIn("FIXTURE_REFUSED", got)
        self.assertEqual(op.calls, [])

    def test_bad_manifest_refused_before_any_http(self):
        self.build()
        with open(self.p("manifest.json"), "w", encoding="utf-8") as fh:
            fh.write("{not json")
        got, op = self.run_fetch({})
        self.assertIn("MANIFEST_UNREADABLE", got)
        self.assertEqual(op.calls, [])
        m = self.build_fresh_with_unknown_field()
        got, op = self.run_fetch({})
        self.assertIn("SCHEMA_UNKNOWN_FIELD", got)
        self.assertEqual(op.calls, [])

    def build_fresh_with_unknown_field(self):
        shutil.rmtree(self.pack)
        m = self.build()
        m["images"][0]["surprise"] = "x"
        with open(self.p("manifest.json"), "w", encoding="utf-8") as fh:
            json.dump(m, fh)
        return m


class MirrorTest(FetchCase):
    def test_mirror_hit_fetches_by_hash_only(self):
        self.build()
        routes = {f"{MIRROR}/{sha(BLOB_A)}": BLOB_A,
                  f"{MIRROR}/{sha(BLOB_B)}": BLOB_B}
        got, op = self.run_fetch(routes, mirror=MIRROR + "/")
        self.assertEqual(got, set())
        self.assertEqual(sorted(op.calls), sorted(routes))
        with open(self.p("images", fi.REPORT), encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["source"], "mirror")

    def test_mirror_miss_refuses_without_source_fallback(self):
        self.build()
        routes = {f"{MIRROR}/{sha(BLOB_A)}": BLOB_A,
                  URL_B: BLOB_B}
        got, op = self.run_fetch(routes, mirror=MIRROR)
        self.assertEqual(got, {"MIRROR_MISS"})
        self.assertNotIn(URL_B, op.calls)
        self.assert_no_usable_cache()

    def test_non_https_mirror_refused_before_any_http(self):
        self.build()
        got, op = self.run_fetch({}, mirror="http://mirror.example.test")
        self.assertIn("URL_NOT_HTTPS", got)
        self.assertEqual(op.calls, [])

    def test_mirror_is_flag_only(self):
        with open(os.path.join(TOOLS, "fetch_images.py"),
                  encoding="utf-8") as fh:
            src = fh.read()
        self.assertNotIn("os.environ", src)
        self.assertNotIn("getenv", src)


class AttributionKeyTermTest(FetchCase):
    # The reported shape: a possessive key term, apostrophe
    # percent-encoded, hyphen-joined, in an image filename.
    POSSESSIVE = "fixture's dermatosis"

    def got(self, mode="import"):
        if mode == "load":
            return codes(vp.verify_pack(self.pack, "load", "FIXTURE-001",
                                        "P-FIX-PLAIN"))
        return codes(vp.verify_pack(self.pack, mode))

    def test_clean_pack_has_no_hit(self):
        self.build()
        self.assertNotIn("ATTRIBUTION_KEY_TERM",
                         codes(vp.verify_manifest(self.pack)))

    def test_percent_encoded_possessive_path_hits(self):
        self.images[0]["path"] = "images/fixture%27s-dermatosis.png"
        self.build(synonyms=[self.POSSESSIVE])
        self.assertIn("ATTRIBUTION_KEY_TERM",
                      codes(vp.verify_manifest(self.pack)))
        got, op = self.run_fetch({URL_A: BLOB_A, URL_B: BLOB_B})
        self.assertIn("ATTRIBUTION_KEY_TERM", got)
        self.assertEqual(op.calls, [])

    def test_curly_apostrophe_encoded_path_hits(self):
        self.images[0]["path"] = "images/fixture%E2%80%99s-dermatosis.png"
        self.build(synonyms=[self.POSSESSIVE])
        self.assertIn("ATTRIBUTION_KEY_TERM",
                      codes(vp.verify_manifest(self.pack)))

    def test_source_url_hit(self):
        self.images[0]["source_url"] = \
            "https://images.example.test/Fixture_Mimic-Beta/1.jpg"
        self.build()
        self.assertIn("ATTRIBUTION_KEY_TERM",
                      codes(vp.verify_manifest(self.pack)))

    def test_attribution_hit_including_item_id(self):
        self.images[0]["attribution"] = "Fixture Author: FXD example"
        self.build()
        self.assertIn("ATTRIBUTION_KEY_TERM",
                      codes(vp.verify_manifest(self.pack)))
        self.images[0]["attribution"] = "Fixture Author, plate K-D1"
        shutil.rmtree(self.pack)
        self.build()
        self.assertIn("ATTRIBUTION_KEY_TERM",
                      codes(vp.verify_manifest(self.pack)))

    def test_item_ids_excluded_from_url_and_path(self):
        self.images[0]["path"] = "images/k-d1.bin"
        self.images[0]["source_url"] = "https://images.example.test/K-D1"
        self.build()
        self.assertNotIn("ATTRIBUTION_KEY_TERM",
                         codes(vp.verify_manifest(self.pack)))

    def test_hit_is_hard_in_import_and_load(self):
        self.images[0]["path"] = "images/fixture-dermatosis.bin"
        self.build()
        for blob, im in ((BLOB_A, self.images[0]),
                         (BLOB_B, self.images[1])):
            os.makedirs(os.path.dirname(self.p(im["path"])), exist_ok=True)
            with open(self.p(im["path"]), "wb") as fh:
                fh.write(blob)
        self.assertEqual(self.got("import"), {"ATTRIBUTION_KEY_TERM"})
        self.assertEqual(self.got("load"), {"ATTRIBUTION_KEY_TERM"})
        with self.assertRaises(dr.LoadRefused):
            dr.load_case(self.pack, "FIXTURE-001", "P-FIX-PLAIN")

    def test_whole_tokens_and_empty_terms(self):
        from textnorm import contains_folded, fold
        self.assertEqual(fold("images/fixture%27s-dermatosis.png"),
                         "images fixture s dermatosis png")
        self.assertTrue(contains_folded("a/FIXTURE_dermatosis.png",
                                        "fixture dermatosis"))
        self.assertFalse(contains_folded("prefixture dermatosis",
                                         "fixture dermatosis"))
        self.assertFalse(contains_folded("anything 123", "123"))
        # Known gap, recorded rather than solved.
        self.assertFalse(contains_folded("FixtureDermatosis.png",
                                         "fixture dermatosis"))


class LoadIsOfflineTest(FetchCase):
    def test_load_path_performs_no_fetch(self):
        self.build()
        self.run_fetch({URL_A: BLOB_A, URL_B: BLOB_B})

        def boom(*a, **k):
            raise AssertionError("network touched on the load path")

        with mock.patch.object(socket, "create_connection", boom), \
                mock.patch.object(socket.socket, "connect", boom), \
                mock.patch.object(urllib.request, "urlopen", boom), \
                mock.patch.object(fi, "default_opener", boom):
            loaded = dr.load_case(self.pack, "FIXTURE-001", "P-FIX-PLAIN")
        self.assertFalse(loaded.fixture)

    def test_loader_and_verifier_import_no_network_code(self):
        for name in ("derm_rehearsal.py", "verify_pack.py"):
            with open(os.path.join(TOOLS, name), encoding="utf-8") as fh:
                src = fh.read()
            for mod in ("urllib", "socket", "http.client", "fetch_images",
                        "requests"):
                with self.subTest(file=name, mod=mod):
                    self.assertNotIn(f"import {mod}", src)
                    self.assertNotIn(f"from {mod}", src)


class VendoringGuardTest(unittest.TestCase):
    def test_images_gitignore_ignores_fetched_bytes(self):
        with open(os.path.join(MODULE, "images", ".gitignore"),
                  encoding="utf-8") as fh:
            lines = [ln.strip() for ln in fh
                     if ln.strip() and not ln.startswith("#")]
        self.assertEqual(lines, ["*", "!.gitignore"])


if __name__ == "__main__":
    unittest.main()
