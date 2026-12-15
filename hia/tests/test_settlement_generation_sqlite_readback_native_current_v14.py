"""Normal original readback versus both genuinely composed native HIA owners."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

from hia.platform.generation_sqlite_readback_native_current_v14.qualify import qualify


class GenerationNativeCurrentV14Tests(unittest.TestCase):
    def test_complete_original_readback_with_native_witness_current(self):
        selected = os.environ.get("HIA_GENERATION_NATIVE_CURRENT_V14_EVIDENCE")
        runner = os.environ.get("RUNNER_TEMP")
        output = (Path(selected) if selected else
                  Path(runner) / "hia-observations" / "generation-native-current-v14" if runner else
                  Path(tempfile.mkdtemp(prefix="trnm-native-current-v14-")) / "normal")
        if not output.is_absolute():
            raise ValueError("HIA_GENERATION_NATIVE_CURRENT_V14_EVIDENCE must be absolute")
        print("Retained native readback/Current composition evidence: " + str(output),
              file=sys.stderr, flush=True)
        proof = qualify(output)
        self.assertEqual(proof["status"], "NORMAL_DOMAIN_PASS")
        self.assertEqual(set(proof["backends"]), {"selfhost", "direct"})
        for field, expected in (
            ("native_readback_calls", 14), ("native_readback_stage_calls", 56),
            ("native_witness_current_calls", 14), ("native_witness_stage_calls", 126),
            ("native_physical_effect_calls", 112), ("actual_clock_reads", 56),
            ("actual_sign_and_selfverify_calls", 14), ("actual_reply_verify_calls", 14),
            ("actual_current_transport_calls", 14), ("actual_full_snapshots", 28),
            ("native_owner_pairs", 4), ("original_public_current_calls", 7),
            ("complete_original_fields", 9), ("original_deadline_ns", 250000000),
            ("proof_callbacks_executed", 0),
        ):
            self.assertEqual(proof[field], expected, field)
        for field in (
            "source_unchanged", "original_public_oracle_unchanged",
            "all_native_calls_completed_before_original_public_current",
            "two_real_closed_snapshots_per_call", "native_current_packet_reaches_real_readback",
            "actual_cold_witness_reopen", "persistent_private_native_last_verified",
            "valid_unknown_does_not_quarantine", "v11_v13_composition_qualified",
        ):
            self.assertTrue(proof[field], field)
        for field in (
            "runtime_c_carrier", "external_authenticated_current_callback",
            "host_business_decision_proxy", "canonical_auth_constructor_retired",
            "original_v3_constructor_retired", "inherited_deadline_migrated",
            "advance_or_cas_late_match_migrated", "all_error_equivalence",
            "rollback_or_fault_qualification", "production_activation", "current_is_a_lease",
        ):
            self.assertFalse(proof[field], field)


if __name__ == "__main__":
    unittest.main()
