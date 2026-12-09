"""Module 16 — mutation proof (module 15 pattern): stub any one tool and
its tests go red. Each tool is replaced, in a scratch copy of tools/, by
a stub that exits 0 having done nothing; the tests that cover it must
then fail."""
import os, shutil, subprocess, sys, tempfile, unittest

from continuity_fixture import TOOLS, mechanics_dir

STUB = "import sys\nif __name__ == '__main__':\n    sys.exit(0)\n"
COVERS = {
    "gap_walk.py": "test_continuity_gap_walk.py",
    "pack.py": "test_continuity_pack.py",
    "runtime_manifest.py": "test_continuity_docs.py",
    "restore_doc.py": "test_continuity_docs.py",
}


class MutationProofTest(unittest.TestCase):
    def test_every_tool_is_covered(self):
        shipped = sorted(f for f in os.listdir(TOOLS) if f.endswith(".py"))
        self.assertEqual(shipped, sorted(COVERS))

    def test_stubbing_any_tool_turns_its_tests_red(self):
        mech = mechanics_dir()
        for tool, tests in sorted(COVERS.items()):
            with self.subTest(tool=tool), tempfile.TemporaryDirectory() as td:
                copy = os.path.join(td, "tools")
                shutil.copytree(TOOLS, copy, ignore=shutil.ignore_patterns("__pycache__"))
                with open(os.path.join(copy, tool), "w") as f:
                    f.write(STUB)
                env = dict(os.environ, CONTINUITY_MECHANICS=mech, PYTHONDONTWRITEBYTECODE="1")
                r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s",
                                    os.path.join(copy, "tests"), "-t", os.path.join(copy, "tests"),
                                    "-p", tests], capture_output=True, text=True, env=env, timeout=600)
                self.assertNotEqual(r.returncode, 0, f"stubbed {tool} but {tests} stayed green")
                self.assertRegex(r.stderr, r"FAILED \((failures|errors)=")


if __name__ == "__main__":
    unittest.main()
