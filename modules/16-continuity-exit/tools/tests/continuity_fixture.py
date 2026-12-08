"""Shared fixture for module 16's tests (not a test file itself).

Builds a scratch installation — a memory store (git repo), an identity
tree and an environment tree — plus an inventory, and runs the tools
in-process so tests can patch them. Fake secrets are assembled at
runtime so no file in the kit carries a literal any scanner would flag.
"""
import contextlib, io, json, os, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

TESTS = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(TESTS)
sys.path.insert(0, TOOLS)

FAKE_GH = "gh" + "p_" + "Q7" * 18                      # github_token shape
FAKE_GH2 = "gh" + "p_" + "R8" * 18
FAKE_AWS = "AK" + "IA" + "Z3" * 8                      # aws_access_key_id shape
FAKE_DOTENV = "API_" + "KEY=" + "a1b2" * 8

GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
           "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def mechanics_dir():
    """Module 15's tools directory: env override, kit layout, or installed side by side."""
    env = os.environ.get("CONTINUITY_MECHANICS")
    cands = ([env] if env else []) + [
        os.path.join(TOOLS, "..", "..", "15-mechanics", "tools"),
        os.path.join(TOOLS, "..", "mechanics")]
    for c in cands:
        if os.path.isfile(os.path.join(c, "upload_guard.py")):
            return os.path.abspath(c)
    raise unittest.SkipTest("module 15 upload_guard.py not found (set CONTINUITY_MECHANICS)")


def call(mod, argv):
    """Run mod.main(argv) in-process; return (exit code, stdout, parsed JSON or None)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = mod.main(list(argv))
    out = buf.getvalue()
    try:
        data = json.loads(out)
    except ValueError:
        data = None
    return code, out, data


class Fixture(unittest.TestCase):
    """A scratch installation per test."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.d = os.path.realpath(self.td.name)
        p = mock.patch.dict(os.environ, GIT_ENV)
        p.start()
        self.addCleanup(p.stop)
        self.mem = os.path.join(self.d, "memory")
        self.idn = os.path.join(self.d, "identity")
        self.env = os.path.join(self.d, "environment")
        self.dest = os.path.join(self.d, "backups")
        self.inv = os.path.join(self.d, "backup-inventory.txt")
        self.health = os.path.join(self.d, "health.json")
        os.makedirs(self.dest)          # a destination must exist (pack fails loud otherwise)
        self.write(self.idn, "SOUL.md", "# Persona\nwarm, direct\n")
        self.write(self.idn, "USER.md", "Prefers mornings.\n")
        self.write(self.env, "app/config.toml", "[app]\nport = 8080\n")
        self.write(self.env, "app/node_modules/dep/index.js", "module.exports = 1\n")
        self.write(self.env, "app/.env", FAKE_DOTENV + "\n")
        self.write(self.env, "scripts/run.sh", "#!/bin/sh\necho run\n")
        os.makedirs(self.mem)
        self.git("init", "-q")
        self.write(self.mem, "MEMORY.md", "- fact one\n")
        self.write(self.mem, "notes/2026-12-01.md", "a dated note\n")
        self.commit("first")
        self.headers = [f"root memory {self.mem}", f"root identity {self.idn}",
                        f"root environment {self.env}", f"dest {self.dest}", "rotate 7"]
        self.entries = [
            ("identity", "SOUL.md", "include", "persona"),
            ("identity", "USER.md", "include", "user profile"),
            ("environment", "app", "include", ""),
            ("environment", "app/node_modules", "derived", "npm ci in app/"),
            ("environment", "scripts", "include", ""),
        ]

    # helpers
    def write(self, root, rel, text, mode="w"):
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, mode) as f:
            f.write(text)
        return p

    def git(self, *args):
        return subprocess.run(["git", "-C", self.mem, *args], check=True, capture_output=True)

    def commit(self, msg):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", msg)

    def write_inventory(self, extra_headers=(), extra_entries=()):
        lines = list(self.headers) + list(extra_headers)
        lines += ["\t".join(e) for e in list(self.entries) + list(extra_entries)]
        with open(self.inv, "w") as f:
            f.write("# test inventory\n" + "\n".join(lines) + "\n")
        return self.inv

    def pack(self, date, *extra, write=True):
        import pack
        if write:
            self.write_inventory()
        return call(pack, [self.inv, "--date", date, "--mechanics", mechanics_dir(),
                           "--health", self.health, *extra])

    def snapshot(self, root):
        """{relpath: bytes} for every file under root (dotfiles included)."""
        out = {}
        for dp, dn, fn in os.walk(root):
            for f in fn:
                p = os.path.join(dp, f)
                with open(p, "rb") as fh:
                    out[os.path.relpath(p, root)] = fh.read()
        return out

    def assert_no_value(self, text, *values):
        for v in values:
            self.assertNotIn(v, text)
            self.assertNotIn(v[:12], text)
