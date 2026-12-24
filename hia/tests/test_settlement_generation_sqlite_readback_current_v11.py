"""Normal current readback against the real original Node V3 public API."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from hia.platform.generation_sqlite_readback_current_v11.qualify import qualify
class GenerationSqliteReadbackCurrentV11Tests(unittest.TestCase):
    def test_original_public_current_with_actual_signed_witness(self):
        selected=os.environ.get("HIA_GENERATION_READBACK_CURRENT_V11_EVIDENCE")
        runner=os.environ.get("RUNNER_TEMP")
        output=(Path(selected) if selected else
                Path(runner)/"hia-observations"/"generation-sqlite-readback-current-v11" if runner else
                Path(tempfile.mkdtemp(prefix="trnm-generation-current-v11-"))/"normal")
        if not output.is_absolute():
            raise ValueError("HIA_GENERATION_READBACK_CURRENT_V11_EVIDENCE must be absolute")
        print("Retained generation current v11 evidence: "+str(output),file=sys.stderr,flush=True)
        proof=qualify(output)
        self.assertEqual(proof["status"],"NORMAL_DOMAIN_PASS")
        self.assertEqual(set(proof["backends"]),{"selfhost","direct"})
        self.assertEqual(proof["native_current_calls"],14)
        self.assertEqual(proof["native_core_stage_calls"],56)
        self.assertEqual(proof["actual_native_witness_current_calls"],14)
        self.assertEqual(proof["original_public_current_calls"],7)
        self.assertEqual(proof["complete_original_fields"],9)
        self.assertEqual(proof["proof_callbacks_executed"],0)
        for field in ("source_unchanged","two_real_closed_snapshots_per_call",
                      "valid_unknown_does_not_quarantine",
                      "all_native_calls_completed_before_original_public_current"):
            self.assertTrue(proof[field])
        for field in ("authenticated_witness_client_retired","original_v3_constructor_retired",
                      "runtime_c_carrier","host_business_decision_proxy","all_error_equivalence",
                      "rollback_or_fault_qualification","production_activation"):
            self.assertFalse(proof[field])
if __name__=="__main__":unittest.main()
