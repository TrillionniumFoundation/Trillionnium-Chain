#!/usr/bin/env python3
"""Ordinary report/CI contracts; fixtures do not represent a source-gate PASS."""
from __future__ import annotations

import copy
import hashlib
from pathlib import Path
import re
import unittest

import pq_provider_current_ci_v4 as gate

ROOT = Path(__file__).resolve().parents[2]


class CurrentProviderCiControls(unittest.TestCase):
    def setUp(self):
        self.report = {"schema": gate.SCHEMA, "result": "PASS", "status": "HOLD",
                       "source_commit": "1" * 40, "source_tree": "2" * 40,
                       "provider_correspondence": {"fixture_only": True, "all_entries_and_edges_read": True},
                       "qualification": dict(gate.provider.QUALIFICATION)}

    def test_exact_current_report_requires_fresh_complete_result(self):
        raw = gate.historical.canonical(self.report)
        self.assertEqual(gate.verify_report(raw, copy.deepcopy(self.report)), self.report)
        changed = copy.deepcopy(self.report)
        changed["provider_correspondence"]["all_entries_and_edges_read"] = False
        with self.assertRaisesRegex(ValueError, "fresh complete inspection"):
            gate.verify_report(raw, changed)

    def test_changed_source_identity_or_qualification_is_refused(self):
        for field, value in (("source_commit", "3" * 40), ("source_tree", "4" * 40),
                             ("qualification", {**gate.provider.QUALIFICATION, "production_activation": True})):
            with self.subTest(field=field):
                changed = {**self.report, field: value}
                with self.assertRaises(ValueError):
                    gate.verify_report(gate.historical.canonical(changed), self.report)
        with self.assertRaisesRegex(ValueError, "unsupported scope/qualification"):
            bad = {**self.report, "qualification": {**gate.provider.QUALIFICATION, "production_activation": True}}
            gate.verify_report(gate.historical.canonical(bad), bad)

    def test_duplicate_json_key_is_refused(self):
        raw = gate.historical.canonical(self.report)
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            gate.verify_report(b'{"status":"PASS",' + raw[1:], self.report)

    def test_every_required_stage_must_succeed(self):
        complete = {name: "success" for name in gate.STAGES}
        gate.require_stages(complete)
        for name in sorted(gate.STAGES):
            for outcome in ("failure", "skipped", "cancelled", "", None):
                with self.subTest(stage=name, outcome=outcome):
                    with self.assertRaisesRegex(ValueError, "did not succeed"):
                        gate.require_stages({**complete, name: outcome})

    def test_extra_stage_cannot_replace_a_required_stage(self):
        complete = {name: "success" for name in gate.STAGES}
        for name in sorted(gate.STAGES):
            changed = {key: value for key, value in complete.items() if key != name}
            with self.assertRaisesRegex(ValueError, "stage roster"):
                gate.require_stages(changed)
            with self.assertRaisesRegex(ValueError, "stage roster"):
                gate.require_stages({**changed, "unrelated": "success"})

    def test_historical_report_cannot_be_relabelled_current(self):
        history = {**self.report, "schema": gate.HISTORY_SCHEMA,
                   "historical_commit": gate.provider.BASE_COMMIT,
                   "historical_tree": gate.provider.BASE_TREE,
                   "original_v2_report": {"source_revision_bound": False, "fixture_only": True}}
        self.assertEqual(gate.verify_report(gate.historical.canonical(history), history), history)
        with self.assertRaisesRegex(ValueError, "fresh complete inspection"):
            gate.verify_report(gate.historical.canonical(history), self.report)

    def control_record(self):
        names = list(gate.REQUIRED_CONTROLS)
        return {"schema": gate.CONTROL_SCHEMA, "source_commit": "1" * 40,
                "status": "PASS_METADATA_ONLY", "required_tests": len(names), "required_ids": names,
                "registered_ids": names, "started_ids": names, "success_ids": names,
                "tests_run": len(names), "qualification": dict(gate.provider.QUALIFICATION),
                **{field: [] for field in ("loader_errors", "failures", "errors", "skips",
                                           "expected_failures", "unexpected_successes")}}

    def test_named_controls_require_every_started_successful_id(self):
        original = self.control_record()
        gate.require_named(original, "1" * 40)
        for field in ("registered_ids", "started_ids", "success_ids"):
            for names in (original[field][:-1], original[field] + original[field][:1], []):
                with self.subTest(field=field, count=len(names)):
                    with self.assertRaisesRegex(ValueError, "omit or repeat"):
                        gate.require_named({**original, field: names}, "1" * 40)
        with self.assertRaisesRegex(ValueError, "scope differs"):
            gate.require_named(original, "2" * 40)

    def test_skips_failures_and_expected_failures_are_not_success(self):
        original = self.control_record()
        for field in ("loader_errors", "failures", "errors", "skips", "expected_failures", "unexpected_successes"):
            with self.subTest(field=field):
                with self.assertRaisesRegex(ValueError, "unsuccessful or incomplete"):
                    gate.require_named({**original, field: ["fixture observation"]}, "1" * 40)

    def test_workflow_retains_original_controls_clock_and_source_binding(self):
        body = (ROOT / ".github/workflows/pq-corpus-current-source-v2.yml").read_text()
        required = (
            "name: PQ current provider v4 and fixed V2 history\n", "  current-provider-v4:\n",
            "    timeout-minutes: 10\n", "          fetch-depth: 0\n",
            "trnm-pq-current-source-job-clock-v1", '"operation_budget_seconds": 540',
            '"original_job_timeout_seconds": 600', '"retention_reserve_seconds": 60',
            "python3 scripts/ci/run_pq_fixture_tmpfs_v1.py", "--fixture-receipt", "--job-clock",
            "python3 scripts/ci/pq_provider_current_ci_v4.py controls", "python3 scripts/ci/pq_provider_current_ci_v4.py historical",
            "python3 scripts/ci/pq_provider_current_ci_v4.py current", "python3 scripts/ci/pq_provider_current_ci_v4.py finalize",
            "python3 scripts/refresh_distributed_source_inventory.py --check",
            'cmp "$CURRENT_CORPUS_OUT/source-before.json" "$CURRENT_CORPUS_OUT/source-after.json"',
            "948770dc3cc30e242afe8981d6940780ee961784", "if: always()",
            "actions/checkout@de0fac2e4500dabe0009e67214ff5f5447ce83dd",
            "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02",
            "persist-credentials: false", "contents: read", "if-no-files-found: error",
        )
        for text in required:
            with self.subTest(text=text):
                self.assertIn(text, body)
        identifiers = re.findall(r"^        id: ([a-z_]+)$", body, re.MULTILINE)
        self.assertEqual(set(identifiers), set(gate.STAGES))
        self.assertEqual(len(identifiers), len(gate.STAGES))
        self.assertEqual(body.count("scripts/ci/verify_ci_source.py --kind head"), 2)
        for name in gate.STAGES:
            self.assertIn("steps." + name + ".outcome", body)
        self.assertNotIn("continue-on-error", body)

    def test_original_native_workflows_are_not_silently_migrated(self):
        import cpq1_metadata_current_v1 as migration
        migration.inspect_repository_workflows(ROOT)
        # Historical identity and old-command assertions remain unchanged.
        body = migration.historical_workflow(ROOT, ".github/workflows/pon-pq-system-continuation.yml")
        self.assertEqual(hashlib.sha256(body).hexdigest(),
                         "f9febd55fc8416ace730988f54ee711a1ca9f99b680601ac67f7ba9362db0934")
        self.assertIn(b'pq-source python3 -B scripts/ci/cpq1_current_gate.py', body)
        self.assertEqual((len(gate.PROVIDER_TESTS), len(gate.CI_TESTS), len(gate.REQUIRED_CONTROLS)), (21, 10, 31))


if __name__ == "__main__":
    unittest.main()
