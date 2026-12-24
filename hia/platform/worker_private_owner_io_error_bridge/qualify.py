"""Qualify genuine std/rustix I/O errors from the complete static shared owner."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tomllib
from unittest.mock import patch

from hia.tests import check_worker_task_lock_consumer as retained
from hia.tests import check_worker_private_owner_bridge as bridge
from hia.tests.original_locked_graph import project_original_lock
from hia.tests.test_worker_commitment_hash import registry_inputs
from hia.platform.worker_private_automatic_submission import original
from hia.platform.worker_private_manual_submission import original as typed_original
from hia.platform.worker_private_owner_bridge import package, image

ROOT = package.ROOT
HERE = Path(__file__).resolve().parent
NAME = "trnm-worker-private-owner-io-error-bridge-qualification"
PROFILE = "HIA_PRIVATE_OWNER_IO_QUALIFICATION"
BOUNDARY_PROFILE = "TRNM_WORKER_PRIVATE_OWNER_BRIDGE_PROFILE"
NEW_TESTS = {
    "adapter::tests::complete_original_and_shared_native_io_errors_match_for_all_three_entries",
    "adapter::tests::genuine_standard_specials_use_original_public_error_representations",
    "adapter::tests::unrelated_outcomes_and_unadmitted_status_details_are_refused",
    "adapter::tests::owned_error_types_survive_owner_reuse_and_downcast_by_value",
    "adapter::tests::genuine_std_and_rustix_errno_types_remain_distinct",
}
identity, save, require = package.identity, package.save, package.require


def sources():
    result = bridge.inventory()
    names = [
        "hia/tests/original_locked_graph.py",
        "hia/tests/test_worker_audit_active_scope.py",
        "hia/tests/test_worker_commitment_hash.py",
        "hia/tests/worker_automatic_submission_replay_original.py",
        "hia/tests/test_worker_automatic_submission_replay.py",
        "hia/tests/check_worker_task_lock_consumer.py",
        "hia/tests/check_worker_private_owner_bridge.py",
        "hia/tests/test_worker_private_owner_io_error_bridge.py",
        "hia/tools/ml_dsa_original.py",
    ]
    names += [p.relative_to(ROOT).as_posix() for p in HERE.rglob("*")
              if p.is_file() and "__pycache__" not in p.parts]
    for name in names:
        path = ROOT / name
        require(path.is_file() and path.stat().st_nlink == 1
                and not any(part.is_symlink() for part in (path, *path.parents)),
                "Missing or aliased genuine I/O bridge source: " + name)
        result[name] = identity(path)
    return dict(sorted(result.items()))


class Commands(retained.Commands):
    def __init__(self, output):
        with patch.object(retained, "inventory", sources):
            super().__init__(output)

    def run(self, name, argv, **kwargs):
        with patch.object(retained, "inventory", sources):
            return super().run(name, argv, **kwargs)


def captured_original(output):
    full, declarations = typed_original.fixture_source()
    automatic_full, automatic_declarations = original.fixture_source()
    marker = b"// Observation-only transport."
    require(automatic_full.count(marker) == 1, "Ambiguous original observation-only transport boundary")
    prefix = automatic_full.split(marker, 1)[0]
    for declaration in (b"use std::ffi::OsStr;\n", b"use std::os::unix::ffi::OsStrExt;\n"):
        require(prefix.count(declaration) == 1, "Original fixture prologue import changed")
        prefix = prefix.replace(declaration, b"", 1)
    prefix += b"\nmod commit_salt { pub(crate) use super::append_private_manual_submission; }\n"
    prefix += declarations["append_submission"] + b"\n"
    require(set(declarations) == set(automatic_declarations) | {"append_submission"},
            "Complete three-entry original declaration closure changed")
    for name, raw in declarations.items():
        require(prefix.count(raw) == 1, "Original declaration missing or changed: " + name)
    folder = output / "original"; folder.mkdir()
    (folder / "complete-fixture.rs").write_bytes(full)
    (folder / "compiled-prefix.rs").write_bytes(prefix)
    for name, raw in declarations.items():
        (folder / (name + ".rs.raw")).write_bytes(raw)
    proof = {
        "complete_source": identity(folder / "complete-fixture.rs"),
        "compiled_prefix": identity(folder / "compiled-prefix.rs"),
        "declarations": {name: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
                         for name, raw in declarations.items()},
        "complete_automatic_body_unchanged": True, "complete_manual_body_unchanged": True,
        "complete_typed_manual_body_unchanged": True, "one_original_LOCAL_OWNER": True,
        "original_business_body_instrumented": False, "removed_observation_transport": True,
        "removed_unused_observation_imports": 2,
    }
    save(folder / "capture.json", proof)
    return prefix, proof


def projected_lock():
    raw = (ROOT / "trillionnium/Cargo.lock").read_bytes()
    registry = project_original_lock(raw, original.LOCK_SHA256, NAME, (*original.PACKAGES, "rustix 1.1.6"))
    rows = tomllib.loads(registry.decode())["package"]
    original_rows = tomllib.loads(raw.decode())["package"]
    boundary = [row for row in original_rows if row["name"] == "trnm-worker-task-state-boundary"]
    require(len(boundary) == 1 and boundary[0] == {
        "name": "trnm-worker-task-state-boundary", "version": "0.1.0", "dependencies": ["hex", "sha2 0.10.9"],
    }, "Authentic local boundary Cargo.lock entry changed")
    root, = [row for row in rows if row["name"] == NAME]
    root["dependencies"].append("trnm-worker-task-state-boundary")
    root["dependencies"].sort()
    # This projection retains one sha2 revision; only its redundant lock-edge
    # suffix is normalized. The authentic workspace entry above stays pinned.
    rows.append({**boundary[0], "dependencies": ["hex", "sha2"]})
    lines = ["version = 4", ""]
    for row in sorted(rows, key=lambda value: (value["name"], value["version"])):
        lines += ["[[package]]"]
        lines += [key + " = " + json.dumps(row[key]) for key in ("name", "version", "source", "checksum") if key in row]
        if row.get("dependencies"):
            lines += ["dependencies = [", *(" " + json.dumps(edge) + "," for edge in row["dependencies"]), "]"]
        lines += [""]
    return "\n".join(lines).encode()


def project(output, prefix, native):
    directory = output / "project"; (directory / "src").mkdir(parents=True)
    manifest = original.MANIFEST
    require(manifest.count(original.NAME) == 1 and 'crate-type=["cdylib"]' in manifest,
            "Original exact registry manifest shape changed")
    manifest = manifest.replace(original.NAME, NAME).replace('crate-type=["cdylib"]', 'path="src/lib.rs"')
    manifest += '\ntrnm-worker-task-state-boundary={path=' + json.dumps(str(package.BOUNDARY)) + '}\n'
    (directory / "Cargo.toml").write_text(manifest)
    lock = projected_lock(); (directory / "Cargo.lock").write_bytes(lock)
    source = prefix + (
        "\n#[cfg(private_owner_io_qualification)]\n#[path = " + json.dumps(str(HERE / "adapter.rs"))
        + "]\npub mod adapter;\n"
    ).encode()
    (directory / "src/lib.rs").write_bytes(source)
    script = [
        'fn main() {',
        ' println!("cargo::rustc-check-cfg=cfg(private_owner_io_qualification)");',
        ' println!("cargo::rerun-if-env-changed=' + PROFILE + '");',
        ' println!("cargo::rerun-if-env-changed=' + BOUNDARY_PROFILE + '");',
        ' let selected = std::env::var_os("' + PROFILE + '");',
        ' if selected.is_none() { assert!(std::env::var_os("' + BOUNDARY_PROFILE + '").is_none()); return; }',
        ' assert_eq!(selected.as_deref(), Some(std::ffi::OsStr::new("selfhost")));',
        ' assert_eq!(std::env::var("' + BOUNDARY_PROFILE + '").as_deref(), Ok("selfhost"));',
    ]
    script += [' println!("cargo::rustc-link-arg=-Wl,--undefined=' + symbol + '");' for symbol in package.owner.PUBLIC]
    script += [
        ' let section_plan = ' + json.dumps(str(native / "owner_sections.ld")) + ';',
        ' println!("cargo::rustc-link-arg=-Wl,-T,{section_plan}");',
        ' println!("cargo::rustc-link-arg=-Wl,-z,noexecstack,-z,relro,-z,now");',
        ' println!("cargo::rustc-cfg=private_owner_io_qualification");',
        '}', '',
    ]
    (directory / "build.rs").write_text("\n".join(script))
    return directory, lock, {path.relative_to(directory).as_posix(): identity(path)
                             for path in (directory / "Cargo.toml", directory / "Cargo.lock",
                                          directory / "src/lib.rs", directory / "build.rs")}


def check_metadata(raw, lock, directory):
    metadata = json.loads(raw)
    locked = {(row["name"], row["version"]): row for row in tomllib.loads(lock.decode())["package"]}
    nodes = {row["id"]: row for row in metadata["packages"]}
    require({(row["name"], row["version"]) for row in nodes.values()} == set(locked)
            and len(metadata["resolve"]["nodes"]) == len(nodes)
            and all(row["source"] == locked[(row["name"], row["version"])].get("source") for row in nodes.values())
            and all(set(row["dependencies"]) <= set(nodes) for row in metadata["resolve"]["nodes"]),
            "Exact live error bridge locked graph differs")
    local = {row["name"]: Path(row["manifest_path"]).resolve() for row in nodes.values() if row["source"] is None}
    require(local == {NAME: directory / "Cargo.toml",
                     "trnm-worker-task-state-boundary": package.BOUNDARY / "Cargo.toml"},
            "Unexpected local Cargo input entered the error bridge")
    features = {nodes[row["id"]]["name"]: row["features"] for row in metadata["resolve"]["nodes"]}
    require(features["serde_json"] == ["default", "std"]
            and features["serde"] == ["alloc", "default", "derive", "serde_derive", "std"]
            and features["sha2"] == ["asm", "default", "sha2-asm", "std"]
            and features["hex"] == ["alloc", "default", "std"]
            and features["rustix"] == ["alloc", "default", "fs", "process", "std"]
            and features["anyhow"] == ["default", "std"]
            and features["trnm-worker-task-state-boundary"] == [],
            "Original exact dependency features or boundary selection features changed")
    return metadata, features


def cargo_argv(cargo, directory, target, action, extra=()):
    return [cargo, action, "--locked", "--offline", "--manifest-path", directory / "Cargo.toml",
            "--target-dir", target, *extra]


def binary(commands, cargo, directory, target, env, name):
    raw = commands.run(name + "-build",
        cargo_argv(cargo, directory, target, "test", ("--no-run", "--message-format=json")),
        env=env, cwd=directory).stdout
    events = [json.loads(line) for line in raw.splitlines()]
    require(events[-1] == {"reason": "build-finished", "success": True}, "Error bridge build did not finish")
    values = [Path(row["executable"]) for row in events if row.get("reason") == "compiler-artifact"
              and row.get("manifest_path") == str(directory / "Cargo.toml") and row.get("executable")
              and row["profile"]["test"]]
    require(len(values) == 1 and values[0].resolve().is_relative_to(target), "Ambiguous error bridge test image")
    listing = commands.run(name + "-list", [values[0], "--list", "--format=terse"], env=env, cwd=directory).stdout
    lines = listing.decode().splitlines()
    require(all(line.endswith(": test") for line in lines), "Unexpected error bridge test roster")
    return values[0], [line[:-6] for line in lines]


def expected_tests():
    return sorted(NEW_TESTS)


def observe(output):
    folder = output / "observations"
    matrix = json.loads((folder / "matrix.json").read_bytes())
    cases = matrix["cases"]
    require(matrix["count"] == len(cases) == 48 and len({row["name"] for row in cases}) == 48
            and {row["entry"] for row in cases} == {"raw", "typed", "automatic"}
            and matrix["one_original_LOCAL_OWNER"] and matrix["one_actual_native_context"]
            and matrix["all_three_original_bodies_unchanged"] and not matrix["native_fault_injection"],
            "Actual complete-owner I/O case roster or shared context differs")
    require(all(row["original"] == row["candidate"] and len(row["original"]["chain"]) == 1
                and row["file_effects_equal"] and row["owned_descriptors_before_and_after"] == 0
                and row["shared_owner_followup_succeeded"]
                and row["error_survived_outcome_drop_and_owner_reuse"] for row in cases),
            "Genuine error observations, File effects, descriptor cleanup, or owner reuse differs")
    for row in cases:
        key = {"StandardIo": "std", "RustixIo": "rustix"}.get(row["native_status_category"])
        require(key is not None and row["candidate"][key + "_downcast"] is not None
                and row["candidate"]["root_" + key + "_downcast"] is not None,
                "Actual original I/O downcasts differ from native category")
    require(sum(row["new_parents_retained_after_leaf_nul"] for row in cases) == 3,
            "The real failed-call parent-directory effects were lost")
    specials = json.loads((folder / "specials.json").read_bytes())
    require([row["detail"] for row in specials["cases"]] == [65536, 65537, 65538]
            and all(row["original"] == row["candidate"] for row in specials["cases"])
            and not specials["native_owner_write_zero_or_eof_branches_exercised"]
            and specials["native_owner_parent_NUL_covered_in_matrix"],
            "Special standard-error construction or qualified scope differs")
    refused = json.loads((folder / "refusals.json").read_bytes())
    require(len(refused["copied_status_controls"]) == 15
            and all(row["reason"] for row in refused["copied_status_controls"])
            and refused["actual_success_outcomes_refused"] == 3
            and refused["actual_domain_outcomes_refused"] == 2
            and not refused["copied_native_record_executed"], "I/O refusal controls differ")
    ownership = json.loads((folder / "ownership.json").read_bytes())
    require(ownership["all_three_followup_entries_succeeded"] and ownership["owned_downcast_std_succeeded"]
            and ownership["owned_descriptors_after"] == 0
            and not ownership["success_journal_timestamps_compared"],
            "Owned real errors or three-entry reuse observations differ")
    distinct = json.loads((folder / "distinct.json").read_bytes())
    require(distinct["same_errno_and_Display"] and distinct["different_genuine_types"]
            and distinct["both_owned_downcasts_succeeded"] and distinct["standard"] != distinct["rustix"],
            "Standard and rustix types were flattened into identical text")
    return {"complete_owner_pairs": 48, "categories": matrix["categories"],
            "copied_status_refusals": 15, "actual_unrelated_refusals": 5,
            "standard_specials": specials, "owned_error_lifetime": ownership,
            "same_text_distinct_types": distinct,
            "raw_observations": {path.name: identity(path) for path in sorted(folder.glob("*.json"))}}


def qualify(output, target):
    output, target = Path(output).resolve(), Path(target).resolve()
    require(not output.is_relative_to(ROOT) and not target.is_relative_to(ROOT), "Keep qualification outputs outside source")
    require(PROFILE not in os.environ and BOUNDARY_PROFILE not in os.environ,
            "Start the error gate without an ambient selected qualification or boundary profile")
    output.mkdir(parents=True, exist_ok=False); target.mkdir(parents=True, exist_ok=True)
    commands = Commands(output)
    result = {"schema": "trnm.worker-private-owner-io-error-bridge.v1", "status": "FAIL",
              "worker_consumer_selected": False, "production_activation": False, "ptrace_invoked": False,
              "allocator_diagnostic_time_equivalence": False, "panic_poisoning_clock_equivalence": False,
              "all_native_error_categories_adapted": False}
    try:
        commands.run("preflight", ["bash", "scripts/project-preflight.sh"])
        cargo, env, runtime = retained.fixed_toolchain(commands)
        for name in (PROFILE, BOUNDARY_PROFILE):
            env.pop(name, None); runtime.pop(name, None)
        env["LC_ALL"] = runtime["LC_ALL"] = "C"
        retained.original_sources(commands)
        native = output / "reproduced"
        commands.run("reproduce-complete-static-owner", [sys.executable, "-B", "-m",
            "hia.platform.worker_private_owner_bridge.package", "--output", native],
            env=dict(os.environ, LC_ALL="C"))
        for name in package.FILES:
            require((native / name).read_bytes() == (package.BOUNDARY / "native" / name).read_bytes(),
                    "Tracked live owner package is not reproducible: " + name)
        prefix, original_proof = captured_original(output)
        directory, lock, project_inputs = project(output, prefix, native / "native")
        metadata_raw = commands.run("locked-metadata", [cargo, "metadata", "--offline", "--locked",
            "--format-version=1", "--manifest-path", directory / "Cargo.toml"], env=env, cwd=directory).stdout
        metadata, features = check_metadata(metadata_raw, lock, directory)
        registry = output / "registry"; registry.mkdir()
        registry_before = registry_inputs(metadata, lock, registry)
        save(output / "registry-before.json", registry_before)
        baseline, roster = binary(commands, cargo, directory, target, env, "unselected")
        require(roster == [], "Unselected error project compiled selected adapter tests")
        _, _, symbols, _ = package.owner.elf(baseline.read_bytes())
        require(not any(row["name"] in package.owner.PUBLIC for row in symbols(".symtab")),
                "Unselected Rust project linked the complete private owner")
        runtime_dependencies = image.needed(baseline)
        artifacts = output / "artifacts"; artifacts.mkdir()
        shutil.copyfile(baseline, artifacts / "unselected")
        selected = dict(env, **{PROFILE: "selfhost", BOUNDARY_PROFILE: "selfhost"})
        executable, roster = binary(commands, cargo, directory, target, selected, "selected")
        require(sorted(roster) == expected_tests(), "Exact genuine I/O error bridge test roster differs")
        inspection = image.inspect_consumer(executable, native / "native", runtime_dependencies)
        before = identity(executable)
        (output / "observations").mkdir()
        temporary = output / "tmp"; temporary.mkdir()
        runtime.update({"HIA_PRIVATE_OWNER_IO_OBSERVATIONS": str(output / "observations"),
                        "TMPDIR": str(temporary)})
        execution = retained.execute_suite(commands, "genuine-io-errors", executable, runtime, sorted(roster))
        require(execution["status"] == "PASS" and identity(executable) == before, "Genuine I/O error tests failed")
        observations = observe(output)
        shutil.copyfile(executable, artifacts / "selected")
        commands.run("strict-selected-clippy", cargo_argv(cargo, directory, target, "clippy",
            ("--all-targets", "--", "-D", "warnings")), env=selected, cwd=directory)
        registry_after = registry_inputs(metadata, lock, registry)
        save(output / "registry-after.json", registry_after)
        require(registry_before == registry_after, "Actual locked dependency sources changed")
        require({name: identity(directory / name) for name in project_inputs} == project_inputs,
                "Generated qualification source, manifest, lock or section plan changed")
        result.update({"status": "PASS", "native_test_roster": roster, "execution": execution,
                       "original": original_proof,
                       "project_inputs": project_inputs, "projected_lock_sha256": hashlib.sha256(lock).hexdigest(),
                       "full_original_lock_sha256": original.LOCK_SHA256, "features": features,
                       "observations": observations,
                       "rust_runtime_dependencies": runtime_dependencies, "final_image": inspection,
                       "strict_clippy": True, "genuine_std_rustix_and_anyhow_observations_equal": True,
                       "actual_complete_native_outcomes_used": True, "caller_paths_passed_to_adapter": False,
                       "actual_owner_write_zero_or_eof_branches_exercised": False,
                       "backtrace_capture_location_equivalence": False})
    except Exception as error:
        result["failure"] = repr(error)
        raise
    finally:
        after = sources(); save(output / "source-after.json", after)
        result["source_unchanged"] = after == commands.expected
        result["command_count"] = len(commands.records)
        if not result["source_unchanged"]: result["status"] = "FAIL"
        save(output / "result.json", result)
    require(result["status"] == "PASS" and result["source_unchanged"], "Genuine I/O error bridge qualification failed")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--target-dir", required=True, type=Path)
    args = parser.parse_args()
    proof = qualify(args.output, args.target_dir)
    print(json.dumps({"status": proof["status"], "tests": len(proof["native_test_roster"]),
                      "complete_owner_io_pairs": proof["observations"]["complete_owner_pairs"],
                      "commands": proof["command_count"], "worker_consumer_selected": False}))


if __name__ == "__main__":
    main()
