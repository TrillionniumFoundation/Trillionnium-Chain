"""Ordinary metadata consistency controls; never reruns the finite model.

These controls read the retained record and vary metadata in temporary files.
They do not change the frozen five modules, capsule, cloud results or authority.
Their count is separate from the historical 39-method model experiment.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
import tempfile
import unittest

import check_finite_record as reader

ROOT = Path(__file__).resolve().parent
RETAINED = ROOT.parents[1] / (
    "evidence/system-audit-20261210-ccee9c/revocation-dag-colab-v1/"
    "revocation_report.json"
)


class FiniteRecordMetadataControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = json.loads(RETAINED.read_text(encoding="utf-8"))

    def assert_refused(self, record):
        with tempfile.TemporaryDirectory(prefix="revocation-metadata-control-") as name:
            path = Path(name) / "record.json"
            path.write_text(json.dumps(record), encoding="utf-8")
            with self.assertRaises(ValueError):
                reader.check(path)

    def test_actual_retained_record_has_only_finite_qualification(self):
        result = reader.check(RETAINED)
        self.assertEqual(result["result"], "PASS_FINITE_REFERENCE_MODEL_ONLY")
        self.assertIs(result["production_authority"], False)
        self.assertIs(result["final_use_authorized"], False)

    def test_test_count_does_not_replace_the_exact_method_roster(self):
        changed = copy.deepcopy(self.original)
        changed["unit_tests"]["success_ids"][0] = (
            "test_revocation_model.ReferenceModelTests.test_unplanned_metadata_fixture"
        )
        self.assertEqual(len(set(changed["unit_tests"]["success_ids"])), 39)
        self.assert_refused(changed)

    def test_random_graph_details_must_agree_with_the_full_plan(self):
        changes = [
            ("graph_number", 1),
            ("comparisons_attempted", 11),
            ("comparisons_matched", 11),
            ("linear_comparisons_attempted", 11),
            ("linear_comparisons_matched", 11),
            ("monotonic_steps_attempted", 11),
            ("monotonic_steps_matched", 11),
        ]
        for field, value in changes:
            with self.subTest(field=field):
                changed = copy.deepcopy(self.original)
                changed["random_dag_verification"]["graphs"][0][field] = value
                self.assert_refused(changed)
        changed = copy.deepcopy(self.original)
        changed["random_dag_verification"]["node_range_configured"] = [8, 95]
        self.assert_refused(changed)

    def test_benchmark_scope_and_oracles_cannot_be_relabelled(self):
        for field, value in (
            ("scope", "different_measurement_scope"),
            ("not_chain_tps", False),
            ("not_model_training_throughput", False),
            ("oracle_baselines_per_comparison", 1),
            ("seed", 2026121002),
            ("sizes", [128, 512, 2049]),
        ):
            with self.subTest(field=field):
                changed = copy.deepcopy(self.original)
                changed["benchmark"][field] = value
                self.assert_refused(changed)
        changed = copy.deepcopy(self.original)
        changed["benchmark_plan"]["oracle_baselines"] = 1
        self.assert_refused(changed)


if __name__ == "__main__":
    unittest.main()
