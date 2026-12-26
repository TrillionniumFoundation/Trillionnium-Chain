"""Fail closed on a changed current source or any historical support/map."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import check_current_probability_joint as current

class CurrentProbabilityJointTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="current-fixed-joint-control-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        _, d, _, _ = current.inputs(current.ROOT)
        self.data = d
        paths = set(d["current_joint_source_sha256"]) | set(d["historical_support_sha256"]) | {current.MANIFEST}
        for p in paths:
            path = self.root / p
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((current.ROOT / p).read_bytes())

    def test_current_and_original_sources_differ_and_fixed_and_joint_remain_hold(self):
        r = current.current_check(self.root)
        self.assertEqual(r["source_files_checked"], 23)
        self.assertEqual(r["current_fixed_source_count"], 4)
        self.assertEqual(len(r["current_cost"]["unknown_cost_points"]), 16)
        self.assertEqual(r["qualification"], "HOLD_NO_GO")
        self.assertIs(r["production_activation"], False)
        self.assertIsNone(r["actual_lifetime_failure_bound"])
        with self.assertRaises(current.fixed.ContractError):
            current.fixed.audit_contract(current.fixed.load_contract(
                self.root / current.joint.COST_CONTRACT), root=self.root)

    def test_each_current_source_mutation_refuses(self):
        for p in self.data["source_advancements"]:
            with self.subTest(p=p):
                path = self.root / p
                b = path.read_bytes()
                path.write_bytes(b + b"\n")
                with self.assertRaisesRegex(ValueError, "CURRENT_SOURCE_DIGEST"):
                    current.current_check(self.root)
                path.write_bytes(b)

    def test_frozen_historical_contract_mutations_refuse(self):
        for p in (current.joint.MANIFEST, current.joint.COST_CONTRACT):
            with self.subTest(p=p):
                path = self.root / p
                b = path.read_bytes()
                path.write_bytes(b + b"\n")
                with self.assertRaisesRegex(ValueError, "HISTORICAL_CONTRACT_DIGEST"):
                    current.current_check(self.root)
                path.write_bytes(b)

    def test_original_control_source_mutation_refuses(self):
        p = self.root / (current.FORMAL + "test_joint_consensus_qualification.py")
        p.write_bytes(p.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "HISTORICAL_SUPPORT_DIGEST"):
            current.current_check(self.root)

    def test_old_source_cannot_become_current_or_current_manifest_rebound(self):
        p = self.root / current.MANIFEST
        old = p.read_bytes()
        d = json.loads(old)
        row = next(iter(d["source_advancements"].values()))
        row["current_sha256"] = row["historical_sha256"]
        p.write_text(json.dumps(d))
        with self.assertRaisesRegex(ValueError, "CURRENT_CONTINUATION_DIGEST"):
            current.current_check(self.root)

    def test_original_command_roster_exact(self):
        self.assertEqual(current.COMMANDS, {
            "fixed-tests": ("-m","unittest","discover","-s","formal/pon-nakamoto-v1","-p","test_fixed_probability_contract.py","-v"),
            "fixed-check": ("formal/pon-nakamoto-v1/fixed_probability_contract.py",),
            "joint-check": ("formal/pon-nakamoto-v1/joint_consensus_qualification.py","--check"),
            "joint-tests": ("formal/pon-nakamoto-v1/test_joint_consensus_qualification.py",),
        })

    def test_original_exact_historical_blob_mismatch_refuses(self):
        with tempfile.TemporaryDirectory() as output, patch.object(current.subprocess,"check_output",return_value=b"wrong"):
            with self.assertRaisesRegex(ValueError, "HISTORICAL_SOURCE_DIGEST"):
                current.historical_root(current.ROOT, Path(output))

if __name__ == "__main__":
    unittest.main()
