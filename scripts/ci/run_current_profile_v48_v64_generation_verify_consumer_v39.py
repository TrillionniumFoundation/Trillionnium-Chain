#!/usr/bin/env python3
'Execute retained generation-verify-consumer-v39 native observations under genuine current V48/V64 admission.\n\nThe separately versioned source route preserves the historical driver. Native\ncommands, deadlines, observers, comparison counts and refusal gates are retained.\nHistorical execution is not current qualification.'
from __future__ import annotations
import argparse
from contextlib import contextmanager
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import struct
import sys
import traceback

ROOT = Path(__file__).resolve().parents[2]
CI_ROOT = ROOT / "scripts/ci"
for entry in (ROOT, CI_ROOT):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))
if __name__ == "__main__":
    import hia_exact_ci_python as python_entry
    if Path(python_entry.__file__).resolve(strict=True) != CI_ROOT / "hia_exact_ci_python.py":
        raise RuntimeError("Canonical Python entry belongs to another producer")
    python_entry.reexec_canonical_python()
import hia_exact_ci_inputs_v32 as inputs
import hia_current_profiles_current_v48_v64 as current_profile
import hia_current_execution_scope_current_v48_v64 as execution_scope
import run_generation_streaming_prepare_v32 as shared
inputs.require(Path(inputs.__file__).resolve(strict=True) == CI_ROOT / "hia_exact_ci_inputs_v32.py"
               and Path(shared.__file__).resolve(strict=True) ==
               CI_ROOT / "run_generation_streaming_prepare_v32.py" and shared.ROOT == ROOT,
               "V39 shared input and consumer readers belong to another producer")

from run_generation_streaming_prepare_v32 import (
    exact, ordinary, retain, extra_compiled_snapshot, compiled_dependencies,
    reference_snapshot, provider_snapshot, provider_environment, build_python,
    cargo_environment, reader_environment, registered_tests, executed_tests,
    public_symbols, normalization_matches, rejected, STATE_CONTROLS,
    REFERENCE, REFERENCE_LOCK, REFERENCE_RUST_TREE, BOUNDARY, PACKAGES,
    ORIGINAL_NODE_IGNORED, ORIGINAL_NODE_IGNORED_SOURCE, ORIGINAL_NODE_IGNORED_BLOB,
    EXTRA_COMPILED_INPUTS, PQ_KEYS)

PROFILE = "hia/platform/generation_bulk_consumer_v37"
LOCAL_PROFILE = "hia/platform/generation_streaming_local_mutation_v33"
BULK = "hia-generation-checked-bulk-fold-native"
VERIFY = "hia-generation-verify-native"
VERIFY_PROFILE = "hia/platform/generation_streaming_verify_v39"
RAW_FILES = {"fold": "g34-fold-raw.o", "prepare": "g32-prepare-raw.o"}
OBJECT_FILES = {"fold": "g34-fold.o", "prepare": "g32-prepare.o", "mutation": "mutation.o",
                "verify": "verify.o", "readback": "readback.o", "checkpoint": "checkpoint.o"}
NATIVE_ENVIRONMENT_KEYS = (
    "HIA_TOOLCHAIN_ROOT", "TRNM_HIA_PREPARE_BACKEND", "TRNM_HIA_PREPARE_COMPILER",
    "TRNM_HIA_PREPARE_COMPILER_SHA256", "TRNM_HIA_PYTHON", "PATH",
)
PREPARE = "hia-generation-prepare-native"
LOCAL = "hia-generation-local-mutation-native"
CI_FILES = (*shared.CI_FILES,
    "scripts/ci/run_generation_checked_bulk_consumer_v37.py",
    "scripts/ci/hia_local_mutation_original_v33.py",
    "scripts/ci/hia_original_observer_inputs_v33.py",
    "scripts/ci/test_hia_original_observer_inputs_v33.py",
    ".github/workflows/generation-checked-bulk-consumer-v37.yml",
    "scripts/ci/hia_exact_ci_graph_v33.py", "scripts/ci/hia_exact_ci_graph_v37.py",
    "scripts/ci/test_hia_exact_ci_graph_v37.py", "scripts/ci/test_hia_exact_ci_inputs_v37.py",
    "scripts/ci/test_hia_generation_checked_bulk_consumer_v37.py",
    PROFILE + "/build_static.py", PROFILE + "/readback.py",
    "scripts/ci/run_generation_verify_consumer_v39.py",
    "scripts/ci/hia_exact_ci_graph_v39.py", "scripts/ci/test_hia_exact_ci_graph_v39.py",
    "scripts/ci/test_hia_exact_ci_inputs_v39.py", "scripts/ci/test_hia_generation_verify_consumer_v39.py",
    ".github/workflows/generation-verify-consumer-v39.yml",
    VERIFY_PROFILE + "/build_static.py", VERIFY_PROFILE + "/readback.py")
CI_FILES = (*CI_FILES, *current_profile.source_files('generation-verify-consumer-v39'))
LOCAL_TESTS = {
    "m12": (
        ("trnm-service-settlement/src/native_generation_budget_v2/tests/native_local_v33.rs",
         "native_generation_budget_v2::tests::native_local_v33::"),
        ("trnm-service-settlement/src/native_generation_budget_v2/native_error_v32.rs",
         "native_generation_budget_v2::native_error_v32::tests::")),
    "node": (
        ("trnm-pon-node/src/store/async_w1_generation_v2/tests/recovery_v3/native_local_v33.rs",
         "store::async_w1_generation_v2::tests::recovery_v3::native_local_v33::"),),
}
VERIFY_TESTS = {
    "m12": (("trnm-service-settlement/src/native_generation_budget_v2/tests/native_verify_v39.rs",
             "native_generation_budget_v2::tests::native_verify_v39::"),),
    "node": (("trnm-pon-node/src/store/async_w1_generation_v2/tests/recovery_v3/native_verify_v39.rs",
              "store::async_w1_generation_v2::tests::recovery_v3::native_verify_v39::"),),
}
ENTRIES = {"fold": "trnm_g34_fold_step", "prepare": "trnm_g32_prepare_step",
           "mutation": "trnm_g33_mutate_step", "verify": "trnm_g39_verify_step",
           "readback": "trnm_g44_readback_step", "checkpoint": "trnm_g45_checkpoint_step",
           "recovery_context": "trnm_g47_recovery_context",
           "recovery_checkpoint": "trnm_g47_recovery_checkpoint"}


def declarations(rows):
    names = []
    for relative, prefix in rows:
        source = (ROOT / "trillionnium/crates" / relative).read_text()
        inputs.require(re.search(r"#\[\s*ignore(?:\s|\]|=)", source) is None,
                       "A required native local mutation test was ignored")
        found = re.findall(r"(?m)^\s*#\[test\]\s*\n\s*fn ([A-Za-z_][A-Za-z0-9_]*)\s*\(", source)
        inputs.require(len(found) == source.count("#[test]"), "Unaccounted local mutation test declaration")
        names.extend(prefix + name for name in found)
    inputs.require(names and len(names) == len(set(names)), "Empty or duplicate local mutation tests")
    return sorted(names)


def declared_tests(kind):
    if kind == "provider":
        original = shared.declared_tests(kind)
        common = execution_scope.common_tests("boundary")
        inputs.require(not set(original) & set(common), "Boundary native tests overlap the default registry")
        return {"default": original, "native": sorted(original + common)}
    local = declarations(LOCAL_TESTS[kind])
    combined = sorted(set(local) | set(shared.declared_tests(kind)))
    expected = {"m12": (19, 27), "node": (4, 8)}[kind]
    inputs.require((len(local), len(combined)) == expected,
                   "The complete local-only or combined required test roster changed")
    verify = declarations(VERIFY_TESTS[kind])
    inputs.require(len(verify) == {"m12": 11, "node": 5}[kind]
                   and not set(verify) & set(combined), "New verify tests are missing or collide with retained tests")
    common = execution_scope.common_tests(kind)
    inputs.require(not set(common) & set(combined + verify), "Common V48 execution tests collide with retained native tests")
    return {"verify": sorted(combined + verify + common)}


