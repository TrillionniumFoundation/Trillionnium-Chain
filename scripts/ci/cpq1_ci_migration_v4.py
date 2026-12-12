#!/usr/bin/env python3
"""Explicit OpenSSL 3.5.10 current owner; historical CPQ V3/V2 stay immutable."""
from __future__ import annotations
import ast
import hashlib
from pathlib import Path
import re
import sys

import cpq1_ci_migration_v2 as prior
import cpq1_ci_migration_v3 as historical_v3

BASELINE_COMMIT = "8339b71d499afcec43d5f00c40037da8e3b4cae4"
BASELINE_TREE = "c90f28c70e5e76e3b763e9f6de62ba07f7e8b800"
SELF = "scripts/ci/cpq1_ci_migration_v4.py"
PROFILE = "config/pon/cpq1-orchestration-v4.json"
PROFILE_SHA256 = "5c21e8cfcdb1e9713f1f58185a261b9453316afbb6b1e693a6a563415da8aefe"
SCHEMA = "trnm-cpq1-explicit-ci-migration-v4"
PROVIDER_SCRIPT = "scripts/ci/prepare_pq_provider_3510_v1.sh"
OLD_PROVIDER_SCRIPT = "scripts/ci/prepare_pq_provider.sh"
PROVIDER_SCRIPT_SHA256 = "ca071784947ae74e71f75383bfad645feddab9b33d6ba2add54ad92da1fc38f7"
OLD_PROVIDER_SCRIPT_SHA256 = "ccdcf7e8bb9871607c73adc78624a607b616c227b7fe581b96c48761a3805bfa"
ARCHIVE_SHA256 = "809c73022dfbda5dc7c6c6908cb838d59cbbace61c02f4e6b5cbf0b3c456ca03"
OLD_ARCHIVE_SHA256 = "603f5602e2eef00d77fbd429d34dcd5822bb301757a1bc9cdb24c670f1eb859a"
WORKFLOWS = {'.github/workflows/cpq1-full-content.yml': 'ac3c86e0ede1278b91c31162d11eeec6fdb89742a8abdf659fa3600d44f24aee', '.github/workflows/pon-pq-system-continuation.yml': '254e2d07d5025f27a702e18eb251299e3a7113fad1e46e7df16c656eab193bd9', '.github/workflows/pon-throughput-evidence.yml': 'a8e3748fab3795b21c83b4e02703f67afc1f9a96194ecb29b34791cb83c9dfd2', '.github/workflows/trnm-required-baseline.yml': 'a93a36bf4a93f078b162403825ea45d92dc4a34989f678125bdbc928662da844', '.github/workflows/pon-recent-batch-acceptance.yml': '9f7d8316034c013e78f8c4b0105c8c75ecf9c642ac57a827a7f8e4f57a0e77b7', '.github/workflows/pon-branch-encoding-acceptance.yml': '11fa74a841c9db70ccfebd50f414a56a18585a6b1552d029a3c6f61b67542704', '.github/workflows/pon-baseline-diagnostic-readback.yml': 'b4df34292121c03dad051571ad14d09f2e4e7ad6d2b54d45ca905d2c4a7c0bdf', '.github/workflows/pon-original-workspace-large-state-cpu.yml': '4656a4ba72eb3187e5fef3d648532a12e95d2fc776e5980a0af70fdff39df3c0', '.github/workflows/pon-w1-work-security.yml': 'd0aecad58f736b02a3a7225934ce385c75e1e2047bce12b8531b73d0797931df'}
TESTS = {'scripts/ci/test_cpq1_current_gate.py': ('4af8dda2f147e1c05bce76f2e92c6d384a6ddc8ec1ce338e658b37645ae6fc02', 8), 'scripts/ci/test_pq_provider_current_ci_v4.py': ('e0aa02785cdd5da44a2a680470947ff3db0719bd60bf99ad7afae245c4db6886', 10)}
NEW_PATHS = ('scripts/ci/cpq1_ci_migration_v4.py', 'scripts/ci/cpq1_provider_current_gate_v4.py', 'scripts/ci/run_cpq1_shard_v4.py', 'scripts/ci/check_cpq1_shards_v4.py', 'scripts/ci/test_cpq1_shards_v4.py', 'scripts/ci/prepare_pq_provider_3510_v1.sh', 'scripts/ci/pq_provider_wiring_3510_v1.py', 'scripts/ci/run_cpq1_historical_controls_v4.py', 'scripts/ci/cpq1_historical_controls_worker_v4.py', 'scripts/ci/run_cpq1_provider_interop_v4.py', 'scripts/ci/check_cpq1_provider_interop_v4.py', 'scripts/ci/observe_cpq1_interop_binaries_v4.py', 'config/pon/cpq1-orchestration-v4.json', '.github/workflows/pon-pq-provider-interop-v4.yml')
CURRENT_MUTABLE_INPUTS = ("config/pon/pq-source-provider-candidate-v4.json",)
ORCHESTRATION = (*NEW_PATHS, *TESTS, *WORKFLOWS, *CURRENT_MUTABLE_INPUTS)
STATIC_NATIVE_TRIGGER_INPUTS = ('evidence/cell-capacity-release-dc0357-20261109/model/index.json', 'evidence/cell-capacity-release-dc0357-20261109/model/source-inputs.v2.json', 'evidence/pft-candidate-readback-20261128/SYNTHETIC_CANDIDATE.json', 'evidence/pft-historical-selected-readout-20261128/HISTORICAL_CANDIDATE.json', 'evidence/pft-native-loader-20261128/SYNTHETIC_EXPECTED.json', 'evidence/pft-native-loader-20261128/SYNTHETIC_FEATURES.json', 'evidence/pft-selected-inspection-20261128/SYNTHETIC_BINDING_EXPECTED.json', 'evidence/pft-selected-owner-controls-20261128/SYNTHETIC_OWNER_FIXTURE.json', 'evidence/pft-selected-readout-20261128/SYNTHETIC_OWNER_FIXTURE.json', 'formal/pon-nakamoto-v1/q4_reference_go/q4-reference-development-vector.json', 'formal/pon-nakamoto-v1/vectors/accepted-block/expected.json', 'formal/pon-nakamoto-v1/vectors/accepted-block/header.bin', 'formal/pon-nakamoto-v1/vectors/accepted-block/post-state.json', 'formal/pon-nakamoto-v1/vectors/accepted-block/transaction.bin', 'formal/pon-nakamoto-v1/vectors/accepted-block/work.bin', 'formal/pon-nakamoto-v1/vectors/cell-complete-version-v1.json', 'formal/pon-nakamoto-v1/vectors/cell-dependency-closure-v1.json', 'formal/pon-nakamoto-v1/vectors/cell-discovery-epoch-v3.json', 'formal/pon-nakamoto-v1/vectors/cell-model-root-v1.json', 'formal/pon-nakamoto-v1/vectors/cell-storage-owner-vectors-v1.json', 'formal/pon-nakamoto-v1/vectors/cell-version-content-v2.json', 'formal/pon-nakamoto-v1/vectors/cell-version-retention-v3.json', 'formal/pon-nakamoto-v1/vectors/consensus-arithmetic-v1.json', 'formal/pon-nakamoto-v1/vectors/consensus-domain-v2.json', 'formal/pon-nakamoto-v1/vectors/evaluation-quorum-v2.json', 'formal/pon-nakamoto-v1/vectors/header.bin', 'formal/pon-nakamoto-v1/vectors/model-evolution-v5.json', 'formal/pon-nakamoto-v1/vectors/model-task-windows-v1.json', 'formal/pon-nakamoto-v1/vectors/model-task-windows-v1.manifest.json', 'formal/pon-nakamoto-v1/vectors/quantum-daa-asert-bchn-v1.json', 'formal/pon-nakamoto-v1/vectors/work.bin', 'tests/fixtures/cell-content-graph-v3/vectors.json', 'tests/fixtures/cpq1-content-v1/vectors.json', 'tests/vectors/pon/native-growth-reference-v2.json')
SOURCE_TRIGGER_INPUTS_SHA256 = "a7550e40a7f895043a1da8f8e3ece952cf4d310ae9d27753239d1d07a1f0abd2"
SHARDS = historical_v3.SHARDS
RUNNERS = historical_v3.RUNNERS
ENVIRONMENT = historical_v3.ENVIRONMENT
QUALIFICATION = {**historical_v3.QUALIFICATION,
                 "openssl_3510_rust_interop_qualified_by_metadata": False,
                 "historical_359_evidence_transferred": False}
