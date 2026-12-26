"""Prepare and execute the retained Node scope against both merged publications."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import re
import sys
from node_init_elf import identity, require, validate_archive
from directory_archive import validate_directory_archive
import db_metadata_archive as database
import owner_metadata_archive as ownermetadata
import path_primitives_archive as pathprimitives
import existing_owner_archive as existingowner
from qualification_common import (DIRECTORY_HEX, DIRECTORY_MANIFEST, SOURCE_SCHEMA,
                                  current_binding, metadata_consumer_binding, open_consumer_binding, path_metadata_consumer_binding, owner_lock_consumer_binding, create_consumer_binding, exists_consumer_binding, directory_permissions_consumer_binding, directory_create_all_consumer_binding, directory_metadata_consumer_binding, directory_names_consumer_binding, db_metadata_consumer_binding, owner_metadata_consumer_binding, path_primitives_consumer_binding, existing_owner_consumer_binding, existing_io_consumer_binding, mode_snapshot,
                                  HEX, INTEGRATION, MANIFEST, PLATFORM, RUSTFMT_PATHS,
                                  UNIT_ACTIVE, UNIT_CHILD, UNIT_PREFIX, Commands,
                                  actual_parent_binding, cargo_argv, environment, regular, save, snapshot,
                                  source_census, source_path, validate_source_contract, validate_fresh_tcp_inputs)
from qualify import CLI_BACKENDS, TCP_BEHAVIOR_TESTS, cargo_environment, cli_argv, git_snapshot, qualify, tool_snapshot

DESKTOP_SETTINGS = {
    "home": "/home/qian-qi",
    "rust_bin": "/home/qian-qi/.rustup/toolchains/1.95.0-x86_64-unknown-linux-gnu/bin",
    "cargo_home": "/home/qian-qi/chain-hia-913b-index-validation-cargo-home-r1",
    "hia_toolchain_root": "/home/qian-qi/chain-hia-913b-desktop-toolchain-20261222/Hepta",
    "hia_compiler": "/home/qian-qi/chain-hia-913b-desktop-toolchain-20261222/native-compiler.elf",
}

def execution_plan(root, output, settings):
    result = {"schema": "trnm.fixed4fa.node-execution-plan.v1", "checkout": str(root),
              "output": str(output), "whole_node_qualified": False,
              "scope": "original initialization/cold-recovery with existing-only boundary, database, namespace, read and schema routing, existing-only owner acquisition and ordinary canonicalize including generic long-cwd fallback, borrowed owner metadata, directory name enumeration, permissions, recursive creation, no-follow directory metadata, follow-symlink path existence, exclusive marker creation, owner open/flock, no-follow pathname metadata, marker open, descriptor metadata and separate directory sync",
              "actual_command_count": 44, "archive_members": {"initialization": 29, "directory_sync": 2, "database_metadata": 2, "owner_metadata": 2, "path_primitives": 12, "existing_owner_lock": 2},
              "profiles": {}, "cli": []}
    for mode in ("default", "selected"):
        unit = output / mode / "unit.elf"
        integration = output / mode / "integration.elf"
        result["profiles"][mode] = {
            "env": environment(settings, output, mode),
            "cargo_env": {action: cargo_environment(settings, output, mode, action)
                          for action in ("metadata", "ordinary-build", "unit-build", "integration-build", "clippy")},
            "cargo": {action: cargo_argv(root, settings["rust_bin"], mode, action)
                      for action in ("metadata", "ordinary-build", "unit-build", "integration-build", "clippy")},
            "rosters": [
                [str(unit), UNIT_PREFIX, "--list"],
                [str(unit), "--ignored", "--exact", UNIT_CHILD, "--list"],
                [str(integration), "--exact", INTEGRATION, "--list"]],
            "original_tests": [[str(unit), "--exact", name, "--nocapture", "--test-threads=1"] for name in UNIT_ACTIVE]
                              + [[str(integration), "--exact", INTEGRATION, "--nocapture", "--test-threads=1"]],
            "unit_list": [*UNIT_ACTIVE, UNIT_CHILD],
            "directly_executed_unit_list": list(UNIT_ACTIVE),
            "ignored_child": {"name": UNIT_CHILD, "execution": "only through unchanged original parent test"},
            "integration_list": [INTEGRATION],
        }
    for backend in CLI_BACKENDS:
        for creator in ("default", "selected"):
            other = "selected" if creator == "default" else "default"
            store = output / "cli" / (backend + "-" + creator + "-created") / "store"
            for mode, command in ((creator, "status"), (other, "recover")):
                result["cli"].append({"backend": backend, "mode": mode, "operation": command,
                                      "argv": cli_argv(output / mode / "ordinary.elf", command, store, backend)})
    result["rustfmt"] = [str(Path(settings["rust_bin"]) / "rustfmt"), "--edition", "2021",
                         "--config", "skip_children=true", "--check", *[str(root / name) for name in RUSTFMT_PATHS]]
    result["additional_readonly_commands"] = {
        "git_before_and_after": [["/usr/bin/git", "--no-optional-locks", *args] for args in
                                (["rev-parse", "--verify", "HEAD"], ["ls-files", "--stage", "-z"],
                                 ["status", "--porcelain=v1", "--untracked-files=no"])],
        "preflight": ["/usr/bin/bash", "scripts/project-preflight.sh", "--dev"],
        "rustc_version": [str(Path(settings["rust_bin"]) / "rustc"), "-vV"],
        "versioned_binding_regressions": [sys.executable, "-B", "-m", "unittest", "-v",
                                        "hia.tests.test_node_directory_sync_qualification",
                                        "hia.tests.test_node_initialization_current_qualification"],
    }
    result["additional_tcp_scope"] = {
        "commands": 20, "tests_per_mode": list(TCP_BEHAVIOR_TESTS),
        "profiles": ["default", "selected"], "new_native_objects": 2,
        "uses_current_original_scope_unit_artifacts": True,
        "original_44_command_scope_changed": False,
    }
    require(len(result["cli"]) == 8, "execution-plan CLI roster differs")
    return result

def prepare(root, plan_dir, run_output, settings, *, fresh_native_refs):
    root, plan_dir, run_output = Path(root), Path(plan_dir), Path(run_output)
    require(root.is_absolute() and root.resolve() == root, "checkout path is not canonical")
    for path in (plan_dir, run_output):
        require(path.is_absolute() and path.parent.resolve() == path.parent
                and not path.exists() and not path.is_relative_to(root),
                "plan/output must be new canonical external directories")
    require(plan_dir != run_output, "plan and execution directories must differ")
    require(Path(__file__).resolve() == root / PLATFORM / "qualification_controller.py",
            "controller must be the bound checkout source")
    plan_dir.mkdir(mode=0o700)
    commands = Commands(root, plan_dir)
    report = {"schema": "trnm.fixed4fa.node-prepared-plan.v1", "status": "FAIL",
              "cargo_builds": 0, "node_processes": 0, "commands": commands.records}
    try:
        native_manifest = json.loads(source_path(root, MANIFEST).read_bytes())
        validate_archive(source_path(root, HEX).read_bytes(), native_manifest)
        directory_manifest = json.loads(source_path(root, DIRECTORY_MANIFEST).read_bytes())
        validate_directory_archive(source_path(root, DIRECTORY_HEX).read_bytes(), directory_manifest)
        db_manifest_raw = source_path(root, database.DB_MANIFEST_PATH).read_bytes()
        db_manifest = json.loads(db_manifest_raw)
        database.validate_db_archive(source_path(root, database.DB_HEX_PATH).read_bytes(), db_manifest)
        require(source_path(root, database.DB_BINDING_PATH).read_bytes()
                == database.render_binding(db_manifest_raw),
                "database metadata generated Rust binding differs")
        owner_manifest_raw = source_path(root, ownermetadata.OWNER_MANIFEST_PATH).read_bytes()
        owner_manifest = json.loads(owner_manifest_raw)
        ownermetadata.validate_owner_archive(source_path(root, ownermetadata.OWNER_HEX_PATH).read_bytes(), owner_manifest)
        require(source_path(root, ownermetadata.OWNER_BINDING_PATH).read_bytes()
                == ownermetadata.render_binding(owner_manifest_raw),
                "owner metadata generated Rust binding differs")
        path_manifest_raw = source_path(root, pathprimitives.PATH_MANIFEST_PATH).read_bytes()
        path_manifest = json.loads(path_manifest_raw)
        pathprimitives.validate_path_archive(source_path(root, pathprimitives.PATH_HEX_PATH).read_bytes(), path_manifest)
        require(source_path(root, pathprimitives.PATH_BINDING_PATH).read_bytes()
                == pathprimitives.render_binding(path_manifest_raw),
                "path primitives generated Rust binding differs")
        existing_manifest_raw = source_path(root, existingowner.EXISTING_OWNER_MANIFEST_PATH).read_bytes()
        existing_manifest = json.loads(existing_manifest_raw)
        existingowner.validate_existing_owner_archive(
            source_path(root, existingowner.EXISTING_OWNER_HEX_PATH).read_bytes(), existing_manifest)
        require(source_path(root, existingowner.EXISTING_OWNER_BINDING_PATH).read_bytes()
                == existingowner.render_binding(existing_manifest_raw),
                "existing owner generated Rust binding differs")
        files = snapshot(root, source_census(root))
        binding = current_binding(root)
        validate_fresh_tcp_inputs(root, fresh_native_refs)
        contract = {"schema": SOURCE_SCHEMA, "fresh_native_refs": fresh_native_refs,
                    "files": files, "source_modes": mode_snapshot(root, files),
                    "environment": settings, "tools": tool_snapshot(settings),
                    "actual_parent": binding["actual_parent"], "merged_source_binding": binding,
                    "metadata_consumer_binding": metadata_consumer_binding(root),
                    "open_consumer_binding": open_consumer_binding(root),
                    "path_metadata_consumer_binding": path_metadata_consumer_binding(root),
                    "owner_lock_consumer_binding": owner_lock_consumer_binding(root),
                    "create_consumer_binding": create_consumer_binding(root),
                    "exists_consumer_binding": exists_consumer_binding(root),
                    "directory_permissions_consumer_binding": directory_permissions_consumer_binding(root),
                    "directory_create_all_consumer_binding": directory_create_all_consumer_binding(root),
                    "directory_metadata_consumer_binding": directory_metadata_consumer_binding(root),
                    "directory_names_consumer_binding": directory_names_consumer_binding(root),
                    "db_metadata_consumer_binding": db_metadata_consumer_binding(root),
                    "owner_metadata_consumer_binding": owner_metadata_consumer_binding(root),
                    "path_primitives_consumer_binding": path_primitives_consumer_binding(root),
                    "existing_owner_consumer_binding": existing_owner_consumer_binding(root),
                    "existing_io_consumer_binding": existing_io_consumer_binding(root),
                    }
        validate_source_contract(root, contract, native_manifest, directory_manifest,
                                 db_manifest, owner_manifest, path_manifest, existing_manifest)
        env = environment(settings, plan_dir, "default")
        Path(env["TMPDIR"]).mkdir(parents=True, mode=0o700)
        contract["git"] = git_snapshot(root, commands, env, "prepare-before")
        require(contract["git"]["head"] == contract["actual_parent"]["commit"],
                "plan HEAD differs from admitted remote parent")
        require(snapshot(root, files) == files, "sources changed during plan preparation")
        require(mode_snapshot(root, files) == contract["source_modes"],
                "source modes changed during plan preparation")
        require(current_binding(root) == binding, "merged source binding changed during plan preparation")
        require(tool_snapshot(settings) == contract["tools"], "tools changed during plan preparation")
        require(git_snapshot(root, commands, env, "prepare-after") == contract["git"],
                "Git state changed during plan preparation")
        contract_path = plan_dir / "source-contract.json"
        save(contract_path, contract)
        contract_identity = identity(contract_path.read_bytes())
        plan = execution_plan(root, run_output, settings)
        plan["source_contract"] = {"path": str(contract_path), **contract_identity}
        plan["run_command"] = [str(Path(sys.executable).resolve()), str(root / PLATFORM / "qualify.py"),
                               "--root", str(root), "--output", str(run_output),
                               "--source-contract", str(contract_path),
                               "--source-contract-sha256", contract_identity["sha256"]]
        save(plan_dir / "plan.json", plan)
        commands.reread()
        report.update(status="PREPARED_NOT_EXECUTED", source_count=len(files),
                      source_contract=plan["source_contract"], plan=identity((plan_dir / "plan.json").read_bytes()),
                      whole_node_qualified=False)
    except BaseException as error:
        report["error"] = {"type": type(error).__name__, "message": str(error)}
        save(plan_dir / "result.json", report)
        raise
    save(plan_dir / "result.json", report)
    return report

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    prep = sub.add_parser("prepare")
    prep.add_argument("--root", required=True, type=Path)
    prep.add_argument("--plan-dir", required=True, type=Path)
    prep.add_argument("--run-output", required=True, type=Path)
    prep.add_argument("--environment-json", type=Path)
    prep.add_argument("--source-admission", required=True, type=Path)
    prep.add_argument("--source-admission-sha256", required=True)
    prep.add_argument("--tcp-frame-static-result", required=True, type=Path)
    prep.add_argument("--tcp-frame-static-result-sha256", required=True)
    run = sub.add_parser("run")
    run.add_argument("--root", required=True, type=Path)
    run.add_argument("--output", required=True, type=Path)
    run.add_argument("--source-contract", required=True, type=Path)
    run.add_argument("--source-contract-sha256", required=True)
    args = parser.parse_args()
    if args.operation == "prepare":
        settings = json.loads(regular(args.environment_json).read_bytes()) if args.environment_json else DESKTOP_SETTINGS
        def reference(path, expected_sha256):
            raw = regular(path).read_bytes()
            require(re.fullmatch(r"[0-9a-f]{64}", expected_sha256) is not None
                    and identity(raw)["sha256"] == expected_sha256,
                    "fresh native/admission original digest differs")
            return {"path": str(path), "identity": identity(raw)}
        fresh = {
            "schema": "trnm.final-product-selection.native-inputs.v1", "component": "tcp_frame",
            "source_admission": reference(args.source_admission, args.source_admission_sha256),
            "static_result": reference(args.tcp_frame_static_result, args.tcp_frame_static_result_sha256),
        }
        result = prepare(args.root, args.plan_dir, args.run_output, settings, fresh_native_refs=fresh)
    else:
        require(re.fullmatch(r"[0-9a-f]{64}", args.source_contract_sha256) is not None, "invalid source contract digest")
        result = qualify(args.root, args.output, args.source_contract, args.source_contract_sha256)
    print(json.dumps({"status": result["status"], "cargo_or_node_executed": args.operation == "run"}, sort_keys=True))

if __name__ == "__main__":
    main()
