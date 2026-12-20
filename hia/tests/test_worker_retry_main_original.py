"""Exact whole-main controls, including refusal by the later diagnostic inverse.

The same eight source mutations remain required. A later whole-file inverse may
reject them before the retry-specific diagnostics, without changing any pin.
"""
from hashlib import sha256
from pathlib import Path
import os
import tempfile
import unittest

from hia.tests.worker_retry_main_original import (
    MAIN, ORIGINAL_SHA256, REGIONS, TEST_MODULE, recover_original_worker_main,
    read_original_main,
)

ROOT = Path(__file__).resolve().parents[2]


class WorkerRetryMainOriginalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.active = (ROOT / MAIN).read_bytes()
        cls.original = recover_original_worker_main(cls.active)

    def test_recovery_matches_the_unchanged_complete_historical_pin(self):
        self.assertEqual(sha256(self.original).hexdigest(), ORIGINAL_SHA256)
        self.assertEqual(len(self.original), 70819)
        self.assertNotIn(b"fn backoff_delay_ms_original(", self.original)
        self.assertNotIn(TEST_MODULE, self.original)

    def test_historical_main_is_returned_verbatim(self):
        self.assertEqual(recover_original_worker_main(self.original), self.original)

    def test_each_selected_region_is_exactly_bound(self):
        for name, (prefix, _, _) in REGIONS.items():
            with self.subTest(name=name):
                at = self.active.index(prefix) + len(prefix)
                altered = self.active[:at] + b"\t" + self.active[at:]
                with self.assertRaisesRegex(ValueError, "selection region differs|complete prior Worker main differs"):
                    recover_original_worker_main(altered)

    def test_retained_original_cannot_reach_the_selected_wrapper(self):
        before = b"    backoff_delay_ms_original(base_ms, attempt)\n}"
        # The original exp helper contains this call; target its declaration
        # explicitly so the active default dispatch is not the mutation site.
        prefix = b"fn exp_backoff_delay_ms_original("
        start = self.active.index(prefix)
        end = self.active.index(b"\n}", start) + 2
        function = self.active[start:end]
        self.assertIn(before, function)
        altered = function.replace(before, b"    backoff_delay_ms(base_ms, attempt)\n}", 1)
        with self.assertRaisesRegex(ValueError, "Retained Worker retry declarations differ|complete prior Worker main differs"):
            recover_original_worker_main(self.active[:start] + altered + self.active[end:])

    def test_other_main_bytes_cannot_change(self):
        for altered in (self.active + b"\n", self.active.replace(b"use ", b"// changed\nuse ", 1)):
            with self.assertRaisesRegex(ValueError, "complete (?:original|prior) Worker main differs|selected import header differs"):
                recover_original_worker_main(altered)

    def test_missing_or_duplicate_new_test_module_is_refused(self):
        self.assertEqual(self.active.count(TEST_MODULE), 1)
        for altered in (self.active.replace(TEST_MODULE, b"", 1), self.active + TEST_MODULE):
            with self.assertRaisesRegex(ValueError, "test-module boundary differs|complete prior Worker main differs"):
                recover_original_worker_main(altered)

    def test_changed_original_arithmetic_is_refused(self):
        altered = self.active.replace(b"saturating_mul", b"wrapping_mul", 1)
        self.assertNotEqual(altered, self.active)
        with self.assertRaisesRegex(ValueError, "Retained Worker retry declarations differ|complete prior Worker main differs"):
            recover_original_worker_main(altered)

    def test_linked_original_inputs_are_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            regular = root / "main.rs"
            regular.write_bytes(self.active)
            self.assertEqual(read_original_main(regular), self.original)
            symbolic = root / "symbolic.rs"
            symbolic.symlink_to(regular)
            with self.assertRaisesRegex(ValueError, "missing or aliased"):
                read_original_main(symbolic)
            hard = root / "hard.rs"
            os.link(regular, hard)
            with self.assertRaisesRegex(ValueError, "missing or aliased"):
                read_original_main(hard)


if __name__ == "__main__":
    unittest.main()
