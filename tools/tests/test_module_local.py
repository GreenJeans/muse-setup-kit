"""Module-local tests ride the kit's own test run.

A module that ships tests keeps them beside its tools, in
modules/<folder>/tools/tests/, so they travel with the module on
install. This loader folds every such directory into
`python3 -m unittest discover -s tools/tests`, so a module's tests
gate the kit the same way the tooling tests do. Module-local test
files carry a module prefix (test_<module>_*.py) so names stay
unique across modules.
"""
import glob
import os
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))


def module_test_dirs():
    return sorted(d for d in glob.glob(
        os.path.join(REPO, "modules", "*", "tools", "tests"))
        if os.path.isdir(d))


def load_tests(loader, tests, pattern):
    for d in module_test_dirs():
        tests.addTests(unittest.TestLoader().discover(
            start_dir=d, pattern="test*.py", top_level_dir=d))
    return tests


class ModuleLocalWiringTest(unittest.TestCase):
    def test_mechanics_tests_are_wired(self):
        dirs = [os.path.relpath(d, REPO) for d in module_test_dirs()]
        self.assertIn(os.path.join("modules", "15-mechanics", "tools",
                                   "tests"), dirs)
        found = loader_count(os.path.join(
            REPO, "modules", "15-mechanics", "tools", "tests"))
        self.assertGreaterEqual(found, 5)


def loader_count(d):
    return unittest.TestLoader().discover(
        start_dir=d, pattern="test*.py", top_level_dir=d
    ).countTestCases()
