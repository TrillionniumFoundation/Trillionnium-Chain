"""Run the pinned observation three times against only real Linux children."""
import argparse
from pathlib import Path
import tempfile
import unittest

from hia.platform.service_budget_wait4 import qualify

TOOLCHAIN = None
HIA_COMPILER = None


class ActualWait4(unittest.TestCase):
    def test_original_and_hia_observe_the_same_named_terminal_wait(self):
        if TOOLCHAIN is None or HIA_COMPILER is None:
            self.skipTest("Run this real Linux observer with the explicit pinned Hepta and compiler paths")
        with tempfile.TemporaryDirectory(prefix="trnm-real-wait4-") as td:
            reports = [qualify.qualify(TOOLCHAIN, HIA_COMPILER, Path(td) / f"run-{i}")
                       for i in range(3)]
        for report in reports:
            self.assertEqual(report["result"], "PASS_FINITE_DIAGNOSTIC_ONLY")
            self.assertTrue(report["same_terminal_receipt_to_both"])
            rows = report["children"]
            self.assertEqual({row["operation"]: row["kernel_wait_status"] for row in rows}, qualify.EXPECTED)
            self.assertTrue(all(row["actual_pending_observations"] >= 1 and
                                row["actual_terminal_observations"] == 1 and
                                row["post_retirement_errno"] == 10 for row in rows))
            for row in rows:
                self.assertEqual((row["hia_user_us"], row["hia_system_us"]),
                                 (row["original_user_us"], row["original_system_us"]))
            for claim in ("af_unix_or_cgroup_delegation_used", "service_budget_or_whole_node_qualified",
                          "paid_cpu_meter", "production"):
                self.assertIs(report[claim], False)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("toolchain", type=Path)
    p.add_argument("compiler", type=Path)
    a = p.parse_args()
    TOOLCHAIN = a.toolchain.resolve(strict=True)
    HIA_COMPILER = a.compiler.resolve(strict=True)
    unittest.main(argv=[__file__], verbosity=2)