def feature_selection(mode, kind):
    inputs.require(mode in (None, "verify"), "Unknown checked-fold feature configuration")
    inputs.require(kind in PACKAGES, "Unknown checked-fold consumer package")
    selected = ["pq-native-openssl"] if kind == "node" else []
    if mode == "verify":
        selected.append(VERIFY)
    return selected


def verify_feature_profile(features, mode, label):
    inputs.require(mode in (None, "verify") and isinstance(features, list)
                   and all(isinstance(name, str) for name in features)
                   and len(features) == len(set(features)), "Unadmitted or duplicate Cargo feature observation")
    inputs.require(label in ("m12", "node", "provider"), "Unknown verify consumer feature observation")
    native = mode == "verify"
    if label == "provider":
        exact(sorted(name for name in features if name != "default"),
              sorted(("native", "local-mutation", "checked-bulk-fold", "verify")) if native else [],
              "Actual boundary did not select the complete explicit verify profile")
    else:
        exact(sorted(name for name in features if name.startswith("hia-generation-")),
              sorted((PREPARE, LOCAL, BULK, VERIFY)) if native else [],
              "Actual consumer generation feature closure differs")


def verify_entry_profile(symbols, mode, kind="m12"):
    inputs.require(mode in (None, "verify") and kind in ("m12", "node", "provider")
                   and isinstance(symbols, dict)
                   and all(isinstance(name, str) and isinstance(value, str)
                           for name, value in symbols.items()),
                   "Unadmitted actual consumer native symbol observation")
    actual = {name: value for name, value in symbols.items()
              if re.fullmatch(r"trnm_g[0-9]+_[A-Za-z0-9_]+", name) is not None}
    roles = () if mode is None else ("fold", "mutation", "prepare", "verify", "readback", "checkpoint",
                                    *execution_scope.DIGEST_COMPONENTS)
    expected = {ENTRIES[role]: "T" for role in roles}
    if kind == "provider":
        inputs.require(set(actual) <= set(expected) and all(value == "T" for value in actual.values()),
                       "Actual boundary ELF exposes an unselected native entry")
        required = {ENTRIES[role] for role in execution_scope.DIGEST_COMPONENTS} if mode else set()
        inputs.require(required <= set(actual), "Actual boundary ELF omitted a G47 digest")
        return
    exact(actual, expected, "Actual consumer ELF feature-specific HIA entry roster differs")


def bulk_reader():
    reader = importlib.import_module("hia.platform.generation_bulk_consumer_v37.readback")
    inputs.require(Path(reader.__file__).resolve(strict=True) == ROOT / PROFILE / "readback.py"
                   and Path(reader.build.__file__).resolve(strict=True) == ROOT / PROFILE / "build_static.py",
                   "Checked-fold source and machine readers belong to another producer")
    return reader


@contextmanager
def selected_native_environment(env):
    """Replay the observed Cargo selector scope and restore absent keys too."""
    inputs.require(isinstance(env, dict) and all(isinstance(key, str) and isinstance(value, str)
                   for key, value in env.items()), "Native reader environment must contain explicit strings")
    previous = {key: os.environ.get(key) for key in NATIVE_ENVIRONMENT_KEYS}
    try:
        for key in NATIVE_ENVIRONMENT_KEYS:
            if key in env:
                os.environ[key] = env[key]
            else:
                os.environ.pop(key, None)
        yield
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


@contextmanager
def bulk_reader_environment(prepared, env):
    with reader_environment(prepared, env):
        reader = bulk_reader()
        exact(reader.build.ENVIRONMENT_KEYS, NATIVE_ENVIRONMENT_KEYS,
              "A native selector was added without an exact reader environment binding")
        with selected_native_environment(env):
            yield


def bulk_archives(output, target, backend, source, env):
    reader = bulk_reader()
    receipts = sorted(target.glob(
        "debug/build/trnm-generation-prepare-boundary-*/out/v37-bulk-prepare/v37-native-build.json"))
    inputs.require(receipts, "The actual checked-fold Cargo build emitted no native archive")
    inputs.require(not list(target.glob(
        "debug/build/trnm-generation-prepare-boundary-*/out/libtrnm_generation_prepare_v32.a")),
        "The checked-fold Cargo target also emitted the old fold archive")
    result = []
    for index, receipt in enumerate(receipts):
        directory = receipt.parent
        actual = json.loads(receipt.read_bytes())
        for name, digest in actual["source_sha256"].items():
            inputs.require(name in source["sources"] and source["sources"][name]["sha256"] == digest
                           and ordinary(ROOT / name)["sha256"] == digest,
                           "Actual checked-fold producer input differs from the triggering source")
        evidence = output / ("bulk-archive-" + str(index))
        checked = reader.archive(ROOT, directory, evidence, backend)
        inputs.require(checked["status"] == "PASS" and checked["backend"] == backend
                       and checked["reference"] is False
                       and checked["source_core_and_fresh_raw_objects_replayed"] is True
                       and checked["normalization_independently_replayed"] is True
                       and checked["source_tool_and_artifact_intervals_unchanged"] is True,
                       "Actual checked-fold archive failed independent source/Core/object readback")
        exact(sorted(checked["objects"]), ["fold", "prepare"], "Checked-fold native object roster differs")
        result.append({"receipt_path": str(receipt), "receipt": ordinary(receipt),
                       "directory": str(directory), "cargo_output": str(directory.parent),
                       "archive": ordinary(directory / reader.build.ARCHIVE),
                       "independent_readback": ordinary(evidence / "result.json"),
                       "objects": checked["objects"], "rejected_data_controls": checked["rejected_data_controls"]})
    return result


