"""Negative controls for exact clock/main recovery before the older projections."""
from hashlib import sha256
import os
from pathlib import Path
import tempfile
import unittest

from hia.tests.worker_clock_main_original import (
    NOW_MS_SHA256, PREVIOUS_MAIN_SHA256, PREFIX, RETAINED_MARKER, SELECTED_HEADER,
    TEST_MODULE, declaration, recover_previous_worker_main,
)
from hia.tests.worker_retry_main_original import (
    MAIN, ORIGINAL_SHA256, read_original_main, recover_original_worker_main,
)
from hia.tests.worker_numeric_config_main_original import recover_clock_worker_main

ROOT = Path(__file__).resolve().parents[2]


class WorkerClockMainOriginalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The later numeric layer must first recover the exact eighth main.
        # All clock-layer mutations, assertions, and historical pins stay below.
        cls.active = recover_clock_worker_main((ROOT / MAIN).read_bytes())
        cls.previous = recover_previous_worker_main(cls.active)
        cls.original = recover_original_worker_main(cls.active)

    def test_complete_previous_and_original_pins_remain_unchanged(self):
        self.assertEqual((len(self.previous), sha256(self.previous).hexdigest()),
                         (76007, PREVIOUS_MAIN_SHA256))
        self.assertEqual((len(self.original), sha256(self.original).hexdigest()),
                         (70819, ORIGINAL_SHA256))
        self.assertEqual(sha256(declaration(self.original, "now_ms")).hexdigest(), NOW_MS_SHA256)
        self.assertNotIn(RETAINED_MARKER, self.previous)
        self.assertNotIn(TEST_MODULE, self.previous)

    def test_prior_main_and_historical_main_return_verbatim_at_their_layers(self):
        self.assertEqual(recover_previous_worker_main(self.previous), self.previous)
        self.assertEqual(recover_original_worker_main(self.previous), self.original)
        self.assertEqual(recover_original_worker_main(self.original), self.original)

    def test_selected_call_and_profile_order_are_exact(self):
        for before, after in ((b"boundary::clock::now_ms()", b"boundary::clock::other()"),
                              (b"#[cfg(worker_decisions_hia)]", b"#[cfg(test)]")):
            start = self.active.index(PREFIX)
            changed = self.active[:start] + self.active[start:].replace(before, after, 1)
            self.assertNotEqual(changed, self.active)
            with self.assertRaisesRegex(ValueError, "selection region differs"):
                recover_original_worker_main(changed)

    def test_retained_clock_is_the_exact_original_body(self):
        start = self.active.index(RETAINED_MARKER)
        for before, after in ((b".unwrap_or(0)", b".unwrap_or(1)"),
                              (b".as_millis()", b".as_micros()"),
                              (b"SystemTime::now()", b"now_ms()")):
            changed = self.active[:start] + self.active[start:].replace(before, after, 1)
            self.assertNotEqual(changed, self.active)
            with self.assertRaisesRegex(ValueError, "clock declaration differs"):
                recover_original_worker_main(changed)

    def test_selected_import_header_is_not_normalized_or_discarded(self):
        self.assertTrue(self.active.startswith(SELECTED_HEADER))
        for changed in (b"// added\n" + self.active,
                        self.active.replace(b"use std::time", b"use other::time", 1)):
            with self.assertRaisesRegex(ValueError, "selected import header differs"):
                recover_original_worker_main(changed)

    def test_test_module_cannot_be_missing_or_duplicated(self):
        self.assertEqual(self.active.count(TEST_MODULE), 1)
        for changed in (self.active.replace(TEST_MODULE, b"", 1), self.active + TEST_MODULE):
            with self.assertRaisesRegex(ValueError, "test-module boundary differs"):
                recover_original_worker_main(changed)

    def test_tail_and_other_callers_remain_in_the_complete_source_pin(self):
        for changed in (self.active + b"\n", self.active + b"// trailing\n",
                        self.active.replace(b"ts_unix_ms: now_ms()", b"ts_unix_ms: 0", 1)):
            self.assertNotEqual(changed, self.active)
            with self.assertRaisesRegex(ValueError, "complete prior Worker main differs"):
                recover_original_worker_main(changed)

    def test_retained_declaration_cannot_be_duplicated(self):
        original = declaration(self.active, "now_ms_original")
        with self.assertRaisesRegex(ValueError, "clock declaration is absent or duplicated"):
            recover_original_worker_main(self.active + original)

    def test_older_retry_and_diagnostic_changes_are_not_laundered(self):
        for before, after in ((b"saturating_mul", b"wrapping_mul"),
                              (b"truncate_for_error(&stderr, 512)", b"truncate_for_error(&stderr, 513)")):
            changed = self.active.replace(before, after, 1)
            self.assertNotEqual(changed, self.active)
            with self.assertRaisesRegex(ValueError, "complete prior Worker main differs"):
                recover_original_worker_main(changed)

    def test_main_symlink_and_hardlink_aliases_are_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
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
