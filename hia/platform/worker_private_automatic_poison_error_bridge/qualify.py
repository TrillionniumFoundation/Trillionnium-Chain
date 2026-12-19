"""Qualify the live v5 poison factory and frozen normal errors on the same owner."""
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
from hia.platform.worker_private_automatic_submission_v2 import qualify_replay
from hia.platform.worker_private_automatic_continuation_v5 import build as native_build, compose
from hia.platform.worker_private_owner_error_bridge import qualify as previous
from hia.platform.worker_private_owner_bridge import package, image
from hia.platform.worker_private_manual_continuation_v4 import build as native_image
from . import derive

ROOT = package.ROOT
HERE = Path(__file__).resolve().parent
BOUNDARY = ROOT / "trillionnium/crates/trnm-worker-task-state-boundary/src"
NAME = "trnm-worker-private-automatic-poison-error-qualification"
PROFILE = "HIA_PRIVATE_AUTOMATIC_POISON_ERROR_QUALIFICATION"
LIBRARY = "libtrnm_worker_private_manual_continuation_v4.so"
NEW_TESTS = {
    "poison_factory_tests::actual_poison_error_survives_guard_drop_in_a_fresh_process",
    "adapter::tests::live_borrowed_json_matches_the_complete_original_corpus",
    "adapter::tests::genuine_utf8_uses_actual_held_history_for_all_error_widths",
    "adapter::tests::automatic_io_types_match_while_its_actual_guard_remains_live",
    "adapter::tests::automatic_literal_errors_keep_original_static_payloads_in_custody",
    "adapter::tests::actual_payloads_and_owned_errors_survive_absent_paths_and_drop",
    "adapter::tests::copied_diagnostic_controls_do_not_forge_or_mutate_a_pending",
    "adapter::tests::standard_constructor_and_copied_status_refusals_remain_explicit_controls",
}
identity, save, require = package.identity, package.save, package.require


def sources():
    result = previous.sources()
    result.update(native_build.sources())
    for name in derive.PINS:
        result[name] = identity(ROOT / name)
    names = [p.relative_to(ROOT).as_posix() for p in HERE.rglob("*")
             if p.is_file() and "__pycache__" not in p.parts]
    names += [
        "hia/tests/test_worker_private_automatic_poison_error_bridge.py",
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
            and all(parent_bytes.count(name) == 1 for name in
                    (b"pub mod automatic;", b"pub mod manual;", b"pub mod automatic_v5;")),
            "Composed continuation is not the unchanged one-custodian parent")
    parent.write_bytes(parent_bytes)
    normal, normal_proof, copied = derive.normal_module(directory)
    modules = [
        "extern crate self as trnm_worker_task_state_boundary;",
        "#[path=" + json.dumps(str(BOUNDARY / "private_owner.rs")) + "]\npub mod private_owner;",
        "#[path=" + json.dumps(str(parent)) + "]\npub mod custody_boundary;",
        "pub use custody_boundary::automatic_v5 as private_automatic_continuation;",
        "#[path=" + json.dumps(str(normal)) + "]\npub mod adapter;",
        "#[path=" + json.dumps(str(HERE / "adapter.rs")) + "]\npub mod poison_adapter;",
        "#[cfg(test)]\n#[path=" + json.dumps(str(HERE / "adapter_tests.rs")) + "]\nmod poison_factory_tests;",
    ]
    module = ("\n" + "\n".join("#[cfg(private_automatic_poison_error_qualification)]\n" + item
                              for item in modules) + "\n").encode()
    (directory / "src/lib.rs").write_bytes(prefix + module)
    script = [
        'fn main() {',
        ' println!("cargo::rustc-check-cfg=cfg(private_automatic_poison_error_qualification)");',
        ' println!("cargo::rerun-if-env-changed=' + PROFILE + '");',
        ' let selected = std::env::var_os("' + PROFILE + '");',
        ' if selected.is_none() { return; }',
        ' assert_eq!(selected.as_deref(), Some(std::ffi::OsStr::new("selfhost")));',
        ' let native = ' + json.dumps(str(native / "runtime")) + ';',
        ' println!("cargo::rustc-link-search=native={native}");',
        ' println!("cargo::rustc-link-lib=dylib=trnm_worker_private_manual_continuation_v4");',
        ' println!("cargo::rustc-link-arg=-Wl,-rpath,{native}");',
        ' println!("cargo::rustc-link-arg=-Wl,-z,noexecstack,-z,relro,-z,now");',
        ' println!("cargo::rustc-cfg=private_automatic_poison_error_qualification");',
        '}', '',
    ]
    (directory / "build.rs").write_text("\n".join(script))
    paths = [directory / name for name in ("Cargo.toml", "Cargo.lock", "src/lib.rs", "build.rs")]
    paths += [parent, *copied]
    return directory, lock, {path.relative_to(directory).as_posix(): identity(path) for path in paths}, normal_proof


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
    def named(path):
        return re.findall(r"(?m)^#\[test\]\nfn ([a-z0-9_]+)\(", path.read_text())
    serde = named(previous.FACTORY / "serde_error_tests.rs")
    legacy = named(BOUNDARY / "private_owner_tests.rs")
    require(len(serde) == len(set(serde)) == 6 and len(legacy) == len(set(legacy)) == 8,
            "Frozen genuine factory or safe-owner test roster differs")
    return sorted(NEW_TESTS | {"adapter::genuine::tests::" + name for name in serde}
                  | {"private_owner::tests::" + name for name in legacy})


