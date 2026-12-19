#!/usr/bin/env python3
"""Replay the original full Node log without relabelling its failed driver."""
from __future__ import annotations

import json
import unittest

import run_generation_current_consumers_v41 as runner


class ActualNodeObservation(unittest.TestCase):
    fixture = runner.ROOT / "scripts/ci/fixtures/generation-current-consumers-v41"

    def setUp(self):
        self.raw = (self.fixture / "ai395-a40-node-execute.stdout.raw").read_bytes()
        self.names = runner.shared.registered_tests(
            (self.fixture / "ai395-a40-node-registry.stdout.raw").read_bytes())
        self.ignored = runner.shared.registered_tests(
            (self.fixture / "ai395-a40-node-ignored-registry.stdout.raw").read_bytes())

    def test_exact_original_bytes_and_failure_provenance_are_preserved(self):
        provenance = json.loads((self.fixture / "provenance.json").read_bytes())
        for name, identity in provenance["files"].items():
            self.assertEqual(runner.ordinary(self.fixture / name), identity)
        self.assertEqual(provenance["source_commit"], "a40aa2cd14292eae8c47154a53d81cb5b54d7a63")
        self.assertEqual(provenance["original_driver_status"], "FAIL")
        self.assertFalse(provenance["new_parser_control_relabels_original_driver_result"])
        self.assertFalse(provenance["v41_native_execution_claimed"])
        original = json.loads((self.fixture / "ai395-a40-node-result-original.json").read_bytes())
        self.assertEqual(original["status"], "ACTUAL_ORIGINAL_PROFILE_DEFAULT_NODE_LIBRARY_PASS")
        self.assertIs(original["old_v40_driver_qualified"], False)
        self.assertIn("disappeared", original["original_node_reader_error"])

    def test_all_named_original_profile_node_results_are_read(self):
        observation = runner.complete_execution(self.raw, self.names, self.ignored)
        self.assertEqual({key: observation[key] for key in
            ("registered", "passed", "failed", "ignored", "filtered")},
            {"registered": 1577, "passed": 1534, "failed": 0, "ignored": 43, "filtered": 0})
        self.assertEqual(observation["tests"], sorted(set(self.names) - set(self.ignored)))
        self.assertFalse(observation["ignored_tests_qualified"])
        with self.assertRaisesRegex(ValueError, "disappeared"):
            runner.dispatch.complete_execution(self.raw, self.names, self.ignored)

    def test_original_counts_cannot_hide_a_missing_or_renamed_test(self):
        name = next(name for name in self.names if name not in self.ignored
                    and (b"test " + name.encode() + b" ... ok\n") in self.raw)
        row = b"test " + name.encode() + b" ... ok\n"
        for altered in (self.raw.replace(row, b"", 1),
                        self.raw.replace(row, b"test synthetic::replacement ... ok\n", 1)):
            with self.assertRaises(ValueError):
                runner.complete_execution(altered, self.names, self.ignored)

    def test_outer_summary_and_ignored_names_cannot_be_replaced_by_counts(self):
        for altered in (self.raw.replace(b"1534 passed; 0 failed; 43 ignored", b"1533 passed; 0 failed; 44 ignored"),
                        self.raw.replace(b"0 measured; 0 filtered out", b"0 measured; 1 filtered out"),
                        self.raw + b"ok\n"):
            with self.assertRaises(ValueError):
                runner.complete_execution(altered, self.names, self.ignored)
        with self.assertRaises(ValueError):
            runner.complete_execution(self.raw, self.names, self.ignored[1:])

    def test_an_actual_named_failure_is_not_hidden_by_the_success_summary(self):
        self.assertIn(b" ... ok\n", self.raw)
        with self.assertRaises(ValueError):
            runner.complete_execution(self.raw.replace(b" ... ok\n", b" ... FAILED\n", 1),
                                      self.names, self.ignored)


if __name__ == "__main__":
    unittest.main()