def local_archives(output, target, backend, source, env, prepare_archives):
    reader = importlib.import_module("hia.platform.generation_witness_native_stack_v27.readback")
    inputs.require(reader.ROOT == ROOT and Path(reader.__file__).resolve(strict=True) ==
                   ROOT / "hia/platform/generation_witness_native_stack_v27/readback.py",
                   "Native source/Core reader belongs to another producer")
    receipts = sorted(target.glob(
        "debug/build/trnm-generation-prepare-boundary-*/out/local-mutation-v33/v33-native-build.json"))
    inputs.require(receipts, "The actual local feature emitted no mutation archive receipt")
    exact(sorted(str(path.parent.parent) for path in receipts),
          sorted(row["cargo_output"] for row in prepare_archives),
          "The fold and local mutation did not come from the same Cargo build invocations")
    component = ROOT / LOCAL_PROFILE / "mutate.hepta"
    _, _, _, _, rows = reader.toolchain.checked_source(component)
    captured = dict(rows)
    helper = ROOT / shared.PROFILE / "build_static.py"
    captured[helper] = helper.read_bytes()
    source_map = {path.relative_to(ROOT).as_posix(): hashlib.sha256(raw).hexdigest()
                  for path, raw in captured.items()}
    producer_map = {name: ordinary(ROOT / LOCAL_PROFILE / name)["sha256"]
                    for name in ("build_static.py", "mutate.hepta", "v32-inputs.json")}
    fold = shared.PROFILE + "/fold.hepta"
    dependency = {"source": fold, "sha256": ordinary(ROOT / fold)["sha256"],
                  "entry": "trnm_g32_fold_step"}
    result = []
    for index, path in enumerate(receipts):
        directory = path.parent
        built = json.loads(path.read_bytes())
        fixed = {"schema": "trnm.hia.generation-streaming-local-mutation-static.v33",
                 "status": "NATIVE_STATIC_ARCHIVE_EMITTED_NOT_EXECUTED", "backend": backend,
                 "public": ENTRIES["mutation"], "sqlite_objects_in_archive": 0,
                 "native_consumer_integrated": False, "production_activation": False}
        exact({key: built[key] for key in fixed}, fixed, "Local archive emission scope differs")
        exact(built["source_sha256"], source_map, "Local archive composition source roster differs")
        exact(built["producer_sha256"], producer_map, "Local archive producer source roster differs")
        exact(built["fold_dependency"], dependency, "Local archive borrowed another fold interface")
        for name, digest in {**source_map, **{LOCAL_PROFILE + "/" + n: h for n, h in producer_map.items()}}.items():
            inputs.require(source["sources"][name]["sha256"] == digest
                           and ordinary(ROOT / name)["sha256"] == digest,
                           "Mutation archive input differs from triggering source")
        omitted = dict(source_map)
        omitted.pop(next(iter(omitted)))
        controls = [rejected(lambda: exact(omitted, source_map, "Omitted mutation source"),
                             "omitted_native_source")]
        raw, normalized = directory / "mutation-raw.o", directory / "mutation.o"
        reader.native_receipt(component, raw, built["compiler_receipt"], backend, "object")
        inputs.require(ordinary(raw)["sha256"] == built["raw_sha256"]
                       and ordinary(normalized)["sha256"] == built["object_sha256"],
                       "Actual local mutation object identity differs")
        label = "local-archive-" + str(index)
        raw_symbols = public_symbols(output, label + "-raw-symbols", raw, env)
        normalized_symbols = public_symbols(output, label + "-symbols", normalized, env)
        inputs.require(raw_symbols.get("f0") == "T" and all(x == "T" for x in raw_symbols.values()),
                       "Raw mutation export surface differs")
        exact(normalized_symbols, {ENTRIES["mutation"]: "T"}, "Mutation public export surface differs")
        command = ["objcopy", "--redefine-sym=f0=" + ENTRIES["mutation"]]
        command += ["--localize-symbol=" + name for name in raw_symbols if name != "f0"]
        command += [str(raw), str(normalized)]
        exact(built["normalization_argv"], command, "Mutation object normalization command differs")
        replayed = output / (label + "-replayed.o")
        inputs.require(not replayed.exists(), "Mutation normalization replay output is not fresh")
        raw_before = ordinary(raw)
        inputs.run(output, label + "-normalization-replay", [*command[:-1], str(replayed)],
                   cwd=ROOT, env=env, timeout=60)
        exact(ordinary(raw), raw_before, "Normalization replay changed the raw mutation object")
        replay_bytes, object_bytes = replayed.read_bytes(), normalized.read_bytes()
        normalization_matches(replay_bytes, object_bytes, built["object_sha256"])
        from hia.platform.generation_sqlite_owner_v2.link_readback import Image
        obj = Image(object_bytes, 1)
        section, offset, _, _ = obj.function(ENTRIES["mutation"])
        changed = bytearray(object_bytes)
        changed[obj.sections[section][4] + offset] ^= 1
        changed = bytes(changed)
        controls.append(rejected(lambda: normalization_matches(replay_bytes, changed,
            hashlib.sha256(changed).hexdigest()), "mutation_text_changed_with_matching_claimed_hash"))
        archive = directory / "libtrnm_generation_local_mutation_v33.a"
        inputs.require(ordinary(archive)["sha256"] == built["archive_sha256"], "Local archive changed")
        exact(built["archive_argv"], ["ar", "rcsD", str(archive), str(normalized)],
              "Local mutation archive command differs")
        members = inputs.run(output, label + "-members", ["ar", "t", archive],
                             cwd=ROOT, env=env, timeout=30).stdout
        exact(members.decode().splitlines(), ["mutation.o"], "Unexpected local static archive member")
        member = inputs.run(output, label + "-member", ["ar", "p", archive, "mutation.o"],
                            cwd=ROOT, env=env, timeout=30).stdout
        inputs.require(member == object_bytes, "Mutation archive member differs from admitted object")
        result.append({"receipt_path": str(path), "receipt": ordinary(path), "archive": ordinary(archive),
                       "directory": str(directory), "source_core_and_actual_objects_rechecked": True,
                       "normalization_independently_replayed": True, "rejected_data_controls": controls})
    return result


def verify_archive_inputs(output, target, backend, source, prepare_archives):
    reader = importlib.import_module("hia.platform.generation_streaming_verify_v39.readback")
    inputs.require(Path(reader.__file__).resolve(strict=True) == ROOT / VERIFY_PROFILE / "readback.py",
                   "Verify native artifact reader belongs to another producer")
    receipts = sorted(target.glob(
        "debug/build/trnm-generation-prepare-boundary-*/out/verify-v39/v39-native-build.json"))
    inputs.require(receipts, "Actual Cargo verify builds did not produce a native archive")
    exact(sorted(str(path.parent.parent) for path in receipts),
          sorted(row["cargo_output"] for row in prepare_archives),
          "The actual verify and selected-fold objects came from different Cargo invocations")
    result = []
    for index, receipt in enumerate(receipts):
        directory = receipt.parent
        actual = json.loads(receipt.read_bytes())
        for name, digest in actual["source_sha256"].items():
            inputs.require(name in source["sources"] and source["sources"][name]["sha256"] == digest
                           and ordinary(ROOT / name)["sha256"] == digest,
                           "Verify archive source differs from triggering actual Git bytes")
        for name, digest in actual["producer_sha256"].items():
            relative = VERIFY_PROFILE + "/" + name
            inputs.require(relative in source["sources"]
                           and source["sources"][relative]["sha256"] == digest,
                           "Verify archive producer differs from the triggering actual Git bytes")
        evidence = output / ("verify-archive-" + str(index))
        checked = reader.archive(ROOT, directory, evidence, backend)
        inputs.require(checked["status"] == "PASS" and checked["backend"] == backend
                       and checked["source_core_and_fresh_raw_objects_replayed"] is True
                       and checked["normalization_independently_replayed"] is True
                       and checked["source_tool_and_artifact_intervals_unchanged"] is True,
                       "Actual Cargo verify archive failed independent source/Core/machine readback")
        exact(sorted(checked["objects"]), ["verify"], "Unexpected verify archive object roster")
        result.append({"receipt_path": str(receipt), "receipt": ordinary(receipt),
                       "directory": str(directory), "cargo_output": str(directory.parent),
                       "archive": ordinary(directory / reader.ARCHIVE),
                       "independent_readback": ordinary(evidence / "result.json"),
                       "objects": checked["objects"], "rejected_data_controls": checked["rejected_data_controls"]})
    return result