def inspect_consumer(executable, library, native, baseline):
    raw = Path(executable).read_bytes()
    header, sections, symbols, string = native_image.elf(raw)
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
    require(not any(row["name"] in native_image.PUBLIC and row["section"] for row in symbols(".symtab"))
            and not any(row["name"] in ("wpm_context", "wpm_statx_state") for row in symbols(".symtab")),
            "Rust executable duplicated native owner definitions")
    inspection = native_image.inspect_product(library, native / "runtime/automatic/custody/v2")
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
              'pub use custody_boundary::automatic_v5 as private_automatic_continuation;\n')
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
            "forge": ("let _=private_automatic_continuation::" + type_name + " {pending:&pending};", "E0451"),
        }
        for suffix, (body, code) in cases.items():
            name = label + "_" + suffix
            source = folder / (name + ".rs")
            source.write_text(prefix + "pub fn ownership_control(pending: private_automatic_continuation::Pending<'_>){" + start + body + "}\n")
            response = commands.run(name, [rustc, "--edition=2021", "--crate-type=lib", "--emit=metadata",
                                          source, "-o", folder / (name + ".rmeta")], succeeds=False)
            require(response.returncode != 0 and ("error[" + code + "]").encode() in response.stderr
                    and not (folder / (name + ".rmeta")).exists(),
                    "Manual Pending ownership control failed for an unrelated reason: " + name)
            result.append({"name": name, "expected_error": code, "source": identity(source), "refused": True,
                           "native_operation_executed": False})
    return result