require = prior.require
MigrationError = prior.MigrationError
GitSnapshot = prior.GitSnapshot
check_execution_identity = prior.check_execution_identity
sha = historical_v3.sha
strict_json = historical_v3.strict_json
read_regular = historical_v3.read_regular
checked_loaded = historical_v3.checked_loaded
named_tests = historical_v3.named_tests
command_argv = historical_v3.command_argv
HISTORICAL_CONTROL_PATHS = {
    "cpq-v3": ("scripts/ci/test_cpq1_shards_v3.py", 32),
    "cpq-v2": ("scripts/ci/test_cpq1_provider_current_gate_v2.py", 13),
    "provider-359": ("scripts/ci/test_pq_provider_ci.py", 9),
}

def trigger_patterns(raw):
    lines = raw.decode().splitlines()
    require(lines.count("  pull_request:") + lines.count("  pull_request: {}") == 1, "PR event missing or ambiguous")
    if "  pull_request: {}" in lines:
        return ["**"]
    start = lines.index("  pull_request:") + 1
    block = []
    for line in lines[start:]:
        if line.strip() and len(line) - len(line.lstrip()) <= 2:
            break
        if line.strip() and not line.lstrip().startswith("#"):
            block.append(line)
    if not block:
        return ["**"]  # An explicit unfiltered PR event includes every input.
    require(block[0] == "    paths:" and all(x.startswith("      - ") for x in block[1:]),
            "unreviewed PR event/filter shape")
    paths = [x[len("      - "):] for x in block[1:]]
    require(paths and len(paths) == len(set(paths)), "missing or duplicate PR path pattern")
    return paths