def linked_consumers(context, suites, prepare_archives, mutation_archives, verify_archives, mode, common_archives):
    module = importlib.import_module("hia.platform.generation_witness_constructor_v17.link_readback")
    inputs.require(Path(module.__file__).resolve(strict=True) ==
                   ROOT / "hia/platform/generation_witness_constructor_v17/link_readback.py",
                   "Actual machine-text reader belongs to another producer")
    inputs.require(mode == "verify", "Unadmitted linked native feature configuration")
    Image, check = module.Image, module.check_object
    roles = ("fold", "mutation", "prepare", "verify", "readback", "checkpoint")
    permitted = {ENTRIES[role] for role in (*roles, *execution_scope.DIGEST_COMPONENTS)}
    prepare_directories = [Path(row["directory"]) for row in prepare_archives]
    mutation_directories = [Path(row["directory"]) for row in mutation_archives]
    verify_directories = [Path(row["directory"]) for row in verify_archives]
    exact(sorted(common_archives), sorted(execution_scope.COMMON_COMPONENTS), "Both common archive rosters are required")
    common_directories = {role: [Path(row["directory"]) for row in common_archives[role]]
                          for role in execution_scope.COMMON_COMPONENTS}
    directories = {"fold": prepare_directories, "prepare": prepare_directories,
                   "mutation": mutation_directories, "verify": verify_directories,
                   **common_directories}
    inputs.require(all(directories.values()), "A required native object producer is absent")
    objects = {role: (directories[role][0] / OBJECT_FILES[role]).read_bytes() for role in roles}
    for role, raw in objects.items():
        for directory in directories[role]:
            inputs.require((directory / OBJECT_FILES[role]).read_bytes() == raw,
                           "Cargo builds supplied different native objects to the two consumers")
    result = {}
    for kind in ("m12", "node"):
        path = Path(suites[kind]["executable"])
        exact(ordinary(path), suites[kind]["identity"], "Executed native consumer ELF changed")
        raw = path.read_bytes()
        linked = Image(raw, 3)
        result[kind] = {"image": ordinary(path), "mode": mode, "objects": {}, "rejected_data_controls": []}
        entries = {name for table in linked.tables.values() for name, _, section, _, _ in table
                   if section and re.fullmatch(r"trnm_g[0-9]+_[A-Za-z0-9_]+", name) is not None}
        exact(sorted(entries), sorted(permitted),
              "Actual V39 consumer omits an entry or retains an unselected native fold")
        result[kind]["native_entries"] = sorted(entries)
        result[kind]["original_g32_fold_absent"] = True
        result[kind]["rejected_data_controls"].append(rejected(
            lambda: exact(sorted(entries | {"trnm_g32_fold_step"}), sorted(permitted), "Unexpected old fold export"),
            "retained_old_g32_fold"))
        for role, object_bytes in objects.items():
            anchor = ENTRIES[role]
            result[kind]["objects"][role] = check(raw, object_bytes, anchor, permitted)
            obj = Image(object_bytes, 1)
            object_section, offset, _, _ = obj.function(anchor)
            image_section, address, _, _ = linked.function(anchor)
            section = linked.sections[image_section]
            at = section[4] + address - section[3]
            changed = bytearray(raw)
            changed[at] ^= 1
            result[kind]["rejected_data_controls"].append(rejected(
                lambda: check(bytes(changed), object_bytes, anchor, permitted), role + "_linked_body_byte"))
            changed = bytearray(raw)
            changed_symbols = 0
            for index, symbols in linked.tables.items():
                table = linked.sections[index]
                for position, symbol in enumerate(symbols):
                    name, info, target_section, value, _ = symbol
                    if name == anchor and target_section and info & 15 == 2:
                        struct.pack_into("<Q", changed, table[4] + 24 * position + 8, value + 1)
                        changed_symbols += 1
            inputs.require(changed_symbols > 0, "Entry-retargeting control had no actual symbol")
            result[kind]["rejected_data_controls"].append(rejected(
                lambda: check(bytes(changed), object_bytes, anchor, permitted), role + "_entry_retargeted"))
            relocations = [row for row in obj.sections if row[1] == 4 and row[7] == object_section and row[5]]
            inputs.require(relocations, "Native call-retargeting control had no actual relocation")
            location, info, addend = struct.unpack_from("<QQq", object_bytes, relocations[0][4])
            inputs.require(info & 0xffffffff == 4 and addend == -4, "Unexpected control relocation shape")
            start = address - offset
            changed = bytearray(raw)
            relocated_at = section[4] + start - section[3] + location
            changed[relocated_at] ^= 1
            result[kind]["rejected_data_controls"].append(rejected(
                lambda: check(bytes(changed), object_bytes, anchor, permitted), role + "_call_retargeted"))
        exact(ordinary(path), suites[kind]["identity"], "Data controls changed the executed ELF")
        result[kind]["mutated_native_images_executed"] = False
    result["recovery_digests"] = execution_scope.linked_recovery(
        context, suites, common_archives, permitted)
    inputs.save(context / "linked-consumer-readback.json", result)
    return result


def library_suite(context, root, package, selector, features, env, expected, mode, label):
    cargo = Path(env["TRNM_HIA_RUSTC"]).with_name("cargo")
    argv = [cargo, "test", "--locked", "--offline", "--manifest-path", root / "trillionnium/Cargo.toml",
            "-p", package, "--lib", "--no-run", "--message-format=json"]
    if features:
        argv += ["--features", ",".join(features)]
    compiled = inputs.run(context, label + "-build", argv, cwd=root / "trillionnium",
                          env=cargo_environment(env), timeout=2400)
    events = [json.loads(line) for line in compiled.stdout.splitlines() if line]
    inputs.require(events and events[-1] == {"reason": "build-finished", "success": True},
                   "Incomplete real Cargo test build")
    artifacts = [row for row in events if row.get("reason") == "compiler-artifact"
                 and row["target"]["kind"] == ["lib"] and row["target"]["name"] == package.replace("-", "_")
                 and row["profile"]["test"] is True and row.get("executable")]
    inputs.require(len(artifacts) == 1, "Expected one actual library test executable")
    artifact = artifacts[0]
    executable, target = Path(artifact["executable"]), Path(env["CARGO_TARGET_DIR"])
    execution_scope.verify_original_test_profile(artifact["profile"], label)
    inputs.require(not artifact["fresh"] and executable.parent == target / "debug/deps"
                   and Path(artifact["target"]["src_path"]) == root / "trillionnium/crates" / package / "src/lib.rs"
                   and artifact["profile"]["debug_assertions"] is True
                   and artifact["profile"]["opt_level"] == ("3" if label == "node" else "0"),
                   "Actual test artifact source, freshness or original profile differs")
    verify_feature_profile(artifact["features"], mode, label)
    if label == "node":
        inputs.require("pq-native-openssl" in artifact["features"], "Original Node PQ feature was omitted")
        provider_environment(env)
        providers = [row for row in events if row.get("reason") == "build-script-executed"
                     and row["package_id"].endswith("#openssl-sys@0.9.117")]
        inputs.require(len(providers) == 1, "Actual openssl-sys build-script observation is missing")
        selected = providers[0]
        exact(selected["linked_paths"], ["native=" + str(Path(env["OPENSSL_DIR"]) / "lib")],
              "Actual openssl-sys link search selected another provider")
        inputs.require("static=ssl" in selected["linked_libs"] and "static=crypto" in selected["linked_libs"]
                       and not any(value in ("ssl", "crypto", "dylib=ssl", "dylib=crypto")
                                   for value in selected["linked_libs"]),
                       "Actual openssl-sys did not select both admitted static archives")
        inputs.save(context / "node-provider-build-script.json", selected)
    identity = ordinary(executable)
    with executable.open("rb") as stream:
        inputs.require(stream.read(4) == b"\x7fELF", "Actual test executable is not ELF")
    inputs.save(context / (label + "-artifact.json"), {"artifact": artifact, "identity": identity})
    package_cwd = root / "trillionnium/crates" / package
    listing = inputs.run(context, label + "-registry", [executable, selector, "--list", "--format", "terse"],
                         cwd=package_cwd, env=env, timeout=60)
    names = registered_tests(listing.stdout)
    ignored = ORIGINAL_NODE_IGNORED if label == "node" else {}
    ignored_listing = inputs.run(context, label + "-ignored-registry",
        [executable, selector, "--ignored", "--list", "--format", "terse"],
        cwd=package_cwd, env=env, timeout=60)
    exact(registered_tests(ignored_listing.stdout, allow_empty=True), sorted(ignored),
          "The exact original ignored registry changed or a new test was ignored")
    if expected is not None:
        exact(names, expected, "Original or required native tests disappeared or changed: " + label)
    if label in (*PACKAGES, "provider"):
        symbols = public_symbols(context, label + "-elf-symbols", executable, env)
        verify_entry_profile(symbols, mode, label)
    if label == "node":
        dynamic = inputs.run(context, label + "-dynamic", ["readelf", "--dynamic", executable],
                             cwd=package_cwd, env=env, timeout=60).stdout.decode()
        inputs.require(not re.search(r"NEEDED.*\[(?:libssl|libcrypto)\.so", dynamic),
                       "Node used a dynamic system OpenSSL instead of the admitted static provider")
    run = inputs.run(context, label + "-execute",
                     [executable, selector, "--test-threads=1", "--format", "pretty"],
                     cwd=package_cwd, env=env, timeout=2400, check=False)
    inputs.require(run.returncode == 0, "Actual required Rust suite failed: " + label)
    observed = executed_tests(run.stdout, names, ignored)
    exact(ordinary(executable), identity, "Test ELF changed during real execution")
    return {"executable": str(executable), "identity": identity, "features": artifact["features"],
            "original_test_profile": artifact["profile"], "registry": names, "executed": observed}

