"""Normal public Current against the original authenticated implementation."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from hia.platform.generation_witness_current_v13.qualify import qualify
class GenerationWitnessCurrentV13Tests(unittest.TestCase):
    def test_original_current_with_actual_signed_witness(self):
        selected=os.environ.get("HIA_GENERATION_WITNESS_CURRENT_V13_EVIDENCE")
        runner=os.environ.get("RUNNER_TEMP")
        output=(Path(selected) if selected else
                Path(runner)/"hia-observations"/"generation-witness-current-v13" if runner else
                Path(tempfile.mkdtemp(prefix="trnm-witness-current-v13-"))/"normal")
        if not output.is_absolute():
            raise ValueError("HIA_GENERATION_WITNESS_CURRENT_V13_EVIDENCE must be absolute")
        print("Retained Witness Current v13 evidence: "+str(output),file=sys.stderr,flush=True)
        proof=qualify(output)
        self.assertEqual(proof["status"],"NORMAL_DOMAIN_PASS")
        self.assertEqual(set(proof["backends"]),{"selfhost","direct"})
        for name,want in (("native_current_calls",14),("native_core_stage_calls",126),
                          ("native_effect_calls",112),("actual_clock_reads",56),
                          ("actual_sign_and_selfverify_calls",14),("actual_reply_verify_calls",14),
                          ("actual_current_transport_calls",14),("actual_service_exchanges",33),
                          ("native_owner_constructors",4),("original_public_current_calls",7),
                          ("original_deadline_ns",250000000)):
            self.assertEqual(proof[name],want,name)
        for name in ("source_unchanged","complete_checkpoint_and_durable_state_equal",
                     "actual_cold_witness_reopen","persistent_private_hia_last_verified",
                     "all_native_calls_completed_before_original_public_current"):
            self.assertTrue(proof[name],name)
        for name in ("canonical_auth_constructor_retired","inherited_deadline_migrated",
                     "advance_or_cas_late_match_migrated","v11_callback_composition_qualified",
                     "runtime_c_carrier","host_business_decision_proxy","all_error_equivalence",
                     "rollback_or_fault_qualification","production_activation"):
            self.assertFalse(proof[name],name)
if __name__=="__main__":unittest.main()