def observations(output, corpus):
    directory = output / "observations"
    coverage = json.loads((directory / "json-coverage.json").read_bytes())
    inputs = [json.loads(line) for line in (output / "corpus/corpus.jsonl").read_text().splitlines()]
    names = [f"json-case-{index:04}.json" for index in range(len(inputs))]
    require(sorted(p.name for p in directory.glob("json-case-*.json")) == sorted(names),
            "Incomplete real JSON corpus observations")
    rows = [json.loads((directory / name).read_bytes()) for name in names]
    require([row["name"] for row in rows] == [row["name"] for row in inputs]
            and coverage["total"] == corpus["cases"] == len(inputs) == 24750
            and coverage["pairs"] == 17298 and coverage["exclusions"] == 7452
            and sum(row["native_executed"] for row in rows) == coverage["pairs"]
            and coverage["codes"] == [*range(1, 13), *range(14, 20), *range(40, 47)],
            "Actual original JSON corpus accounting changed")
    pairs = [row for row in rows if row["native_executed"]]
    matrices = {}
    for name, count in (("utf8", 650), ("io", 16), ("domains", 28)):
        value = json.loads((directory / (name + ".json")).read_bytes())
        require(value["pairs"] == len(value["cases"]) == count, "Incomplete Pending " + name + " matrix")
        matrices[name] = value
        pairs += value["cases"]
    for row in pairs:
        custody = row["custody"]
        require(row["original"] == row["candidate"]
                and custody["before_mapper"] == custody["after_mapper_before_drop"]
                and custody["error_survived_actual_drop"],
                "Actual error types or live custody observations differ")
    lifetime = json.loads((directory / "lifetime.json").read_bytes())
    require(len(lifetime["cases"]) == 3 and lifetime["none_and_some_empty_distinct"]
            and [row["decoded_utf8"] for row in lifetime["cases"]] == ["abc\0界", "", None]
            and all(row["path_absent_during_mapper"] and row["both_mappings_actually_released"]
                    and row["same_owner_followup_succeeded"] and row["genuine_error_survived_drop_and_reuse"]
                    and row["original"] == row["candidate"] for row in lifetime["cases"]),
            "Actual borrowed payload or post-Drop lifetime evidence differs")
    controls = json.loads((directory / "controls.json").read_bytes())
    require(len(controls["controls"]) == 28 and all(row["refused"] for row in controls["controls"])
            and controls["live_owned_payload_unchanged"] and not controls["mutated_native_record_executed"],
            "Copied diagnostic refusal coverage differs")
    constructors = json.loads((directory / "constructor-controls.json").read_bytes())
    require(len(constructors["constructors"]) == 3 and constructors["copied_status_refusals"] == 16
            and constructors["forged_pending_views"] == 0, "Standard constructor/copied-status control differs")
    return {"complete_original_native_error_pairs": len(pairs), "json": coverage,
            "utf8_pairs": 650, "io_pairs": 16, "literal_domain_pairs": 28, "lifetime_histories": 3,
            "copied_diagnostic_refusals": 28, "copied_status_refusals": 16,
            "separate_standard_constructor_controls": 3, "forged_live_pending_views": 0,
            "path_replacement_domains_and_native_zero_write_eof_not_executed": True}


def poison_observations(output, executable):
    directory = output / "observations"
    value = json.loads((directory / "poison.json").read_bytes())
    process = json.loads((directory / "poison-process.json").read_bytes())
    require(value["pairs"] == len(value["cases"]) == 3
            and [row["index"] for row in value["cases"]] == [0, 1, 2]
            and value["actual_rust_guard_unwind_setup"]
            and not value["actual_original_clock_error_history"]
            and not value["allocator_event_count_observed_by_this_test"],
            "Actual poison factory histories or stated scope differ")
    for row in value["cases"]:
        require(row["original"] == row["candidate"]
                and row["real_poison_error_guard_held_during_factory"]
                and not row["native_status_forged"] and row["error_survived_actual_guard_drop"],
                "Poison factory lost its true type or live guard")
        require(row["candidate"]["static_str_downcast"] == "submission owner lock poisoned"
                and row["candidate"]["string_downcast"] is None,
                "Poison factory erased the original static literal payload")
    require(process["fresh_process"] and process["exit_code"] == 0
            and process["executable_sha256"] == identity(executable)["sha256"]
            and process["parent_lock_before"] == process["parent_lock_after"],
            "Poison child used another image or altered the parent owner")
    stdout, stderr = bytes.fromhex(process["stdout_hex"]), bytes.fromhex(process["stderr_hex"])
    require((f"1 passed; 0 failed; 0 ignored; 0 measured; {len(expected_tests()) - 1} filtered out").encode() in stdout,
            "Poison child did not execute exactly its selected real test")
    (directory / "poison-child.stdout.raw").write_bytes(stdout)
    (directory / "poison-child.stderr.raw").write_bytes(stderr)
    return {"separate_poisoned_owner_original_error_pairs": 3, "poisoned_owner_fresh_processes": 1,
            "poison_setup_is_real_guard_unwind_primitive_control": True,
            "original_clock_error_history_executed_by_this_gate": False,
            "allocator_event_count_observed_by_this_gate": False}


