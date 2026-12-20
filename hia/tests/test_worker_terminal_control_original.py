"""Exact active proof-adapter identity and uncontaminated caller references."""
from pathlib import Path
import os
import tempfile
import unittest

from hia.tests.worker_terminal_control_original import (
    FUNCTIONS, ORIGINAL_PROOF_SHA256, PROOF, ROOT, TESTS, TEST_MODULE,
    declaration, digest, ordinary_file, original_functions,
    recover_original_proof_adapter, retained_caller_functions,
)


class WorkerTerminalOriginalControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.active = (ROOT / PROOF).read_bytes()
        cls.references = (ROOT / TESTS).read_bytes()
        cls.original = recover_original_proof_adapter(cls.active)

    def test_complete_prior_proof_and_three_actual_declarations_are_exact(self):
        self.assertEqual(digest(self.original), ORIGINAL_PROOF_SHA256)
        self.assertEqual(len(self.original), 64017)
        self.assertEqual(original_functions(self.active)[1], FUNCTIONS)
        self.assertEqual(set(retained_caller_functions(self.references)),
                         {"parse_response_with_standard_rules", "has_non_empty_auditable_value"})

    def test_prior_complete_source_is_returned_verbatim(self):
        self.assertEqual(recover_original_proof_adapter(self.original), self.original)
        self.assertEqual(original_functions(self.original)[0], "strip_terminal_control_sequences")

    def test_selected_dispatch_and_existing_verifier_bytes_cannot_change(self):
        changes = [
            self.active.replace(b"terminal_control::strip_terminal_control_sequences",
                                b"terminal_control::another_function", 1),
            self.active.replace(b"decisions::verify_model_output", b"decisions::other_verifier", 1),
            self.active + b"\n",
        ]
        for changed in changes:
            self.assertNotEqual(changed, self.active)
            with self.assertRaises(ValueError):
                recover_original_proof_adapter(changed)

    def test_original_cleaner_and_both_actual_callers_remain_bound(self):
        changes = [
            ("strip_terminal_control_sequences_original", b"ch.is_control()", b"ch.is_whitespace()"),
            ("parse_response_with_standard_rules", b"strip_terminal_control_sequences(stdout)",
             b"strip_terminal_control_sequences(\"\")"),
            ("has_non_empty_auditable_value", b".unwrap_or(false)", b".unwrap_or(true)"),
        ]
        for name, old, new in changes:
            raw = declaration(self.active, name)
            self.assertEqual(raw.count(old), 1)
            with self.assertRaises(ValueError):
                recover_original_proof_adapter(self.active.replace(raw, raw.replace(old, new, 1), 1))

    def test_missing_duplicate_module_and_duplicate_original_are_refused(self):
        original = declaration(self.active, "strip_terminal_control_sequences_original")
        for changed in (self.active.replace(TEST_MODULE, b"", 1),
                        self.active + TEST_MODULE, self.active + b"\n" + original):
            with self.assertRaises(ValueError):
                recover_original_proof_adapter(changed)

    def test_retained_caller_cannot_reach_the_selected_cleaner(self):
        for name in ("parse_response_with_standard_rules_original",
                     "has_non_empty_auditable_value_original"):
            raw = declaration(self.references, name)
            marker = b"strip_terminal_control_sequences_original"
            self.assertEqual(raw.count(marker), 1)
            changed = raw.replace(marker, b"strip_terminal_control_sequences", 1)
            with self.assertRaisesRegex(ValueError, "reaches the selected cleaner"):
                retained_caller_functions(self.references.replace(raw, changed, 1))

    def test_retained_caller_body_cannot_be_substituted(self):
        changed = self.references.replace(b'Err("invalid-json".to_string())',
                                          b'Err("another-error".to_string())', 1)
        self.assertNotEqual(changed, self.references)
        with self.assertRaisesRegex(ValueError, "caller body differs"):
            retained_caller_functions(changed)

    def test_linked_source_inputs_are_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            regular = root / "proof.rs"
            regular.write_bytes(self.active)
            self.assertEqual(ordinary_file(regular), self.active)
            symbolic = root / "symbolic.rs"
            symbolic.symlink_to(regular)
            with self.assertRaisesRegex(ValueError, "missing or aliased"):
                ordinary_file(symbolic)
            os.link(regular, root / "hard.rs")
            with self.assertRaisesRegex(ValueError, "missing or aliased"):
                ordinary_file(regular)


if __name__ == "__main__":
    unittest.main()