def verify_trigger_domain(raw, paths):
    import fnmatch
    patterns = trigger_patterns(raw)
    require(all(any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns) for path in paths),
            "bound input lacks a PR trigger")

def actual_source_trigger_inputs(root):
    # Independently derive the old source domain from its preserved raw maps;
    # never infer dependency closure from the new orchestration path list.
    frozen = strict_json(read_regular(root, "config/pon/pq-cross-branch-corpus-v1.json"))
    old_current = strict_json(read_regular(root, "config/pon/pq-corpus-current-source-v2.json"))
    provider = strict_json(read_regular(root, CURRENT_MUTABLE_INPUTS[0]))
    domain = set(frozen["pinned_blobs"]) | set(old_current["additions"])
    require(len(frozen["pinned_blobs"]) == 2613 and len(old_current["additions"]) == 63
            and len(domain) == 2676, "historical trigger domain changed")
    domain.update(provider["supplemental_provider_inputs"]["inputs"])
    domain.update((provider["upstream_archive"], provider["metadata"]["gzip_path"],
                   provider["metadata"]["receipt_path"], frozen["native_network_owner_slice_v2"]["evidence"],
                   frozen["native_account_owner_slice_v1"]["evidence"]))
    domain.update(("config/pon/pq-cross-branch-corpus-v1.json", "config/pon/pq-corpus-current-source-v2.json",
                   CURRENT_MUTABLE_INPUTS[0], "PROJECT_BOUNDARY.json", "rust-toolchain.toml",
                   "scripts/project-preflight.sh", "scripts/ci/project_boundary.py",
                   "trillionnium/Cargo.toml", "trillionnium/Cargo.lock"))
    domain.update(STATIC_NATIVE_TRIGGER_INPUTS)
    return sorted(domain)

