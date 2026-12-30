"""Compiler imports are deferred until actual HIA source generation."""
import os
import subprocess
import sys
import unittest
from unittest.mock import patch

from hia.platform.pq_tuf import contract

class PqTufImportControls(unittest.TestCase):
    def test_discovery_does_not_require_or_import_the_compiler(self):
        environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        environment.pop("HIA_TOOLCHAIN_ROOT", None)
        script = """import importlib.abc, sys, unittest
class RejectCompiler(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "hepta" or fullname.startswith("hepta."):
            raise AssertionError("test discovery imported the compiler")
sys.meta_path.insert(0, RejectCompiler())
import hia.platform.pq_tuf.build
suite = unittest.TestLoader().loadTestsFromName(
    "hia.tests.test_pq_tuf.PqTufMessageTests")
assert suite.countTestCases() == 5
assert not any(name == "hepta" or name.startswith("hepta.") for name in sys.modules)
"""
        result = subprocess.run([sys.executable, "-B", "-c", script],
                                cwd=contract.ROOT, env=environment,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_actual_generation_still_requires_the_compiler_environment(self):
        from hia.platform.pq_tuf.authoring.generate import generate
        environment = dict(os.environ)
        environment.pop("HIA_TOOLCHAIN_ROOT", None)
        with patch.dict(os.environ, environment, clear=True):
            with self.assertRaisesRegex(KeyError, "HIA_TOOLCHAIN_ROOT"):
                generate()


if __name__ == "__main__":
    unittest.main()
