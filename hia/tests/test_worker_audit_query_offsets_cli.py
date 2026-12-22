"""Current offset-selector binding and unchanged original CLI replay guards."""
from __future__ import annotations
import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from hia.platform.worker_decisions import audit_query_offsets_cli as cli


class AuditQueryOffsetsCli(unittest.TestCase):
    def test_actual_qualifier_captures_current_sources_before_worker_execution(self):
        from hia.tests import worker_audit_original as original
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            expected = {}
            for name in cli.SOURCE_PATHS:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                raw = ("unreviewed-source-fixture:" + name + "\n").encode()
                path.write_bytes(raw)
                expected[name] = cli.transport.identity(raw)
            workers = {}
            for mode in cli.MODES:
                path = root / ("unused-" + mode + "-worker")
                path.write_bytes(("must-not-execute:" + mode).encode())
                path.chmod(0o500)
                workers[mode] = path
            output = root / "rejected-before-execution"
            with patch.object(cli, "ROOT", root), patch.object(cli, "invoke") as invoke, \
                    patch.object(original, "original_audit_binding") as binding:
                self.assertEqual(cli.source_snapshot(), expected)
                with self.assertRaisesRegex(ValueError, "exact reviewed current sources"):
                    cli.qualify(output, workers)
                invoke.assert_not_called()
                binding.assert_not_called()
            self.assertFalse(output.exists())

    def test_current_offsets_inverse_cannot_be_replaced_by_prior_lookup_qualification(self):
        from hia.tests import worker_audit_original as original
        with patch.object(original, "original_audit_binding") as binding:
            with self.assertRaisesRegex(ValueError, "exact reviewed current sources"):
                cli.strict_binding({})
            binding.assert_not_called()
        reviewed = {name: {"bytes": 1, "sha256": "0" * 64} for name in cli.REVIEWED_PATHS}
        reviewed.update(cli.FROZEN_HELPERS)
        current = {"active_file_bytes": 1, "active_file_sha256": "0" * 64,
                   "lookup_projection_applied": True,
                   "index_validation_projection_applied": True, "query_projection_applied": True}
        actual_root = cli.query.ROOT
        with patch.object(cli, "ROOT", actual_root), patch.object(cli, "REVIEWED", reviewed), \
                patch.object(cli.lookup, "__file__", str(actual_root / "hia/platform/worker_decisions/audit_lookup_cli.py")), \
                patch.object(cli.validation, "__file__", str(actual_root / "hia/platform/worker_decisions/audit_index_validation_cli.py")), \
                patch.object(original, "original_audit_binding", return_value=current), \
                patch.object(cli.lookup, "qualify") as old_run, \
                patch.object(cli.lookup, "strict_binding") as old_binding:
            with self.assertRaisesRegex(ValueError, "strict current query offsets consumer inverse"):
                cli.strict_binding(reviewed)
            current["query_offsets_projection_applied"] = True
            self.assertEqual(cli.strict_binding(reviewed), current)
            old_run.assert_not_called()
            old_binding.assert_not_called()

    def test_all_twenty_one_reviewed_sources_and_seven_frozen_helpers_are_required(self):
        self.assertEqual(len(cli.REVIEWED_PATHS), 21)
        self.assertEqual(len(cli.FROZEN_HELPERS), 7)
        self.assertEqual(len(cli.SOURCE_PATHS), len(set(cli.SOURCE_PATHS)))
        self.assertTrue(cli.REVIEWED_PATHS <= set(cli.SOURCE_PATHS))
        reviewed = {name: {"bytes": 1, "sha256": "0" * 64} for name in cli.REVIEWED_PATHS}
        reviewed.update(cli.FROZEN_HELPERS)
        with patch.object(cli, "REVIEWED", reviewed):
            cli.validate_reviewed(reviewed)
            for name in cli.REVIEWED_PATHS:
                changed = copy.deepcopy(reviewed)
                changed[name]["sha256"] = "1" * 64
                with self.assertRaisesRegex(ValueError, "exact reviewed current sources"):
                    cli.validate_reviewed(changed)

    def test_actual_qualification_is_current_and_original_fixture_oracles_stay_frozen(self):
        self.assertIsNot(cli.qualify, cli.lookup.qualify)
        self.assertIsNot(cli.strict_binding, cli.lookup.strict_binding)
        for name in ("success_fixture", "refusal_fixture", "spec_list", "query_value",
                     "prepare_fixture", "validate_fixture", "refusal_diagnostic"):
            self.assertIs(getattr(cli, name), getattr(cli.lookup, name))
        self.assertEqual(cli.SUCCESS_SCENARIOS, cli.lookup.SUCCESS_SCENARIOS)
        self.assertEqual(cli.REFUSAL_SCENARIOS, cli.lookup.REFUSAL_SCENARIOS)
        self.assertEqual((len(cli.SUCCESS_SCENARIOS), len(cli.REFUSAL_SCENARIOS)), (51, 65))
        self.assertEqual((cli.SUCCESS_INVOCATIONS, cli.REFUSAL_INVOCATIONS), (306, 130))
        self.assertEqual(cli.QUERY_NAMES, ("task-hit", "task-missing", "fingerprint-hit"))


if __name__ == "__main__":
    unittest.main()
