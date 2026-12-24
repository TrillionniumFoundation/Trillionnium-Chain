"""Required live exact-child measurement, never a whole-service receipt."""
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from hia.platform.service_budget_wait4 import qualify, test_observe


class ServiceBudgetWait4Tests(unittest.TestCase):
    def test_genuine_kernel_wait4_preserves_original_child_measurement(self):
        self.assertEqual(os.environ.get("HIA_NATIVE_COMPILER_SHA256"), qualify.COMPILER_SHA)
        toolchain = Path(os.environ["HIA_TOOLCHAIN_ROOT"]).resolve(strict=True)
        compiler = Path(os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
        original = test_observe.ActualWait4(
            "test_original_and_hia_observe_the_same_named_terminal_wait")
        # Only supply real pinned paths; all subprocess results are unmodified.
        with patch.object(test_observe, "TOOLCHAIN", toolchain), patch.object(
                test_observe, "HIA_COMPILER", compiler):
            original.test_original_and_hia_observe_the_same_named_terminal_wait()
