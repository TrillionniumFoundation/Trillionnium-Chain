"""Qualify genuine domain and UTF-8 errors from actual complete shared-owner outcomes."""
from pathlib import Path
import argparse
import hashlib
import json
import os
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
NAME = "trnm-worker-private-owner-domain-error-bridge-qualification"
PROFILE = "HIA_PRIVATE_OWNER_DOMAIN_QUALIFICATION"
BOUNDARY_PROFILE = "TRNM_WORKER_PRIVATE_OWNER_BRIDGE_PROFILE"
NEW_TESTS = {
    "adapter::tests::complete_raw_and_typed_literal_domain_errors_match",
    "adapter::tests::complete_automatic_literal_domain_errors_match",
    "adapter::tests::actual_complete_utf8_failures_retain_genuine_type_and_positions",
    "adapter::tests::unknown_domains_and_unavailable_utf8_diagnostics_are_refused",
    "adapter::tests::genuine_errors_outlive_outcomes_and_absent_journal_paths",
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
        "hia/tests/test_worker_private_owner_domain_error_bridge.py",
        "hia/tools/ml_dsa_original.py",
    ]
    names += [p.relative_to(ROOT).as_posix() for p in HERE.rglob("*")
              if p.is_file() and "__pycache__" not in p.parts]
    for name in names:
        path = ROOT / name
        require(path.is_file() and path.stat().st_nlink == 1
                and not any(part.is_symlink() for part in (path, *path.parents)),
                "Missing or aliased genuine domain bridge source: " + name)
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
        "\n#[cfg(private_owner_domain_qualification)]\n#[path = " + json.dumps(str(HERE / "adapter.rs"))
        + "]\npub mod adapter;\n"
    ).encode()
    (directory / "src/lib.rs").write_bytes(source)
    script = [
        'fn main() {',
        ' println!("cargo::rustc-check-cfg=cfg(private_owner_domain_qualification)");',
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
        ' println!("cargo::rustc-cfg=private_owner_domain_qualification");',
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
    manual = json.loads((folder / "manual.json").read_bytes())
    automatic = json.loads((folder / "automatic.json").read_bytes())
    utf8 = json.loads((folder / "utf8.json").read_bytes())
    for value, count in ((manual, 12), (automatic, 28), (utf8, 650)):
        require(value["pairs"] == len(value["cases"]) == count
                and len({row["name"] for row in value["cases"]}) == count
                and all(row["original"] == row["candidate"]
                        and len(row["original"]["chain"]) == 1 for row in value["cases"]),
                "Actual complete-function domain error roster or observations differ")
    require(all(row["candidate"]["static_str_downcast"] is not None
                and row["candidate"]["String_downcast"] is None
                and row["File_effects_unchanged"] and row["owned_descriptors"] == 0
                for row in manual["cases"] + automatic["cases"]),
            "Genuine literal payload types or real File effects differ")
    require({row["detail"] for row in automatic["cases"]} == {1,2,3,4,5,6,8,10,11,12}
            and {row["detail"] for row in manual["cases"] if row["entry"] == "raw"} == {1,2,4,5}
            and {row["detail"] for row in manual["cases"] if row["entry"] == "typed"} == {2,4,5},
            "Actual reachable literal domain coverage differs")
    require(utf8["error_lengths"] == [1,2,3] and utf8["complete_original_function_used"]
            and not utf8["adapter_received_original_history"]
            and utf8["position_construction_uses_classified_buffer"]
            and all(row["candidate"]["utf8_downcast"] is not None
                    and row["candidate"]["root_utf8_downcast"] is not None
                    and row["journal_unchanged"] and row["error_survived_outcome_drop"]
                    and row["genuine_field_values_from_same_native_invocation"] for row in utf8["cases"]),
            "Live original UTF-8 diagnostics or genuine error types differ")
    refused = json.loads((folder / "refusals.json").read_bytes())
    require(len(refused["copied_utf8_controls"]) == 10
            and all(row["reason"] for row in refused["copied_utf8_controls"])
            and refused["copied_manual_status_refusals"] == 12
            and refused["actual_unrelated_refusals"] == 5
            and not refused["copied_native_record_executed"]
            and refused["owned_JSON_mapping_released"]
            and refused["unreachable_incomplete_utf8_None_refused"], "Domain refusal controls differ")
    lifetime = json.loads((folder / "lifetime.json").read_bytes())
    require(lifetime["path_absent_during_error_reconstruction"]
            and lifetime["error_survived_outcome_release_and_owner_reuse"]
            and lifetime["actual_owned_utf8_downcast_equal"] and lifetime["actual_owned_static_str_downcast_equal"]
            and lifetime["same_invocation_fields_unchanged"] and not lifetime["journal_reread_by_adapter"]
            and lifetime["owned_descriptors"] == 0, "Actual domain error ownership changed")
    require(not manual["native_path_replacement_branch_executed"]
            and not automatic["native_path_replacement_branches_executed"]
            and not automatic["post_encoding_capacity_history_executed"], "Unexecuted histories were mislabeled")
    return {"manual_pairs":12, "automatic_literal_pairs":28, "automatic_utf8_pairs":650,
            "complete_owner_pairs":690, "copied_diagnostic_or_status_refusals":22,
            "actual_unrelated_refusals":5, "lifetime":lifetime,
            "automatic_literal_details":sorted({row["detail"] for row in automatic["cases"]}),
            "utf8_error_lengths":[1,2,3],
            "raw_observations":{path.name:identity(path) for path in sorted(folder.glob("*.json"))}}


def literal_source_binding():
    _, declarations = typed_original.fixture_source()
    manual = {1:"manual submission requires one complete JSON line",2:"private manual submission journal required",
              4:"manual submission journal capacity",5:"incomplete manual submission log",
              6:"manual submission journal replaced during append"}
    automatic = {1:"invalid worker identity",2:"invalid result digest",3:"invalid proposed salt",
                 4:"private automatic submission journal required",5:"submission log capacity",
                 6:"incomplete submission log; refuse replay",8:"empty submission log row",
                 10:"conflicting task submission identity",11:"tampered retained commitment",
                 12:"conflicting duplicate submission records",13:"retained submission journal replaced during replay",
                 14:"submission journal replaced during commit"}
    adapter = (HERE / "adapter.rs").read_bytes()
    for name, values in (("append_private_manual_submission", manual), ("journal_automatic_submission", automatic)):
        for message in values.values():
            quoted = json.dumps(message).encode()
            require(quoted in declarations[name] and adapter.count(b"anyhow::anyhow!(" + quoted + b")") == 1,
                    "A mapped literal does not match its unchanged original body: " + message)
    return {"manual":manual,"automatic":automatic,"literal_payload_type":"&'static str",
            "source_bound_but_not_executed_owner_histories":["manual/6","automatic/13","automatic/14"],
            "whole_source_declarations_unchanged":True}


def qualify(output, target):
    output, target = Path(output).resolve(), Path(target).resolve()
    require(not output.is_relative_to(ROOT) and not target.is_relative_to(ROOT), "Keep qualification outputs outside source")
    require(PROFILE not in os.environ and BOUNDARY_PROFILE not in os.environ,
            "Start the error gate without an ambient selected qualification or boundary profile")
    output.mkdir(parents=True, exist_ok=False); target.mkdir(parents=True, exist_ok=True)
    commands = Commands(output)
    result = {"schema": "trnm.worker-private-owner-domain-error-bridge.v1", "status": "FAIL",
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
        literal_binding = literal_source_binding()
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
        require(sorted(roster) == expected_tests(), "Exact genuine domain error bridge test roster differs")
        inspection = image.inspect_consumer(executable, native / "native", runtime_dependencies)
        before = identity(executable)
        (output / "observations").mkdir()
        temporary = output / "tmp"; temporary.mkdir()
        runtime.update({"HIA_PRIVATE_OWNER_DOMAIN_OBSERVATIONS": str(output / "observations"),
                        "TMPDIR": str(temporary)})
        execution = retained.execute_suite(commands, "genuine-domain-errors", executable, runtime, sorted(roster))
        require(execution["status"] == "PASS" and identity(executable) == before, "Genuine domain error tests failed")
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
                       "strict_clippy": True, "genuine_literal_utf8_and_anyhow_observations_equal": True,
                       "literal_source_binding": literal_binding,
                       "same_invocation_utf8_fields_used": True,
                       "classified_utf8_position_buffer_used": True,
                       "actual_complete_native_outcomes_used": True, "caller_paths_passed_to_adapter": False,
                       "all_owner_domain_histories_exercised": False,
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
    require(result["status"] == "PASS" and result["source_unchanged"], "Genuine domain error bridge qualification failed")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--target-dir", required=True, type=Path)
    args = parser.parse_args()
    proof = qualify(args.output, args.target_dir)
    print(json.dumps({"status": proof["status"], "tests": len(proof["native_test_roster"]),
                      "complete_owner_domain_pairs": proof["observations"]["complete_owner_pairs"],
                      "commands": proof["command_count"], "worker_consumer_selected": False}))


if __name__ == "__main__":
    main()
