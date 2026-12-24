"""Negative controls for the exact whole-module Ack original recovery."""
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest

from hia.tests import worker_ack_flush_original as reference


class AckOriginalRecovery(unittest.TestCase):
    def setUp(self):
        self.active = (reference.ROOT / reference.FLUSH).read_bytes()
        self.original = reference.read_original_ack()

    def test_complete_original_file_and_all_closures_are_retained(self):
        self.assertEqual(sha256(self.original).hexdigest(), reference.ORIGINAL_SHA256)
        self.assertEqual(reference.recover_original_ack(self.original), self.original)
        self.assertEqual(reference.recover_original_ack(self.active), self.original)
        self.assertEqual(sha256(reference.original_value_core(self.active)).hexdigest(),
                         reference.VALUE_CORE_SHA256)
        for marker in reference.FUNCTIONS:
            reference.original_function(self.original, marker)

    def test_original_decision_mutation_refuses(self):
        changed = self.active.replace(b"if commit_idempotent_ok\n", b"if !commit_idempotent_ok\n", 1)
        self.assertNotEqual(changed, self.active)
        with self.assertRaises(ValueError):
            reference.recover_original_ack(changed)

    def test_actual_process_caller_mutation_refuses(self):
        changed = self.active.replace(b"classify_flush_ack(&commit_res, &reveal_res, ack_log, rec.task_id)?",
                                      b"classify_flush_ack(&reveal_res, &commit_res, ack_log, rec.task_id)?", 1)
        self.assertNotEqual(changed, self.active)
        with self.assertRaises(ValueError):
            reference.recover_original_ack(changed)

    def test_original_test_mutation_refuses(self):
        changed = self.active.replace(b"fn classify_flush_ack_prefers_rejection_on_terminal_commit()",
                                      b"fn changed_retained_test()", 1)
        self.assertNotEqual(changed, self.active)
        with self.assertRaises(ValueError):
            reference.recover_original_ack(changed)

    def test_each_selected_block_mutation_refuses(self):
        for start, _, _ in reference.BLOCKS:
            with self.subTest(marker=start):
                changed = self.active.replace(start, start + b"// extra\n", 1)
                with self.assertRaises(ValueError):
                    reference.recover_original_ack(changed)

    def test_missing_or_duplicate_marker_refuses(self):
        for start, _, _ in reference.BLOCKS:
            for changed in (self.active.replace(start, b"", 1), start + self.active):
                with self.assertRaises(ValueError):
                    reference.recover_original_ack(changed)

    def test_original_rename_or_extra_tail_refuses(self):
        for changed in (self.active.replace(reference.RETAINED_DECLARATION,
                                             reference.CFG + b"fn another_original(", 1),
                        self.active + b"\n// unreviewed tail\n"):
            with self.assertRaises(ValueError):
                reference.recover_original_ack(changed)

    def test_linked_source_refuses(self):
        with tempfile.TemporaryDirectory() as directory:
            actual = Path(directory) / "actual.rs"
            actual.write_bytes(self.active)
            linked = Path(directory) / "linked.rs"
            linked.symlink_to(actual)
            with self.assertRaises(ValueError):
                reference.read_original_ack(linked)

    def test_frozen_publication_projection_keeps_independent_whole_file_pin(self):
        observed = reference.recover_publication_original(self.active)
        self.assertEqual(sha256(observed).hexdigest(), reference.PUBLICATION_ORIGINAL_SHA256)
        self.assertNotEqual(observed, self.original)
        reference.original_function(observed, reference.ORIGINAL_DECLARATION)
        self.assertEqual(reference.recover_publication_original(observed), observed)
        with self.assertRaises(ValueError):
            reference.recover_original_ack(observed)

    def test_publication_projection_refuses_modified_old_or_active_source(self):
        original = reference.recover_publication_original(self.active)
        for raw in (original + b"\n", self.active + b"\n",
                    original.replace(b"if commit_idempotent_ok\n", b"if !commit_idempotent_ok\n", 1)):
            with self.assertRaises(ValueError):
                reference.recover_publication_original(raw)


if __name__ == "__main__":
    unittest.main()
