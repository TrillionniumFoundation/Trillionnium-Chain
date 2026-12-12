#!/usr/bin/env python3
"""Read the complete current CPQ matrix; missing/cancelled records never pass.

The result concerns complete original commands and source-bound logs. It does
not confer a native profile, independent implementation or whole-chain PQ
qualification. Artifact bytes are observations from this Hosted run, not a
cryptographic attestation of an untrusted execution host.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys

import run_cpq1_historical_controls_v4 as historical_controls

import cpq1_metadata_current_v1 as migration
import cpq1_provider_current_gate_v4 as current_gate
import check_pq_source_provider_candidate_v4 as provider_module
import run_cpq1_shard_v4 as shard_module
from run_cpq1_shard_v4 import SCHEMA as SHARD_SCHEMA, PROVIDER_ENV

SELF = "scripts/ci/check_cpq1_shards_v4.py"
SCHEMA = "trnm-cpq1-complete-shard-observation-v4"
MAX_LOG = 64 * 1024 * 1024
MAX_JSON = 2 * 1024 * 1024
require = migration.require

def read_artifact(root, relative, limit=MAX_JSON):
    root = Path(root).absolute()
    require(root == root.resolve(strict=True), "artifact root is an alias")
    name = PurePosixPath(relative)
    require(type(relative) is str and relative and not name.is_absolute() and str(name) == relative
            and "\\" not in relative and all(x not in ("", ".", "..") for x in relative.split("/")),
            "noncanonical artifact member")
    require(type(limit) is int and 0 < limit <= MAX_LOG, "invalid artifact read bound")
    current = root
    for part in name.parts[:-1]:
        current /= part
        require(stat.S_ISDIR(current.lstat().st_mode), "nonregular artifact ancestor")
    target = root / relative
    fd = os.open(target, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_size <= limit, "nonregular or oversized artifact")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(limit + 1)
        identity = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        require(identity(before) == identity(os.fstat(fd)) == identity(target.lstat())
                and len(raw) == before.st_size, "artifact changed during bounded read")
        return raw
    finally:
        os.close(fd)

def json_artifact(root, relative):
    return migration.strict_json(read_artifact(root, relative))

def validate_source_identity(value, commit, tree, *, kind="head", candidate=None, base=None):
    candidate = commit if candidate is None and kind == "head" else candidate
    require(kind in ("head", "prospective-merge") and type(candidate) is str and re.fullmatch(r"[0-9a-f]{40}", candidate), "exact source kind/candidate required")
    require((kind == "head" and candidate == commit and base is None) or (kind == "prospective-merge" and type(base) is str and re.fullmatch(r"[0-9a-f]{40}", base)), "invalid source identity relation")
    fields = {"schema", "kind", "candidate", "tested_commit", "tested_tree", "base", "prospective_merge",
              "tracked_worktree_verified", "tests_executed_by_identity_check", "tracked_entries", "tracked_bytes"}
    require(type(value) is dict and set(value) == fields and value.get("schema") == "trnm-ci-source-v1"
            and value.get("kind") == kind and value.get("candidate") == candidate
            and value.get("tested_commit") == commit and value.get("tested_tree") == tree
            and value.get("base") == base and value.get("prospective_merge") == (commit if kind == "prospective-merge" else None)
            and value.get("tracked_worktree_verified") is True
            and value.get("tests_executed_by_identity_check") is False,
            "incomplete or different command source identity")
    require(all(type(value.get(k)) is int and value[k] > 0 for k in ("tracked_entries", "tracked_bytes")),
            "complete tracked source denominator absent")

def validate_receipt(receipt, log, label, argv, commit, tree, runner, run_id, attempt,
                     provider_environment=None, *, source_kind="head", candidate=None, base=None):
    require(type(receipt) is dict and receipt.get("schema") == "trnm-pq-native-command-v1"
            and receipt.get("status") == "command_succeeded"
            and type(receipt.get("exit_code")) is int and receipt["exit_code"] == 0,
            "command is not a complete terminal success: " + label)
    require(receipt.get("argv") == argv and receipt.get("log_file") == label + ".log", "actual argv/log owner differs")
    require(type(log) is bytes and receipt.get("log_sha256") == hashlib.sha256(log).hexdigest()
            and type(receipt.get("log_bytes")) is int and receipt["log_bytes"] == len(log), "complete log bytes/digest differ")
    require(receipt.get("before") == receipt.get("after"), "command source before/after differs or is absent")
    validate_source_identity(receipt.get("before"), commit, tree, kind=source_kind, candidate=candidate, base=base)
    require(receipt.get("whole_chain_quantum_security_qualified") is False, "command record grants qualification")
    require(type(receipt.get("elapsed_ns")) is int and receipt["elapsed_ns"] >= 0, "terminal duration absent")
    env = receipt.get("environment")
    require(type(env) is dict and env.get("GITHUB_RUN_ID") == run_id and env.get("GITHUB_RUN_ATTEMPT") == attempt
            and env.get("RUNNER_ARCH") == migration.RUNNERS[runner], "record belongs to another run/attempt/architecture")
    require(all(env.get(k) == v for k,v in migration.ENVIRONMENT.items()), "recorded original resource environment differs")
    for key in ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER"):
        require(env.get(key) in (None, ""), "unreviewed compiler flags/wrapper")
    require(env.get("RUSTC") in (None, ""), "original pinned compiler invocation overridden")
    require(type(receipt.get("cwd")) is str and Path(receipt["cwd"]).is_absolute(), "command cwd absent")
    target = env.get("CARGO_TARGET_DIR")
    require(type(target) is str and Path(target).is_absolute()
            and not Path(target).is_relative_to(Path(receipt["cwd"])), "target directory is not outside source")
    if provider_environment is not None:
        for key in ("OPENSSL_DIR", "OPENSSL_STATIC", "TRNM_PQ_OPENSSL", "TRNM_PQ_OPENSSL_SHA256", "TRNM_PQ_OPENSSL_VERSION"):
            require(env.get(key) == provider_environment[key], "native command uses another provider")
    return receipt["before"]

def validate_provider(value, profile):
    require(type(value) is dict and value.get("schema") == "trnm-ci-pq-provider-v3"
            and value.get("result") == "PREPARED_AND_SMOKE_VERIFIED" and value.get("version") == "3.5.10"
            and type(value.get("exit_code")) is int and value["exit_code"] == 0
            and value.get("last_stage") == "complete", "provider did not complete its original preparation")
    for key in ("source_digest_verified", "static_build", "ml_dsa_65_sign_verify_and_wrong_message_rejection", "backend_exported", "github_actions_reported"):
        require(value.get(key) is True, "provider prerequisite absent: " + key)
    for key in ("native_rust_pq_tests_run_by_preparation", "whole_chain_quantum_security_qualified",
                "production_activation", "independent_cryptographic_implementation_claim", "upstream_full_tests_run"):
        require(value.get(key) is False, "provider claim widened: " + key)
    require(value.get("preparation_script_sha256") == profile["provider"]["script_sha256"]
            and value.get("source_archive_sha256_expected") == profile["provider"]["archive_sha256"]
            and value.get("runner_environment_reported") == "github-hosted", "provider source/platform identity differs")
    install = value.get("install_prefix")
    require(type(install) is str and Path(install).is_absolute(), "provider install prefix absent")
    expected_paths = [install + suffix for suffix in ("/bin/openssl", "/include/openssl/opensslv.h",
                                                     "/include/openssl/configuration.h", "/lib/libcrypto.a", "/lib/libssl.a")]
    rows = value.get("native_backend_inputs")
    require(type(rows) is list and len(rows) == 5 and [r.get("path") for r in rows] == expected_paths,
            "provider CLI/header/static-library roster differs")
    require(all(type(r.get("bytes")) is int and r["bytes"] > 0 and type(r.get("sha256")) is str
                and re.fullmatch(r"[0-9a-f]{64}", r["sha256"]) for r in rows), "provider input hashes/sizes absent")
    require(value.get("cli_executable") == expected_paths[0] and value.get("cli_sha256") == rows[0]["sha256"], "provider CLI identity differs")
    require(value.get("openssl_conf") == "/dev/null" and value.get("openssl_modules") == install + "/lib/ossl-modules", "provider environment differs")
    return {"OPENSSL_DIR": install, "OPENSSL_STATIC": "1", "TRNM_PQ_OPENSSL": value["cli_executable"],
            "TRNM_PQ_OPENSSL_SHA256": value["cli_sha256"], "TRNM_PQ_OPENSSL_VERSION": "3.5.10",
            "OPENSSL_CONF": value["openssl_conf"], "OPENSSL_MODULES": value["openssl_modules"]}

def validate_shard_summary(value, profile, commit, tree, runner, shard, run_id, attempt, provider):
    rows = [r for r in profile["commands"] if r["shard"] == shard]
    labels = [r["label"] for r in rows]
    require(type(value) is dict and value.get("schema") == SHARD_SCHEMA and value.get("status") == "COMMANDS_COMPLETED",
            "shard is cancelled, incomplete or failed")
    require((value.get("source_commit"), value.get("source_tree"), value.get("runner"), value.get("runner_arch"),
             value.get("shard"), value.get("run_id"), value.get("run_attempt"))
            == (commit, tree, runner, migration.RUNNERS[runner], shard, run_id, attempt), "shard owner identity differs")
    require(value.get("profile_sha256") == migration.PROFILE_SHA256 and value.get("original_main_commands_per_arch") == 21,
            "shard profile/denominator differs")
    require(value.get("expected_labels") == value.get("started_labels") == value.get("successful_labels") == labels,
            "shard is missing, duplicating or relabelling commands")
    require(value.get("provider_environment") == provider, "seven provider exports do not match this shard")
    require(value.get("qualification") == migration.QUALIFICATION
            and all(value["qualification"][k] is False for k in migration.QUALIFICATION), "shard qualification widened")
    return rows

def metadata_binding_matches(value, profile):
    return (type(value) is dict
            and migration.canonical(value) == migration.canonical(profile["current_metadata_owner"]))

def validate_gate_result(log, commit, tree, profile, kind="head", candidate=None, base=None):
    candidate = commit if candidate is None and kind == "head" else candidate
    value = migration.strict_json(log)
    require(value.get("schema") == current_gate.SCHEMA and value.get("result") == "PASS" and value.get("status") == "HOLD"
            and value.get("source_commit") == commit and value.get("source_tree") == tree
            and value.get("source_kind") == kind and value.get("candidate_commit") == candidate
            and value.get("base_commit") == (base if kind == "prospective-merge" else None)
            and value.get("qualification") == current_gate.QUALIFICATION
            and all(v is False for v in value["qualification"].values())
            and value.get("old_V2_current_gate_accepted_changed_workflows") is False
            and value.get("old_V3_current_gate_accepted_changed_workflows") is False
            and value.get("historical_0238_overall_result") == "cancelled"
            and value.get("historical_result_transferred") is False
            and value.get("current_openssl_provider") == "3.5.10", "current V4 source guard incomplete")
    require(value.get("current_source_owner") == "CPQ-V4-METADATA-CURRENT-V1"
            and metadata_binding_matches(value.get("metadata_binding"), profile),
            "current metadata source owner is missing or different")
    migrated, provider = value.get("workflow_migration"), value.get("provider_correspondence")
    require(type(migrated) is dict and migrated.get("schema") == migration.SCHEMA
            and migrated.get("status") == "PASS_MIGRATION_BYTES_ONLY"
            and migrated.get("source_commit") == commit and migrated.get("source_tree") == tree
            and migrated.get("baseline_commit") == migration.BASELINE_COMMIT
            and migrated.get("qualification") == migration.QUALIFICATION
            and migrated.get("historical_359_evidence_transferred") is False
            and metadata_binding_matches(migrated.get("metadata_binding"), profile)
            and migrated.get("historical_v4_migration_accepted_new_metadata") is False,
            "current V4 migration observation absent")
    require(type(provider) is dict and provider.get("schema") == "trnm-pq-source-provider-candidate-result-v4"
            and provider.get("result") == "PASS" and provider.get("status") == "HOLD"
            and provider.get("source_commit") == commit and provider.get("source_tree") == tree
            and provider.get("qualification") == provider_module.QUALIFICATION,
            "fresh complete RustCrypto provider/source observation absent")
    wiring = value.get("openssl_wiring")
    require(type(wiring) is dict and wiring.get("current_workflows") == 9
            and wiring.get("current_lexical_provider_calls") == 12
            and wiring.get("current_provider_script_sha256") == migration.PROVIDER_SCRIPT_SHA256
            and wiring.get("ordinary_native_interop_executed") is False,
            "current OpenSSL source wiring observation absent")
    return {"scope": "current-V4-source-and-provider-only", "qualification": value["qualification"]}

def command_semantics(label, log, commit, tree, profile, control_count=None):
    text = log.decode("utf-8", errors="strict")
    if label in ("retained-libraries", "retained-feature-libraries", "retained-docs", "native-history", "native-history-features"):
        summaries = re.findall(r"^test result: ok\. ([0-9]+) passed; ([0-9]+) failed; ([0-9]+) ignored; ([0-9]+) measured; ([0-9]+) filtered out; finished in .+$", text, re.M)
        count = 5 if label in ("retained-libraries", "retained-feature-libraries", "retained-docs") else 1
        require(len(summaries) == count and all(row[1] == "0" for row in summaries)
                and sum(int(row[0]) for row in summaries) > 0 and "test result: FAILED" not in text,
                "complete original Cargo harness results absent")
        return {"harnesses": count, "passed": sum(int(r[0]) for r in summaries),
                "ignored": sum(int(r[2]) for r in summaries), "filtered_out": sum(int(r[4]) for r in summaries)}
    if label in ("source-integrity", "shard-source"):
        return validate_gate_result(log, commit, tree, profile)
    if label in ("current-source-contract-controls", "provider-current-contract-controls", "source-controls", "recorder-controls", "v4-controls"):
        counts = re.findall(r"^Ran ([0-9]+) tests? in [0-9.]+s$", text, re.M)
        outcomes = re.findall(r"^(?:OK(?: \(.*\))?|FAILED(?: \(.*\))?)$", text, re.M)
        require(len(counts) == 1 and int(counts[0]) > 0 and outcomes == ["OK"], "unittest roster not complete without skips/failures")
        expected = {"current-source-contract-controls": 8, "provider-current-contract-controls": 13, "v4-controls": control_count}.get(label)
        if expected is not None:
            require(int(counts[0]) == expected, "named control denominator differs")
        names = {"current-source-contract-controls": profile["test_transformations"]["scripts/ci/test_cpq1_current_gate.py"]["named_test_ids"],
                 "provider-current-contract-controls": profile["preserved_v2_control_ids"],
                 "v4-controls": profile["new_controls"]["named_test_ids"]}.get(label)
        if names is not None:
            for name in names:
                cls, method = name.split(".", 1)
                require(len(re.findall(r"^" + re.escape(method) + r" \([^\n]*" + re.escape(cls + "." + method) + r"\) \.\.\. ok$", text, re.M)) == 1,
                        "required named control did not execute exactly once")
        return {"tests_run": int(counts[0]), "skips": 0}
    if label in ("locked-graph", "locked-fuzz-graph"):
        candidates = [line for line in text.splitlines() if line.startswith('{"packages":')]
        require(len(candidates) == 1, "complete independent Cargo graph absent")
        graph = migration.strict_json(candidates[0])
        require(type(graph.get("packages")) is list and graph["packages"] and type(graph.get("resolve")) is dict
                and type(graph["resolve"].get("nodes")) is list and graph["resolve"]["nodes"], "graph metadata incomplete")
        return {"packages": len(graph["packages"]), "nodes": len(graph["resolve"]["nodes"])}
    return {"scope": "complete-original-command-and-exit-status"}

def read_command(root, directory, label, argv, context, provider=None):
    receipt = json_artifact(root, directory + "/" + label + ".json")
    log = read_artifact(root, directory + "/" + label + ".log", MAX_LOG)
    source = validate_receipt(receipt, log, label, argv, *context, provider_environment=provider)
    return receipt, log, source

def expected_artifacts(commit, attempt):
    require(type(commit) is str and re.fullmatch(r"[0-9a-f]{40}", commit)
            and type(attempt) is str and re.fullmatch(r"[0-9]+", attempt), "exact artifact owner required")
    return {f"cpq1-full-content-v4-{runner}-{shard}-{commit}-{attempt}": (runner, shard)
            for runner in migration.RUNNERS for shard in migration.SHARDS}

def validate_artifact_names(observed, expected):
    require(type(observed) is set and observed == set(expected) and len(observed) == 10,
            "missing, duplicate-domain or extra matrix artifact")

def check_matrix(root, artifacts, expected_commit, run_id, attempt, matrix_result):
    require(matrix_result == "success", "one or more Hosted matrix jobs did not succeed")
    require(all(type(x) is str and re.fullmatch(r"[0-9]+", x) for x in (run_id, attempt)), "exact run/attempt required")
    root = Path(root).absolute()
    source = migration.GitSnapshot(root)
    migration.check_execution_identity(source.commit, source.parents, expected_commit, "head", expected_commit)
    migration.checked_loaded(sys.modules[__name__], source, SELF)
    migration.checked_loaded(migration, source, migration.SELF)
    migration.checked_loaded(current_gate, source, current_gate.SELF)
    migration.checked_loaded(shard_module, source, shard_module.SELF)
    migration.checked_loaded(historical_controls, source, historical_controls.SELF)
    migration.checked_loaded(provider_module, source, "scripts/ci/check_pq_source_provider_candidate_v4.py")
    profile, raw = migration.load_profile(root)
    require(source.read(migration.PROFILE) == raw, "aggregate profile differs from tested source")
    migration.inspect_repository_workflows(root, expected_commit)
    require(migration.sha(source.read("scripts/ci/prepare_pq_provider_3510_v1.sh")) == profile["provider"]["script_sha256"], "preparation script changed")
    artifact_root = Path(artifacts).absolute()
    require(artifact_root == artifact_root.resolve(strict=True) and not artifact_root.is_relative_to(root.resolve()),
            "artifact set must be canonical and outside tested source")
    expected_names = expected_artifacts(expected_commit, attempt)
    observed_names = {p.name for p in artifact_root.iterdir()}
    validate_artifact_names(observed_names, expected_names)
    count = len(profile["new_controls"]["named_test_ids"])
    observations, source_identity = [], None
    for name, (runner, shard) in sorted(expected_names.items()):
        folder = artifact_root / name
        require(stat.S_ISDIR(folder.lstat().st_mode), "artifact is not a regular directory")
        context = (expected_commit, source.tree, runner, run_id, attempt)
        provider_meta = json_artifact(folder, "provider/pq-provider/provider.json")
        provider = validate_provider(provider_meta, profile)
        read_artifact(folder, "provider/pq-provider/build-and-smoke.log", MAX_LOG)
        _, _, provider_source = read_command(folder, "provider", "provider", ["bash", "scripts/ci/prepare_pq_provider_3510_v1.sh"], context)
        if source_identity is None:
            source_identity = provider_source
        require(provider_source == source_identity, "provider record covers different complete source bytes")
        summary = json_artifact(folder, "shard.json")
        rows = validate_shard_summary(summary, profile, expected_commit, source.tree, runner, shard, run_id, attempt, provider)
        guard_argv = ["python3", "-B", "scripts/ci/cpq1_provider_current_gate_v4.py", "--kind", "head", "--candidate", expected_commit,
                      "--expected-commit", expected_commit]
        _, guard_log, guard_source = read_command(folder, "guards", "shard-source", guard_argv, context)
        require(guard_source == source_identity, "source prerequisite covers different source bytes")
        command_semantics("shard-source", guard_log, expected_commit, source.tree, profile)
        if shard == "contracts":
            _, log, control_source = read_command(folder, "guards", "v4-controls", ["python3", "-B", "scripts/ci/test_cpq1_metadata_current_v1.py", "-v"], context)
            require(control_source == source_identity, "control prerequisite covers different source bytes")
            command_semantics("v4-controls", log, expected_commit, source.tree, profile, count)
            history_argv = ["python3", "-B", "scripts/ci/run_cpq1_historical_controls_v4.py", "--root", "@ROOT@", "--expected-commit", expected_commit, "--output", "@OUTPUT@"]
            history_receipt = json_artifact(folder, "guards/historical-controls.json")
            actual_argv = history_receipt.get("argv", [])
            require(type(actual_argv) is list and len(actual_argv) == len(history_argv), "historical invocation argv missing")
            history_argv[4] = history_receipt.get("cwd")
            target_directory = str(Path(history_receipt.get("environment", {}).get("CARGO_TARGET_DIR", "")).parent / "cpq1-full-content-v4" / "historical-controls")
            history_argv[8] = target_directory
            _, history_log, history_source = read_command(folder, "guards", "historical-controls", history_argv, context)
            require(history_source == source_identity, "historical invocation covers different current source")
            invocation = json_artifact(folder, "historical-controls/invocation.json")
            require(migration.strict_json(history_log) == invocation and invocation.get("schema") == historical_controls.SCHEMA
                    and invocation.get("status") == "HISTORICAL_CONTROLS_COMPLETED"
                    and (invocation.get("historical_commit"), invocation.get("historical_tree")) == (migration.BASELINE_COMMIT, migration.BASELINE_TREE)
                    and invocation.get("worker_sha256") == migration.sha(source.read(historical_controls.WORKER))
                    and invocation.get("invoking_commit") == expected_commit and invocation.get("invoking_tree") == source.tree
                    and invocation.get("profile_sha256") == migration.original_v4.PROFILE_SHA256
                    and type(invocation.get("worker_returncode")) is int and invocation["worker_returncode"] == 0
                    and invocation.get("qualification") == migration.QUALIFICATION, "historical invocation is incomplete/different")
            expected_outputs = {"worker.stdout", "worker.stderr", "result.json"}
            outputs = invocation.get("retained_outputs")
            require(type(outputs) is list and len(outputs) == 3 and {r.get("path") for r in outputs} == expected_outputs,
                    "historical retained log/result roster differs")
            for output in outputs:
                retained = read_artifact(folder, "historical-controls/" + output["path"], MAX_LOG)
                require(type(output.get("bytes")) is int and output["bytes"] == len(retained)
                        and output.get("sha256") == migration.sha(retained), "historical output bytes differ")
            historical_controls.validate_result(json_artifact(folder, "historical-controls/result.json"), profile)
            for path, digest in profile["historical_input_sha256"].items():
                require(migration.sha(read_artifact(folder, "historical-controls/historical-source/" + path, MAX_LOG)) == digest,
                        "historical source snapshot differs")
        actual_command_names = {p.name for p in (folder / "commands").iterdir()}
        require(actual_command_names == {r["label"] + suffix for r in rows for suffix in (".json", ".log")}, "command receipt/log roster differs")
        records = []
        for row in rows:
            receipt, log, identity = read_command(folder, "commands", row["label"], migration.command_argv(row, expected_commit), context, provider)
            if source_identity is None:
                source_identity = identity
            require(identity == source_identity, "matrix records do not cover the same complete source bytes")
            records.append({"label": row["label"], "argv": receipt["argv"], "log_bytes": len(log),
                            "log_sha256": hashlib.sha256(log).hexdigest(),
                            "observations": command_semantics(row["label"], log, expected_commit, source.tree, profile)})
        observations.append({"runner": runner, "shard": shard, "provider_cli_sha256": provider_meta["cli_sha256"], "commands": records})
    require(sum(len(r["commands"]) for r in observations) == 42, "current original-command matrix denominator differs")
    migration.inspect_repository_workflows(root, expected_commit)
    for module, path in ((sys.modules[__name__], SELF), (migration, migration.SELF),
                         (current_gate, current_gate.SELF), (shard_module, shard_module.SELF),
                         (provider_module, "scripts/ci/check_pq_source_provider_candidate_v4.py"),
                         (historical_controls, historical_controls.SELF)):
        migration.checked_loaded(module, source, path)
    source.unchanged()
    return {"schema": SCHEMA, "result": "COMPLETE_CURRENT_COMMAND_MATRIX", "status": "HOLD",
            "source_commit": source.commit, "source_tree": source.tree, "run_id": run_id, "run_attempt": attempt,
            "matrix_cells": 10, "original_main_commands_per_arch": 21, "current_main_commands_observed": 42,
            "source_integrity_argv_migration": "V2-to-V3-to-V4 explicit current-owner entry only",
            "metadata_binding": profile["current_metadata_owner"],
            "additional_original_command_argv_changes": 0,
            "historical_359_evidence_transferred": False, "separate_interop_counted_as_original_cpq": False,
            "historical_0238_overall_result": "cancelled", "historical_evidence_transferred": False,
            "shards": observations, "scope": "complete-original-command-execution-and-source-bound-log-observations",
            "qualification": dict(migration.QUALIFICATION)}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--expected-commit", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--run-attempt", required=True)
    parser.add_argument("--matrix-result", required=True)
    args = parser.parse_args()
    try:
        result = check_matrix(args.root, args.artifacts, args.expected_commit, args.run_id, args.run_attempt, args.matrix_result)
    except Exception as error:
        print(json.dumps({"schema": SCHEMA, "result": "REFUSE", "status": "HOLD", "reason": str(error),
                          "error_type": type(error).__name__, "qualification": migration.QUALIFICATION}, sort_keys=True), file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