def load_profile(root):
    raw = read_regular(root, PROFILE)
    require(sha(raw) == PROFILE_SHA256, "unreviewed CPQ V4 profile")
    value = strict_json(raw)
    validate_profile(value)
    return value, raw

def validate_profile(value):
    require(type(value) is dict and value.get("schema") == "trnm-cpq1-orchestration-profile-v4"
            and value.get("status") == "HOLD"
            and value.get("scope") == "current-3510-source-and-original-command-records; separate-interop-lane",
            "V4 profile scope differs")
    require((value.get("baseline_commit"), value.get("baseline_tree")) == (BASELINE_COMMIT, BASELINE_TREE),
            "actual8339 baseline identity differs")
    require(value.get("historical_v3_profile_sha256") == historical_v3.PROFILE_SHA256
            and value.get("historical_359_evidence_transferred") is False,
            "historical V3 owner/evidence relabelled")
    require(value.get("runner_architectures") == RUNNERS and value.get("shards") == list(SHARDS)
            and value.get("source_kind") == "head", "original CPQ matrix differs")
    require(value.get("orchestration_paths") == list(ORCHESTRATION), "current input domain differs")
    require(value.get("qualification") == QUALIFICATION and all(x is False for x in value["qualification"].values()),
            "qualification widened")
    require(value.get("original_overall_result") == "cancelled"
            and value.get("original_complete_commands_per_arch") == 18
            and type(value["original_complete_commands_per_arch"]) is int
            and value.get("original_incomplete_commands") == ["native-history-features"]
            and value.get("original_unstarted_commands") == ["format", "strict-clippy"],
            "original0238 cancellation relabelled")
    require(value.get("resources") == {
        "timeout_minutes_per_native_job": 40, "original_matrix_runner_minutes_upper_bound": 80,
        "new_matrix_runner_minutes_upper_bound": 400, "aggregate_job_timeout_minutes": 10,
        "aggregate_cost_unchanged": False, **ENVIRONMENT}, "existing resource budgets changed")
    provider = value.get("provider")
    require(provider == {"version": "3.5.10", "script": PROVIDER_SCRIPT,
                         "script_sha256": PROVIDER_SCRIPT_SHA256, "archive_sha256": ARCHIVE_SHA256,
                         "preparations_per_arch": 5, "independent_implementation_claim": False},
            "current provider pin/owner differs")
    require(set(value.get("workflow_transformations", {})) == set(WORKFLOWS)
            and set(value.get("test_transformations", {})) == set(TESTS), "undeclared transformation domain")
    preserved = value.get("preserved_source_sha256")
    require(type(preserved) is dict and set(preserved) == set(('.github/workflows/pon-legacy-reorg-cost-20261104.yml', 'config/pon/cpq1-orchestration-v3.json', 'config/pon/cpq1-provider-current-gate-v2.json', 'config/pon/pq-corpus-current-source-v2.json', 'config/pon/pq-cross-branch-corpus-v1.json', 'scripts/ci/check_cpq1_shards_v3.py', 'scripts/ci/check_pq_research_integration.py', 'scripts/ci/check_pq_source_provider_candidate_v4.py', 'scripts/ci/cpq1_ci_migration_v2.py', 'scripts/ci/cpq1_ci_migration_v3.py', 'scripts/ci/cpq1_current_gate.py', 'scripts/ci/cpq1_provider_current_gate_v2.py', 'scripts/ci/cpq1_provider_current_gate_v3.py', 'scripts/ci/pinned_native_process.py', 'scripts/ci/pq_corpus_current_v2.py', 'scripts/ci/pq_provider_current_ci_v4.py', 'scripts/ci/pq_source_reader.py', 'scripts/ci/prepare_pq_provider.sh', 'scripts/ci/record_pq_native_command.py', 'scripts/ci/run_cpq1_shard_v3.py', 'scripts/ci/test_cpq1_provider_current_gate_v2.py', 'scripts/ci/test_cpq1_shards_v3.py', 'scripts/ci/test_pq_provider_ci.py', 'scripts/ci/verify_ci_source.py', 'trillionnium/crates/trnm-crypto-primitives/tests/pq_openssl_native.rs', 'trillionnium/crates/trnm-crypto-primitives/tests/pq_root_v3_native.rs'))
            and all(type(d) is str and re.fullmatch(r"[0-9a-f]{64}", d) for d in preserved.values()),
            "preserved history/module roster differs")
    old_profile = value.get("original_v3_commands")
    require(type(old_profile) is list and len(old_profile) == 21, "original V3 argv inventory missing")
    rows = value.get("commands")
    require(type(rows) is list and len(rows) == 21 and len({r.get("label") for r in rows}) == 21,
            "original 21 labels changed")
    for row, old in zip(rows, old_profile):
        require(set(row) == {"label", "shard", "original_argv", "current_argv"}
                and row["label"] == old["label"] and row["shard"] == old["shard"]
                and row["original_argv"] == old["original_argv"], "original command provenance changed")
        wanted = list(old["current_argv"])
        if row["label"] == "source-integrity":
            require(wanted.count("scripts/ci/cpq1_provider_current_gate_v3.py") == 1,
                    "actual V3 source-owner argv missing")
            wanted[wanted.index("scripts/ci/cpq1_provider_current_gate_v3.py")] = "scripts/ci/cpq1_provider_current_gate_v4.py"
        require(row["current_argv"] == wanted, "native/graph/quality argv changed")
    require([len([r for r in rows if r["shard"] == s]) for s in SHARDS] == [15, 3, 1, 1, 1], "original shard owners changed")
    controls = value.get("new_controls")
    require(type(controls) is dict and controls.get("path") == "scripts/ci/test_cpq1_shards_v4.py"
            and type(controls.get("sha256")) is str and re.fullmatch(r"[0-9a-f]{64}", controls["sha256"])
            and type(controls.get("named_test_ids")) is list and len(controls["named_test_ids"]) >= 20
            and controls["named_test_ids"] == sorted(set(controls["named_test_ids"])), "current controls differ")
    historical = value.get("historical_controls")
    require(type(historical) is dict and set(historical) == set(HISTORICAL_CONTROL_PATHS), "historical 32/13/9 owners differ")
    for name, (path, count) in HISTORICAL_CONTROL_PATHS.items():
        row = historical[name]
        require(set(row) == {"path", "sha256", "named_test_ids"} and row["path"] == path
                and row["sha256"] == preserved[path]
                and len(row["named_test_ids"]) == count
                and row["named_test_ids"] == sorted(set(row["named_test_ids"])), "historical control inventory differs")
    require(value.get("preserved_v2_control_ids") == historical["cpq-v2"]["named_test_ids"], "retained original13 differ")
    historical_inputs = value.get("historical_input_sha256")
    require(type(historical_inputs) is dict and set(historical_inputs) == set(('.github/workflows/cpq1-full-content.yml', '.github/workflows/pon-baseline-diagnostic-readback.yml', '.github/workflows/pon-branch-encoding-acceptance.yml', '.github/workflows/pon-pq-system-continuation.yml', '.github/workflows/pon-recent-batch-acceptance.yml', '.github/workflows/pon-throughput-evidence.yml', '.github/workflows/trnm-required-baseline.yml', 'config/pon/cpq1-orchestration-v3.json', 'config/pon/cpq1-provider-current-gate-v2.json', 'scripts/ci/check_cpq1_shards_v3.py', 'scripts/ci/check_pq_research_integration.py', 'scripts/ci/check_pq_source_provider_candidate_v4.py', 'scripts/ci/cpq1_ci_migration_v2.py', 'scripts/ci/cpq1_ci_migration_v3.py', 'scripts/ci/cpq1_current_gate.py', 'scripts/ci/cpq1_provider_current_gate_v2.py', 'scripts/ci/cpq1_provider_current_gate_v3.py', 'scripts/ci/pq_corpus_current_v2.py', 'scripts/ci/pq_source_reader.py', 'scripts/ci/prepare_pq_provider.sh', 'scripts/ci/record_pq_native_command.py', 'scripts/ci/run_cpq1_shard_v3.py', 'scripts/ci/test_cpq1_current_gate.py', 'scripts/ci/test_cpq1_provider_current_gate_v2.py', 'scripts/ci/test_cpq1_shards_v3.py', 'scripts/ci/test_pq_provider_ci.py', 'scripts/ci/test_pq_provider_current_ci_v4.py'))
            and all(type(d) is str and re.fullmatch(r"[0-9a-f]{64}", d) for d in historical_inputs.values()),
            "historical snapshot input closure differs")
    new_workflows = value.get("new_workflow_sha256")
    require(type(new_workflows) is dict and set(new_workflows) == {".github/workflows/pon-pq-provider-interop-v4.yml"}
            and all(type(d) is str and re.fullmatch(r"[0-9a-f]{64}", d) for d in new_workflows.values()), "new workflow identity domain differs")
    trigger_inputs = value.get("source_trigger_inputs")
    require(type(trigger_inputs) is list and trigger_inputs == sorted(set(trigger_inputs))
            and all(type(p) is str and p for p in trigger_inputs)
            and sha((__import__("json").dumps(trigger_inputs, separators=(",", ":")) + "\n").encode()) == SOURCE_TRIGGER_INPUTS_SHA256,
            "native/provider source-trigger domain differs")
    interop = value.get("separate_interop")
    require(interop == {'workflow': '.github/workflows/pon-pq-provider-interop-v4.yml', 'source_kinds': ['head', 'prospective-merge'], 'matrix_cells': 4, 'timeout_minutes_per_cell': 20, 'aggregate_timeout_minutes': 10, 'additional_runner_minutes_upper_bound': 90, 'ordinary_named_tests_per_cell': 2, 'original_cpq_commands_replaced': 0, 'binary_observation_stages': ['before-tests', 'after-tests'], 'binary_observation_commands_per_cell': 2, 'binary_files_uploaded': False, 'commands': [{'label': 'compiler', 'argv': ['rustc', '+1.95.0', '-Vv']}, {'label': 'crypto-feature-graph', 'argv': ['cargo', '+1.95.0', 'metadata', '--locked', '--manifest-path', 'trillionnium/Cargo.toml', '--features', 'trnm-crypto-primitives/pq-native-openssl', '--format-version', '1']}, {'label': 'compile-two-integration-targets', 'argv': ['cargo', '+1.95.0', 'test', '--locked', '--manifest-path', 'trillionnium/Cargo.toml', '-p', 'trnm-crypto-primitives', '--features', 'pq-native-openssl', '--test', 'pq_openssl_native', '--test', 'pq_root_v3_native', '--no-run', '--message-format=json']}, {'label': 'ordinary-native-frame', 'argv': ['cargo', '+1.95.0', 'test', '--locked', '--manifest-path', 'trillionnium/Cargo.toml', '-p', 'trnm-crypto-primitives', '--features', 'pq-native-openssl', '--test', 'pq_openssl_native', 'adapter_and_direct_evp_interoperate_on_the_same_native_frame', '--', '--exact', '--show-output', '--test-threads=1'], 'test': 'adapter_and_direct_evp_interoperate_on_the_same_native_frame'}, {'label': 'ordinary-native-root', 'argv': ['cargo', '+1.95.0', 'test', '--locked', '--manifest-path', 'trillionnium/Cargo.toml', '-p', 'trnm-crypto-primitives', '--features', 'pq-native-openssl', '--test', 'pq_root_v3_native', 'exact_oid_native_generation_and_cross_backend_ml87_verification_work', '--', '--exact', '--show-output', '--test-threads=1'], 'test': 'exact_oid_native_generation_and_cross_backend_ml87_verification_work'}]}, "ordinary interop commands/budgets/denominator differ")
    return value

