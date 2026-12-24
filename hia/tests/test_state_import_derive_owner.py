"""Run complete original derivation, private custody, and real kernel failures."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from hia.platform.state_import_derive.qualify import qualify


class StateImportDeriveOwner(unittest.TestCase):
    def test_complete_original_derive_million_custody_and_kernel_failure(self):
        supplied = os.environ.get("TRNM_HIA_STATE_IMPORT_DERIVE_OUTPUT")
        if supplied is None:
            output = Path(tempfile.mkdtemp(prefix="trnm-hia-derive-")) / "qualification"
        else:
            output = Path(supplied)
            self.assertTrue(output.is_absolute(), "Derive evidence output must be absolute")
        report = qualify(output)
        self.assertEqual(report["status"], "PASS", f"{output}: {report['primary_error']}")
        self.assertEqual(report["source_after"]["status"], "PASS")
        self.assertEqual(report["controls_total"], 11)
        self.assertEqual(len(report["oracle_cases"]), 94)
        self.assertEqual(report["protocol_max_entries"], 1_000_000)
        maximum = next(row for row in report["controls"] if row["name"] ==
                       "actual-million-canonical-operations-limit-plus-one-and-unchanged")
        self.assertEqual(maximum["target_rows"], 1_000_000)
        self.assertEqual(maximum["derived_operations"], 1_000_000)
        self.assertEqual(maximum["overbound_operations"], 1_000_001)
        self.assertEqual(maximum["unchanged_operations"], 0)
        self.assertTrue(maximum["full_original_digests"])
        self.assertTrue(maximum["complete_metadata_and_roots"])
        self.assertEqual(maximum["child_budget_seconds"], 240)
        self.assertFalse(report["source_finality_verified"])
        self.assertFalse(report["verified_source_checkpoint_issued"])
        self.assertFalse(report["application_root_recomputed"])
        self.assertFalse(report["original_authenticated_derive_success_claimed"])
        self.assertTrue(report["canonical_derived_data_only"])
        # Read all observed million-row commands and original operation
        # digests independently. The CLI has no reduced-count option.
        reader = Path(__file__).resolve().parents[1] / "platform/state_import_derive/artifact_reader.py"
        receipt = output / "independent-reader.json"
        command = [sys.executable, "-B", str(reader), "--root", str(output), "--output", str(receipt)]
        with (output / "independent-reader.stdout.raw").open("xb") as stdout, \
                (output / "independent-reader.stderr.raw").open("xb") as stderr:
            process = subprocess.run(command, stdout=stdout, stderr=stderr, check=False)
        (output / "independent-reader-process.json").write_text(
            json.dumps({"command": command, "returncode": process.returncode}, sort_keys=True, indent=2) + "\n")
        self.assertEqual(process.returncode, 0,
                         f"{output}: complete independent reader failed; raw stdout/stderr retained")
        observed = json.loads(receipt.read_bytes())
        for field, expected in (
            ("schema", "trnm.state-import-derive-independent-artifact-reader.v1"),
            ("status", "PASS"), ("profile", "complete-million"),
            ("actual_commands_scanned", 1_000_033),
            ("actual_complete_target_row_inputs_compared", 1_000_000),
            ("actual_append_responses_checked", 1_000_000),
            ("actual_original_operation_digests_recomputed", 1_000_000),
            ("final_objects", 0), ("final_blocks", 0),
            ("native_child_budget_seconds", 240), ("full_original_root_builder_calls", 2),
        ):
            self.assertEqual(observed[field], expected, field)
        for field in ("artifact_before_after_equal", "all_native_response_fields_checked",
                      "overbound_objects_and_blocks_unchanged", "input_groups_released_before_clone_read",
                      "fixture_root_mapping_only"):
            self.assertIs(observed[field], True, field)
        for field in ("source_finality_verified", "verified_context_issued", "application_root_recomputed",
                      "original_authenticated_derive_success_claimed"):
            self.assertIs(observed[field], False, field)


if __name__ == "__main__":
    unittest.main()
