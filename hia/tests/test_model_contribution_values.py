"""Run actual fixed Value original/compact native side-effect comparisons."""
from __future__ import annotations
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))

class ModelContributionValues(unittest.TestCase):
    def test_complete_native_value_observations(self):
        from hia.tools.toolchain import pinned_toolchain
        pinned_toolchain()
        from hia.platform.model_contribution_owner.value_controls import qualify_values
        directory=os.environ.get("TRNM_HIA_MODEL_CONTRIBUTION_VALUES_ARTIFACTS")
        if directory:
            result=qualify_values(Path(directory))
        else:
            with tempfile.TemporaryDirectory(prefix="trnm-model-contribution-values-") as temporary:
                result=qualify_values(Path(temporary)/"qualification")
        self.assertEqual(result["status"],"PASS")
        self.assertEqual(result["source_after"],"PASS")
        self.assertEqual(result["native_modules"],12)
        self.assertTrue(result["full_backing_and_partial_trap_writes_equal"])
        self.assertTrue(result["complete_original_functions_regenerated_byte_identical"])
        self.assertFalse(result["full_contribution_stage_qualified"])

if __name__=="__main__":unittest.main()