def apply_recipe(raw, recipe):
    require(type(recipe) is dict and set(recipe) == {"baseline_sha256", "current_sha256", "changes"}, "recipe fields differ")
    require(sha(raw) == recipe["baseline_sha256"], "fixed baseline bytes differ")
    changes = recipe["changes"]
    require(type(changes) is list and 1 <= len(changes) <= 20, "finite explicit substitutions required")
    pairs = []
    for row in changes:
        require(type(row) is dict and set(row) == {"before", "after"}
                and all(type(row[k]) is str for k in row), "invalid substitution")
        pairs.append((row["before"].encode(), row["after"].encode()))
    out = prior.apply_exact_substitutions(raw, pairs)
    require(sha(out) == recipe["current_sha256"], "current recipe digest differs")
    return out

def validate_new_workflow(path, raw, profile):
    require(path in profile["new_workflow_sha256"] and sha(raw) == profile["new_workflow_sha256"][path], "new workflow bytes differ")

def restore_recipe(current, recipe):
    require(sha(current) == recipe["current_sha256"], "current bytes differ before restore")
    out = current
    for row in reversed(recipe["changes"]):
        out = prior.apply_exact_substitutions(out, ((row["after"].encode(), row["before"].encode()),))
    require(sha(out) == recipe["baseline_sha256"], "restored historical bytes differ")
    return out