def run_original_observer(output, reference, env, reference_source, extra, registry_module,
                          registry_metadata, registry_before):
    module = importlib.import_module(
        "hia.platform.generation_streaming_local_mutation_v33.qualify_original")
    inputs.require(Path(module.__file__).resolve(strict=True) == ROOT / LOCAL_PROFILE / "qualify_original.py",
                   "Original fixture producer belongs to another checkout")
    payload = module.inputs()
    selected = list(module.cases())
    inputs.require(len(selected) == 58 and len({case.name for case in selected}) == 58,
                   "The complete original local fixture roster changed")
    fixture = output / "original-local-input.jsonl"
    inputs.require(not fixture.exists(), "Original local fixture output is not fresh")
    fixture.write_bytes(payload)
    original = output / "original-local-observer"
    inputs.require(not original.exists(), "The original local observer must use a new Cargo target")
    # run_original is a retained standalone observer. Its three commands use
    # one explicitly recorded environment, including the selected Rust tool
    # library directory. The independent original Node and M12 suites retain
    # their separate build-only/runtime environment boundary above.
    build_scope = cargo_environment(env)
    observer_keys = (
        "PATH", "LANG", "LANGUAGE", "LC_ALL", "TMPDIR", "RUSTC", "RUSTUP_HOME",
        "CARGO_HOME", "CARGO_BUILD_JOBS", "CARGO_INCREMENTAL", "CARGO_NET_OFFLINE",
        "TRNM_HIA_RUSTC", "TRNM_HIA_PYTHON", "PYTHONDONTWRITEBYTECODE", "LD_LIBRARY_PATH",
        "GIT_OPTIONAL_LOCKS", "GIT_NO_REPLACE_OBJECTS", "GIT_TERMINAL_PROMPT")
    observer_env = {name: build_scope[name] for name in observer_keys if name in build_scope}
    inputs.save(output / "original-local-environment.json", observer_env)
    context_guard = importlib.import_module("hia.platform.auth_delta_candidate.run_signed_h1")
    inputs.require(Path(context_guard.__file__).resolve(strict=True) ==
                   ROOT / "hia/platform/auth_delta_candidate/run_signed_h1.py",
                   "Original observer Cargo context reader belongs to another producer")
    context_guard.check_cargo_context(output, observer_env)
    registry_start = registry_module.snapshot(ROOT, Path(env["CARGO_HOME"]), registry_metadata)
    exact(registry_start, registry_before, "Registry sources changed before the original observer")
    inputs.save(output / "original-local-registry-before.json", registry_start)
    inputs.run(output, "original-local-observer", [sys.executable, "-B", "-m",
        "hia.platform.generation_streaming_local_mutation_v33.run_original",
        "--reference-root", reference, "--output-dir", original, "--input", fixture],
        cwd=ROOT, env=observer_env, timeout=2400)
    context_guard.check_cargo_context(original / "observer", observer_env)
    record = json.loads((original / "result.json").read_bytes())
    inputs.require(record["status"] == "ORIGINAL_PUBLIC_METHODS_EXECUTED_NOT_COMPARED"
                   and record["cases"] == [case.name for case in selected]
                   and record["original_service_features"] == []
                   and record["registry_entries_unchanged"] is True,
                   "The actual original local observer did not execute the complete original domain")
    exact(ordinary(fixture), ordinary(original / "input.jsonl"), "Observer input copy changed")
    observer_inputs = importlib.import_module("hia_original_observer_inputs_v33")
    inputs.require(Path(observer_inputs.__file__).resolve(strict=True) ==
                   CI_ROOT / "hia_original_observer_inputs_v33.py",
                   "Original observer input reader belongs to another producer")
    compiled = observer_inputs.admit_compiled_inputs(
        reference, original, reference_source, extra, observer_env)
    inputs.save(original / "actual-original-compiled-inputs.json", compiled)
    exact(extra_compiled_snapshot(reference, REFERENCE), extra,
          "Original compiled inputs changed during the standalone observer")
    exact(reference_snapshot(reference, output, "after-local-observer", env), reference_source,
          "Original complete source changed during the standalone observer")
    registry_end = registry_module.snapshot(ROOT, Path(env["CARGO_HOME"]), registry_metadata)
    exact(registry_end, registry_start, "Registry sources changed during the original observer")
    inputs.save(output / "original-local-registry-after.json", registry_end)
    return {"directory": str(original), "receipt": ordinary(original / "result.json"),
            "fixture": ordinary(fixture), "cases": record["cases"],
            "actual_source_dependencies": ordinary(original / "actual-original-compiled-inputs.json"),
            "registry_before": ordinary(output / "original-local-registry-before.json"),
            "registry_after": ordinary(output / "original-local-registry-after.json"),
            "environment": ordinary(output / "original-local-environment.json"),
            "source_and_registry_unchanged": True, "independent_node_suite_substituted": False}


def compare_original_observer(context, original, prepare_archives, mutation_archives, backend, env):
    module = importlib.import_module("hia_local_mutation_original_v33")
    inputs.require(Path(module.__file__).resolve(strict=True) ==
                   CI_ROOT / "hia_local_mutation_original_v33.py",
                   "Original native comparison reader belongs to another producer")
    directory = Path(original["directory"])
    exact(ordinary(directory / "result.json"), original["receipt"], "Original observer receipt changed")
    fold = Path(prepare_archives[0]["directory"]) / RAW_FILES["fold"]
    mutation = Path(mutation_archives[0]["directory"]) / "mutation-raw.o"
    expected = {"fold": ordinary(fold), "mutation": ordinary(mutation)}
    destination = context / "original-local-comparison"
    observed = module.qualify(directory, fold, mutation, expected, backend, destination, env)
    inputs.require(observed["status"] == "ORIGINAL_PUBLIC_METHODS_AND_NATIVE_LOCAL_MUTATIONS_MATCH"
                   and observed["backend"] == backend and observed["original_rust_compared"] is True
                   and observed["producer_closure_qualified"] is False
                   and observed["public_node_qualified"] is False
                   and len(observed["cases"]) == 58
                   and [case["name"] for case in observed["cases"]] == original["cases"]
                   and type(observed["native_calls"]) is int and observed["native_calls"] > 0,
                   "Actual original/native local-method comparison did not complete its full domain")
    exact({"fold": ordinary(fold), "mutation": ordinary(mutation)}, expected,
          "Original comparison changed the actual consumer objects")
    exact(ordinary(directory / "result.json"), original["receipt"], "Original observer receipt changed")
    inputs.save(context / "original-local-comparison.json", observed)
    return observed


