"""Actual root quorums, naturally bounded retirement and complete event recovery."""
from pathlib import Path
import json
import os
import sys
import tempfile
import unittest
from hia.platform.pq_release_rotation import contract
from hia.platform.pq_release_rotation.qualify import qualify


class PqReleaseRotationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get("HIA_PQ_RELEASE_ROTATION_EVIDENCE")
        cls.output = (Path(selected) if selected else
                      Path(tempfile.mkdtemp(prefix="trnm-release-rotation-")) / "qualification")
        if not cls.output.is_absolute():
            raise ValueError("HIA_PQ_RELEASE_ROTATION_EVIDENCE must be absolute and fresh")
        rust = os.environ.get("HIA_PQ_RELEASE_RUST_BIN")
        provider = os.environ.get("HIA_PQ_RELEASE_PROVIDER_ENV")
        if not rust or not provider:
            raise ValueError("Explicit actual original Rust and provider environment required")
        print("Retained release rotation evidence: " + str(cls.output), file=sys.stderr, flush=True)
        cls.proof = qualify(cls.output, rust_bin=Path(rust), provider_environment=Path(provider),
            full_original_base=os.environ.get("HIA_PQ_RELEASE_ROTATION_FULL_ORIGINAL"),
            original_repository=os.environ.get("HIA_PQ_RELEASE_ROTATION_ORIGINAL_REPOSITORY"),
            original_target=os.environ.get("HIA_PQ_RELEASE_ROTATION_ORIGINAL_TARGET"))

    def test_complete_original_rotation_and_full_8192_event_recovery(self):
        self.assertEqual(self.proof["status"], "PASS")
        self.assertEqual(self.proof["comparison"], {
            "status": "PASS", "cases": 8266, "accepted_root_rotations": 56,
            "accepted_releases": 8145, "refusals": 54, "recoveries": 13,
            "successful_recoveries": 4, "current_checks": 9,
            "natural_retired_keys": 4096, "full_replayed_events": 8192})
        self.assertTrue(self.proof["actual_public_original_and_native"])
        original = json.loads((self.output / "original-public/report.json").read_text())
        self.assertEqual((original["passed"], original["doctests"]), (67, 0))
        self.assertEqual((self.proof["full_original"]["tests"], self.proof["full_original"]["doctests"]), (343, 2))
        self.assertEqual(self.proof["retained_original_execution"]["fresh_observer_cases"], 8266)

    def test_full_state_atomicity_c_callers_and_recovered_owner_lifetimes(self):
        proof = json.loads((self.output / "normal-controls/report.json").read_text())
        self.assertEqual((proof["status"], proof["controls"]), ("PASS", 12))
        rows = {row["name"]: row for row in proof["rows"]}
        self.assertEqual(rows["ordinary-sysv-event-result-layout"], {
            "name": "ordinary-sysv-event-result-layout", "status": "PASS",
            "event_bytes": 56, "signature_bytes": 48, "result_bytes": 16, "view_bytes": 16})
        self.assertEqual(rows["argument-refusals-preserve-entire-owned-state"]["cases"], 10)
        self.assertEqual(rows["all-functional-refusals-preserve-wrapper-inner-root-and-map"]["cases"], 48)
        self.assertEqual(rows["independent-owner-concurrency"]["authorities"], 32)
        self.assertEqual(rows["independent-owner-concurrency"]["threads"], 8)
        self.assertIn("recovered-owner-outlives-all-event-inputs", rows)
        self.assertIn("checkpoint-and-error-text-outlive-authorities", rows)
        self.assertIn("distinct-sealed-images-retain-descriptor-lifetimes", rows)
        self.assertEqual(proof["owned_handles_remaining"], 0)
        self.assertFalse(proof["runtime_fault_injection"])

    def test_actual_hia_compilation_and_strict_complete_retained_readback(self):
        proof = contract.validate(self.output)
        self.assertEqual(proof["image"], contract.IMAGE)
        build = proof["retained_native_build"]
        self.assertEqual((build["layers"], build["units"], build["compiler_invocations"],
                          build["recorded_stages"], build["exports"]), (4, 9, 31, 38, 109))
        self.assertEqual(proof["retained_native_controls"], {
            "status": "PASS", "emitter_controls": 10, "normal_controls": 12,
            "concurrent_authorities": 32, "complete_atomic_refusals": 48})
        self.assertEqual(proof["source_inputs"], proof["source_after"])
        self.assertTrue(proof["retained_outer_execution"]["fresh_fixture_native_replay_and_normal_controls"])
        self.assertEqual(proof["retained_outer_execution"]["recorded_commands"],
                         4 if proof["full_original"]["source_bound_reused"] else 5)
        self.assertFalse(proof["runtime_host_business_proxy"])
        self.assertEqual(proof["open_scope"], contract.OPEN)

    def test_changed_sources_missing_executions_and_truncated_histories_refuse(self):
        proof = json.loads((self.output / "source-integrity-controls/report.json").read_text())
        self.assertEqual(proof["status"], "PASS")
        self.assertGreaterEqual(proof["controls"], 16)
        self.assertEqual(len(set(proof["names"])), proof["controls"])
        for name in ("missing-row", "reordered-history", "changed-checkpoint", "changed-version",
                     "coincidentally-wrong-new-unknown-before-old-equation",
                     "coincidentally-wrong-retired-capacity-rejects-one-more-before-signatures",
                     "coincidentally-wrong-event-capacity-before-clock-and-invalid-next-root",
                     "coincidentally-wrong-recovery-8193-before-bootstrap-and-pin",
                     "truncated-natural-recovery-history"):
            self.assertIn(name, proof["names"])
        self.assertFalse(proof["runtime_fault_injection"])
        from hia.platform.pq_release_rotation.qualification import readback_controls
        controls = readback_controls.validate(self.output / "readback-controls")
        self.assertEqual(controls, self.proof["readback_controls"])
        self.assertEqual(controls["controls"], 36)
        for name in ("missing-observer-executable", "empty-original-stage-graph-library-rosters",
                     "failed-full-original-with-zero-tests", "empty-emitter-roster",
                     "empty-native-stage-roster", "duplicate-native-compiler-invocations",
                     "missing-native-symbol-stream", "resealed-native-symbol-mismatch",
                     "missing-complete-refusal-state", "changed-complete-refusal-state",
                     "truncated-natural-recovery-inputs", "missing-fixture-command-receipt",
                     "missing-native-replay-command-output", "resealed-native-replay-timeout",
                     "empty-source-comparison-control-roster", "resealed-development-preflight-mode"):
            self.assertIn(name, controls["names"])


if __name__ == "__main__":
    unittest.main()
