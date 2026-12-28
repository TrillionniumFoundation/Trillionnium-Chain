"""Refuse stale counts, missing methods and successful but incomplete runs."""
from __future__ import annotations

import ast
from pathlib import Path
import sys
import tempfile
import unittest

import run_cell_learning_business_readback as collector

EXPECTED_CI_METHODS = (
    "test_actual_merged_lanes_keep_all_original_controls",
    "test_independent_literals_keep_original_neighbors_and_unique_commands",
    "test_original_attempt_and_artifact_races_cannot_skip_duplicate_move_or_swallow_failure",
    "test_original_circuit_dataflow_readback_cannot_skip_duplicate_move_or_swallow_failure",
    "test_original_paired_loop_identity_cannot_skip_duplicate_move_or_swallow_failure",
    "test_recovered_current_frozen_head_pft_guards_cannot_skip_duplicate_move_or_swallow_failure",
    "test_credit_commands_cannot_change_position_multiplicity_or_failure_policy",
    "test_pq_effect_root_commands_cannot_change_position_multiplicity_or_failure_policy",
    "test_native_observation_guard_commands_cannot_change_position_multiplicity_or_failure_policy",
    "test_partial_campaign_reader_cannot_skip_duplicate_move_or_swallow_failure",
    "test_current_mapping_commands_cannot_change_position_multiplicity_or_failure_policy",
    "test_upstream_security_controls_cannot_be_skipped_or_suppressed",
    "test_posterior_policy_controls_cannot_be_skipped_or_suppressed",
    "test_hash_use_commands_cannot_change_position_multiplicity_or_failure_policy",
    "test_stark_route_field_commands_cannot_change_position_multiplicity_or_failure_policy",
    "test_conditional_sampler_commands_cannot_change_position_multiplicity_or_failure_policy",
    "test_current_lifetime_commands_cannot_change_position_multiplicity_or_failure_policy",
    "test_fixed_probability_commands_cannot_change_position_multiplicity_or_failure_policy",
    "test_joint_consensus_qualification_commands_cannot_be_omitted_moved_or_skipped",
    "test_joint_resource_commands_cannot_be_omitted_moved_or_skipped",
    "test_completion_commands_cannot_change_position_multiplicity_or_failure_policy",
    "test_learning_business_commands_cannot_change_position_multiplicity_or_failure_policy",
    "test_system_security_commands_cannot_change_position_multiplicity_or_failure_policy",
    "test_complete_groups_cannot_reorder_duplicate_or_hide_in_shell_conditions",
    "test_whole_repository_and_external_lanes_cannot_suppress_failures",
)
EXPECTED_COUNTS = {
    "adoption-controls": 26, "iteration-controls": 25, "completion-controls": 23,
    "economics-controls": 29, "business-controls": 29, "trainer-no-update-controls": 17,
    "ci-contract-controls": 25,
}


def transcript(methods=EXPECTED_CI_METHODS, *, count=None, outcome="OK"):
    rows = [
        f"{name} (__main__.MergedQualificationLaneTests.{name}) ... ok"
        for name in sorted(methods)
    ]
    return "\n".join([*rows, "", "-" * 70,
                      f"Ran {len(methods) if count is None else count} tests in 0.123s",
                      "", outcome, ""])


