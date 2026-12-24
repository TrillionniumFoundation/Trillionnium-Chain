"""Compositional complete-main recovery for the fifth ordinary entry."""
from hashlib import sha256
from pathlib import Path
import unittest

from hia.tests.worker_error_truncate_main_original import (
    PREFIX, RETRY_MAIN_SHA256, RETAINED_MARKER, TEST_MODULE,
    recover_retry_worker_main,
)
from hia.tests.worker_retry_main_original import (
    MAIN, ORIGINAL_SHA256, recover_original_worker_main,
)

ROOT = Path(__file__).resolve().parents[2]


class WorkerDiagnosticMainOriginalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.active = (ROOT / MAIN).read_bytes()
        cls.retry = recover_retry_worker_main(cls.active)
        cls.original = recover_original_worker_main(cls.active)

    def test_both_complete_prior_source_hashes_are_preserved(self):
        self.assertEqual(sha256(self.retry).hexdigest(), RETRY_MAIN_SHA256)
        self.assertEqual(sha256(self.original).hexdigest(), ORIGINAL_SHA256)
        self.assertEqual(len(self.retry), 75515)
        self.assertEqual(len(self.original), 70819)
        self.assertNotIn(RETAINED_MARKER, self.retry)
        self.assertNotIn(TEST_MODULE, self.retry)

    def test_previous_sources_are_returned_verbatim(self):
        self.assertEqual(recover_retry_worker_main(self.retry), self.retry)
        self.assertEqual(recover_original_worker_main(self.retry), self.original)
        self.assertEqual(recover_original_worker_main(self.original), self.original)

    def test_selected_dispatch_region_is_exactly_bound(self):
        start = self.active.index(PREFIX)
        mutated = self.active[:start] + self.active[start:].replace(
            b"error_truncate::truncate_for_error", b"error_truncate::another_function", 1)
        self.assertNotEqual(mutated, self.active)
        with self.assertRaisesRegex(ValueError, "selection region differs|complete prior Worker main differs"):
            recover_original_worker_main(mutated)

    def test_original_body_cannot_be_substituted(self):
        start = self.active.index(RETAINED_MARKER)
        mutated = self.active[:start] + self.active[start:].replace(
            b"raw.chars().count()", b"raw.len()", 1)
        self.assertNotEqual(mutated, self.active)
        with self.assertRaisesRegex(ValueError, "diagnostic declarations differ|complete prior Worker main differs"):
            recover_original_worker_main(mutated)

    def test_each_active_diagnostic_caller_is_bound(self):
        for stream in (b"stdout", b"stderr"):
            marker = b"truncate_for_error(&" + stream + b", 512)"
            self.assertEqual(self.active.count(marker), 1)
            mutated = self.active.replace(marker, marker.replace(b"512", b"513"), 1)
            with self.assertRaisesRegex(ValueError, "diagnostic declarations differ|complete prior Worker main differs"):
                recover_original_worker_main(mutated)

    def test_unrelated_source_cannot_be_laundered_by_composition(self):
        for mutated in (self.active + b"\n", self.active.replace(b"use ", b"// altered\nuse ", 1)):
            with self.assertRaisesRegex(ValueError, "complete prior Worker main differs|selected import header differs"):
                recover_original_worker_main(mutated)

    def test_missing_and_duplicate_test_module_are_refused(self):
        self.assertEqual(self.active.count(TEST_MODULE), 1)
        for mutated in (self.active.replace(TEST_MODULE, b"", 1), self.active + TEST_MODULE):
            with self.assertRaisesRegex(ValueError, "test-module boundary differs|complete prior Worker main differs"):
                recover_original_worker_main(mutated)

    def test_duplicate_retained_declaration_is_refused(self):
        start = self.active.index(RETAINED_MARKER)
        end = self.active.index(b"\n}", start) + 2
        with self.assertRaisesRegex(ValueError, "diagnostic declarations differ|complete prior Worker main differs"):
            recover_original_worker_main(self.active + b"\n" + self.active[start:end])


if __name__ == "__main__":
    unittest.main()
