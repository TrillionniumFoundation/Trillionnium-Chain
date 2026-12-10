"""Complete actual release acceptance histories, native ownership and original API."""
from pathlib import Path
import json
import os
import sys
import tempfile
import unittest
from hia.platform.pq_release_transition import contract
from hia.platform.pq_release_transition.qualify import qualify


class PqReleaseTransitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get("HIA_PQ_RELEASE_TRANSITION_EVIDENCE")
        cls.output = (Path(selected) if selected else
                      Path(tempfile.mkdtemp(prefix="trnm-release-transition-")) / "qualification")
        if not cls.output.is_absolute():
            raise ValueError("HIA_PQ_RELEASE_TRANSITION_EVIDENCE must be absolute and fresh")
        rust = os.environ.get("HIA_PQ_RELEASE_RUST_BIN")
        provider = os.environ.get("HIA_PQ_RELEASE_PROVIDER_ENV")
        if not rust or not provider:
            raise ValueError("Explicit actual original Rust and provider environment required")
        print("Retained release transition evidence: " + str(cls.output), file=sys.stderr, flush=True)
        cls.proof = qualify(cls.output, rust_bin=Path(rust), provider_environment=Path(provider),
            full_original_base=os.environ.get("HIA_PQ_RELEASE_TRANSITION_FULL_ORIGINAL"),
            original_repository=os.environ.get("HIA_PQ_RELEASE_TRANSITION_ORIGINAL_REPOSITORY"),
            original_target=os.environ.get("HIA_PQ_RELEASE_TRANSITION_ORIGINAL_TARGET"))

    def test_complete_public_original_history_and_exact_limits(self):
        self.assertEqual(self.proof["status"], "PASS")
        self.assertEqual(self.proof["comparison"], {
            "status": "PASS", "cases": 8309, "accepted_transitions": 8205, "refused_transitions": 82,
            "current_checks": 18, "full_history_unique": 4096, "full_history_renewals": 4096})
        self.assertTrue(self.proof["actual_public_original_and_native"])
        original = json.loads((self.output / "original-public/report.json").read_text())
        self.assertEqual((original["passed"], original["doctests"]), (67, 0))
        self.assertEqual((self.proof["full_original"]["tests"], self.proof["full_original"]["doctests"]), (343, 2))

    def test_normal_c_abi_full_state_refusal_and_result_lifetimes(self):
        proof = json.loads((self.output / "normal-controls/report.json").read_text())
        self.assertEqual((proof["status"], proof["controls"]), ("PASS", 11))
        rows = {row["name"]: row for row in proof["rows"]}
        self.assertEqual(rows["all-short-metadata-extents"]["cases"], 184)
        self.assertEqual(rows["noncanonical-typed-metadata"]["cases"], 43)
        self.assertEqual(rows["independent-owner-concurrency"]["authorities"], 32)
        self.assertEqual(rows["independent-owner-concurrency"]["threads"], 8)
        self.assertIn("verified-result-outlives-authority-metadata-signatures", rows)
        self.assertIn("distinct-sealed-images-never-alias-reused-descriptor-names", rows)
        self.assertEqual(proof["owned_handles_remaining"], 0)
        self.assertFalse(proof["runtime_fault_injection"])

    def test_actual_hia_emitter_exact_image_and_complete_readback(self):
        proof = contract.validate(self.output)
        self.assertEqual(proof["image"], contract.IMAGE)
        emitter = json.loads((self.output / "emitter-controls/report.json").read_text())
        self.assertEqual((emitter["status"], emitter["controls"]), ("PASS", 10))
        self.assertTrue(all(row["atomic_refusal_or_exact_output"] for row in emitter["rows"]))
        self.assertEqual(proof["source_inputs"], proof["source_after"])
        self.assertFalse(proof["runtime_host_business_proxy"])
        self.assertEqual(proof["open_scope"], contract.OPEN)

    def test_changed_sources_and_coincidentally_wrong_observations_refuse(self):
        proof = json.loads((self.output / "source-integrity-controls/report.json").read_text())
        self.assertEqual(proof["status"], "PASS")
        self.assertGreaterEqual(proof["controls"], 12)
        self.assertEqual(len(set(proof["names"])), proof["controls"])
        for name in ("missing-row", "reordered-history", "changed-checkpoint", "changed-version",
                     "coincidentally-wrong-history-full-new-content",
                     "coincidentally-wrong-event-limit-before-clock-and-shape"):
            self.assertIn(name, proof["names"])
        self.assertFalse(proof["runtime_fault_injection"])
        from hia.platform.pq_release_transition.qualification import readback_controls
        controls = readback_controls.validate(self.output / "readback-controls")
        self.assertEqual(controls, self.proof["readback_controls"])
        self.assertEqual(controls["controls"], 24)
        for name in ("missing-observer-executable", "empty-original-stage-graph-library-rosters",
                     "failed-full-original-with-zero-tests", "empty-emitter-roster",
                     "empty-native-stage-roster", "duplicate-native-compiler-invocations",
                     "missing-native-symbol-stream", "resealed-native-symbol-mismatch"):
            self.assertIn(name, controls["names"])


if __name__ == "__main__":
    unittest.main()
