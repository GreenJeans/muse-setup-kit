#!/usr/bin/env python3
"""fetch_images.py — import-time image fetch for a content pack.

The only network step in this module, and it runs at import only.
Sessions stay offline: the session loader (derm_rehearsal.load_case)
never imports this file and never fetches anything.
verify_pack.py stays offline and report-only. This tool fetches the
images, then hands the result back to verify_pack.

Order, failing closed at every step:

  1. Pre-flight, manifest only, before any HTTP:
     verify_pack.verify_manifest in import mode (schema, status,
     fixture refusal, license, attribution, ATTRIBUTION_KEY_TERM,
     sign-off hashes), plus: every image path starts with images/
     (IMAGE_PATH_PREFIX), no two images share a path
     (DUPLICATE_PATH), no path component is a symlink
     (SYMLINK_REFUSED), and every URL this run would fetch is https
     with a host, checked with urlsplit (URL_NOT_HTTPS).
  2. Fetch: each image whose file is missing or hashes wrong is
     downloaded through the opener, from its source_url, or with
     --mirror BASE from BASE/<sha256> (a hash-keyed mirror; a miss
     is MIRROR_MISS, never a fallback to source_url). A response
     whose final URL is not https is REDIRECT_NOT_HTTPS. Bytes land
     in a temporary file in the target's own directory and are
     sha256-checked there.
  3. Commit: only when every image is staged and verified are the
     temporary files renamed into place (a wrong-hash existing file
     is replaced the same way). Any failure deletes every staged
     file and refuses the whole import; nothing is substituted.
  4. verify_pack in import mode over the finished pack. Only when
     it is clean are images/CREDITS (one line per image whose
     license requires attribution) and images/IMPORT-REPORT.json
     written. A run that starts deletes both first, so a failed
     re-import never leaves an old "good" marker.

SCIN images: the image bytes only. Nothing else is fetched, and the
response's headers and metadata are not kept.

The opener is injected: opener(url) returns a response with read(n)
and geturl(). Tests pass fakes; the default opener speaks https only,
ignores proxy environment variables, and refuses a redirect to
anything but https. The mirror is set by flag only, never by
environment.

Usage:
    python3 fetch_images.py PACK_DIR [--mirror https://BASE]
                            [--allowlist FILE]

Exit code: 0 = imported, 1 = refused (findings printed), 2 = bad usage.
"""
import argparse
import datetime
import hashlib
import json
import os
import posixpath
import ssl
import sys
import tempfile
import urllib.error
import urllib.request
from urllib.parse import urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verify_pack as vp  # noqa: E402

IMAGES_PREFIX = "images/"
CREDITS = "CREDITS"
REPORT = "IMPORT-REPORT.json"
STAGE_PREFIX = ".fetch-"
TIMEOUT = 60
MAX_BYTES = 64 * 1024 * 1024
CHUNK = 1 << 16
Finding = vp.Finding


class Refused(Exception):
    def __init__(self, findings):
        super().__init__(f"{len(findings)} finding(s)")
        self.findings = findings


def https_ok(url):
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    return parts.scheme == "https" and bool(parts.hostname)


class HttpsOnlyRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not https_ok(newurl):
            raise urllib.error.URLError(
                f"redirect to a non-https URL refused: {newurl}")
        return super().redirect_request(req, fp, code, msg, headers,
                                        newurl)


def default_opener(url):
    """https only: no plain-http handler, no proxies from the
    environment, https-only redirects."""
    od = urllib.request.OpenerDirector()
    for h in (urllib.request.ProxyHandler({}),
              urllib.request.HTTPSHandler(
                  context=ssl.create_default_context()),
              HttpsOnlyRedirect(),
              urllib.request.HTTPDefaultErrorHandler(),
              urllib.request.HTTPErrorProcessor()):
        od.add_handler(h)
    return od.open(url, timeout=TIMEOUT)


def fetch_url(im, mirror):
    if mirror:
        return mirror.rstrip("/") + "/" + im["sha256"]
    return im["source_url"].strip()