class BusinessCollectorRosterTests(unittest.TestCase):
    def test_exact_current_rosters_are_fixed_and_all_original_suites_remain(self):
        self.assertEqual(collector.CI_CONTRACT_METHODS, EXPECTED_CI_METHODS)
        self.assertEqual({item[0]: item[2] for item in collector.TESTS}, EXPECTED_COUNTS)
        self.assertEqual(len(collector.TESTS), 7)
        self.assertEqual(len(set(EXPECTED_CI_METHODS)), 25)

    def test_current_classes_expose_all_frozen_methods_without_skips(self):
        cases = (
            ("scripts/test_cell_learning_business_join.py", "BusinessJoinTests", 29, None),
            ("scripts/ci/test_ci_contract.py", "MergedQualificationLaneTests", 25,
             set(EXPECTED_CI_METHODS)),
        )
        for path, class_name, count, names in cases:
            tree = ast.parse((collector.ROOT / path).read_text())
            classes = [item for item in tree.body
                       if isinstance(item, ast.ClassDef) and item.name == class_name]
            self.assertEqual(len(classes), 1)
            methods = [item for item in classes[0].body
                       if isinstance(item, ast.FunctionDef) and item.name.startswith("test_")]
            with self.subTest(path=path):
                self.assertEqual(len(methods), count)
                self.assertEqual(len({item.name for item in methods}), count)
                self.assertFalse(classes[0].decorator_list)
                self.assertFalse(any(item.decorator_list for item in methods))
                if names is not None:
                    self.assertEqual({item.name for item in methods}, names)

    def test_exact_new_transcripts_pass_without_relaxing_terminal_records(self):
        collector.validate_test_completion("Ran 29 tests in 0.123s\n\nOK\n", 29)
        collector.validate_test_completion(transcript(), 25, EXPECTED_CI_METHODS)

    def test_old_counts_and_each_missing_current_method_are_refused(self):
        for count in (0, 24, 26, 28, 30):
            with self.subTest(business=count), self.assertRaises(ValueError):
                collector.validate_test_completion(f"Ran {count} tests in 0.123s\n\nOK\n", 29)
        for missing in EXPECTED_CI_METHODS:
            methods = tuple(name for name in EXPECTED_CI_METHODS if name != missing)
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                collector.validate_test_completion(transcript(methods, count=25), 25,
                                                   EXPECTED_CI_METHODS)
        with self.assertRaises(ValueError):
            collector.validate_test_completion(transcript(count=21), 25, EXPECTED_CI_METHODS)

    def test_duplicate_relabelled_skipped_or_extra_verbose_records_are_refused(self):
        base = transcript()
        first, second = sorted(EXPECTED_CI_METHODS)[:2]
        mutations = (
            base.replace(second, first),
            base.replace(first, "test_unreviewed_replacement"),
            base.replace(" ... ok", " ... skipped 'unavailable'", 1),
            base.replace(" ... ok", " ... expected failure", 1),
            base + "unexpected output\n",
            base.replace("__main__.MergedQualificationLaneTests.", "other.Tests."),
        )
        for changed in mutations:
            with self.subTest(changed=changed[:80]), self.assertRaises(ValueError):
                collector.validate_test_completion(changed, 25, EXPECTED_CI_METHODS)

    def test_failure_skip_extra_summary_and_duplicate_outcome_are_refused(self):
        for log in (
            "Ran 29 tests in 0.123s\n\nFAILED (failures=1)\n",
            "Ran 29 tests in 0.123s\n\nOK (skipped=1)\n",
            "Ran 29 tests in 0.123s\n\nOK\nOK\n",
            "Ran 29 tests in 0.123s\nRan 29 tests in 0.234s\n\nOK\n",
            "Ran 29 tests in 0.123s\n\nFAILED\nOK\n",
        ):
            with self.subTest(log=log), self.assertRaises(ValueError):
                collector.validate_test_completion(log, 29)

    def test_reduced_expected_count_cannot_hide_a_missing_fixed_method(self):
        fewer = EXPECTED_CI_METHODS[:-1]
        with self.assertRaises(ValueError):
            collector.validate_test_completion(transcript(fewer), 24, EXPECTED_CI_METHODS)
        duplicate = (*EXPECTED_CI_METHODS[:-1], EXPECTED_CI_METHODS[0])
        with self.assertRaises(ValueError):
            collector.validate_test_completion(transcript(duplicate), 25, duplicate)

    def test_successful_incomplete_real_child_is_retained_as_failed_observation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            command = [sys.executable, "-c",
                       "import sys; sys.stderr.write('Ran 26 tests in 0.123s\\n\\nOK\\n')"]
            record = collector.run_one(root, "business-controls", command, "a" * 40,
                                       expected_tests=29)
            self.assertTrue(record["launched"])
            self.assertEqual(record["returncode"], 0)
            self.assertFalse(record["passed"])
            self.assertIn("test count", record["error"])
            self.assertEqual((root / "business-controls/stderr.log").read_text(),
                             "Ran 26 tests in 0.123s\n\nOK\n")
            self.assertTrue((root / "business-controls/command.json").is_file())


if __name__ == "__main__":
    unittest.main()