def compare_workflow_bytes(path, historical, current, profile):
    require(path in WORKFLOWS and sha(historical) == WORKFLOWS[path], "actual8339 workflow identity differs")
    require(current == apply_recipe(historical, profile["workflow_transformations"][path]),
            "workflow changed outside the explicit current-provider migration")
    return {"path": path, "baseline_sha256": sha(historical), "current_sha256": sha(current)}

def assertion_ast(raw):
    return [ast.dump(n, include_attributes=False) for n in ast.walk(ast.parse(raw))
            if isinstance(n, ast.Assert) or (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                                            and n.func.attr.startswith("assert"))]

def compare_test_bytes(path, historical, current, profile):
    digest, count = TESTS[path]
    require(sha(historical) == digest, "original control bytes differ")
    wanted = prior.apply_exact_substitutions(historical, ((b"import cpq1_ci_migration_v3 as migration",
                                                         b"import cpq1_ci_migration_v4 as migration"),))
    row = profile["test_transformations"][path]
    require(current == wanted and sha(current) == row["current_sha256"] and row["baseline_sha256"] == digest,
            "existing control changed beyond one owner import")
    require(len(named_tests(current)) == count and named_tests(historical) == named_tests(current) == row["named_test_ids"]
            and assertion_ast(historical) == assertion_ast(current), "existing named assertions changed")
    return {"path": path, "named_control_count": count, "named_control_ids": named_tests(current)}

