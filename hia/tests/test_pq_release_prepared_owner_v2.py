"""Reusable normal regression for both actual prepared-owner v2 backends."""
from pathlib import Path
import os
import sys
import tempfile
import unittest

from hia.platform.pq_release_prepared_owner_v2.qualify import qualify


class PqReleasePreparedOwnerV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get("HIA_PQ_RELEASE_PREPARED_OWNER_V2_EVIDENCE")
        if selected:
            cls.output = Path(selected)
        elif os.environ.get("RUNNER_TEMP"):
            cls.output = Path(os.environ["RUNNER_TEMP"]) / "hia-observations" / "pq-prepared-owner-v2"
        else:
            cls.output = Path(tempfile.mkdtemp(prefix="trnm-pq-prepared-owner-v2-")) / "qualification"
        if not cls.output.is_absolute():
            raise ValueError("Prepared owner evidence path must be absolute and fresh")
        print("Retained prepared owner v2 normal evidence: " + str(cls.output),
              file=sys.stderr, flush=True)
        cls.proof = qualify(cls.output)

    def test_both_native_backends_execute_the_normal_signed_history(self):
        proof = self.proof
        self.assertEqual(proof["status"], "NORMAL_DOMAIN_PASS")
        self.assertEqual(proof["executed_backends"], ["selfhost", "direct"])
        self.assertTrue(proof["native_regression_executed"])
        self.assertTrue(proof["normal_rows_equal"])
        for backend in proof["executed_backends"]:
            normal = proof["backends"][backend]["normal"]
            self.assertEqual(normal["status"], "NORMAL_DOMAIN_PASS")
            self.assertTrue(normal["signature_execution"])
            self.assertEqual((normal["same_call_accepted"], normal["ordinary_accepted"],
                              normal["root_rotations"], normal["original_native_recoveries"]),
                             (5, 2, 1, 1))
            self.assertEqual((normal["public_states_compared"],
                              normal["public_return_projections_compared"],
                              normal["root_return_projections_compared"]), (10, 7, 1))

    def test_real_emission_and_the_complete_source_interval(self):
        proof = self.proof
        self.assertEqual(proof["source_before"], proof["source_after"])
        self.assertTrue(proof["source_unchanged"])
        self.assertTrue(proof["emitted_bridge_objects_equal"])
        for backend in proof["executed_backends"]:
            built = proof["backends"][backend]
            self.assertTrue(built["native_compiled"])
            self.assertTrue(built["authored_isa_emitted_by_hia"])
            self.assertFalse(built["c_runtime_bridges_linked"])
            self.assertEqual(built["exports"], 112)
            self.assertEqual(set(built["native_object_identities"]), {"lifetime", "bundle_bridge"})

    def test_actual_caches_rotation_recovery_and_shared_references(self):
        proof = self.proof
        self.assertTrue(proof["cache_snapshots_equal"])
        self.assertTrue(proof["shared_material_observations_equal"])
        for backend in proof["executed_backends"]:
            normal = proof["backends"][backend]["normal"]
            self.assertTrue(normal["cache_immutable_through_accepts"])
            self.assertTrue(normal["generation_bound_cache_rotation"])
            self.assertTrue(normal["independent_cache_recovery_equal"])
            self.assertTrue(normal["normal_shared_map_refcount_and_cache_binding_observation"])
            self.assertEqual(normal["shared_material_reference_observations"], [3, 2, 1])
            self.assertEqual(normal["live_public_handles_remaining"], 0)
            self.assertFalse(normal["complete_last_owner_leak_qualification"])
            self.assertFalse(normal["shared_material_cache_reuse_executed"])

    def test_retained_original_comparison_has_no_fresh_or_whole_gate_claim(self):
        proof = self.proof
        self.assertTrue(proof["normal_inputs_only"])
        for field in ("fresh_original_rust_execution", "complete_original_gate",
                      "whole_owner_gate", "all_error_equivalence_qualified",
                      "constant_time_qualified", "production_activation", "retirement_accepted"):
            self.assertFalse(proof[field])
            for backend in proof["executed_backends"]:
                self.assertFalse(proof["backends"][backend]["normal"][field])
        for backend in proof["executed_backends"]:
            self.assertTrue(proof["backends"][backend]["normal"]["retained_original_public_api_comparison"])


if __name__ == "__main__":
    unittest.main()