def _symlink_in(pack_dir, rel):
    cur = pack_dir
    for part in rel.split("/"):
        cur = os.path.join(cur, part)
        if os.path.islink(cur):
            return True
    return False


def preflight(pack_dir, mirror=None, allowlist_path=vp.DEFAULT_ALLOWLIST):
    """Manifest-only checks. Returns (findings, pack). No HTTP."""
    out = []
    if mirror is not None and not https_ok(mirror):
        out.append(Finding("URL_NOT_HTTPS", "--mirror", mirror))
    out += vp.verify_manifest(pack_dir, "import",
                              allowlist_path=allowlist_path)
    try:
        with open(os.path.join(pack_dir, "manifest.json"),
                  encoding="utf-8") as fh:
            pack = json.load(fh)
        images = pack["images"]
        assert isinstance(images, list)
        assert all(isinstance(i, dict) and isinstance(i.get("path"), str)
                   and isinstance(i.get("image_id"), str)
                   for i in images)
    except (OSError, ValueError, KeyError, TypeError, AssertionError):
        # verify_manifest has already named the defect.
        return out or [Finding("MANIFEST_UNREADABLE", pack_dir, "")], None
    seen = {}
    reserved = {IMAGES_PREFIX + CREDITS, IMAGES_PREFIX + REPORT}
    for im in images:
        w, rel = f"image {im['image_id']}", im["path"]
        rel_n = posixpath.normpath(rel)
        if not rel_n.startswith(IMAGES_PREFIX) \
                or ".." in rel.split("/") or "\\" in rel:
            out.append(Finding("IMAGE_PATH_PREFIX", w,
                               f"{rel!r} is not under {IMAGES_PREFIX}"))
            continue
        if rel_n in reserved:
            out.append(Finding("RESERVED_PATH", w,
                               f"{rel!r} collides with an import marker"))
            continue
        if rel_n in seen:
            out.append(Finding("DUPLICATE_PATH", w,
                               f"{rel!r} also used by image {seen[rel_n]}"))
        seen.setdefault(rel_n, im["image_id"])
        if _symlink_in(pack_dir, rel):
            out.append(Finding("SYMLINK_REFUSED", w, rel))
        if mirror is None and not https_ok(
                str(im.get("source_url", "")).strip()):
            out.append(Finding("URL_NOT_HTTPS", w,
                               f"source_url {im.get('source_url')!r}"))
    return out, pack