def state_controls(context, archives, env):
    directory = Path(archives[0]["directory"])
    images, readbacks = {}, {}
    reader = bulk_reader()
    for role in ("fold", "prepare"):
        observed = reader.link_pair(ROOT, context / ("state-linked-" + role),
            directory / reader.build.ARCHIVE, reader.build.PROGRAMS, directory, role)
        inputs.require(observed["status"] == "PASS", "State control image failed whole-archive readback")
        images[role] = {"path": observed["image"], **observed["identity"]}
        readbacks[role] = observed
    process = inputs.run(context, "complete-state-controls", [
        sys.executable, "-B", "-m", "hia.platform.generation_streaming_prepare_v32.qualify_state",
        "--prepare-image", images["prepare"]["path"], "--fold-image", images["fold"]["path"]],
        cwd=ROOT, env=env, timeout=1200)
    observed = json.loads(process.stdout)
    fixed = {"status": "NATIVE_COMPLETE_STATE_CONTROLS_OBSERVED",
             "unchanged_count_root_controls": len(STATE_CONTROLS), "later_legal_suffix": True,
             "equivalent_record_permutation": True, "job_bytes": 512, "settlement_wire_bytes": 4096,
             "record_bytes": 5800, "private_record_banks": 46, "original_rust_compared": False,
             "public_node_qualified": False, "sha_collision_simulated": False, "production_activation": False}
    exact({key: observed[key] for key in fixed}, fixed, "Actual supplemental state controls differ")
    exact(sorted(observed["controls"]), sorted(STATE_CONTROLS), "A complete-state negative control is missing")
    inputs.require(type(observed["native_calls"]) is int and observed["native_calls"] > 0,
                   "State controls made no actual native calls")
    for role, image in images.items():
        inputs.require(observed[role + "_sha256"] == image["sha256"]
                       and ordinary(Path(image["path"])) == {key: image[key] for key in ("bytes", "sha256")},
                       "State controls executed a different native image")
    return {"observation": observed, "images": images, "linked_from_actual_consumer_objects": True,
            "substitute_for_node_execution": False, "linked_machine_readbacks": readbacks}


