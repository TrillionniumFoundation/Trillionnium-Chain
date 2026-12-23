"""Run final functional Native checks on one clean, committed source cohort.

Preparation only until invoked with: root out final_source_manifest settings_json.
No service activation, cryptanalytic experiment, or whole-chain qualification.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import time
import traceback

PREFIX = "hia/platform/node_directory_sync_v1/"
BASE = "8089632b9307882fdade69e20d951bcdcf6d3d15"
FROZEN = "hia/platform/node_init_cleanup_v1/"
NATIVE = "trillionnium/crates/trnm-sqlite-io-boundary/native/"
NODE = "trillionnium/crates/trnm-pon-node/"
INVENTORY = NODE + "examples/support/distributed_source_inventory.rs"
HIA_SOURCES = [PREFIX + name for name in (
    "refresh_predecessor.py", "static_build.py", "qualify_node.py", "qualify.py",
    "active_read_epoch_original.py", "active_read_epoch_inverse.json",
)] + ["hia/tests/test_node_directory_sync_qualification.py",
     "hia/tests/test_active_read_epoch_original.py"]
PUBLICATIONS = [NATIVE + name for name in (
    "node_init_io_selfhost.manifest.json", "node_init_io_binding.rs",
    "node_directory_sync_selfhost.manifest.json", "node_directory_sync_binding.rs",
)]
HEXES = [NATIVE + name for name in
         ("node_init_io_selfhost.hex", "node_directory_sync_selfhost.hex")]
COMMON_KEYS = {"home", "cargo_home", "rust_bin", "hia_compiler", "hia_toolchain_root"}
ACCOUNT_NAMES = tuple("store::native_account_query_tests::" + name for name in (
    "native_account_query_dimensions_precede_any_snapshot_or_state_read",
    "native_account_query_cancellation_preserves_error_snapshot_and_exact_retry_bytes",
    "native_account_query_reads_real_nodes_and_rolls_back_callback_mutations",
    "native_account_query_final_callback_write_is_rejected_and_rolled_back",
    "native_account_query_write_then_restore_still_has_no_commit_authority",
    "native_account_query_cancel_after_write_keeps_original_error_and_rollback",
    "native_nonce_batch_dimensions_precede_database_and_preserve_single_reads",
    "native_nonce_batch_rechecks_actual_state_and_reopens_without_a_verdict_cache",
    "native_nonce_batch_arithmetic_retains_absence_bad_nonce_and_overflow_rules",
    "native_nonce_batch_tracks_signed_execution_heavier_reorg_and_cold_reopen",
    "native_nonce_batch_complete_call_observation_preserves_reference_results",
    "native_active_read_epoch_refuses_final_same_connection_row_write",
    "native_active_read_epoch_refuses_final_generation_restore",
    "native_active_read_epoch_refuses_final_foreign_commit",
    "native_active_read_epoch_preserves_readonly_and_typed_cancellation",
))
READBACK_PREFIX = "store::native_authenticated::post_write_readback::tests::"
SINGLE_TESTS = (
    ("readback-final-write", READBACK_PREFIX + "consumed_active_reader_refuses_a_last_callback_write"),
    ("readback-cancellation", READBACK_PREFIX + "original_cancellation_before_and_after_a_match_is_preserved"),
    ("readback-roles", READBACK_PREFIX + "fences::four_original_roles_are_bounded_and_a_fifth_root_never_becomes_a_receipt"),
    ("error-classification", "store::error_boundary_tests::persisted_state_bytes_and_root_are_local_but_progress_errors_keep_their_identity"),
)
INTEGRATION_NAMES = (
    "test_active_state_cancellation_does_not_publish_a_commitment_or_change_generation",
    "test_active_state_rechecks_generation_before_publishing_a_derived_snapshot",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def regular(path):
    require(path.is_absolute() and path.resolve() == path and path.is_file(),
            "Missing, noncanonical, or linked regular file: " + str(path))
    return path


def relative(root, name):
    p = Path(name)
    require(name and not p.is_absolute() and ".." not in p.parts and p.as_posix() == name,
            "Noncanonical source path: " + name)
    return regular(root / p)


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def source_snapshot(root, paths):
    result = {}
    for name in paths:
        raw = relative(root, name).read_bytes()
        # Git object identity only, to bind materialized bytes to stage 0/HEAD.
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        result[name] = {**identity(raw), "git_blob": blob}
    return result


def external_snapshot(paths):
    return {str(p): identity(regular(p).read_bytes()) for p in paths}


def git_snapshot(root, env):
    def git(*args):
        return subprocess.check_output(
            ["/usr/bin/git", "--no-optional-locks", "--no-replace-objects", *args],
            cwd=root, env=env, timeout=60)
    head = git("rev-parse", "--verify", "HEAD")
    index = git("ls-files", "--stage", "-z")
    status = git("status", "--porcelain=v1", "--untracked-files=no")
    cached = git("diff", "--cached", "--name-only", "HEAD", "--")
    require(re.fullmatch(rb"[0-9a-f]{40}\n", head), "HEAD must name one exact commit")
    require(not status and not cached, "Final validation requires committed, clean tracked inputs")
    return {"head": head.decode().strip(), "index": identity(index),
            "tracked_status": identity(status)}, index


def rust_pass(raw, expected, names=None):
    text = raw.decode("utf-8")
    summaries = re.findall(
        r"(?m)^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [0-9.]+s$",
        text)
    require(len(summaries) == 1 and summaries[0][:4] == (str(expected), "0", "0", "0"),
            "Exact Rust test count/result differs")
    actual = re.findall(r"(?m)^test ([^\s]+) \.\.\.", text)
    if names is not None:
        require(len(actual) == len(set(actual)) == expected and set(actual) == set(names),
                "Executed Rust method roster differs")
    return {"tests_passed": expected, "failed": 0, "ignored": 0, "methods": actual}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "out", "final_source_manifest", "settings_json"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    root, out = args.root.absolute(), args.out.absolute()
    require(root.resolve() == root and root.is_dir(), "Canonical checkout required")
    require(not out.exists() and out.parent.resolve() == out.parent and out.parent.is_dir()
            and out != root and root not in out.parents, "Fresh canonical external output required")
    out.mkdir(mode=0o700)
    (out / "stages").mkdir()
    sys.dont_write_bytecode = True
    results, artifacts = [], {}
    summary = {"schema": "chain-final-native-functional-v1", "status": "FAIL",
               "planned_stages": 18, "stages": results, "whole_chain_qualified": False,
               "production_activation": False, "research_targets_executed": 0}
    before = external_before = git_before = tools_before = None
    commands = None
    try:
        manifest_path = regular(args.final_source_manifest.absolute())
        settings_path = regular(args.settings_json.absolute())
        manifest_raw, settings_raw = manifest_path.read_bytes(), settings_path.read_bytes()
        publication, settings = json.loads(manifest_raw), json.loads(settings_raw)
        require(set(settings) == COMMON_KEYS | {"emission_dir", "cargo_target_root"},
                "Settings require exactly five common environment keys plus emission_dir/cargo_target_root")
        common_settings = {name: settings[name] for name in sorted(COMMON_KEYS)}
        for value in settings.values():
            require(isinstance(value, str) and Path(value).is_absolute()
                    and Path(value).resolve() == Path(value), "Settings paths must be canonical and absolute")
        build, cargo_root = Path(settings["emission_dir"]), Path(settings["cargo_target_root"])
        require(build.is_dir() and root not in build.parents and build != root,
                "External completed emission directory required")
        require(cargo_root != root and root not in cargo_root.parents, "External Cargo target required")
        rows = publication["files"]
        changed = [row["path"] for row in rows]
        require(len(changed) == len(set(changed)), "Duplicate publication source")
        require(set(HIA_SOURCES + PUBLICATIONS) <= set(changed), "Final helper/publication source set incomplete")
        embedded_text = relative(root, INVENTORY).read_text()
        embedded = re.findall(r'(?m)^        "([^"\n]+)",\n        include_bytes!', embedded_text)
        require(len(embedded) == len(set(embedded)) == embedded_text.count("include_bytes!") == 2220,
                "Frozen 2220-entry embedded inventory differs")
        contract = json.loads(relative(root, PREFIX + "active_read_epoch_inverse.json").read_bytes())
        historical = contract["historical_sources"]
        require(len(historical) == 10, "Historical ten-source roster differs")
        paths = sorted(set(embedded + changed + HIA_SOURCES + PUBLICATIONS + HEXES + list(historical) + [
            INVENTORY, FROZEN + "qualify.py", "trillionnium/Cargo.toml", "trillionnium/Cargo.lock",
            NODE + "tests/native_node.rs", "formal/pon-nakamoto-v1/vectors/header.bin",
            "formal/pon-nakamoto-v1/vectors/work.bin"]))
        before = source_snapshot(root, paths)
        for row in rows:
            require(re.fullmatch(r"[0-9a-f]{64}", row["sha256"])
                    and before[row["path"]]["sha256"] == row["sha256"],
                    "Final source manifest differs: " + row["path"])
            if "bytes" in row:
                require(before[row["path"]]["bytes"] == row["bytes"], "Final source size differs: " + row["path"])
        for name, pin in historical.items():
            require({key: before[name][key] for key in ("bytes", "sha256")} == pin,
                    "Frozen historical source differs: " + name)
        # Import the unchanged frozen environment only after its historical pin passed.
        sys.path.insert(0, str(root / FROZEN))
        spec = importlib.util.spec_from_file_location(
            "_final_native_frozen_common", root / FROZEN / "qualification_common.py")
        common = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(common)
        env = common.environment(common_settings, out, "default")
        for name in ("TMPDIR", "CARGO_TARGET_DIR"):
            Path(env[name]).mkdir(parents=True, exist_ok=True)
        git_before, index_raw = git_snapshot(root, env)
        entries = {}
        for record in index_raw.split(b"\0"):
            if record:
                metadata, name = record.split(b"\t", 1)
                mode, blob, stage = metadata.decode().split()
                require(stage == "0", "Unmerged index entry")
                entries[name.decode()] = (mode, blob)
        for name, pin in before.items():
            require(entries.get(name) in (("100644", pin["git_blob"]), ("100755", pin["git_blob"])),
                    "Source bytes are not the exact committed stage-0 object: " + name)
        frozen_hex_tree = subprocess.check_output([
            "/usr/bin/git", "--no-optional-locks", "--no-replace-objects", "ls-tree", "-z",
            BASE, "--", *HEXES], cwd=root, env=env, timeout=60)
        frozen_hexes = {}
        for record in frozen_hex_tree.split(b"\0"):
            if record:
                metadata, name = record.split(b"\t", 1)
                mode, kind, blob = metadata.decode().split()
                require(mode == "100644" and kind == "blob", "Frozen hex tree entry differs")
                frozen_hexes[name.decode()] = blob
        require(set(frozen_hexes) == set(HEXES)
                and all(before[name]["git_blob"] == blob for name, blob in frozen_hexes.items()),
                "One of the two original machine-code hex files changed")
        external_paths = [manifest_path, settings_path, regular(Path(__file__).absolute())] + [
            build / name for name in ("node_directory_sync_selfhost.manifest.json",
                "libtrnm_node_directory_sync_hia.a", "node_directory_sync_step.o",
                "node_directory_sync_transport.o")]
        external_before = external_snapshot(external_paths)
        tool_paths = [Path(settings["rust_bin"]) / name for name in
                      ("rustc", "rustdoc", "cargo", "cargo-clippy", "clippy-driver", "rustfmt")]
        tool_paths += [Path(settings["hia_compiler"]), Path(sys.executable).resolve()]
        tools_before = external_snapshot(tool_paths)
        (out / "input-source-manifest.json").write_bytes(manifest_raw)
        (out / "input-settings.json").write_bytes(settings_raw)
        (out / "git.before.index.raw").write_bytes(index_raw)
        save(out / "sources.before.json", {"git": git_before, "files": before,
             "embedded_source_count": len(embedded), "final_manifest_files": len(rows),
             "historical_sources": historical, "hexes": {name: before[name] for name in HEXES},
             "frozen_hex_reference_commit": BASE,
             "external_inputs": external_before, "tools": tools_before})
        commands = common.Commands(root, out)
        summary.update(code_head=git_before["head"], source_count=len(paths), manifest_files=len(rows))

        def check_artifacts():
            for key, item in artifacts.items():
                expected = item["identity"]
                require(common.file_identity(Path(item["path"])) == expected
                        and common.file_identity(Path(item["cargo_path"]), single_link=False) == expected,
                        "Original compiled/captured ELF changed: " + key)
            return len(artifacts)

        def checkpoint():
            current = source_snapshot(root, paths)
            changed_sources = [name for name in paths if current[name] != before[name]]
            require(not changed_sources, "Source interval changed: " + repr(changed_sources))
            observed_git, _ = git_snapshot(root, env)
            require(observed_git == git_before, "Code HEAD/index changed")
            require(external_snapshot(external_paths) == external_before, "External input/emission changed")
            return {"source_unchanged": True, "git_unchanged": True,
                    "external_inputs_unchanged": True, "unchanged_elf_count": check_artifacts()}

        def run(name, argv, stage_env, validate=None, timeout=1800):
            row = {"stage": name, "passed": False, "errors": []}
            started = time.monotonic()
            try:
                row["before"] = checkpoint()
                raw = commands.run(name, argv, stage_env, timeout=timeout)
                row["validation"] = validate(raw) if validate else {}
            except BaseException as error:
                row["errors"].append({"type": type(error).__name__, "message": str(error),
                                      "traceback": traceback.format_exc()})
            finally:
                try:
                    row["after"] = checkpoint()
                except BaseException as error:
                    row["errors"].append({"type": type(error).__name__, "message": str(error),
                                          "traceback": traceback.format_exc()})
                if commands.records and commands.records[-1]["label"] == name:
                    row["command"] = commands.records[-1]
                row["seconds"] = time.monotonic() - started
                row["passed"] = not row["errors"]
                results.append(row)
                save(out / "stages" / (name + ".json"), row)
                print(json.dumps({"stage": name, "passed": row["passed"],
                                  "validation": row.get("validation", {})}), flush=True)
            require(row["passed"], "Stage failed; original outputs retained: " + name)

        def metadata_pass(raw):
            count = len(json.loads(raw)["workspace_members"])
            require(count == 29, "Locked no-deps workspace must contain exactly 29 members")
            return {"workspace_packages": count}

        def standalone_pass(_):
            directory = out / "standalone"
            report = json.loads((directory / "report.json").read_bytes())
            require(report["status"] == "PASS" and report["source_interval_unchanged"]
                    and report["rust_tests_passed"] == 8
                    and report["current_source_controls"]["tests_passed"] == 14
                    and report["historical_source_tests"]["tests_passed"] == 2
                    and report["ordinary_node_executed"] is False
                    and report["whole_chain_native"] is False
                    and report["production_activation"] is False, "Standalone qualification contract differs")
            rust_pass((directory / "rust-execute.stdout").read_bytes(), 8)
            for label, count in (("current-source-controls", 14), ("historical-original-tests", 2)):
                raw = (directory / (label + ".stderr")).read_bytes()
                require(re.search(rb"(?m)^Ran " + str(count).encode()
                                  + rb" tests in [^\n]+\n\nOK\n\Z", raw),
                        "Exact Python source-control result differs: " + label)
            return {"rust_tests_passed": 8, "current_source_tests_passed": 14,
                    "historical_source_tests_passed": 2,
                    "report": {"path": str(directory / "report.json"),
                               **identity((directory / "report.json").read_bytes())}}

        node_out = out / "node-initialization"

        def node_pass(_):
            report_path = node_out / "result.json"
            report = json.loads(report_path.read_bytes())
            require(report["status"] == "PASS" and report["original_tests_per_profile"] == 5
                    and report["actual_cli_invocations"] == 8 and report["actual_cargo_artifacts"] == 6
                    and report["source_interval_unchanged"] and report["native_interval_unchanged"]
                    and report["whole_node_qualified"] is False
                    and report["production_activation"] is False
                    and report["research_targets_executed"] == 0
                    and set(report["modes"]) == {"default", "selected"},
                    "Original Node initialization qualification contract differs")
            for mode, result in report["modes"].items():
                require(result["strict_clippy"] == "PASS"
                        and result["executed_original_unit_tests"] == list(common.UNIT_ACTIVE)
                        and result["original_integration_tests"] == [common.INTEGRATION]
                        and set(result["artifacts"]) == {"ordinary", "unit", "integration"},
                        "Original mode roster differs: " + mode)
                for role, item in result["artifacts"].items():
                    path, cargo_path = Path(item["path"]), Path(item["cargo_path"])
                    require(path == node_out / mode / (role + ".elf")
                            and cargo_path.is_relative_to(cargo_root / "targets" / mode / role),
                            "Original result artifact path differs: " + mode + "/" + role)
                    artifacts[mode + "/" + role] = {
                        "path": str(path), "cargo_path": str(cargo_path),
                        "identity": {key: item[key] for key in ("bytes", "sha256")}}
            require(check_artifacts() == 6, "Six original ELF artifacts required")
            save(out / "original-elf-identities.json", artifacts)
            return {"original_tests_per_profile": 5, "profiles": 2, "actual_cli_invocations": 8,
                    "actual_cargo_artifacts": 6, "report": {"path": str(report_path),
                    **identity(report_path.read_bytes())}}

        stage_names = ["preflight", "workspace-fmt", "workspace-metadata",
                       "standalone-qualification", "node-initialization-qualification"]
        per_mode = ["account-query", *[name for name, _ in SINGLE_TESTS], "active-state-integration"]
        stage_names += [mode + "-" + name for mode in ("default", "selected") for name in per_mode]
        stage_names.append("default-broader-clippy")
        require(len(stage_names) == 18, "Controller stage roster differs")
        save(out / "plan.json", {"stages": stage_names, "stage_count": 18,
             "additional_native_methods_per_profile": 21, "additional_profile_executions": 42,
             "existing_qualifier_commands_budgets_and_rosters": "unchanged",
             "additional_native_elf_timeout_seconds": 300,
             "wrapper_qualifier_timeout": None, "research_tests_executed": False})
        cargo = Path(settings["rust_bin"]) / "cargo"
        cargo_manifest = root / "trillionnium/Cargo.toml"
        run("preflight", ["/usr/bin/bash", "scripts/project-preflight.sh"], env, timeout=120)
        run("workspace-fmt", [cargo, "fmt", "--manifest-path", cargo_manifest,
                              "--all", "--", "--check"], env)
        run("workspace-metadata", [cargo, "metadata", "--locked", "--offline",
            "--manifest-path", cargo_manifest, "--format-version", "1", "--no-deps"], env, metadata_pass)
        run("standalone-qualification", [sys.executable, "-B", root / PREFIX / "qualify.py",
            "--source-root", root, "--output-dir", out / "standalone", "--build-dir", build,
            "--rustc", Path(settings["rust_bin"]) / "rustc"], env, standalone_pass, timeout=None)
        run("node-initialization-qualification", [
            sys.executable, "-B", root / PREFIX / "qualify_node.py",
            "--source-root", root, "--output-dir", node_out, "--build-dir", build,
            "--cargo-target-root", cargo_root, "--rust-bin", settings["rust_bin"],
            "--cargo-home", settings["cargo_home"], "--home", settings["home"],
            "--hia-toolchain-root", settings["hia_toolchain_root"],
            "--compiler", settings["hia_compiler"]], env, node_pass, timeout=None)
        for mode in ("default", "selected"):
            mode_env = common.environment(common_settings, node_out, mode)
            unit = artifacts[mode + "/unit"]["path"]
            integration = artifacts[mode + "/integration"]["path"]
            # These are the original captured ELFs; no additional cargo build/test command.
            run(mode + "-account-query", [unit, "store::native_account_query_tests::",
                "--nocapture", "--test-threads=1"], mode_env,
                lambda raw: rust_pass(raw, 15, ACCOUNT_NAMES), timeout=300)
            for label, method in SINGLE_TESTS:
                run(mode + "-" + label, [unit, "--exact", method, "--nocapture", "--test-threads=1"],
                    mode_env, lambda raw, method=method: rust_pass(raw, 1, (method,)), timeout=300)
            run(mode + "-active-state-integration", [integration, "test_active_state_",
                "--nocapture", "--test-threads=1"], mode_env,
                lambda raw: rust_pass(raw, 2, INTEGRATION_NAMES), timeout=300)
        lint_env = common.environment(common_settings, cargo_root, "default")
        # Same dedicated default/clippy namespace used by frozen cargo_environment().
        lint_env["CARGO_TARGET_DIR"] = str(Path(lint_env["CARGO_TARGET_DIR"]) / "clippy")
        for name in ("TMPDIR", "CARGO_TARGET_DIR"):
            Path(lint_env[name]).mkdir(parents=True, exist_ok=True)
        run("default-broader-clippy", [cargo, "clippy", "--locked", "--offline",
            "--manifest-path", cargo_manifest, "-p", "trnm-pon-node", "--lib", "--tests",
            "--", "-D", "warnings"], lint_env)
        commands.reread()
        require([row["stage"] for row in results] == stage_names, "Executed stage roster differs")
        summary.update(status="PASS", additional_native_methods_per_profile=21,
                       additional_native_profile_executions=42)
    except BaseException as error:
        summary["error"] = {"type": type(error).__name__, "message": str(error),
                            "traceback": traceback.format_exc()}
    finally:
        final = {}
        try:
            if before is not None:
                final["sources"] = source_snapshot(root, paths)
                require(final["sources"] == before, "Final source interval changed")
            if git_before is not None:
                final["git"], final_index = git_snapshot(root, env)
                (out / "git.after.index.raw").write_bytes(final_index)
                require(final["git"] == git_before, "Final code HEAD/index changed")
            if external_before is not None:
                final["external_inputs"] = external_snapshot(external_paths)
                require(final["external_inputs"] == external_before, "Final external input/emission changed")
            if tools_before is not None:
                final["tools"] = external_snapshot(tool_paths)
                require(final["tools"] == tools_before, "Final compiler/tool bytes changed")
            if artifacts:
                final["unchanged_elf_count"] = check_artifacts()
        except BaseException as error:
            summary["status"] = "FAIL"
            final["error"] = {"type": type(error).__name__, "message": str(error),
                              "traceback": traceback.format_exc()}
        save(out / "sources.after.json", final)
        summary["complete"] = len(results) == summary["planned_stages"]
        summary["all_passed"] = summary["status"] == "PASS" and all(row["passed"] for row in results)
        save(out / "summary.json", summary)
        print(json.dumps({"status": summary["status"], "stages_recorded": len(results),
                          "summary": str(out / "summary.json")}), flush=True)
    return 0 if summary["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
