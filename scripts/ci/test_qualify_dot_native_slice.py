"""Controls for the fail-closed Dot native qualification driver."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import qualify_dot_native_slice as runner


class DotNativeSliceRunnerTests(unittest.TestCase):
    def test_one_exact_success_passes_but_wrong_skipped_and_failed_do_not(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "fixture.py").write_text("""
import unittest
class Cases(unittest.TestCase):
    def test_pass(self):
        print("exact fixture did run")
    @unittest.skip("deliberate exclusion")
    def test_skip(self):
        raise RuntimeError()
    def test_fail(self):
        self.fail("deliberate failure")
    @unittest.expectedFailure
    def test_expected_failure(self):
        self.fail("must not count as equivalence evidence")
""", encoding="utf-8")
            with patch.object(runner, "ROOT", root):
                for name, outcome in (("pass", True), ("skip", False), ("fail", False),
                                      ("missing", False), ("expected_failure", False)):
                    with self.subTest(name=name):
                        case = f"fixture.Cases.test_{name}"
                        report = runner.execute(case, root, 5, {})
                        raw = (root / report["log"]["name"]).read_bytes()
                        self.assertEqual(report["passed"], outcome)
                        self.assertEqual(report["log"]["bytes"], len(raw))
                        self.assertEqual(report["log"]["sha256"], hashlib.sha256(raw).hexdigest())
                        if outcome:
                            self.assertIn(b"exact fixture did run", raw)
                        else:
                            self.assertNotEqual(report["exit_code"], 0)

    def test_bounded_worker_timeout_is_not_a_pass(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "fixture.py").write_text("""
import time
import unittest
class Cases(unittest.TestCase):
    def test_wait(self):
        time.sleep(5)
""", encoding="utf-8")
            with patch.object(runner, "ROOT", root):
                report = runner.execute("fixture.Cases.test_wait", root, 0.1, {})
                self.assertTrue(report["timed_out"])
                self.assertFalse(report["passed"])
                self.assertNotEqual(report["exit_code"], 0)