def qualify(input_receipt, expected_head, output, reference, provider):
    output = Path(output).resolve()
    reference, provider = Path(reference).resolve(strict=True), Path(provider).resolve(strict=True)
    inputs.require(not output.exists() and reference != ROOT and not reference.is_relative_to(ROOT)
                   and not ROOT.is_relative_to(reference)
                   and not any(output.is_relative_to(path) for path in (ROOT, reference)),
                   "Fresh independent current/reference/evidence directories are required")
    output.mkdir(parents=True)
    result = {"schema": 'trnm.hia-current-profile.generation-verify-consumer-v39.v48-v64', "status": "FAIL",
              "expected_head": expected_head, "reference_head": REFERENCE, "contexts": {},
              "current_v48_common_readback_checkpoint_and_g47_digests_qualified": False,
              "historical_original_checkpoint96_compared": False,
              "native_local_mutation_domain_qualified": False, "combined_prepare_domain_qualified": False,
              "native_checked_bulk_consumer_domain_qualified": False, "native_verify_consumer_domain_qualified": False,
              "original_public_verify59_compared_in_this_run": False, "original_m12_registry_preserved": False,
              "original_node_generation_registry_preserved": False,
              "old_builds_or_results_reused": False, "whole_chain_native": False,
              "entire_node_native": False, "all_error_domains_qualified": False,
              "funded_full_w1_ignored_tests_qualified": False,
              "registry_sources_checked_by_qualification": False,
              "production_activation": False, "source_unchanged": False}
    before = reference_before = provider_before = extra_before = None
    registry_before = registry_module = registry_metadata = python_before = None
    env = None
    try:
        prepared, env = current_profile.load_inputs('generation-verify-consumer-v39', input_receipt, ROOT, expected_head)
        inputs.require(prepared["schema"] == "trnm.hia-public-exact-ci-inputs.current-v48-v64"
                       and prepared["workspace_members"] == 30
                       and prepared.get("producer_graph", {}).get("schema") ==
                       "trnm.generation-current-producer-graph.v48-v64",
                       "The retained verify native profile requires the exact current inputs.v8/V42 graph")
        graph_version = "v48_v64"
        result["producer_input_schema"] = prepared["schema"]
        result["consumer_feature_domains"] = ["verify"]
        scoped = {"RUSTC": prepared["tools"]["rustc"]["path"], "CARGO_PROFILE_DEV_DEBUG": "0"}
        exact({name: env.get(name) for name in scoped}, scoped, "Prepared build-only scope differs")
        # The original SQLite I/O boundary requires the admitted absolute RUSTC.
        # Keep that identity; only remove the preparation-only debug override.
        del env["CARGO_PROFILE_DEV_DEBUG"]
        result["prepared_build_only_environment"] = {"CARGO_PROFILE_DEV_DEBUG": "0"}
        result["selected_rustc"] = prepared["tools"]["rustc"]
        python_before = build_python(env)
        result["native_build_python"] = python_before
        overrides = {"RUSTFLAGS", "RUSTDOCFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
            "CARGO_ENCODED_RUSTFLAGS", "CARGO_ENCODED_RUSTDOCFLAGS", "RUSTC_BOOTSTRAP",
            "CARGO_BUILD_TARGET", "CARGO_TARGET_DIR", "OPENSSL_LIB_DIR", "OPENSSL_INCLUDE_DIR",
            "OPENSSL_LIBS", "PKG_CONFIG_PATH", "PKG_CONFIG_LIBDIR", "CC", "CXX", "CFLAGS", "CXXFLAGS", "LDFLAGS"}
        inputs.require(not any(value for name, value in env.items() if name in overrides
                       or name.startswith(("CARGO_PROFILE_", "CARGO_SOURCE_", "CARGO_REGISTRIES_"))),
                       "Unadmitted Cargo/compiler/provider override")
        inputs.require(not any(value for name, value in env.items()
                               if name.startswith(("TRNM_V32_GRAPH_TEST_", "TRNM_V33_GRAPH_TEST_", "TRNM_V37_GRAPH_TEST_", "TRNM_V39_GRAPH_TEST_"))),
                       "Public graph controls must use actual Cargo metadata")
        env["OPENSSL_NO_VENDOR"] = "1"
        before = inputs.source_snapshot(ROOT, expected_head)
        inputs.save(output / "producer-before.json", before)
        result["execution_scope"] = execution_scope.capture(before)
        inputs.save(output / "execution-scope-before.json", result["execution_scope"])
        result["ci_sources"] = {name: before["sources"][name] for name in CI_FILES}
        for name in ("scripts/ci/hia_current_cargo_graph_v48_v64.py",
                     "scripts/ci/test_hia_current_cargo_graph_v48_v64.py"):
            result["ci_sources"][name] = before["sources"][name]
        reference_before = reference_snapshot(reference, output, "before", env)
        extra_before = {"producer": extra_compiled_snapshot(ROOT, expected_head),
                        "reference": extra_compiled_snapshot(reference, REFERENCE)}
        inputs.save(output / "compiled-inputs-before.json", extra_before)
        result["extra_compiled_input_count_per_source"] = len(EXTRA_COMPILED_INPUTS)
        exact(before["sources"][ORIGINAL_NODE_IGNORED_SOURCE],
              reference_before["sources"][ORIGINAL_NODE_IGNORED_SOURCE],
              "The original funded heavy-test definitions or ignore attributes changed")
        original_heavy = (reference / ORIGINAL_NODE_IGNORED_SOURCE).read_bytes()
        original_blob = hashlib.sha1(b"blob " + str(len(original_heavy)).encode() + b"\0" +
                                     original_heavy, usedforsecurity=False).hexdigest()
        inputs.require(original_blob == ORIGINAL_NODE_IGNORED_BLOB,
                       "The original ignored definitions do not match the exact a78 Git blob")
        result["original_ignored_tests"] = {
            "source": ORIGINAL_NODE_IGNORED_SOURCE, "git_blob": original_blob,
            "identity": reference_before["sources"][ORIGINAL_NODE_IGNORED_SOURCE],
            "names_and_reasons": ORIGINAL_NODE_IGNORED, "qualified": False,
            "current_file_identical_to_reference": True}
        inputs.save(output / "original-ignored-tests.json", result["original_ignored_tests"])
        inputs.require(reference_before["sources"]["scripts/ci/prepare_pq_provider.sh"]["sha256"] ==
                       before["sources"]["scripts/ci/prepare_pq_provider.sh"]["sha256"],
                       "The same original PQ preparation must serve all contexts")
        provider_before = provider_snapshot(provider, env, before)
        inputs.save(output / "provider-before.json", provider_before)
        retain(provider, output / "provider/provider.json")
        prefix = Path(env["OPENSSL_DIR"])
        for name in provider_before["inputs"]:
            retain(Path(name), output / "provider/inputs" / Path(name).relative_to(prefix))
        cargo = Path(env["TRNM_HIA_RUSTC"]).with_name("cargo")
        inputs.run(output, "source-fmt", [cargo, "fmt", "--all", "--", "--check"],
                   cwd=ROOT / "trillionnium", env=env, timeout=180)
        inputs.run(output, "source-graph-controls", [sys.executable, "-B",
                   CI_ROOT / "test_hia_current_cargo_graph_v48_v64.py", "-v"],
                   cwd=ROOT, env=env, timeout=180)
        # V39 graph controls also execute the exact v5 input-domain controls.
        inputs.run(output, "checked-consumer-source-controls", [sys.executable, "-B",
                   CI_ROOT / "test_hia_generation_verify_consumer_v39.py", "-v"],
                   cwd=ROOT, env=env, timeout=180)
        inputs.run(output, "source-migration", [sys.executable, "-B", "-m", "hia.tools.check_migration"],
                   cwd=ROOT, env=env, timeout=300)
        registry_module = importlib.import_module("hia_registry_source_snapshot")
        inputs.require(Path(registry_module.__file__).resolve(strict=True) ==
                       CI_ROOT / "hia_registry_source_snapshot.py", "Foreign registry source admission")
        inputs.run(output, "original-observer-input-controls", [sys.executable, "-B",
                   CI_ROOT / "test_hia_original_observer_inputs_current_v42.py", "-v"],
                   cwd=ROOT, env=env, timeout=180)
        inputs.run(output, "registry-source-controls", [sys.executable, "-B",
                   CI_ROOT / "test_hia_registry_source_snapshot.py", "-v"], cwd=ROOT, env=env, timeout=180)
        # Resolve the explicit native/PQ graph before the immutable cache
        # interval. Cargo may unpack the five optional original archives here;
        # no source, lockfile, default-graph rule or compiled target is changed.
        metadata = inputs.run(output, "native-registry-metadata", [cargo, "metadata", "--locked",
            "--offline", "--format-version=1", "--manifest-path", ROOT / "trillionnium/Cargo.toml",
            "--features", "trnm-pon-node/pq-native-openssl,trnm-pon-node/" + VERIFY],
            cwd=ROOT / "trillionnium", env=env, timeout=180)
        registry_metadata = json.loads(metadata.stdout)
        registry_before = registry_module.snapshot(ROOT, Path(env["CARGO_HOME"]), registry_metadata)
        inputs.require(registry_before["locked_registry_packages"] == 162
                       and registry_before["active_registry_packages"] == 162
                       and registry_before["materialized_registry_packages"] == 162,
                       "The actual native/PQ source domain is incomplete")
        inputs.save(output / "registry-before.json", registry_before)
        rust_tools = importlib.import_module("hia.platform.auth_delta_candidate.run_signed_h1")
        inputs.require(Path(rust_tools.__file__).resolve(strict=True) ==
                       ROOT / "hia/platform/auth_delta_candidate/run_signed_h1.py",
                       "Cargo-context admission belongs to another producer")
        additions = {name: declared_tests(name) for name in ("m12", "node", "provider")}
        result["declared_native_tests"] = additions
        common_components = execution_scope.fresh_components(output, env, before)
        for role in execution_scope.STREAM_COMPONENTS:
            result["fresh_" + role + "_component"] = ordinary(output / (role + "-component/result.json"))
        result["fresh_recovery_digests_component"] = ordinary(output / "recovery-digests-component/result.json")
        original_observer = run_original_observer(output, reference, env, reference_before,
                                                   extra_before["reference"], registry_module,
                                                   registry_metadata, registry_before)
        result["original_local_observer"] = original_observer
        baseline = {}
        for name, root, backend, mode in (
                ("reference-default", reference, None, None), ("current-default", ROOT, None, None),
                ("direct-verify", ROOT, "direct", "verify"),
                ("selfhost-verify", ROOT, "selfhost", "verify")):
            context = output / name
            context.mkdir()
            target, temporary = context / "target", context / "tmp"
            inputs.require(not target.exists(), "A supposedly fresh Cargo target already exists")
            temporary.mkdir()
            runtime = {**env, "CARGO_TARGET_DIR": str(target), "TMPDIR": str(temporary)}
            if backend is not None:
                runtime.update(TRNM_HIA_PREPARE_BACKEND=backend,
                    TRNM_HIA_PREPARE_COMPILER=env["HIA_NATIVE_COMPILER"],
                    TRNM_HIA_PREPARE_COMPILER_SHA256=env["HIA_NATIVE_COMPILER_SHA256"])
            else:
                for key in ("TRNM_HIA_PREPARE_BACKEND", "TRNM_HIA_PREPARE_COMPILER",
                            "TRNM_HIA_PREPARE_COMPILER_SHA256"):
                    runtime.pop(key, None)
            rust_tools.check_cargo_context(root / "trillionnium", runtime)
            row = {"status": "RUNNING", "root": str(root), "backend": backend, "target": str(target),
                   "fresh_target": True, "feature_mode": mode,
                   "provider_environment": {key: runtime[key] for key in PQ_KEYS},
                   "suites": {}}
            result["contexts"][name] = row
            extra_role = "reference" if name == "reference-default" else "producer"
            extra_head = REFERENCE if extra_role == "reference" else expected_head
            extra_start = extra_compiled_snapshot(root, extra_head)
            exact(extra_start, extra_before[extra_role], "Compiled inputs changed before a context")
            inputs.save(context / "compiled-inputs-before.json", extra_start)
            registry_start = registry_module.snapshot(ROOT, Path(env["CARGO_HOME"]), registry_metadata)
            exact(registry_start, registry_before, "Actual registry sources changed before a context")
            inputs.save(context / "registry-before.json", registry_start)
            selected_environment = {key: runtime[key] for key in (
                "CARGO_HOME", "CARGO_TARGET_DIR", "CARGO_BUILD_JOBS", "CARGO_INCREMENTAL",
                "CARGO_NET_OFFLINE", "TMPDIR", "TRNM_HIA_RUSTC", "RUSTC", "TRNM_HIA_PYTHON",
                "HIA_TOOLCHAIN_ROOT", "HIA_NATIVE_COMPILER", "HIA_NATIVE_COMPILER_SHA256",
                "OPENSSL_NO_VENDOR", "PATH", *PQ_KEYS)}
            selected_environment.update({key: runtime[key] for key in (
                "TRNM_HIA_PREPARE_BACKEND", "TRNM_HIA_PREPARE_COMPILER",
                "TRNM_HIA_PREPARE_COMPILER_SHA256") if key in runtime})
            selected_environment["build_only_environment"] = {
                "LD_LIBRARY_PATH": cargo_environment(runtime)["LD_LIBRARY_PATH"]}
            inputs.save(context / "environment.json", selected_environment)
            if name != "reference-default":
                clippy = [cargo, "clippy", "--workspace", "--all-targets", "--locked", "--offline"]
                if backend is not None:
                    activated = ["trnm-pon-node/pq-native-openssl"]
                    for package in ("trnm-service-settlement", "trnm-pon-node"):
                        activated.append(package + "/" + VERIFY)
                    clippy += ["--features", ",".join(activated)]
                clippy += ["--", "-D", "warnings"]
                inputs.run(context, "workspace-strict-clippy", clippy,
                           cwd=ROOT / "trillionnium", env=cargo_environment(runtime), timeout=2400)
            for kind, (package, selector) in PACKAGES.items():
                features = feature_selection(mode, kind)
                expected = None if name == "reference-default" else sorted(
                    baseline[kind] + (additions[kind][mode] if mode is not None else []))
                row["suites"][kind] = library_suite(context, root, package, selector, features,
                                                    runtime, expected, mode, kind)
                if name == "reference-default":
                    baseline[kind] = row["suites"][kind]["registry"]
                    inputs.require(len(baseline[kind]) == {"m12": 18, "node": 38}[kind],
                                   "The actual a78 original test registry count differs")
                    inputs.require(not set(baseline[kind]) & set(additions[kind]["verify"]),
                                   "Native additions collide with an original test")
            if name != "reference-default":
                row["suites"]["provider"] = library_suite(context, root, BOUNDARY, "",
                    ["local-mutation", "checked-bulk-fold", "verify"] if backend is not None else [], runtime, additions["provider"]["native" if backend is not None else "default"],
                    mode, "provider")
            if backend is not None:
                audit = context / "native-readback"
                audit.mkdir()
                with bulk_reader_environment(prepared, runtime):
                    row["prepare_archives"] = bulk_archives(audit, target, backend, before, runtime)
                    row["local_archives"] = local_archives(audit, target, backend, before, runtime,
                                                           row["prepare_archives"])
                    row["verify_archives"] = verify_archive_inputs(audit, target, backend, before,
                                                                   row["prepare_archives"])
                row["common_archives"] = execution_scope.common_archives(
                    audit, target, backend, before, runtime, row["prepare_archives"], common_components)
                row["linked_consumers"] = linked_consumers(context, row["suites"], row["prepare_archives"],
                                                             row["local_archives"], row["verify_archives"], mode,
                                                             row["common_archives"])
                row["original_local_comparison"] = compare_original_observer(
                    context, original_observer, row["prepare_archives"], row["local_archives"], backend, runtime)
                with bulk_reader_environment(prepared, runtime):
                    row["complete_state_controls"] = state_controls(context, row["prepare_archives"], runtime)
            else:
                inputs.require(not list(target.glob("debug/build/trnm-generation-prepare-boundary-*/out/*.a")),
                               "A default context unexpectedly built the native backend")
            rust_tools.check_cargo_context(root / "trillionnium", runtime)
            compiled = compiled_dependencies(root, target,
                reference_before if extra_role == "reference" else before, extra_start)
            inputs.save(context / "actual-compiled-inputs.json", compiled)
            row["actual_compiler_dependencies"] = {
                "dep_info_count": len(compiled["dep_infos"]),
                "admitted_input_count": len(compiled["source_inputs"]),
                "extra_inputs": compiled["extra_inputs"],
                "receipt": ordinary(context / "actual-compiled-inputs.json")}
            extra_end = extra_compiled_snapshot(root, extra_head)
            exact(extra_end, extra_start, "Actual compiled inputs changed during a context")
            inputs.save(context / "compiled-inputs-after.json", extra_end)
            row["extra_compiled_inputs_unchanged"] = True
            registry_end = registry_module.snapshot(ROOT, Path(env["CARGO_HOME"]), registry_metadata)
            exact(registry_end, registry_start, "Actual compiled registry sources changed during a context")
            inputs.save(context / "registry-after.json", registry_end)
            row["registry_source_interval"] = {"before": ordinary(context / "registry-before.json"),
                                               "after": ordinary(context / "registry-after.json"),
                                               "locked_and_materialized_packages": 162}
            row["status"] = "EXECUTED"
            inputs.save(context / "result.json", row)
        for mode in ("verify",):
            for kind in ("m12", "node", "provider"):
                exact(result["contexts"]["direct-" + mode]["suites"][kind]["registry"],
                      result["contexts"]["selfhost-" + mode]["suites"][kind]["registry"],
                      "The two actual native backends ran different feature-specific test registries")
        current_profile.load_inputs('generation-verify-consumer-v39', input_receipt, ROOT, expected_head)
        result["status"] = "PENDING_SOURCE_INTERVAL"
    except Exception as error:
        result.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        intervals = []
        if extra_before is not None:
            try:
                extra_after = {"producer": extra_compiled_snapshot(ROOT, expected_head),
                               "reference": extra_compiled_snapshot(reference, REFERENCE)}
                inputs.save(output / "compiled-inputs-after.json", extra_after)
                exact(extra_after, extra_before, "Actual compiled inputs changed across qualification")
                intervals.append("compiled")
            except Exception as error:
                result.update(status="FAIL", compiled_input_interval_failure=repr(error))
                (output / "compiled-input-interval-failure.txt").write_text(traceback.format_exc())
        if before is not None:
            try:
                after = inputs.source_snapshot(ROOT, expected_head)
                inputs.save(output / "producer-after.json", after)
                exact(after, before, "Actual producer changed during the qualification")
                scope_after = execution_scope.capture(after)
                execution_scope.exact(scope_after, result["execution_scope"], "V48 common execution scope changed")
                inputs.save(output / "execution-scope-after.json", scope_after)
                intervals.append("producer")
            except Exception as error:
                result.update(status="FAIL", producer_interval_failure=repr(error))
                (output / "producer-interval-failure.txt").write_text(traceback.format_exc())
        if reference_before is not None:
            try:
                after = reference_snapshot(reference, output, "after", env)
                exact(after, reference_before, "Independent original source changed")
                intervals.append("reference")
            except Exception as error:
                result.update(status="FAIL", reference_interval_failure=repr(error))
                (output / "reference-interval-failure.txt").write_text(traceback.format_exc())
        if provider_before is not None:
            try:
                after = provider_snapshot(provider, env, before)
                inputs.save(output / "provider-after.json", after)
                exact(after, provider_before, "Actual static PQ provider changed")
                intervals.append("provider")
            except Exception as error:
                result.update(status="FAIL", provider_interval_failure=repr(error))
                (output / "provider-interval-failure.txt").write_text(traceback.format_exc())
        if registry_before is not None:
            try:
                after = registry_module.snapshot(ROOT, Path(env["CARGO_HOME"]), registry_metadata)
                inputs.save(output / "registry-after.json", after)
                exact(after, registry_before, "Actual registry sources changed across the qualification")
                intervals.append("registry")
            except Exception as error:
                result.update(status="FAIL", registry_interval_failure=repr(error))
                (output / "registry-interval-failure.txt").write_text(traceback.format_exc())
        if python_before is not None:
            try:
                after = {"path": python_before["path"], **ordinary(Path(python_before["path"]))}
                exact(after, python_before, "The actual native build interpreter changed")
                inputs.save(output / "native-build-python-after.json", after)
                intervals.append("python")
            except Exception as error:
                result.update(status="FAIL", python_interval_failure=repr(error))
                (output / "python-interval-failure.txt").write_text(traceback.format_exc())
        result["source_unchanged"] = sorted(intervals) == ["compiled", "producer", "provider", "python", "reference", "registry"]
        if result["status"] == "PENDING_SOURCE_INTERVAL" and result["source_unchanged"]:
            result.update(status=execution_scope.PROFILE_SUCCESS, current_v48_common_readback_checkpoint_and_g47_digests_qualified=True,
                          native_local_mutation_domain_qualified=True,
                          combined_prepare_domain_qualified=True, native_checked_bulk_consumer_domain_qualified=True,
                          native_verify_consumer_domain_qualified=True,
                          original_m12_registry_preserved=True, original_node_generation_registry_preserved=True,
                          registry_sources_checked_by_qualification=True)
        inputs.save(output / "result.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("inputs", "output", "reference-root", "pq-provider"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--expected-head", required=True)
    args = parser.parse_args()
    result = qualify(args.inputs, args.expected_head, args.output, args.reference_root, args.pq_provider)
    print(json.dumps({key: result.get(key) for key in (
        "status", "expected_head", "native_verify_consumer_domain_qualified", "original_m12_registry_preserved",
        "original_node_generation_registry_preserved", "source_unchanged", "failure")}, sort_keys=True))
    return 0 if result["status"] == execution_scope.PROFILE_SUCCESS else 1


if __name__ == "__main__":
    raise SystemExit(main())