def historical_workflow(root, path):
    """Keep old fb77 literal assertions bound to the original historical owner."""
    return prior.historical_workflow(root, path)

def validate_provider_script(old, current):
    require(sha(old) == OLD_PROVIDER_SCRIPT_SHA256 and sha(current) == PROVIDER_SCRIPT_SHA256,
            "provider script is not the reviewed original/two-literal candidate")
    substitutions = ((b"readonly openssl_version='3.5.9'", b"readonly openssl_version='3.5.10'"),
                     (("readonly openssl_sha256='" + OLD_ARCHIVE_SHA256 + "'").encode(),
                      ("readonly openssl_sha256='" + ARCHIVE_SHA256 + "'").encode()))
    require(prior.apply_exact_substitutions(old, substitutions) == current, "provider change exceeds two literals")

def inspect_repository_workflows(root, expected_commit=None):
    root = Path(root).absolute()
    current, baseline = GitSnapshot(root), GitSnapshot(root, BASELINE_COMMIT)
    require((baseline.commit, baseline.tree) == (BASELINE_COMMIT, BASELINE_TREE), "fixed8339 tree differs")
    if expected_commit is not None:
        require(current.commit == expected_commit, "current workflow owner differs")
    for module, path in ((sys.modules[__name__], SELF), (prior, "scripts/ci/cpq1_ci_migration_v2.py"),
                         (historical_v3, "scripts/ci/cpq1_ci_migration_v3.py")):
        checked_loaded(module, current, path)
    profile, raw = load_profile(root)
    initial = {}
    for path in (*ORCHESTRATION, *profile["preserved_source_sha256"]):
        initial[path] = current.read(path)
        require(initial[path] == read_regular(root, path), "current input differs from Git: " + path)
    require(initial[PROFILE] == raw, "profile changed during read")
    for path, digest in profile["preserved_source_sha256"].items():
        require(initial[path] == baseline.read(path) and sha(initial[path]) == digest, "historical/guard input changed: " + path)
    old_profile = strict_json(baseline.read(historical_v3.PROFILE))
    require(sha(baseline.read(historical_v3.PROFILE)) == historical_v3.PROFILE_SHA256, "actual V3 profile differs")
    historical_v3.validate_profile(old_profile)
    require(profile["original_v3_commands"] == old_profile["commands"], "argv lineage is not actual V3")
    workflows = [compare_workflow_bytes(p, baseline.read(p), initial[p], profile) for p in WORKFLOWS]
    controls = [compare_test_bytes(p, baseline.read(p), initial[p], profile) for p in TESTS]
    for path, digest in profile["historical_input_sha256"].items():
        require(sha(baseline.read(path)) == digest, "historical snapshot input differs")
    for row in (*profile["historical_controls"].values(), profile["new_controls"]):
        require(sha(initial[row["path"]]) == row["sha256"]
                and named_tests(initial[row["path"]]) == row["named_test_ids"], "control source/IDs differ")
    validate_provider_script(initial[OLD_PROVIDER_SCRIPT], initial[PROVIDER_SCRIPT])
    for path in profile["new_workflow_sha256"]:
        validate_new_workflow(path, initial[path], profile)
    for path in WORKFLOWS:
        verify_trigger_domain(initial[path], initial)
    require(actual_source_trigger_inputs(root) == profile["source_trigger_inputs"], "actual native/provider trigger closure differs")
    verify_trigger_domain(initial[profile["separate_interop"]["workflow"]], (*initial, *profile["source_trigger_inputs"]))
    for path, value in initial.items():
        require(read_regular(root, path) == value == current.read(path), "bound current input changed during inspection")
    current.unchanged(); baseline.unchanged()
    return {"schema": SCHEMA, "status": "PASS_MIGRATION_BYTES_ONLY", "source_commit": current.commit,
            "source_tree": current.tree, "baseline_commit": BASELINE_COMMIT, "baseline_tree": BASELINE_TREE,
            "workflow_transformations": workflows, "retained_named_controls": controls,
            "original_main_commands_per_arch": 21, "explicit_source_gate_argv_migrations": 1,
            "historical_controls_owner": BASELINE_COMMIT, "historical_controls_executed_by_this_check": False,
            "current_provider": "OpenSSL-3.5.10", "historical_359_evidence_transferred": False,
            "separate_interop_native_executed_by_this_check": False, "qualification": dict(QUALIFICATION)}