def qualify(output, target):
    output, target = Path(output).resolve(), Path(target).resolve()
    require(not output.is_relative_to(ROOT) and not target.is_relative_to(ROOT), "Keep evidence outside source")
    require(PROFILE not in os.environ, "Begin without an ambient selected Pending qualification")
    output.mkdir(parents=True, exist_ok=False)
    target.mkdir(parents=True, exist_ok=True)
    commands = Commands(output)
    for source in [*HERE.iterdir(), ROOT / "hia/tests/test_worker_private_automatic_poison_error_bridge.py"]:
        if source.is_file():
            destination = output / "authored-source" / source.relative_to(ROOT)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
    result = {"schema": "trnm.worker-private-live-automatic-poison-error-bridge.v1", "status": "FAIL",
              "ptrace_invoked": False, "worker_consumer_selected": False, "production_activation": False,
              "raw_typed_continuation_implemented_here": False, "clock_poisoning_qualified_by_this_gate": False,
              "allocator_failure_and_allocation_timing_equivalence": False,
              "serde_position_factory_has_original_time_cost": False, "complete_backtrace_positions_equal": False,
              "static_worker_dispatch_changed": False}
    try:
        commands.run("preflight", ["bash", "scripts/project-preflight.sh"])
        context = commands.run("actual-head", ["git", "--no-replace-objects", "rev-parse", "HEAD", "HEAD^{tree}"])
        result["actual_git_head_and_tree"] = context.stdout.decode().splitlines()
        previous.frozen_factory()
        cargo, env, runtime = retained.fixed_toolchain(commands)
        for name in (PROFILE, "TRNM_WORKER_PRIVATE_OWNER_BRIDGE_PROFILE", "HIA_AUTOMATIC_V5_POISON_FACTORY_CHILD"):
            env.pop(name, None); runtime.pop(name, None)
        env["LC_ALL"] = runtime["LC_ALL"] = "C"
        temporary = output / "tmp"
        temporary.mkdir()
        env["TMPDIR"] = runtime["TMPDIR"] = str(temporary)
        retained.original_sources(commands)
        native = output / "native"
        commands.run("actual-continuation-build", [sys.executable, "-B", "-m",
                     "hia.platform.worker_private_automatic_continuation_v5.build", "--output", native],
                     env=dict(os.environ, LC_ALL="C", TMPDIR=str(temporary)))
        library = native / "runtime" / LIBRARY
        native_proof = json.loads((native / "build.json").read_bytes())
        require(native_proof["status"] == "PASS" and native_proof["artifact"] == identity(library),
                "Actual continuation image did not build")
        prefix, original_proof = previous.captured_original(output)
        directory, lock, project_inputs, normal_test_derivation = project(output, prefix, native)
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
        corpus_directory = output / "corpus"
        corpus_directory.mkdir()
        corpus = qualify_replay.corpus(corpus_directory)
        (output / "observations").mkdir()
        runtime.update({"HIA_PRIVATE_PENDING_ERROR_CORPUS": str(corpus_directory / "corpus.jsonl"),
                        "HIA_PRIVATE_PENDING_ERROR_OBSERVATIONS": str(output / "observations")})
        execution = retained.execute_suite(commands, "live-pending-errors", executable, runtime, sorted(roster))
        require(execution["status"] == "PASS", "Real Pending error tests failed; original streams retained")
        observed = observations(output, corpus)
        observed.update(poison_observations(output, executable))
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
        previous.frozen_factory()
        result.update(status="PASS", execution=execution, native_test_roster=roster, original=original_proof,
                      native_artifact=native_proof["artifact"], final_image=inspection,
                      project_inputs=project_inputs, normal_test_derivation=normal_test_derivation,
                      frozen_factory=dict(previous.FROZEN), features=features,
                      full_original_lock_sha256=original.LOCK_SHA256,
                      projected_lock_sha256=hashlib.sha256(lock).hexdigest(), corpus=corpus,
                      observations=observed, strict_clippy=True, ownership_compile_refusals=controls,
                      actual_history_and_diagnostic_borrowed_from_live_pending=True,
                      owned_errors_survive_actual_release=True, original_error_types_and_chains_equal=True)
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
