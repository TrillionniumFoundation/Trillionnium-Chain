#!/usr/bin/env python3
"""Finite metadata/receipt controls, never native or real-Git qualification.

Ordinary fixture records use synthetic identities. Whole current Git/V4 and
native execution remain separate mandatory Hosted stages, never mocked PASS.
"""
from __future__ import annotations
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import cpq1_ci_migration_v3 as migration
import check_cpq1_shards_v3 as reader
import run_cpq1_shard_v3 as runner

ROOT = Path(__file__).resolve().parents[2]

class ShardV3Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile, cls.profile_raw = migration.load_profile(ROOT)

    def refusal(self, function, *args, **kwargs):
        with self.assertRaises((ValueError, OSError, KeyError, TypeError)):
            function(*args, **kwargs)

    def identity(self):
        return {"schema": "trnm-ci-source-v1", "kind": "head", "candidate": "1" * 40,
                "tested_commit": "1" * 40, "tested_tree": "2" * 40, "base": None,
                "prospective_merge": None, "tracked_worktree_verified": True,
                "tests_executed_by_identity_check": False, "tracked_entries": 3, "tracked_bytes": 27}

    def receipt(self):
        log = b"ordinary finite fixture\n"
        value = {"schema": "trnm-pq-native-command-v1", "status": "command_succeeded", "exit_code": 0,
                 "argv": ["ordinary-fixture"], "log_file": "fixture.log", "log_bytes": len(log),
                 "log_sha256": hashlib.sha256(log).hexdigest(), "before": self.identity(), "after": self.identity(),
                 "whole_chain_quantum_security_qualified": False, "elapsed_ns": 1,
                 "cwd": "/ordinary/source", "environment": {**migration.ENVIRONMENT, "GITHUB_RUN_ID": "71",
                 "GITHUB_RUN_ATTEMPT": "2", "RUNNER_ARCH": "X64", "CARGO_TARGET_DIR": "/ordinary/target"}}
        return value, log

    def check_receipt(self, value, log):
        return reader.validate_receipt(value, log, "fixture", ["ordinary-fixture"], "1" * 40,
                                       "2" * 40, "ubuntu-24.04", "71", "2")

    def provider(self):
        install = "/ordinary/provider"
        paths = [install + s for s in ("/bin/openssl", "/include/openssl/opensslv.h", "/include/openssl/configuration.h",
                                       "/lib/libcrypto.a", "/lib/libssl.a")]
        return {"schema": "trnm-ci-pq-provider-v3", "result": "PREPARED_AND_SMOKE_VERIFIED", "version": "3.5.9",
                "exit_code": 0, "last_stage": "complete", "source_digest_verified": True, "static_build": True,
                "ml_dsa_65_sign_verify_and_wrong_message_rejection": True, "backend_exported": True,
                "github_actions_reported": True, "native_rust_pq_tests_run_by_preparation": False,
                "whole_chain_quantum_security_qualified": False, "production_activation": False,
                "independent_cryptographic_implementation_claim": False, "upstream_full_tests_run": False,
                "preparation_script_sha256": self.profile["provider"]["script_sha256"],
                "source_archive_sha256_expected": self.profile["provider"]["archive_sha256"],
                "runner_environment_reported": "github-hosted", "install_prefix": install,
                "native_backend_inputs": [{"path": p, "bytes": 1, "sha256": "3" * 64} for p in paths],
                "cli_executable": paths[0], "cli_sha256": "3" * 64,
                "openssl_conf": "/dev/null", "openssl_modules": install + "/lib/ossl-modules"}

    def test_fixed_profile_is_an_explicit_hold_scope(self):
        self.assertEqual(migration.sha(self.profile_raw), migration.PROFILE_SHA256)
        self.assertEqual(migration.validate_profile(self.profile), self.profile)
        self.assertTrue(all(v is False for v in self.profile["qualification"].values()))

    def test_actual0238_original_command_roster_is_preserved(self):
        recipe = self.profile["workflow_transformations"][".github/workflows/cpq1-full-content.yml"]
        original_jobs = recipe["changes"][1]["before"].encode()
        self.assertEqual(migration.original_command_roster(original_jobs),
                         [(r["label"], r["original_argv"]) for r in self.profile["commands"]])
        self.assertEqual(len(self.profile["commands"]), 21)

    def test_only_current_source_entry_has_an_explicit_argv_migration(self):
        changed = [r["label"] for r in self.profile["commands"] if r["original_argv"] != r["current_argv"]]
        self.assertEqual(changed, ["source-integrity"])
        for row in self.profile["commands"]:
            if row["label"] != "source-integrity":
                self.assertEqual(row["original_argv"], row["current_argv"])

    def test_every_original_label_has_exactly_one_shard_owner(self):
        rows = [r for shard in migration.SHARDS for r in runner.selected_commands(self.profile, shard)]
        self.assertEqual(len(rows), 21)
        self.assertEqual(len({r["label"] for r in rows}), 21)
        self.assertEqual([len(runner.selected_commands(self.profile, s)) for s in migration.SHARDS], [15, 3, 1, 1, 1])
        self.refusal(runner.selected_commands, self.profile, "unlisted")

    def test_duplicate_missing_and_reassigned_command_is_refused(self):
        for variant in ("duplicate", "missing", "owner"):
            value = deepcopy(self.profile)
            if variant == "duplicate": value["commands"][1] = deepcopy(value["commands"][0])
            elif variant == "missing": value["commands"].pop()
            else: value["commands"][-1]["shard"] = "contracts"
            self.refusal(migration.validate_profile, value)

    def test_native_args_and_original_quality_scope_cannot_change(self):
        for label in ("retained-libraries", "retained-feature-libraries", "native-history-features", "strict-clippy"):
            value = deepcopy(self.profile)
            row = next(r for r in value["commands"] if r["label"] == label)
            row["current_argv"].append("ordinary-extra-option")
            self.refusal(migration.validate_profile, value)

    def test_original_cancellation_and_new_budget_are_not_relabelled(self):
        value = deepcopy(self.profile); value["original_overall_result"] = "success"
        self.refusal(migration.validate_profile, value)
        value = deepcopy(self.profile); value["resources"]["new_matrix_runner_minutes_upper_bound"] = 80
        self.refusal(migration.validate_profile, value)
        value = deepcopy(self.profile); value["resources"]["timeout_minutes_per_native_job"] = 90
        self.refusal(migration.validate_profile, value)

    def test_provider_upgrade_and_qualification_are_separate(self):
        value = deepcopy(self.profile); value["provider"]["version"] = "3.5.10"
        self.refusal(migration.validate_profile, value)
        for key in self.profile["qualification"]:
            value = deepcopy(self.profile); value["qualification"][key] = True
            self.refusal(migration.validate_profile, value)

    def test_all_three_workflows_have_exact_reversible_transformations(self):
        for path, recipe in self.profile["workflow_transformations"].items():
            current = migration.read_regular(ROOT, path)
            original = current
            for row in reversed(recipe["changes"]):
                original = migration.prior.apply_exact_substitutions(original, ((row["after"].encode(), row["before"].encode()),))
            migration.compare_workflow_bytes(path, original, current, self.profile)
            self.refusal(migration.compare_workflow_bytes, path, original, current + b"# extra change\n", self.profile)

    def test_two_existing_control_imports_preserve_every_other_byte_and_id(self):
        for path in migration.TESTS:
            current = migration.read_regular(ROOT, path)
            original = migration.prior.apply_exact_substitutions(current, ((b"import cpq1_ci_migration_v3 as migration", b"import cpq1_ci_migration_v2 as migration"),))
            result = migration.compare_test_bytes(path, original, current, self.profile)
            self.assertEqual(result["named_control_count"], migration.TESTS[path][1])
            self.refusal(migration.compare_test_bytes, path, original, current + b"# extra change\n", self.profile)

    def test_original_v2_gate_profile_and_13_controls_are_frozen(self):
        for path, digest in self.profile["preserved_source_sha256"].items():
            self.assertEqual(migration.sha(migration.read_regular(ROOT, path)), digest)
        raw = migration.read_regular(ROOT, "scripts/ci/test_cpq1_provider_current_gate_v2.py")
        self.assertEqual(len(migration.named_tests(raw)), 13)

    def test_all_bound_inputs_trigger_all_three_workflows(self):
        required = (*migration.ORCHESTRATION, *self.profile["preserved_source_sha256"])
        for path in migration.WORKFLOWS:
            migration.verify_trigger_domain(migration.read_regular(ROOT, path), required)
        self.refusal(migration.verify_trigger_domain, b"on:\n  pull_request:\n    paths:\n      - ordinary.txt\n", required)

    def test_absent_or_repeated_transformations_refuse(self):
        for raw in (b"different", b"before before"):
            self.refusal(migration.prior.apply_exact_substitutions, raw, ((b"before", b"after"),))

    def test_head_and_ordered_merge_owners_remain_distinct(self):
        a, b, c = "1" * 40, "2" * 40, "3" * 40
        migration.check_execution_identity(a, [], a, "head", a)
        migration.check_execution_identity(c, [b, a], c, "prospective-merge", a, b)
        self.refusal(migration.check_execution_identity, c, [a, b], c, "prospective-merge", a, b)
        self.refusal(migration.check_execution_identity, c, [], c, "head", a)

    def test_exact_2_by_5_artifact_inventory_is_required(self):
        expected = reader.expected_artifacts("1" * 40, "2")
        self.assertEqual(len(expected), 10)
        reader.validate_artifact_names(set(expected), expected)
        missing = set(expected); missing.pop()
        self.refusal(reader.validate_artifact_names, missing, expected)
        self.refusal(reader.validate_artifact_names, set(expected) | {"old-attempt"}, expected)

    def test_complete_receipt_requires_real_before_after_and_full_log(self):
        value, log = self.receipt(); self.check_receipt(value, log)
        changed = deepcopy(value); del changed["after"]
        self.refusal(self.check_receipt, changed, log)
        self.refusal(self.check_receipt, value, log + b"changed")
        changed = deepcopy(value); changed["before"]["tracked_worktree_verified"] = False
        changed["after"] = deepcopy(changed["before"])
        self.refusal(self.check_receipt, changed, log)

    def test_cancelled_running_failed_and_boolean_exit_receipts_refuse(self):
        value, log = self.receipt()
        for status, code in (("running", None), ("command_failed", 1), ("cancelled", 0), ("command_succeeded", False)):
            changed = deepcopy(value); changed.update(status=status, exit_code=code)
            self.refusal(self.check_receipt, changed, log)

    def test_wrong_run_attempt_architecture_or_argv_refuses(self):
        value, log = self.receipt()
        for key, new in (("GITHUB_RUN_ID", "72"), ("GITHUB_RUN_ATTEMPT", "1"), ("RUNNER_ARCH", "ARM64")):
            changed = deepcopy(value); changed["environment"][key] = new
            self.refusal(self.check_receipt, changed, log)
        changed = deepcopy(value); changed["argv"] = ["other-fixture"]
        self.refusal(self.check_receipt, changed, log)

    def test_target_inside_source_and_changed_compiler_flags_refuse(self):
        value, log = self.receipt()
        for key, new in (("CARGO_TARGET_DIR", "/ordinary/source/target"), ("RUSTFLAGS", "ordinary-flag"), ("CARGO_BUILD_JOBS", "8")):
            changed = deepcopy(value); changed["environment"][key] = new
            self.refusal(self.check_receipt, changed, log)

    def test_provider_requires_original_archive_smoke_and_five_inputs(self):
        value = self.provider(); environment = reader.validate_provider(value, self.profile)
        self.assertEqual(set(environment), set(runner.PROVIDER_ENV))
        for field, new in (("source_digest_verified", False), ("ml_dsa_65_sign_verify_and_wrong_message_rejection", False),
                           ("source_archive_sha256_expected", "4" * 64), ("native_backend_inputs", value["native_backend_inputs"][:-1])):
            changed = deepcopy(value); changed[field] = new
            self.refusal(reader.validate_provider, changed, self.profile)

    def test_provider_metadata_never_becomes_native_or_production_qualification(self):
        for key in ("native_rust_pq_tests_run_by_preparation", "production_activation", "whole_chain_quantum_security_qualified"):
            changed = self.provider(); changed[key] = True
            self.refusal(reader.validate_provider, changed, self.profile)

    def test_runner_requires_all_seven_provider_exports_and_actual_architecture(self):
        env = {**migration.ENVIRONMENT, **reader.validate_provider(self.provider(), self.profile),
               "RUNNER_ARCH": "X64", "GITHUB_RUN_ID": "71", "GITHUB_RUN_ATTEMPT": "2"}
        runner.validate_environment("ubuntu-24.04", env)
        for key in runner.PROVIDER_ENV:
            changed = dict(env); del changed[key]
            self.refusal(runner.validate_environment, "ubuntu-24.04", changed)
        self.refusal(runner.validate_environment, "ubuntu-24.04-arm", env)

    def test_compile_only_and_missing_cargo_harnesses_do_not_pass(self):
        self.refusal(reader.command_semantics, "native-history-features", b"Compiling ordinary fixture\n", "1" * 40, "2" * 40, self.profile)
        line = b"test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s\n"
        self.assertEqual(reader.command_semantics("retained-libraries", line * 5, "1" * 40, "2" * 40, self.profile)["harnesses"], 5)
        self.refusal(reader.command_semantics, "retained-libraries", line * 4, "1" * 40, "2" * 40, self.profile)
        empty = line.replace(b"1 passed", b"0 passed")
        self.refusal(reader.command_semantics, "native-history", empty, "1" * 40, "2" * 40, self.profile)

    def test_unittest_skips_and_missing_named_controls_refuse(self):
        for log in (b"Ran 8 tests in 0.01s\nOK (skipped=1)\n", b"Ran 7 tests in 0.01s\nOK\n", b"Ran 8 tests in 0.01s\nOK\n"):
            self.refusal(reader.command_semantics, "current-source-contract-controls", log, "1" * 40, "2" * 40, self.profile)

    def test_matrix_cancellation_cannot_be_backfilled_by_old_success(self):
        self.refusal(reader.check_matrix, ROOT, ROOT, "1" * 40, "71", "2", "cancelled")

    def test_noncanonical_oversized_and_symlink_artifact_members_refuse(self):
        with tempfile.TemporaryDirectory(prefix="cpq-v3-ordinary-fixture-") as temporary:
            root = Path(temporary); (root / "plain").write_bytes(b"ordinary")
            self.assertEqual(reader.read_artifact(root, "plain"), b"ordinary")
            self.refusal(reader.read_artifact, root, "../plain")
            self.refusal(reader.read_artifact, root, "plain", 2)
            (root / "alias").symlink_to("plain")
            self.refusal(reader.read_artifact, root, "alias")

    def test_duplicate_json_and_nonfinite_values_refuse(self):
        for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":Infinity}'):
            self.refusal(migration.strict_json, raw)

    def test_source_and_merge_observations_cannot_replace_head_receipts(self):
        value = self.identity(); value.update(kind="prospective-merge", base="4" * 40)
        self.refusal(reader.validate_source_identity, value, "1" * 40, "2" * 40)
        value = self.identity(); value["tested_tree"] = "5" * 40
        self.refusal(reader.validate_source_identity, value, "1" * 40, "2" * 40)

    def test_partial_source_guard_cannot_replace_complete_v3_and_v4(self):
        partial = {"schema": reader.current_gate.SCHEMA, "result": "PASS", "status": "HOLD",
                   "source_commit": "1" * 40, "source_tree": "2" * 40, "source_kind": "head",
                   "candidate_commit": "1" * 40, "base_commit": None,
                   "qualification": reader.current_gate.QUALIFICATION}
        self.refusal(reader.command_semantics, "shard-source", json.dumps(partial).encode(), "1" * 40, "2" * 40, self.profile)

    def test_complete_shard_summary_requires_all_its_original_labels(self):
        provider = reader.validate_provider(self.provider(), self.profile)
        rows = runner.selected_commands(self.profile, "libraries")
        labels = [r["label"] for r in rows]
        value = {"schema": runner.SCHEMA, "status": "COMMANDS_COMPLETED", "source_commit": "1" * 40,
                 "source_tree": "2" * 40, "runner": "ubuntu-24.04", "runner_arch": "X64", "shard": "libraries",
                 "run_id": "71", "run_attempt": "2", "profile_sha256": migration.PROFILE_SHA256,
                 "original_main_commands_per_arch": 21, "expected_labels": labels, "started_labels": labels,
                 "successful_labels": labels, "provider_environment": provider, "qualification": migration.QUALIFICATION}
        args = (self.profile, "1" * 40, "2" * 40, "ubuntu-24.04", "libraries", "71", "2", provider)
        self.assertEqual(reader.validate_shard_summary(value, *args), rows)
        for status in ("RUNNING", "FAILED", "REFUSE"):
            changed = deepcopy(value); changed["status"] = status
            self.refusal(reader.validate_shard_summary, changed, *args)
        changed = deepcopy(value); changed["successful_labels"] = labels[:-1]
        self.refusal(reader.validate_shard_summary, changed, *args)

    def test_distinct_current_provider_record_cannot_fill_another_shard(self):
        value, log = self.receipt()
        provider = reader.validate_provider(self.provider(), self.profile)
        value["environment"].update({key: provider[key] for key in ("OPENSSL_DIR", "OPENSSL_STATIC", "TRNM_PQ_OPENSSL", "TRNM_PQ_OPENSSL_SHA256", "TRNM_PQ_OPENSSL_VERSION")})
        reader.validate_receipt(value, log, "fixture", ["ordinary-fixture"], "1" * 40, "2" * 40,
                                "ubuntu-24.04", "71", "2", provider)
        changed = deepcopy(provider); changed["TRNM_PQ_OPENSSL_SHA256"] = "4" * 64
        self.refusal(reader.validate_receipt, value, log, "fixture", ["ordinary-fixture"], "1" * 40, "2" * 40,
                     "ubuntu-24.04", "71", "2", changed)

    def test_runner_temp_is_resolved_in_a_run_step_not_job_env(self):
        body = migration.read_regular(ROOT, ".github/workflows/cpq1-full-content.yml").decode()
        lines = body.splitlines()
        start = lines.index("    env:") + 1
        environment = []
        for line in lines[start:]:
            if line.strip() and len(line) - len(line.lstrip()) <= 4:
                break
            environment.append(line)
        self.assertTrue(environment)
        self.assertNotIn("runner.", "\n".join(environment))
        self.assertIn('export CARGO_TARGET_DIR="$RUNNER_TEMP/cpq1-full-content-v3-target"', body)
        self.assertIn('"CARGO_TARGET_DIR=$CARGO_TARGET_DIR" >> "$GITHUB_ENV"', body)

if __name__ == "__main__":
    unittest.main()
