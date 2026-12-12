#!/usr/bin/env python3
"""Read a separate 2-architecture x head/ordered-merge ordinary interop matrix.

Original CPQ42 commands keep their own aggregate. Build-script link instructions
and named ordinary test outcomes are observations from this trusted Hosted run,
not independent binary attestation, TLS acceptance, or production qualification.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import re
import stat
import sys

import cpq1_metadata_current_v1 as migration
import cpq1_provider_current_gate_v4 as gate
import check_cpq1_shards_v4 as common
import run_cpq1_provider_interop_v4 as execution
import observe_cpq1_interop_binaries_v4 as binary_observer

SELF = "scripts/ci/check_cpq1_provider_interop_v4.py"
SCHEMA = "trnm-cpq1-separate-provider-interop-observation-v4"
require = migration.require

def expected_artifacts(candidate, attempt):
    require(re.fullmatch(r"[0-9a-f]{40}", candidate) and re.fullmatch(r"[0-9]+", attempt), "exact interop owner required")
    return {f"cpq1-provider-interop-v4-{runner}-{kind}-{candidate}-{attempt}": (runner, kind)
            for runner in migration.RUNNERS for kind in ("head", "prospective-merge")}

def validate_named_test(log, name):
    text = log.decode("utf-8")
    executions = re.findall(r"^test ([A-Za-z0-9_:]+) \.\.\. (\S+)$", text, re.M)
    summaries = re.findall(r"^test result: ([^\n]+)$", text, re.M)
    require(executions == [(name, "ok")] and len(summaries) == 1
            and re.fullmatch(r"ok\. 1 passed; 0 failed; 0 ignored; 0 measured; [0-9]+ filtered out; finished in .+", summaries[0]),
            "exact one original ordinary named test did not complete")
    return {"test": name, "passed": 1, "failed": 0, "ignored": 0}

def validate_compile_log(log, provider):
    messages = [migration.strict_json(line) for line in log.decode().splitlines() if line.startswith("{")]
    require([m.get("success") for m in messages if m.get("reason") == "build-finished"] == [True], "compile did not finish once")
    names = ("pq_openssl_native", "pq_root_v3_native")
    artifacts = [m for m in messages if m.get("reason") == "compiler-artifact"
                 and m.get("target", {}).get("name") in names and m.get("executable")]
    require(len(artifacts) == 2 and {m["target"]["name"] for m in artifacts} == set(names)
            and all(m["target"].get("kind") == ["test"] and m.get("profile", {}).get("test") is True for m in artifacts),
            "both original integration test targets must actually be present")
    links = [m for m in messages if m.get("reason") == "build-script-executed" and "openssl-sys" in m.get("package_id", "")]
    require(len(links) == 1 and all(x in links[0].get("linked_libs", []) for x in ("static=ssl", "static=crypto"))
            and "native=" + provider["OPENSSL_DIR"] + "/lib" in links[0].get("linked_paths", []),
            "native static link instructions do not identify this provider")
    return {"integration_targets": sorted(names), "openssl_sys_link_instructions": links[0],
            "independent_binary_attestation": False, "native_tests_executed_by_compile": False}

def validate_summary(value, profile, commit, tree, kind, candidate, base, runner, run_id, attempt, provider):
    labels = [r["label"] for r in profile["separate_interop"]["commands"]]
    require(type(value) is dict and value.get("schema") == execution.SCHEMA and value.get("status") == "SEPARATE_COMMANDS_COMPLETED",
            "separate interop is incomplete/cancelled/failed")
    require((value.get("source_commit"), value.get("source_tree"), value.get("source_kind"), value.get("candidate_commit"), value.get("base_commit"))
            == (commit, tree, kind, candidate, base if kind == "prospective-merge" else None), "interop source identity differs")
    require((value.get("runner"), value.get("runner_arch"), value.get("run_id"), value.get("run_attempt"))
            == (runner, migration.RUNNERS[runner], run_id, attempt), "interop job owner differs")
    require(value.get("profile_sha256") == migration.PROFILE_SHA256
            and type(value.get("original_cpq_commands_replaced")) is int and value["original_cpq_commands_replaced"] == 0,
            "separate lane relabelled original denominator")
    require(value.get("expected_labels") == value.get("started_labels") == value.get("successful_labels") == labels,
            "separate command execution incomplete")
    require(value.get("expected_observation_labels") == value.get("started_observation_labels") == value.get("successful_observation_labels") == ["binary-before-tests", "binary-after-tests"], "actual binary observations incomplete")
    require(value.get("provider_environment") == provider and value.get("qualification") == migration.QUALIFICATION
            and all(v is False for v in value["qualification"].values()), "provider environment or qualification differs")

def read_command(folder, directory, label, argv, context, provider=None):
    receipt = common.json_artifact(folder, directory + "/" + label + ".json")
    log = common.read_artifact(folder, directory + "/" + label + ".log", common.MAX_LOG)
    commit, tree, kind, candidate, base, runner, run_id, attempt = context
    identity = common.validate_receipt(receipt, log, label, argv, commit, tree, runner, run_id, attempt,
                                       provider_environment=provider, source_kind=kind, candidate=candidate, base=base)
    return receipt, log, identity

def validate_binary_report(folder, stage, report, compile_receipt, compile_log, provider_meta, provider, context):
    commit, tree, kind, candidate, base, runner, run_id, attempt = context
    require(type(report) is dict and report.get("schema") == binary_observer.SCHEMA
            and report.get("status") == "BINARY_FILES_OBSERVED" and report.get("stage") == stage,
            "binary observation incomplete")
    require((report.get("source_commit"), report.get("source_tree"), report.get("source_kind"),
             report.get("candidate_commit"), report.get("base_commit"), report.get("runner"),
             report.get("runner_arch"), report.get("run_id"), report.get("run_attempt"))
            == (commit, tree, kind, candidate, base, runner, migration.RUNNERS[runner], run_id, attempt),
            "binary observation source/job identity differs")
    target = compile_receipt["environment"]["CARGO_TARGET_DIR"]
    require(report.get("cargo_target_dir") == target and report.get("profile_sha256") == migration.PROFILE_SHA256
            and report.get("compile_log_sha256") == migration.sha(compile_log)
            and report.get("provider_environment") == provider
            and report.get("provider_inputs") == provider_meta["native_backend_inputs"], "binary/provider build identity differs")
    require(report.get("qualification") == migration.QUALIFICATION
            and all(v is False for v in report["qualification"].values())
            and all(report.get(k) is False for k in ("test_binaries_executed_by_observer", "kernel_test_process_executable_proved", "independent_binary_attestation")),
            "file observations were promoted to execution/remote attestation")
    expected = binary_observer.compile_artifacts(compile_log, Path(compile_receipt["cwd"]), Path(target))
    rows = report.get("binaries")
    require(type(rows) is list and [r.get("target") for r in rows] == list(binary_observer.TARGETS), "two ordinary binary identities required")
    members = {"report.json"}
    projected = []
    for row in rows:
        name = row["target"]
        require(row.get("path") == expected[name] and type(row.get("bytes")) is int and 0 < row["bytes"] <= binary_observer.MAX_BINARY
                and type(row.get("sha256")) is str and re.fullmatch(r"[0-9a-f]{64}", row["sha256"])
                and row.get("same_open_file_object_observed") is True, "ordinary file hash/path identity incomplete")
        prefix = row.get("elf_prefix_hex")
        require(type(prefix) is str and re.fullmatch(r"[0-9a-f]{128}", prefix)
                and row.get("elf") == binary_observer.elf_header(bytes.fromhex(prefix), migration.RUNNERS[runner]),
                "actual ELF header/machine observation differs")
        records = row.get("readelf")
        require(type(records) is list and len(records) == 2, "both original readelf outputs required")
        needed = None
        for record, (option, suffix) in zip(records, (("-h", "elf-header"), ("-d", "dynamic"))):
            argv = record.get("argv")
            require(type(argv) is list and len(argv) == 3 and argv[:2] == ["readelf", option]
                    and type(argv[2]) is str and re.fullmatch(r"/proc/self/fd/[0-9]+", argv[2])
                    and type(record.get("exit_code")) is int and record["exit_code"] == 0,
                    "readelf original command incomplete")
            for stream in ("stdout", "stderr"):
                expected_path = name + "." + suffix + "." + stream
                meta = record.get(stream)
                require(type(meta) is dict and meta.get("path") == expected_path, "readelf stream owner differs")
                contents = common.read_artifact(folder, "binary-observations/" + stage + "/" + expected_path, 1024 * 1024)
                require(type(meta.get("bytes")) is int and meta["bytes"] == len(contents)
                        and meta.get("sha256") == migration.sha(contents), "readelf full bytes differ")
                members.add(expected_path)
                if option == "-d" and stream == "stdout":
                    needed = binary_observer.needed_libraries(contents)
        require(row.get("needed_libraries") == needed, "ELF dynamic dependency observation differs")
        projected.append({key: row[key] for key in ("target", "path", "bytes", "sha256", "elf", "elf_prefix_hex", "needed_libraries")})
    directory = folder / "binary-observations" / stage
    require({p.name for p in directory.iterdir()} == members, "binary observation output roster differs")
    return projected

def check(root, artifacts, candidate, base, merged, run_id, attempt, matrix_result):
    require(matrix_result == "success", "one or more separate Hosted interop jobs did not succeed")
    require(all(type(x) is str and re.fullmatch(r"[0-9]+", x) for x in (run_id, attempt)), "exact run/attempt required")
    source = migration.GitSnapshot(root)
    merge_source = migration.GitSnapshot(root, merged)
    migration.check_execution_identity(source.commit, source.parents, candidate, "head", candidate)
    migration.check_execution_identity(merge_source.commit, merge_source.parents, merged, "prospective-merge", candidate, base)
    for module, path in ((sys.modules[__name__], SELF), (migration, migration.SELF), (gate, gate.SELF),
                         (common, common.SELF), (execution, execution.SELF), (binary_observer, binary_observer.SELF)):
        migration.checked_loaded(module, source, path)
    migration.inspect_repository_workflows(root, candidate)
    profile, raw = migration.load_profile(root)
    require(source.read(migration.PROFILE) == merge_source.read(migration.PROFILE) == raw, "head and merge use different interop contracts")
    # The lane owner/provider and unchanged ordinary test bodies must be the same
    # declared revision in both actual Git trees. Complete native source differs
    # only as declared by the actual source verifier, never inferred from head.
    for path in (*migration.ORCHESTRATION, *profile["preserved_source_sha256"]):
        require(source.read(path) == merge_source.read(path), "head/merge bound owner differs: " + path)
    artifacts = Path(artifacts).absolute()
    require(artifacts == artifacts.resolve(strict=True) and not artifacts.is_relative_to(Path(root).resolve()), "artifacts must be canonical and external")
    expected = expected_artifacts(candidate, attempt)
    require({p.name for p in artifacts.iterdir()} == set(expected), "exact four separate artifacts required")
    observations, identities = [], {}
    for name, (runner, kind) in sorted(expected.items()):
        folder = artifacts / name
        require(stat.S_ISDIR(folder.lstat().st_mode), "nonordinary artifact directory")
        tested = source if kind == "head" else merge_source
        actual_base = base if kind == "prospective-merge" else None
        context = (tested.commit, tested.tree, kind, candidate, actual_base, runner, run_id, attempt)
        provider_meta = common.json_artifact(folder, "provider/pq-provider/provider.json")
        provider = common.validate_provider(provider_meta, profile)
        common.read_artifact(folder, "provider/pq-provider/build-and-smoke.log", common.MAX_LOG)
        _, _, identity = read_command(folder, "provider", "provider", ["bash", migration.PROVIDER_SCRIPT], context)
        if kind in identities:
            require(identity == identities[kind], "architectures did not cover identical complete source for this kind")
        identities[kind] = identity
        require(common.json_artifact(folder, "source-after.json") == identity, "final source observation differs from complete command source")
        guard_argv = ["python3", "-B", "scripts/ci/cpq1_provider_current_gate_v4.py", "--kind", kind,
                      "--candidate", candidate, "--expected-commit", tested.commit]
        if kind == "prospective-merge":
            guard_argv += ["--base", base]
        _, guard_log, guard_identity = read_command(folder, "guards", "interop-source", guard_argv, context)
        require(guard_identity == identity, "interop source guard covers different bytes")
        common.validate_gate_result(guard_log, tested.commit, tested.tree, profile, kind=kind, candidate=candidate, base=actual_base)
        validate_summary(common.json_artifact(folder, "interop.json"), profile, *context[:5], runner, run_id, attempt, provider)
        rows = profile["separate_interop"]["commands"]
        require({p.name for p in (folder / "commands").iterdir()} == {r["label"] + suffix for r in rows for suffix in (".log", ".json")},
                "separate command receipt/log roster differs")
        records = []
        compiled_receipt, compiled_log = None, None
        for row in rows:
            receipt, log, command_identity = read_command(folder, "commands", row["label"], row["argv"], context, provider)
            require(command_identity == identity, "separate command source differs")
            if row.get("test"):
                detail = validate_named_test(log, row["test"])
            elif row["label"] == "compile-two-integration-targets":
                detail = validate_compile_log(log, provider)
                compiled_receipt, compiled_log = receipt, log
            elif row["label"] == "crypto-feature-graph":
                detail = common.command_semantics("locked-graph", log, tested.commit, tested.tree, profile)
            else:
                text = log.decode()
                host = "x86_64-unknown-linux-gnu" if runner == "ubuntu-24.04" else "aarch64-unknown-linux-gnu"
                require("release: 1.95.0\n" in text and "host: " + host + "\n" in text, "compiler version/host differs")
                detail = {"compiler_release": "1.95.0", "host": host}
            records.append({"label": row["label"], "argv": receipt["argv"], "log_sha256": migration.sha(log),
                            "log_bytes": len(log), "observations": detail})
        require(compiled_receipt is not None and compiled_log is not None, "compile receipt missing")
        require({p.name for p in (folder / "binary-commands").iterdir()} == {label + suffix for label in ("binary-before-tests", "binary-after-tests") for suffix in (".log", ".json")}, "two binary observation command records required")
        require({p.name for p in (folder / "binary-observations").iterdir()} == {"before-tests", "after-tests"}, "binary observation phases differ")
        runtime_root = Path(compiled_receipt["cwd"])
        evidence_root = Path(compiled_receipt["environment"]["CARGO_TARGET_DIR"]).parent / "cpq1-provider-interop-v4"
        prior_binary_identity = None
        binary_observations = []
        for stage in ("before-tests", "after-tests"):
            argv = binary_observer.command_argv(runtime_root, evidence_root, stage, tested.commit, kind, candidate, actual_base, runner)
            _, observation_log, observation_identity = read_command(folder, "binary-commands", "binary-" + stage, argv, context, provider)
            require(observation_identity == identity, "binary observer covered different complete source bytes")
            report = common.json_artifact(folder, "binary-observations/" + stage + "/report.json")
            require(migration.strict_json(observation_log) == report, "binary output differs from original recorder log")
            actual_binary_identity = validate_binary_report(folder, stage, report, compiled_receipt, compiled_log, provider_meta, provider, context)
            if prior_binary_identity is not None:
                require(actual_binary_identity == prior_binary_identity, "binary files changed between compile and ordinary tests")
            prior_binary_identity = actual_binary_identity
            binary_observations.append({"stage": stage, "binaries": actual_binary_identity, "independent_binary_attestation": False})
        observations.append({"runner": runner, "source_kind": kind, "source_commit": tested.commit,
                             "source_tree": tested.tree, "provider_cli_sha256": provider_meta["cli_sha256"], "commands": records,
                             "binary_file_observations": binary_observations})
    source.unchanged(); merge_source.unchanged()
    migration.inspect_repository_workflows(root, candidate)
    return {"schema": SCHEMA, "result": "SEPARATE_ORDINARY_INTEROP_MATRIX_COMPLETE", "status": "HOLD",
            "candidate_commit": candidate, "base_commit": base, "prospective_merge_commit": merged,
            "run_id": run_id, "run_attempt": attempt, "matrix_cells": 4,
            "ordinary_named_tests_per_cell": 2, "ordinary_named_test_executions": 8,
            "original_cpq_commands_replaced": 0, "historical_359_evidence_transferred": False,
            "metadata_binding": profile["current_metadata_owner"],
            "binary_observation_commands_per_cell": 2, "independent_binary_attestation": False,
            "observations": observations, "qualification": dict(migration.QUALIFICATION)}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--artifacts", type=Path, required=True)
    for name in ("candidate", "base", "merge", "run-id", "run-attempt", "matrix-result"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    try:
        value = check(args.root, args.artifacts, args.candidate, args.base, args.merge, args.run_id, args.run_attempt, args.matrix_result)
    except Exception as error:
        print(json.dumps({"schema": SCHEMA, "result": "REFUSE", "status": "HOLD", "reason": str(error),
                          "qualification": migration.QUALIFICATION}), file=sys.stderr)
        return 1
    print(json.dumps(value, sort_keys=True, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
