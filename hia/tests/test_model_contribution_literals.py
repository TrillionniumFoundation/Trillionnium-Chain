"""Complete original/new native private-Value comparison, including traps."""
from __future__ import annotations
import os
from pathlib import Path
import tempfile
import unittest

class ModelContributionLiterals(unittest.TestCase):
    def test_complete_native_literal_observations(self):
        from hia.platform.model_contribution_owner.literal_controls import qualify_literals
        requested=os.environ.get("TRNM_HIA_MODEL_CONTRIBUTION_LITERALS_ARTIFACTS")
        def check(path):
            report=qualify_literals(path)
            self.assertEqual(report["status"],"PASS")
            self.assertEqual(report["source_after"],"PASS")
            self.assertEqual(report["native_modules"],12)
            self.assertEqual(report["private_domain_refusals"],30)
            self.assertTrue(report["complete_original_functions_regenerated_byte_identical"])
            self.assertTrue(report["full_backing_and_partial_trap_writes_equal"])
            self.assertTrue(report["source_read_order_and_alias_side_effects_equal"])
            self.assertFalse(report["full_contribution_stage_qualified"])
        if requested:
            check(Path(requested))
        else:
            with tempfile.TemporaryDirectory(prefix="trnm-model-contribution-literals-") as tmp:
                check(Path(tmp)/"qualification")

if __name__=="__main__":
    unittest.main()
