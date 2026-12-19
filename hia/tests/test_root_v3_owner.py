"""Complete original RootV3 verifier ownership and actual kernel controls."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class RootV3Owner(unittest.TestCase):
    def test_original_root_state_normal_apply_current_intent_and_atomic_refusal(self):
        supplied = os.environ.get("TRNM_HIA_ROOT_V3_NORMAL_OUTPUT")
        output = (Path(tempfile.mkdtemp(prefix="trnm-hia-root-v3-normal-")) / "observations"
                  if supplied is None else Path(supplied))
        self.assertTrue(output.is_absolute(), "Normal apply evidence output must be absolute")
        output.mkdir(mode=0o700)
        repository = Path(__file__).resolve().parents[2]
        with (output / "qualification.stdout.raw").open("xb") as stdout, (output / "qualification.stderr.raw").open("xb") as stderr:
            result = subprocess.run(
                [sys.executable, "-B", "-m", "hia.platform.root_v3.qualify_normal", "--output", str(output / "qualification")],
                cwd=repository, stdout=stdout, stderr=stderr, timeout=3600, check=False)
        self.assertEqual(result.returncode, 0, f"Normal apply comparison: complete evidence retained in {output}")
        report = json.loads((output / "qualification/report.json").read_text())
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["semantic_status"], "PASS")
        self.assertEqual(report["physical_control_status"], "PASS")
        self.assertEqual(report["source_after"]["status"], "PASS")
        self.assertFalse(report["mechanical_carrier"]["runtime_assembler_or_loader"])
        self.assertEqual(report["normal"]["successful_original_native_applies"], 128)
        self.assertEqual(report["normal"]["actual_original_signatures"], 512)
        self.assertEqual(report["normal"]["full_state_bytes"], 2181251)
        self.assertEqual(report["normal"]["maximum_payload_intents"], 128)
        self.assertEqual(report["normal"]["complete_state_snapshot_windows"], 34)
        self.assertTrue(report["normal"]["comparison"]["all_equal"])
        self.assertTrue(report["independent_stream_readback"]["semantic_fields_equal"])
        self.assertEqual(report["independent_stream_readback"]["excluded_comparison_fields"], ["live_blocks"])
        self.assertEqual(report["independent_stream_readback"]["native_terminal_live_blocks"], 0)
        self.assertEqual(len(report["final_checkpoint_controls"]), 2)
        self.assertTrue(all(row["status"] == "PASS" and row["actual_monotonic_calls"] == 12
                            and row["actual_readonly_arithmetic_frames"] == 4
                            for row in report["final_checkpoint_controls"]))
        self.assertTrue(report["original_build"]["actual_original_root_state_normal_apply"])
        self.assertTrue(report["original_build"]["actual_original_root_state_check_current"])
        self.assertTrue(report["normal_apply_only"])
        self.assertFalse(report["other_root_actions_exercised"])
        self.assertFalse(report["caller_supplied_state_or_crypto_result"])
        self.assertFalse(report["trusted_current_root_authority"])
        self.assertFalse(report["production_activation"])


    def test_original_root_state_bootstrap_private_custody_and_full_checkpoint(self):
        supplied = os.environ.get("TRNM_HIA_ROOT_V3_STATE_OUTPUT")
        output = (Path(tempfile.mkdtemp(prefix="trnm-hia-root-v3-state-")) / "observations"
                  if supplied is None else Path(supplied))
        self.assertTrue(output.is_absolute(), "RootState evidence output must be absolute")
        output.mkdir(mode=0o700)
        repository = Path(__file__).resolve().parents[2]
        with (output / "qualification.stdout.raw").open("xb") as stdout, (output / "qualification.stderr.raw").open("xb") as stderr:
            result = subprocess.run(
                [sys.executable, "-B", "-m", "hia.platform.root_v3.qualify_state", "--output", str(output / "qualification")],
                cwd=repository, stdout=stdout, stderr=stderr, timeout=900, check=False)
        self.assertEqual(result.returncode, 0, f"RootState comparison: complete evidence retained in {output}")
        report = json.loads((output / "qualification/report.json").read_text())
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["source_after"]["status"], "PASS")
        self.assertTrue(report["comparison"]["all_equal"])
        self.assertEqual(report["comparison"]["cases"], 228)
        self.assertTrue(report["independent_stream_readback"]["semantic_fields_equal"])
        self.assertEqual(report["independent_stream_readback"]["excluded_comparison_fields"], ["live_blocks"])
        self.assertEqual(report["independent_stream_readback"]["native_terminal_live_blocks"], 0)
        self.assertTrue(report["original_build"]["actual_original_root_state_bootstrap"])
        self.assertTrue(report["original_build"]["actual_original_root_state_clone_and_snapshot"])
        self.assertTrue(report["synthetic_public_rosters_only"])
        self.assertFalse(report["trusted_current_root_authority"])
        self.assertFalse(report["root_state_apply"])
        self.assertFalse(report["production_activation"])

    def test_actual_dual_family_verification_private_budget_and_kernel_refusals(self):
        supplied = os.environ.get("TRNM_HIA_ROOT_V3_OUTPUT")
        output = (Path(tempfile.mkdtemp(prefix="trnm-hia-root-v3-")) / "observations"
                  if supplied is None else Path(supplied))
        self.assertTrue(output.is_absolute(), "RootV3 evidence output must be absolute")
        output.mkdir(mode=0o700)
        repository = Path(__file__).resolve().parents[2]
        stages = [
            ("qualification", ["-m", "hia.platform.root_v3.qualify", "--output", str(output / "qualification")]),
            ("independent-reader", ["-m", "hia.platform.root_v3.verify", "--directory", str(output / "qualification"),
                                    "--output", str(output / "independent-reader.json")]),
        ]
        for name, arguments in stages:
            with (output / (name + ".stdout.raw")).open("xb") as stdout, (output / (name + ".stderr.raw")).open("xb") as stderr:
                result = subprocess.run([sys.executable, "-B", *arguments], cwd=repository,
                                        stdout=stdout, stderr=stderr, timeout=900, check=False)
            self.assertEqual(result.returncode, 0, f"{name}: complete evidence retained in {output}")
        report = json.loads((output / "qualification/report.json").read_text())
        reader = json.loads((output / "independent-reader.json").read_text())
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["source_after"]["status"], "PASS")
        self.assertEqual(len(report["controls"]), 14)
        self.assertEqual(reader["status"], "PASS")
        self.assertEqual(reader["controls"], 14)
        self.assertEqual(reader["kernel_controls"], 9)
        self.assertFalse(reader["trusted_current_root_authority"])
        self.assertFalse(reader["hosted_ci_claim"])


if __name__ == "__main__":
    unittest.main()
