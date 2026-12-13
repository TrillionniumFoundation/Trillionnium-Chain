"""Qualify genuine errors from sealed raw, typed and poisoned-owner loans."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import sys
import tomllib
from unittest.mock import patch

from hia.tests import check_worker_task_lock_consumer as retained
from hia.tests.original_locked_graph import project_original_lock
from hia.tests.test_worker_commitment_hash import registry_inputs
from hia.platform.worker_private_automatic_submission import original
from hia.platform.worker_private_manual_continuation_v4 import build as native_build, compose
from hia.platform.worker_private_owner_io_error_bridge import qualify as previous
from hia.platform.worker_private_owner_bridge import package, image

ROOT = package.ROOT
HERE = Path(__file__).resolve().parent
BOUNDARY = ROOT / "trillionnium/crates/trnm-worker-task-state-boundary/src"
NAME = "trnm-worker-private-manual-pending-error-qualification"
PROFILE = "HIA_PRIVATE_MANUAL_PENDING_ERROR_QUALIFICATION"
LIBRARY = "libtrnm_worker_private_manual_continuation_v4.so"
NEW_TESTS = {
    "adapter::tests::raw_and_typed_io_errors_match_complete_original_calls_in_live_custody",
    "adapter::tests::literal_domains_preserve_original_static_payloads_and_branch_order",
    "adapter::tests::errors_survive_absent_paths_actual_release_and_shared_owner_reuse",
    "adapter::tests::copied_status_stage_controls_refuse_unproven_errors_without_forging_views",
    "adapter::tests::special_std_constructors_retain_actual_static_error_representations",
    "adapter::tests::actual_non_failure_phases_do_not_publish_a_borrowed_error",
    "adapter::tests::poisoned_owner_factory_keeps_the_authentic_poison_error_guard_live",
}
identity, save, require = package.identity, package.save, package.require


def sources():
    result = previous.sources()
    result.update(native_build.sources())
    names = [p.relative_to(ROOT).as_posix() for p in HERE.rglob("*")
             if p.is_file() and "__pycache__" not in p.parts]
    names += [
        "hia/tests/test_worker_private_manual_pending_error_bridge.py",
        "hia/platform/worker_private_owner_error_bridge/qualify.py",
        "trillionnium/crates/trnm-worker-task-state-boundary/src/private_owner.rs",
        "trillionnium/crates/trnm-worker-task-state-boundary/src/private_owner_tests.rs",
    ]
    for name in names:
        path = ROOT / name
        require(path.is_file() and path.stat().st_nlink == 1
                and not any(part.is_symlink() for part in (path, *path.parents)),
                "Missing or aliased Pending mapper input: " + name)
        result[name] = identity(path)
    return dict(sorted(result.items()))


class Commands(retained.Commands):
    def __init__(self, output):
        with patch.object(retained, "inventory", sources):
            super().__init__(output)

    def run(self, name, argv, **kwargs):
        with patch.object(retained, "inventory", sources):
            return super().run(name, argv, **kwargs)


def project(output, prefix, native):
    directory = output / "project"
    (directory / "src").mkdir(parents=True)
    manifest = original.MANIFEST
    require(manifest.count(original.NAME) == 1 and 'crate-type=["cdylib"]' in manifest,
            "Original locked registry manifest shape changed")
    manifest = manifest.replace(original.NAME, NAME).replace('crate-type=["cdylib"]', 'path="src/lib.rs"')
    (directory / "Cargo.toml").write_text(manifest)
    lock = project_original_lock((ROOT / "trillionnium/Cargo.lock").read_bytes(),
                                 original.LOCK_SHA256, NAME, (*original.PACKAGES, "rustix 1.1.6"))
    (directory / "Cargo.lock").write_bytes(lock)
    parent = directory / "custody-parent.rs"
    parent_bytes = compose.parent_source()
    frozen = (ROOT / "hia/platform/worker_private_resource_custody_v3/rust_boundary.rs").read_bytes()
    require(parent_bytes.startswith(frozen) and parent_bytes.count(b"static CUSTODIAN: Owner") == 1
            and parent_bytes.count(b"pub mod automatic;") == 1
            and parent_bytes.count(b"pub mod manual;") == 1,
            "Composed continuation is not the unchanged one-custodian parent")
    parent.write_bytes(parent_bytes)
    module = (
        '\n#[cfg(private_manual_pending_error_qualification)]\nextern crate self as trnm_worker_task_state_boundary;\n'
        '#[cfg(private_manual_pending_error_qualification)]\n#[path=' + json.dumps(str(BOUNDARY / "private_owner.rs"))
        + ']\npub mod private_owner;\n#[cfg(private_manual_pending_error_qualification)]\n#[path='
        + json.dumps(str(parent)) + ']\npub mod custody_boundary;\n'
        '#[cfg(private_manual_pending_error_qualification)]\npub use custody_boundary::manual as private_manual_continuation;\n'
        '#[cfg(private_manual_pending_error_qualification)]\n#[path=' + json.dumps(str(HERE / "adapter.rs"))
        + ']\npub mod adapter;\n'
    ).encode()
    (directory / "src/lib.rs").write_bytes(prefix + module)
    script = [
        'fn main() {',
        ' println!("cargo::rustc-check-cfg=cfg(private_manual_pending_error_qualification)");',
        ' println!("cargo::rerun-if-env-changed=' + PROFILE + '");',
        ' let selected = std::env::var_os("' + PROFILE + '");',
        ' if selected.is_none() { return; }',
        ' assert_eq!(selected.as_deref(), Some(std::ffi::OsStr::new("selfhost")));',
        ' let native = ' + json.dumps(str(native)) + ';',
        ' println!("cargo::rustc-link-search=native={native}");',
        ' println!("cargo::rustc-link-lib=dylib=trnm_worker_private_manual_continuation_v4");',
        ' println!("cargo::rustc-link-arg=-Wl,-rpath,{native}");',
        ' println!("cargo::rustc-link-arg=-Wl,-z,noexecstack,-z,relro,-z,now");',
        ' println!("cargo::rustc-cfg=private_manual_pending_error_qualification");',
        '}', '',
    ]
    (directory / "build.rs").write_text("\n".join(script))
    return directory, lock, {path.relative_to(directory).as_posix(): identity(path) for path in
                             (directory / "Cargo.toml", directory / "Cargo.lock", directory / "src/lib.rs",
                              directory / "build.rs", parent)}


def check_metadata(raw, lock, directory):
    metadata = json.loads(raw)
    locked = {(row["name"], row["version"]): row for row in tomllib.loads(lock.decode())["package"]}
    nodes = {row["id"]: row for row in metadata["packages"]}
    require({(row["name"], row["version"]) for row in nodes.values()} == set(locked)
            and len(metadata["resolve"]["nodes"]) == len(nodes)
            and all(row["source"] == locked[(row["name"], row["version"])].get("source") for row in nodes.values())
            and all(set(row["dependencies"]) <= set(nodes) for row in metadata["resolve"]["nodes"]),
            "Pending mapper exact original locked registry graph differs")
    require({row["name"]: Path(row["manifest_path"]).resolve()
             for row in nodes.values() if row["source"] is None} == {NAME: directory / "Cargo.toml"},
            "Unexpected local crate entered Pending error qualification")
    features = {nodes[row["id"]]["name"]: row["features"] for row in metadata["resolve"]["nodes"]}
    require(features["serde_json"] == ["default", "std"]
            and features["serde"] == ["alloc", "default", "derive", "serde_derive", "std"]
            and features["sha2"] == ["asm", "default", "sha2-asm", "std"]
            and features["hex"] == ["alloc", "default", "std"]
            and features["rustix"] == ["alloc", "default", "fs", "process", "std"]
            and features["anyhow"] == ["default", "std"],
            "Pending mapper changed exact original dependency features")
    return metadata, features


def cargo_argv(cargo, directory, target, action, extra=()):
    return [cargo, action, "--locked", "--offline", "--manifest-path", directory / "Cargo.toml",
            "--target-dir", target, *extra]


def binary(commands, cargo, directory, target, env, name):
    raw = commands.run(name + "-build",
        cargo_argv(cargo, directory, target, "test", ("--no-run", "--message-format=json")),
        env=env, cwd=directory).stdout
    events = [json.loads(line) for line in raw.splitlines()]
    require(events[-1] == {"reason": "build-finished", "success": True}, "Pending mapper build did not finish")
    values = [Path(row["executable"]) for row in events if row.get("reason") == "compiler-artifact"
              and row.get("manifest_path") == str(directory / "Cargo.toml") and row.get("executable")
              and row["profile"]["test"]]
    require(len(values) == 1 and values[0].resolve().is_relative_to(target), "Ambiguous actual test image")
    listing = commands.run(name + "-list", [values[0], "--list", "--format=terse"],
                           env=env, cwd=directory).stdout
    lines = listing.decode().splitlines()
    require(all(line.endswith(": test") for line in lines), "Unexpected Pending mapper test roster")
    return values[0], [line[:-6] for line in lines]


def expected_tests():
    legacy = re.findall(r"(?m)^#\[test\]\nfn ([a-z0-9_]+)\(", (BOUNDARY / "private_owner_tests.rs").read_text())
    require(len(legacy) == len(set(legacy)) == 8, "Frozen safe-owner test roster differs")
    return sorted(NEW_TESTS | {"private_owner::tests::" + name for name in legacy})


def inspect_consumer(executable, library, native, baseline):
    raw = Path(executable).read_bytes()
    header, sections, symbols, string = native_build.elf(raw)
    require(header[1] == 3 and header[9] == 56 and header[10] > 0, "Rust qualification must be ordinary PIE")
    segments = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + index * header[9])
                for index in range(header[10])]
    require(not any(row[0] == 1 and row[1] & 3 == 3 for row in segments)
            and [row[1] for row in segments if row[0] == 0x6474e551] == [6]
            and len([row for row in segments if row[0] == 0x6474e552 and row[1] == 4]) == 1,
            "Rust Pending consumer has RWX, executable stack, or missing RELRO")
    dynamics = list(struct.iter_unpack("<QQ", sections[".dynamic"]["data"]))
    needed = image.needed(executable)
    require(needed.count(LIBRARY) == 1 and [name for name in needed if name != LIBRARY] == baseline
            and set(baseline) <= {"libgcc_s.so.1", "libc.so.6", "ld-linux-x86-64.so.2", "libm.so.6"}
            and len(set(baseline)) == len(baseline) and "libc.so.6" in baseline,
            "Rust Pending consumer changed ordinary runtime dependencies or linked another owner")
    paths = [string(sections[".dynstr"]["data"], value) for tag, value in dynamics if tag in (15, 29)]
    require(paths == [str(Path(library).parent)] and not any(tag == 22 for tag, _ in dynamics),
            "Rust Pending consumer has an unexpected library path or text relocation")
    require(any(tag == 30 and value & 8 for tag, value in dynamics)
            and any(tag == 0x6ffffffb and value & 1 for tag, value in dynamics), "Require eager binding")
    require(not any(row["name"] in native_build.PUBLIC and row["section"] for row in symbols(".symtab"))
            and not any(row["name"] in ("wpm_context", "wpm_statx_state") for row in symbols(".symtab")),
            "Rust executable duplicated native owner definitions")
    inspection = native_build.inspect_product(library, native / "automatic/custody/v2")
    require(len(inspection["genuine_hia_text"]) == 11, "Actual continuation image lost a genuine HIA body")
    return {"artifact": identity(executable), "native_artifact": identity(library), "needed": needed,
            "qualified_library_path": paths[0], "native_inspection": inspection,
            "exactly_one_combined_native_dependency": True, "separate_native_context_in_rust_image": False,
            "shared_object_transport": True, "ordinary_worker_static_consumer_selected": False}


def ownership_controls(commands, output, rustc, parent):
    folder = output / "ownership-controls"
    folder.mkdir()
    prefix = ('extern crate self as trnm_worker_task_state_boundary;\n#[path='
              + json.dumps(str(BOUNDARY / "private_owner.rs")) + ']\npub mod private_owner;\n#[path='
              + json.dumps(str(parent)) + ']\npub mod custody_boundary;\n'
              'pub use custody_boundary::manual as private_manual_continuation;\n')
    result = []
    for label, getter, type_name, tail in (
        ("failure", "status", "BorrowedPendingFailure", '.failure().unwrap()'),
        ("poisoned", "owner_is_poisoned", "BorrowedPoisonedOwner", '.poisoned_owner().unwrap()'),
    ):
        start = "let view=pending" + tail + ";"
        cases = {
            "drop": ("drop(pending);let _=view." + getter + "();", "E0505"),
            "send": ("std::thread::scope(|scope| {scope.spawn(move || drop(view));});", "E0277"),
            "sync": ("fn require_sync<T:Sync>(_:&T){} require_sync(&view);", "E0277"),
            "clone": ("let _copy=view.clone();", "E0599"),
            "forge": ("let _=private_manual_continuation::" + type_name + " {pending:&pending};", "E0451"),
        }
        for suffix, (body, code) in cases.items():
            name = label + "_" + suffix
            source = folder / (name + ".rs")
            source.write_text(prefix + "pub fn ownership_control(pending: private_manual_continuation::Pending<'_>){" + start + body + "}\n")
            response = commands.run(name, [rustc, "--edition=2021", "--crate-type=lib", "--emit=metadata",
                                          source, "-o", folder / (name + ".rmeta")], succeeds=False)
            require(response.returncode != 0 and ("error[" + code + "]").encode() in response.stderr
                    and not (folder / (name + ".rmeta")).exists(),
                    "Manual Pending ownership control failed for an unrelated reason: " + name)
            result.append({"name": name, "expected_error": code, "source": identity(source), "refused": True,
                           "native_operation_executed": False})
    return result


def observations(output, executable):
    directory = output / "observations"
    matrices, pairs = {}, []
    for name, count in (("io", 32), ("domains", 22)):
        value = json.loads((directory / (name + ".json")).read_bytes())
        require(value["pairs"] == len(value["cases"]) == count, "Incomplete manual " + name + " matrix")
        matrices[name] = value
        pairs += value["cases"]
    for name, expected in (("io", {"Raw": 16, "Typed": 16}), ("domains", {"Raw": 14, "Typed": 8})):
        require({role: sum(row["role"] == role for row in matrices[name]["cases"])
                 for role in ("Raw", "Typed")} == expected, "Manual role accounting differs")
    for row in pairs:
        custody = row["custody"]
        require(row["original"] == row["candidate"]
                and custody["before_mapper"] == custody["after_mapper_before_drop"]
                and custody["error_survived_actual_drop"], "Actual manual error types or held custody differ")
    lifetime = json.loads((directory / "lifetime.json").read_bytes())
    require(lifetime["histories"] == len(lifetime["cases"]) == 4
            and lifetime["ordinary_shared_owner_followup_pairs"] == 4
            and not lifetime["journal_reread_in_factory"]
            and all(row["path_absent_during_factory"] and row["same_owner_followup_succeeded"]
                    and row["owned_error_survived_actual_drop_and_reuse"]
                    and row["original"] == row["candidate"] for row in lifetime["cases"]),
            "Actual absent-path/release/shared-owner reuse histories differ")
    controls = json.loads((directory / "controls.json").read_bytes())
    require(controls["copied_status_stage_refusals"] == len(controls["controls"]) == 323
            and all(row["refused"] for row in controls["controls"])
            and controls["forged_live_pending_views"] == 0
            and not controls["actual_native_failure_branches_executed_by_these_controls"],
            "Copied status/stage control scope differs")
    constructors = json.loads((directory / "constructor-controls.json").read_bytes())
    require(len(constructors["constructors"]) == 3 and constructors["direct_standard_type_controls_only"]
            and constructors["native_zero_write_eof_not_executed"]
            and all(row["original"] == row["candidate"] for row in constructors["constructors"]),
            "Separate genuine standard constructors differ")
    nonfailure = json.loads((directory / "nonfailure.json").read_bytes())
    require(len(nonfailure["actual_non_failure_phases"]) == 5
            and all(row["actual_failure_view_absent"] for row in nonfailure["actual_non_failure_phases"])
            and nonfailure["ordinary_success_controls"] == 2
            and not nonfailure["complete_original_success_equivalence_claimed"],
            "Actual nonfailure admission controls differ")
    poison = json.loads((directory / "poison.json").read_bytes())
    require(poison["pairs"] == len(poison["cases"]) == 2
            and {row["role"] for row in poison["cases"]} == {"Raw", "Typed"}
            and poison["actual_rust_guard_unwind_setup"] and poison["original_business_bodies_unchanged"]
            and not poison["actual_original_clock_error_history"]
            and not poison["allocator_event_count_observed_by_this_test"]
            and not poison["old_native_entries_use_this_custodian"]
            and all(row["original"] == row["candidate"] and row["real_poison_error_guard_held_during_factory"]
                    and row["error_survived_actual_guard_drop"] and not row["native_status_forged"]
                    for row in poison["cases"]), "Actual poisoned-owner loan evidence differs")
    process = json.loads((directory / "poison-process.json").read_bytes())
    stdout, stderr = bytes.fromhex(process["stdout_hex"]), bytes.fromhex(process["stderr_hex"])
    name = "adapter::tests::poisoned_owner_factory_keeps_the_authentic_poison_error_guard_live"
    require(process["fresh_process"] and process["exit_code"] == 0
            and process["executable_sha256"] == identity(executable)["sha256"]
            and process["args"] == ["--exact", name, "--test-threads=1", "--nocapture"]
            and process["parent_lock_before"] == process["parent_lock_after"]
            and re.findall(rb"test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; "
                           rb"(\d+) ignored; (\d+) measured; (\d+) filtered out;", stdout)
                == [(b"ok", b"1", b"0", b"0", b"0", b"14")]
            and b"qualification original guard unwind" in stderr
            and b"qualification native guard unwind" in stderr,
            "Fresh poisoned-owner primitive control did not execute completely")
    (directory / "poison-child.stdout.raw").write_bytes(stdout)
    (directory / "poison-child.stderr.raw").write_bytes(stderr)
    return {"complete_original_native_normal_error_pairs": len(pairs), "io_pairs": 32, "literal_domain_pairs": 22,
            "separate_poisoned_owner_original_error_pairs": 2, "poisoned_owner_fresh_processes": 1,
            "poison_setup_is_real_guard_unwind_primitive_control": True,
            "original_clock_error_history_executed_by_this_gate": False,
            "allocator_event_count_observed_by_this_gate": False,
            "lifetime_histories": 4, "shared_owner_followup_success_pairs": 4,
            "copied_status_stage_refusals": 323, "separate_standard_constructor_controls": 3,
            "actual_nonfailure_phase_controls": 5, "forged_live_pending_views": 0,
            "path_replacement_domain_and_native_zero_write_eof_not_executed": True}


def qualify(output, target):
    output, target = Path(output).resolve(), Path(target).resolve()
    require(not output.is_relative_to(ROOT) and not target.is_relative_to(ROOT), "Keep evidence outside source")
    require(PROFILE not in os.environ, "Begin without an ambient selected Pending qualification")
    output.mkdir(parents=True, exist_ok=False)
    target.mkdir(parents=True, exist_ok=True)
    commands = Commands(output)
    for source in [*HERE.iterdir(), ROOT / "hia/tests/test_worker_private_manual_pending_error_bridge.py"]:
        if source.is_file():
            destination = output / "authored-source" / source.relative_to(ROOT)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
    result = {"schema": "trnm.worker-private-live-manual-pending-error-bridge.v1", "status": "FAIL",
              "ptrace_invoked": False, "worker_consumer_selected": False, "production_activation": False,
              "raw_typed_continuation_implemented_here": False, "borrowed_manual_error_factories_implemented_here": True, "clock_poisoning_qualified_by_this_gate": False,
              "allocator_failure_and_allocation_timing_equivalence": False,
              "poison_error_allocation_events_counted_here": False, "complete_backtrace_positions_equal": False,
              "static_worker_dispatch_changed": False}
    try:
        commands.run("preflight", ["bash", "scripts/project-preflight.sh"])
        context = commands.run("actual-head", ["git", "--no-replace-objects", "rev-parse", "HEAD", "HEAD^{tree}"])
        result["actual_git_head_and_tree"] = context.stdout.decode().splitlines()
        cargo, env, runtime = retained.fixed_toolchain(commands)
        for name in (PROFILE, "TRNM_WORKER_PRIVATE_OWNER_BRIDGE_PROFILE", "HIA_MANUAL_PENDING_POISON_FACTORY_CHILD"):
            env.pop(name, None); runtime.pop(name, None)
        env["LC_ALL"] = runtime["LC_ALL"] = "C"
        temporary = output / "tmp"
        temporary.mkdir()
        env["TMPDIR"] = runtime["TMPDIR"] = str(temporary)
        retained.original_sources(commands)
        native = output / "native"
        commands.run("actual-continuation-build", [sys.executable, "-B", "-m",
                     "hia.platform.worker_private_manual_continuation_v4.build", "--output", native],
                     env=dict(os.environ, LC_ALL="C", TMPDIR=str(temporary)))
        library = native / LIBRARY
        native_proof = json.loads((native / "build.json").read_bytes())
        require(native_proof["status"] == "PASS" and native_proof["artifact"] == identity(library),
                "Actual continuation image did not build")
        prefix, original_proof = previous.captured_original(output)
        directory, lock, project_inputs = project(output, prefix, native)
        raw = commands.run("locked-metadata", [cargo, "metadata", "--offline", "--locked", "--format-version=1",
                           "--manifest-path", directory / "Cargo.toml"], env=env, cwd=directory).stdout
        metadata, features = check_metadata(raw, lock, directory)
        registry = output / "registry"
        registry.mkdir()
        registry_before = registry_inputs(metadata, lock, registry)
        save(output / "registry-before.json", registry_before)
        baseline, roster = binary(commands, cargo, directory, target, env, "unselected")
        require(roster == [], "Unselected project exposed Pending qualification tests")
        baseline_needed = image.needed(baseline)
        require(LIBRARY not in baseline_needed, "Unselected project linked the continuation")
        artifacts = output / "artifacts"
        artifacts.mkdir()
        shutil.copyfile(baseline, artifacts / "unselected")
        selected = dict(env, **{PROFILE: "selfhost"})
        executable, roster = binary(commands, cargo, directory, target, selected, "selected")
        require(sorted(roster) == expected_tests(), "Complete Pending/frozen test roster differs")
        inspection = inspect_consumer(executable, library, native, baseline_needed)
        shutil.copyfile(executable, artifacts / "selected")
        artifact_before = {str(path): identity(path) for path in (executable, library)}
        (output / "observations").mkdir()
        runtime["HIA_PRIVATE_MANUAL_PENDING_ERROR_OBSERVATIONS"] = str(output / "observations")
        execution = retained.execute_suite(commands, "live-pending-errors", executable, runtime, sorted(roster))
        require(execution["status"] == "PASS", "Real Pending error tests failed; original streams retained")
        observed = observations(output, executable)
        require(artifact_before == {name: identity(name) for name in artifact_before}, "Actual image changed")
        inspect_consumer(executable, library, native, baseline_needed)
        commands.run("strict-selected-clippy", cargo_argv(cargo, directory, target, "clippy",
                     ("--all-targets", "--", "-D", "warnings")), env=selected, cwd=directory)
        compiler = Path(env.get("RUSTC", shutil.which("rustc"))).resolve(strict=True)
        controls = ownership_controls(commands, output, compiler, directory / "custody-parent.rs")
        commands.run("mapper-rustfmt", [compiler.parent / "rustfmt", "--edition=2021", "--check",
                     "--config", "skip_children=true", HERE / "adapter.rs", HERE / "adapter_tests.rs"])
        registry_after = registry_inputs(metadata, lock, registry)
        save(output / "registry-after.json", registry_after)
        require(registry_before == registry_after, "Actual locked crate sources changed")
        require({name: identity(directory / name) for name in project_inputs} == project_inputs,
                "Generated original/continuation qualification input changed")
        result.update(status="PASS", execution=execution, native_test_roster=roster, original=original_proof,
                      native_artifact=native_proof["artifact"], final_image=inspection,
                      project_inputs=project_inputs, features=features,
                      full_original_lock_sha256=original.LOCK_SHA256,
                      projected_lock_sha256=hashlib.sha256(lock).hexdigest(),
                      observations=observed, strict_clippy=True, ownership_compile_refusals=controls,
                      actual_failure_and_poisoned_owner_loans_borrow_live_pending=True,
                      owned_errors_survive_actual_release=True, original_error_types_and_chains_equal=True, poison_error_guard_held_during_factory=True)
    except Exception as error:
        result["failure"] = repr(error)
        raise
    finally:
        after = sources()
        save(output / "source-after.json", after)
        result["source_unchanged"] = after == commands.expected
        result["command_count"] = len(commands.records)
        if not result["source_unchanged"]:
            result["status"] = "FAIL"
        save(output / "result.json", result)
    require(result["status"] == "PASS" and result["source_unchanged"], "Pending error qualification failed")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--target-dir", required=True, type=Path)
    args = parser.parse_args()
    result = qualify(args.output, args.target_dir)
    print(json.dumps({name: result[name] for name in
                      ("schema", "status", "source_unchanged", "command_count", "observations")}, sort_keys=True))


if __name__ == "__main__":
    main()
