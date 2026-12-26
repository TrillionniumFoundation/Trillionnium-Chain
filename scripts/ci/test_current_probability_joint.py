"""Fail closed on a changed current source or any historical support/map."""
import hashlib
import json
import subprocess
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
        paths = set(d["current_joint_source_sha256"]) | set(d["historical_support_sha256"]) | {current.MANIFEST, current.SUPPORT_CONTINUATION, current.CURRENT_SUPPORT_PATH}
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

    def test_support_continuation_refuses_current_mutation_or_historical_replacement(self):
        p = self.root / current.CURRENT_SUPPORT_PATH
        fresh = p.read_bytes()
        old = subprocess.check_output(["git", "-C", str(current.ROOT), "cat-file", "blob",
            "b8579d1ea76e8c84214570f3f08d84595bfc77b6"])
        self.assertNotEqual(fresh, old)
        previous_current = subprocess.check_output(["git", "-C", str(current.ROOT), "cat-file", "blob",
            "252abc1d84a34e38cdccea04e349666190648968"])
        self.assertEqual(current.git_blob(previous_current), "252abc1d84a34e38cdccea04e349666190648968")
        self.assertNotEqual(fresh, previous_current)
        for raw in (fresh + b"\n", old, previous_current):
            p.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "CURRENT_SUPPORT_DIGEST"):
                current.current_check(self.root)
        p.write_bytes(fresh)
        self.assertEqual(current.current_check(self.root)["current_support_source_sha256"],
                         {current.CURRENT_SUPPORT_PATH: current.sha(fresh)})

    def test_frozen_active_historical_support_cannot_be_replaced_by_current(self):
        p = self.root / current.SUPPORT_PATH
        historical = p.read_bytes()
        current_raw = (self.root / current.CURRENT_SUPPORT_PATH).read_bytes()
        self.assertNotEqual(historical, current_raw)
        p.write_bytes(current_raw)
        with self.assertRaisesRegex(ValueError, "HISTORICAL_SUPPORT_DIGEST"):
            current.current_check(self.root)
        p.write_bytes(historical)
        self.assertEqual(current.current_check(self.root)["qualification"], "HOLD_NO_GO")

    def test_support_continuation_cannot_be_rebound(self):
        p = self.root / current.SUPPORT_CONTINUATION
        raw = p.read_bytes()
        data = json.loads(raw)
        row = data["historical_support_advancements"][current.SUPPORT_PATH]
        row["historical_sha256"] = row["current_sha256"]
        p.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "CURRENT_SUPPORT_CONTINUATION_DIGEST"):
            current.current_check(self.root)

    def test_original_support_is_restored_from_exact_historical_git_blob(self):
        before = (current.ROOT / current.SUPPORT_PATH).read_bytes()
        current_raw = (current.ROOT / current.CURRENT_SUPPORT_PATH).read_bytes()
        with tempfile.TemporaryDirectory() as output:
            out = Path(output)
            pins = current.historical_root(current.ROOT, out)
            restored = (out / current.SUPPORT_PATH).read_bytes()
            self.assertEqual(current.git_blob(restored), "b8579d1ea76e8c84214570f3f08d84595bfc77b6")
            self.assertEqual(current.sha(restored), pins[current.SUPPORT_PATH])
            self.assertEqual(restored, before)
            self.assertNotEqual(restored, current_raw)
        self.assertEqual((current.ROOT / current.SUPPORT_PATH).read_bytes(), before)
        self.assertEqual((current.ROOT / current.CURRENT_SUPPORT_PATH).read_bytes(), current_raw)

    def test_original_support_wrong_or_missing_git_blob_refuses(self):
        check = subprocess.check_output
        oid = "b8579d1ea76e8c84214570f3f08d84595bfc77b6"
        for missing in (False, True):
            def observe(args, *pos, **kw):
                if args[-1] == oid:
                    if missing:
                        raise subprocess.CalledProcessError(1, args)
                    return b"wrong"
                return check(args, *pos, **kw)
            with self.subTest(missing=missing), tempfile.TemporaryDirectory() as output, \
                    patch.object(current.subprocess, "check_output", side_effect=observe):
                with self.assertRaisesRegex(ValueError, "HISTORICAL_SUPPORT_BLOB_UNAVAILABLE"
                                                 if missing else "HISTORICAL_SOURCE_DIGEST:" + current.SUPPORT_PATH):
                    current.historical_root(current.ROOT, Path(output))

if __name__ == "__main__":
    unittest.main()
