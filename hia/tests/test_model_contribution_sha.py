"""Run real native controls for the model contribution SHA memory layout."""
from __future__ import annotations
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))

class ModelContributionSha(unittest.TestCase):
    def test_complete_native_sha_observations(self):
        from hia.tools.toolchain import pinned_toolchain
        pinned_toolchain()
        from hia.platform.model_contribution_owner.sha_controls import qualify_sha
        directory=os.environ.get("TRNM_HIA_MODEL_CONTRIBUTION_SHA_ARTIFACTS")
        if directory:
            result=qualify_sha(Path(directory))
        else:
            with tempfile.TemporaryDirectory(prefix="trnm-model-contribution-sha-") as temporary:
                result=qualify_sha(Path(temporary)/"qualification")
        self.assertEqual(result["status"],"PASS")
        self.assertEqual(result["source_after"],"PASS")
        self.assertEqual(result["native_modules"],20)
        self.assertEqual(len(result["negative_controls"]),7)
        self.assertTrue(result["complete_backing_bytes_equal"])
        self.assertFalse(result["full_contribution_stage_qualified"])

if __name__=="__main__":unittest.main()
