#!/usr/bin/env python3
"""Ordinary finite CI receipt/routing controls, without Git/native qualification."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
import w1_qrom_provider_ci_v4 as ci

ROOT = Path(__file__).resolve().parents[2]

class ProviderCIV4Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.roster_raw = ci.read_regular(ROOT, ci.ROSTER)
        cls.roster = ci.strict_json(cls.roster_raw)
        cls.old = ci.strict_json(ci.read_regular(ROOT, ci.OLD_ROSTER))

    def refusal(self, function, *args):
        with self.assertRaises((ci.ObservationError, OSError, ValueError)):
            function(*args)

    def named(self):
        rows = []
        for row in self.roster["suites"]:
            ids = row["tests"]
            rows.append(dict(module=row["module"], expected_ids=ids, registered_ids=list(ids),
                             started_ids=list(ids), success_ids=list(ids), passed=True,
                             tests_run=row["expected_tests"], loader_errors=[], skipped=[], failures=[],
                             errors=[], expected_failures=[], unexpected_successes=[]))
        return {"schema": "TRNM-W1-QROM-PROVIDER-NAMED-OBSERVATION4", "roster_sha256": ci.ROSTER_SHA256,
                "required_tests": self.roster["expected_tests"], "suites": rows,
                "all_named_controls_passed": True, "qualification": dict(ci.QUALIFICATION)}

    def test_actual_roster_retains_all_48_math_controls_and_new_owners(self):
        self.assertEqual(ci.sha(self.roster_raw), ci.ROSTER_SHA256)
        self.assertEqual(ci.validate_roster(self.roster, self.old), self.roster)
        self.assertEqual(sum(row["expected_tests"] for row in self.roster["suites"][:3]), 48)
        self.assertEqual([row["expected_tests"] for row in self.roster["suites"][-2:]], [25, 8])
        for change in ("missing_name", "new_name", "new_module"):
            altered = deepcopy(self.roster)
            if change == "missing_name":
                altered["suites"][0]["tests"].pop()
                altered["suites"][0]["expected_tests"] -= 1
                altered["expected_tests"] -= 1
            elif change == "new_name":
                altered["suites"][0]["tests"][0] += "_changed"
            else:
                altered["suites"][0]["module"] = "another_module"
            self.refusal(ci.validate_roster, altered, self.old)

    def test_named_receipts_require_registered_started_and_successful_exact_ids(self):
        ci.validate_named(self.named(), self.roster)
        for field in ("registered_ids", "started_ids", "success_ids"):
            for missing in (True, False):
                altered = self.named()
                if missing:
                    altered["suites"][0][field].pop()
                else:
                    altered["suites"][0][field].append(altered["suites"][0][field][0])
                self.refusal(ci.validate_named, altered, self.roster)
        altered = self.named(); altered["required_tests"] = True
        self.refusal(ci.validate_named, altered, self.roster)

    def test_named_failures_errors_skips_and_expected_failures_never_complete(self):
        for field in ("loader_errors", "skipped", "failures", "errors", "expected_failures", "unexpected_successes"):
            altered = self.named(); altered["suites"][0][field] = ["retained failure"]
            self.refusal(ci.validate_named, altered, self.roster)
        altered = self.named(); altered["suites"][0]["passed"] = False
        self.refusal(ci.validate_named, altered, self.roster)
        altered = self.named(); altered["suites"][0]["exception"] = "loader refused"
        self.refusal(ci.validate_named, altered, self.roster)

    def test_full_source_records_bind_actual_head_and_prospective_merge_separately(self):
        head, base, merge, tree = "a"*40, "b"*40, "c"*40, "d"*40
        before = {"schema": "trnm-ci-source-v1", "kind": "head", "tested_commit": head,
                  "candidate": head, "base": None, "prospective_merge": None, "tested_tree": tree,
                  "tracked_worktree_verified": True, "tests_executed_by_identity_check": False,
                  "tracked_entries": 10, "tracked_bytes": 100}
        ci.validate_source(before, deepcopy(before), "head", head, head, base)
        for field, value in (("tested_commit", merge), ("candidate", base),
                             ("tracked_worktree_verified", False), ("tracked_entries", True)):
            altered = deepcopy(before); altered[field] = value
            self.refusal(ci.validate_source, altered, altered, "head", head, head, base)
        after = deepcopy(before); after["tracked_bytes"] += 1
        self.refusal(ci.validate_source, before, after, "head", head, head, base)
        before.update(kind="prospective-merge", tested_commit=merge, base=base, prospective_merge=merge)
        ci.validate_source(before, deepcopy(before), "prospective-merge", merge, head, base)
        self.refusal(ci.validate_source, before, before, "prospective-merge", head, head, base)
        self.refusal(ci.validate_source, before, before, "prospective-merge", merge, head, "e"*40)

    def test_all_stage_outcomes_and_conclusions_are_required(self):
        good = {name: {"outcome": "success", "conclusion": "success"} for name in ci.REQUIRED_STAGES}
        self.assertEqual(ci.failed_stages(good), [])
        for stage in ci.REQUIRED_STAGES:
            absent = deepcopy(good); absent.pop(stage)
            self.assertEqual(ci.failed_stages(absent), [stage])
            for field in ("outcome", "conclusion"):
                for result in ("failure", "cancelled", "skipped"):
                    altered = deepcopy(good); altered[stage][field] = result
                    self.assertEqual(ci.failed_stages(altered), [stage])

    def test_current_structural_observations_cannot_transfer_native_or_security_authority(self):
        source, tree = "a"*40, "b"*40
        report = {"schema": "TRNM-W1-QROM-CURRENT-PROVIDER-OBSERVATION4",
                  "result": "CURRENT_PROVIDER_STRUCTURAL_REEVALUATION", "status": "HOLD",
                  "source_commit": source, "source_tree": tree, "qualification": dict(ci.QUALIFICATION),
                  "whole_worktree_source_certified": False, "native_program_executed": False,
                  "fresh_cryptographic_verification": False, "historical_positive_test_replay_established": False}
        ci.validate_structural(report, source, tree)
        for key in ci.QUALIFICATION:
            for value in (True, 0, "false"):
                altered = deepcopy(report); altered["qualification"][key] = value
                self.refusal(ci.validate_structural, altered, source, tree)
        for key in ("whole_worktree_source_certified", "native_program_executed", "fresh_cryptographic_verification",
                    "historical_positive_test_replay_established"):
            altered = deepcopy(report); altered[key] = True
            self.refusal(ci.validate_structural, altered, source, tree)
        altered = deepcopy(report); altered["source_commit"] = "c"*40
        self.refusal(ci.validate_structural, altered, source, tree)

    def test_workflow_keeps_original_v1_fixed_v2_and_current_v3_owners(self):
        raw = ci.read_regular(ROOT, ci.WORKFLOW)
        ci.validate_workflow(raw)
        blocks = ci.workflow_blocks(raw)
        self.assertEqual(ci.sha(blocks[0].encode()), ci.V1_JOB_SHA256)
        self.assertEqual(ci.sha(ci.predecessor_current_job(blocks[2]).encode()),
                         ci.HISTORICAL_CURRENT_JOB_SHA256)
        self.assertIn("--suite historical", blocks[1])
        self.assertIn("--suite current", blocks[1])
        self.assertIn("scripts/ci/w1_qrom_current_ci.py named", blocks[1])
        self.assertIn("scripts/ci/w1_qrom_current_ci.py verify", blocks[1])
        self.assertIn("source: [head, prospective-merge]", blocks[2])
        self.assertNotIn("continue-on-error", blocks[2])
        self.refusal(ci.validate_workflow, raw.replace(b"  pull_request:\n", b"  pull_request:\n    paths: [README.md]\n"))
        self.refusal(ci.validate_workflow, raw.replace(ci.HISTORICAL_V2.encode(), b"0"*40))
        self.refusal(ci.validate_workflow, raw.replace(b"--suite current", b"--suite omitted"))
        self.refusal(ci.validate_workflow, raw.replace(b"id: source_after", b"id: source_omitted"))

    def test_observation_reads_remain_bounded_regular_and_strict(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / "receipt").write_bytes(b"{}")
            self.assertEqual(ci.read_regular(root, "receipt"), b"{}")
            (root / "alias").symlink_to(root / "receipt")
            self.refusal(ci.read_regular, root, "alias")
            self.refusal(ci.read_regular, root, "../receipt")
            with (root / "oversized").open("wb") as stream:
                stream.truncate(ci.MAX_BYTES + 1)
            self.refusal(ci.read_regular, root, "oversized")
        self.refusal(ci.strict_json, '{"name":1,"name":2}')
        self.refusal(ci.strict_json, '{"name":NaN}')

if __name__ == "__main__":
    unittest.main()