def _stage(opener, url, target, want_sha, where, mirror):
    """Download url to a temp file beside target and check its hash.
    Returns the temp path; raises Refused (the temp is removed)."""
    fd, tmp = tempfile.mkstemp(prefix=STAGE_PREFIX,
                               dir=os.path.dirname(target))
    try:
        h, n = hashlib.sha256(), 0
        with os.fdopen(fd, "wb") as fh:
            try:
                resp = opener(url)
            except Exception as exc:  # noqa: BLE001 — any failure refuses
                code = "MIRROR_MISS" if mirror else "FETCH_UNREACHABLE"
                raise Refused([Finding(code, where, f"{url}: {exc}")])
            try:
                final = resp.geturl()
                if not https_ok(final):
                    raise Refused([Finding("REDIRECT_NOT_HTTPS", where,
                                           f"{url} ended at {final}")])
                while True:
                    try:
                        buf = resp.read(CHUNK)
                    except Exception as exc:  # noqa: BLE001
                        raise Refused([Finding("FETCH_UNREACHABLE", where,
                                               f"{url}: {exc}")])
                    if not buf:
                        break
                    n += len(buf)
                    if n > MAX_BYTES:
                        raise Refused([Finding("FETCH_TOO_LARGE", where,
                                               f"{url} over {MAX_BYTES}")])
                    h.update(buf)
                    fh.write(buf)
            finally:
                close = getattr(resp, "close", None)
                if close:
                    close()
            fh.flush()
            os.fsync(fh.fileno())
        got = h.hexdigest()
        if got != want_sha:
            raise Refused([Finding("FETCH_SHA_MISMATCH", where,
                                   f"{url} hashes {got[:12]}…, manifest "
                                   f"says {want_sha[:12]}…")])
        return tmp
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def _write_atomic(path, text):
    fd, tmp = tempfile.mkstemp(prefix=STAGE_PREFIX,
                               dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def credits_text(pack):
    lines = [f"# Image credits for {pack['pack_id']} "
             f"{pack['pack_version']}",
             "# Written by fetch_images.py after a clean import."]
    for im in pack["images"]:
        if im["license"] in vp.ATTRIBUTION_LICENSES:
            lines.append(f"{im['path']}: {im['attribution'].strip()} "
                         f"[{im['license']}] {im['source_url'].strip()}")
    return "\n".join(lines) + "\n"


def fetch_images(pack_dir, opener=default_opener, mirror=None,
                 allowlist_path=vp.DEFAULT_ALLOWLIST, now=None):
    """Import a pack's images. Returns the report dict; raises
    Refused with findings on any failure."""
    findings, pack = preflight(pack_dir, mirror, allowlist_path)
    if findings:
        raise Refused(findings)
    img_dir = os.path.join(pack_dir, "images")
    for marker in (CREDITS, REPORT):
        p = os.path.join(img_dir, marker)
        if os.path.lexists(p):
            os.unlink(p)
    staged, rows = [], []
    try:
        for im in pack["images"]:
            target = os.path.join(pack_dir, im["path"])
            where = f"image {im['image_id']}"
            row = {"image_id": im["image_id"], "path": im["path"],
                   "sha256": im["sha256"]}
            if os.path.isfile(target) and \
                    vp.file_sha256(target) == im["sha256"]:
                rows.append(dict(row, action="kept"))
                continue
            os.makedirs(os.path.dirname(target), exist_ok=True)
            if _symlink_in(pack_dir, im["path"]):
                raise Refused([Finding("SYMLINK_REFUSED", where,
                                       im["path"])])
            url = fetch_url(im, mirror)
            tmp = _stage(opener, url, target, im["sha256"], where, mirror)
            staged.append((tmp, target))
            rows.append(dict(row, fetched_from=url,
                             action="replaced" if os.path.exists(target)
                             else "fetched"))
    except BaseException:
        for tmp, _ in staged:
            if os.path.exists(tmp):
                os.unlink(tmp)
        raise
    for tmp, target in staged:
        os.replace(tmp, target)
    final = vp.verify_pack(pack_dir, "import", allowlist_path=allowlist_path)
    if final:
        raise Refused(final)
    os.makedirs(img_dir, exist_ok=True)
    stamp = (now or datetime.datetime.now(datetime.timezone.utc))
    report = {"pack_id": pack["pack_id"],
              "pack_version": pack["pack_version"],
              "imported_at": stamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
              "source": "mirror" if mirror else "source_url",
              "mirror": mirror,
              "verify_pack": "import PASS",
              "images": rows}
    _write_atomic(os.path.join(img_dir, CREDITS), credits_text(pack))
    _write_atomic(os.path.join(img_dir, REPORT),
                  json.dumps(report, indent=1) + "\n")
    return report


def main(argv, opener=default_opener):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pack_dir")
    ap.add_argument("--mirror", metavar="https://BASE",
                    help="fetch each image from BASE/<sha256> instead "
                         "of its source_url; a miss refuses")
    ap.add_argument("--allowlist", default=vp.DEFAULT_ALLOWLIST)
    args = ap.parse_args(argv)
    try:
        report = fetch_images(args.pack_dir, opener, args.mirror,
                              args.allowlist)
    except Refused as exc:
        for f in exc.findings:
            print(f"- [refused] {f.code} {f.where}: {f.detail}")
        print(f"fetch_images: REFUSED findings={len(exc.findings)}")
        return 1
    counts = {}
    for r in report["images"]:
        counts[r["action"]] = counts.get(r["action"], 0) + 1
    summary = " ".join(f"{k}={v}" for k, v in sorted(counts.items()))
    print(f"fetch_images: IMPORTED images={len(report['images'])} "
          f"{summary}".rstrip())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
