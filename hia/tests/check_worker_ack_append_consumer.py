"""Qualify complete native Ack append in the ordinary retained Worker.

The exact retained source/body/test checks remain unchanged. This gate extends
their source fence and also composes the real Ack and TaskLock native owners.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
import lzma
import os
from pathlib import Path
import shutil
import struct
import sys
import tempfile
import time
from unittest.mock import patch

from hia.tests import check_worker_task_lock_consumer as retained
from hia.platform.worker_journal_ack_append import static_build
from hia.platform.worker_journal_ack_append.build import sources as ack_sources
from hia.platform.worker_journal_write.contract import elf

ROOT, WORKSPACE, AGENT, BOUNDARY = retained.ROOT, retained.WORKSPACE, retained.AGENT, retained.BOUNDARY
require, identity, save = retained.require, retained.identity, retained.save
PROFILE = "TRNM_WORKER_ACK_APPEND_PROFILE"
FEATURE = "worker-task-state-candidate"
PROFILES = ("default", "feature-unselected", "ack-selfhost", "ack-and-task-lock-selfhost")
BASE_INVENTORY = retained.inventory
CONSUMER_TESTS = {
    "flush_submission::native_ack_append::consumer_tests::" + name
    for name in (
        "actual_flush_writes_complete_native_ack_before_followup_effects",
        "actual_flush_ack_deadline_preserves_history_and_releases_outer_lock",
        "actual_flush_followup_failure_retains_the_completed_native_ack",
    )
}
DIAGNOSTIC_TESTS = {
    "flush_submission::native_ack_append::native_ack_json_error::tests::" + name
    for name in (
        "all_reachable_history_reasons_preserve_original_serde_and_anyhow_errors",
        "generic_public_factory_covers_the_other_four_reasons_without_admitting_them_to_ack",
        "virtual_prefix_preserves_real_positions_including_multibyte_input_columns",
        "invalid_reasons_categories_phases_and_positions_refuse_before_prefix_reads",
        "final_possible_history_column_uses_constant_prefix_storage_with_linear_work",
    )
}
ERROR_TESTS = {"flush_submission::native_ack_append::error_tests::"
               "nul_path_error_preserves_all_original_standard_observations"}
ADDED_TESTS = CONSUMER_TESTS | DIAGNOSTIC_TESTS | ERROR_TESTS


def inventory():
    result = BASE_INVENTORY()
    result.update(ack_sources())
    result["hia/tests/check_worker_ack_append_consumer.py"] = identity(Path(__file__))
    return dict(sorted(result.items()))


class Commands(retained.Commands):
    """Extend, never replace, the retained complete-source command fence."""
    def __init__(self, output):
        with patch.object(retained, "inventory", inventory):
            super().__init__(output)

    def run(self, name, argv, **kwargs):
        before = len(self.records)
        try:
            with patch.object(retained, "inventory", inventory):
                return super().run(name, argv, **kwargs)
        finally:
            if len(self.records) == before + 1:
                row = self.records[-1]
                row["selected_ack_append_profile"] = (kwargs.get("env") or os.environ).get(PROFILE)
                save(Path(row["directory"]) / "command.json",
                     {key: value for key, value in row.items() if key != "directory"})
                save(self.output / "commands.json", self.records)


def features(mode):
    return [] if mode == "default" else sorted(
        [FEATURE, retained.FEATURE] if mode == "ack-and-task-lock-selfhost" else [FEATURE])


def cargo_argv(cargo, target, mode, *, tests=False):
    args = [cargo, "test" if tests else "build", "--locked", "--offline",
            "--manifest-path", WORKSPACE / "Cargo.toml", "-p", "trnm-worker-agent",
            "--target-dir", target, "--message-format=json"]
    args += ["--no-run"] if tests else ["--bin", "trnm-worker-agent"]
    if features(mode):
        args += ["--features", ",".join(features(mode))]
    return args


def built_artifacts(commands, cargo, target, env, mode, *, tests=False):
    label = mode + ("-tests-build" if tests else "-build")
    retained.rust_tools.check_cargo_context(WORKSPACE, env)
    result = commands.run(label, cargo_argv(cargo, target, mode, tests=tests), env=env, cwd=WORKSPACE)
    retained.rust_tools.check_cargo_context(WORKSPACE, env)
    events = [json.loads(line) for line in result.stdout.splitlines()]
    require(events and events[-1] == {"reason": "build-finished", "success": True},
            "Cargo did not complete the ordinary Ack Worker build")
    outputs, scripts = {}, []
    for event in events:
        if event.get("reason") != "compiler-artifact":
            continue
        if event["manifest_path"] == str(BOUNDARY / "Cargo.toml") and event["target"]["kind"] == ["custom-build"]:
            scripts += [Path(name) for name in event["filenames"] if Path(name).name == "build-script-build"]
        if event["manifest_path"] != str(AGENT / "Cargo.toml") or not event.get("executable"):
            continue
        if event["profile"]["test"] != tests:
            continue
        name = event["target"]["name"]
        binary = Path(event["executable"])
        expected = AGENT / ("src/main.rs" if name == "trnm-worker-agent" else f"tests/{name}.rs")
        require(name not in outputs and name in retained.SUITES
                and event["target"]["src_path"] == str(expected)
                and event["target"]["kind"] == (["bin"] if name == "trnm-worker-agent" else ["test"])
                and event["features"] == features(mode)
                and binary.resolve(strict=True).is_relative_to(target), "Unexpected Ack Worker artifact")
        outputs[name] = binary
    require(set(outputs) == (set(retained.SUITES) if tests else {"trnm-worker-agent"}),
            "Complete Ack Worker executable/test inventory changed")
    require(all(script.resolve(strict=True).is_relative_to(target) for script in scripts),
            "Ack boundary build script escaped the target")
    return outputs, scripts


def preserve(binary, output):
    """Retain each exact executable losslessly without duplicate debug images."""
    before = identity(binary)
    directory = output / "artifacts"
    directory.mkdir(exist_ok=True)
    packed = directory / (before["sha256"] + ".elf.xz")
    if not packed.exists():
        with Path(binary).open("rb") as source, lzma.open(packed, "wb", preset=1) as destination:
            shutil.copyfileobj(source, destination, 1 << 20)
    digest, count = sha256(), 0
    with lzma.open(packed, "rb") as source:
        for block in iter(lambda: source.read(1 << 20), b""):
            digest.update(block)
            count += len(block)
    require({"bytes": count, "sha256": digest.hexdigest()} == before == identity(binary),
            "Lossless Worker artifact preservation differs")
    return {"original": before, "lossless_path": str(packed), "stored": identity(packed)}


def reproduce_ack(commands, env):
    output = commands.output / "rust-bridge"
    commands.run("complete-rust-ack-bridge", [
        sys.executable, "-B", "-m", "hia.platform.worker_journal_ack_append.rust_qualify", "--output", output,
    ], env=env)
    static = output / "static"
    for name in ("ack_append_source.json", "ack_append_binding.rs", "ack_append_selfhost.hex", "ack_append_sections.ld"):
        require((static / name).read_bytes() == (BOUNDARY / "native" / name).read_bytes(),
                "Tracked Ack owner cannot be reproduced: " + name)
    raw = (static / "ack_append_source.json").read_bytes()
    manifest = json.loads(raw)
    require(static_build.rust_binding(manifest, raw) == (BOUNDARY / "native/ack_append_binding.rs").read_bytes()
            and manifest["sources"] == ack_sources(), "Actual Ack source binding differs")
    bridge = json.loads((output / "result.json").read_bytes())
    require(bridge["status"] == "PASS" and bridge["original_error_classifier_unchanged"],
            "Complete original Rust Ack bridge did not pass")
    return static, bridge, manifest


def inspect_image(binary, static, selected):
    raw = Path(binary).read_bytes()
    header, sections, symbols, string = elf(raw)
    require(header[1] in (2, 3) and header[9] == 56
            and header[5] + header[10] * 56 <= len(raw), "Ack Worker is not an ELF executable")
    names = {row["name"] for row in symbols(".symtab") if row["section"]}
    dynamic = sections[".dynamic"]["data"]
    require(len(dynamic) % 16 == 0, "Invalid ordinary Worker dynamic table")
    entries = [struct.unpack_from("<QQ", dynamic, at) for at in range(0, len(dynamic), 16)]
    needed = [string(sections[".dynstr"]["data"], value) for tag, value in entries if tag == 1]
    if not selected:
        require(not any(name.startswith(("trnm_worker_journal_append_ack_", "wjaa_")) for name in names)
                and not any(name.startswith(".wja_") for name in sections),
                "Unselected Worker unexpectedly contains native Ack")
        return {"artifact": identity(binary), "needed": needed, "ack_symbols": [], "ack_sections": []}
    return inspect_selected(binary, raw, header, sections, symbols, entries, needed, static)


def inspect_selected(binary, raw, header, sections, symbols, entries, needed, static):
    for name in static_build.DEFINITIONS:
        static_build.unique_symbol(symbols(".symtab"), name)
    programs = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + i * 56) for i in range(header[10])]
    loads = [row for row in programs if row[0] == 1]
    require(loads and all(row[1] in (4, 5, 6) and row[5] <= row[6]
                         and row[2] + row[5] <= len(raw) for row in loads), "Invalid Ack Worker load protection")
    require([row[1] for row in programs if row[0] == 0x6474e551] == [6]
            and len([row for row in programs if row[0] == 0x6474e552 and row[1] == 4]) == 1,
            "Ack Worker requires a non-executable stack and RELRO")
    rx, rw = sections[".wja_read_rx"], sections[".wja_read_rw"]
    reader = (static / "native/append/reader/owner.elf").read_bytes()
    require((rx["bytes"], rw["bytes"], rx["flags"], rw["flags"]) == (49152, 4096, 6, 3)
            and rx["address"] % 4096 == 0 and rw["address"] == rx["address"] + 49152
            and rx["data"] + rw["data"] == reader, "Ack Worker reader image or cache layout changed")
    for section, flags in ((rx, 5), (rw, 6)):
        owners = [row for row in loads if row[3] <= section["address"]
                  and section["address"] + section["bytes"] <= row[3] + row[6]]
        require(len(owners) == 1 and owners[0][1] == flags
                and section["offset"] - owners[0][2] == section["address"] - owners[0][3],
                "Ack Worker reader protection differs")
    require(not any(tag in (15, 22, 29) for tag, _ in entries)
            and any(tag == 30 and value & 8 for tag, value in entries)
            and any(tag == 0x6ffffffb and value & 1 for tag, value in entries),
            "Ack Worker imports are not immediately bound without runtime path overrides")
    imports = {row["name"] for row in symbols(".dynsym") if row["name"] and not row["section"]}
    require(set(static_build.RUNTIME_IMPORTS) <= imports
            and not imports & static_build.DEFINITIONS
            and not any("fixture" in name or "observer" in name for name in [*imports, *needed]),
            "Ack Worker linked a dynamic native owner or qualification observer")
    objects = {name: static / "objects" / name for name, _ in static_build.MEMBERS}
    return {"artifact": identity(binary), "needed": needed,
            "text": static_build.inspect_text(raw, objects),
            "append_projection": static_build.append_shared.verify_linked_projection(
                raw, (static / "native/append-shared/owner.o").read_bytes()),
            "reader_image_exact": True, "single_embedded_reader_cache": True,
            "rwx": False, "executable_stack": False, "relro": True, "immediate_binding": True}


def negative_controls(commands, cargo, target, env, script, manifest):
    for name, mode, profile, diagnostic in (
        ("ack-missing-feature", "default", "selfhost", b"requires --features worker-task-state-candidate"),
        ("ack-unknown-profile", "feature-unselected", "unknown", b"unsupported Worker Ack append"),
    ):
        selected = dict(env, **{PROFILE: profile})
        retained.rust_tools.check_cargo_context(WORKSPACE, selected)
        observed = commands.run(name, cargo_argv(cargo, target, mode), env=selected,
                                cwd=WORKSPACE, succeeds=False)
        require(observed.returncode != 0 and diagnostic in observed.stderr, "Ack selection did not refuse " + name)
    root = commands.output / "source-refusal"
    for name in manifest["sources"]:
        destination = root / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, destination)
    for name in ("ack_append_source.json", "ack_append_binding.rs", "ack_append_selfhost.hex", "ack_append_sections.ld"):
        destination = root / BOUNDARY.relative_to(ROOT) / "native" / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(BOUNDARY / "native" / name, destination)
    crate = root / BOUNDARY.relative_to(ROOT)
    output = root / "out"
    output.mkdir()
    selected = dict(env, **{PROFILE: "selfhost"}, CARGO_MANIFEST_DIR=str(crate), OUT_DIR=str(output),
                    HOST="x86_64-unknown-linux-gnu", TARGET="x86_64-unknown-linux-gnu")
    mutations = []
    for name, path in (
        ("stale-hia-source", root / "hia/src/worker_agent/journal_ack_record_encode.hepta"),
        ("stale-static-archive", crate / "native/ack_append_selfhost.hex"),
        ("stale-linker-script", crate / "native/ack_append_sections.ld"),
    ):
        original = path.read_bytes()
        changed = (b"1" if original[:1] == b"0" else b"0") + original[1:]
        path.write_bytes(changed)
        mutation = root / (name + ".raw")
        mutation.write_bytes(changed)
        try:
            observed = commands.run(name, [script], env=selected, cwd=crate, succeeds=False)
            require(observed.returncode != 0
                    and b"native Worker Ack append source/artifact identity differs" in observed.stderr
                    and not any(output.iterdir()) and path.read_bytes() == changed,
                    "Changed Ack source/artifact was not refused before staging: " + name)
            mutations.append({"name": name, "path": str(path), "mutated_bytes": identity(mutation)})
        finally:
            path.write_bytes(original)
    unsupported = dict(selected, TARGET="aarch64-unknown-linux-gnu")
    observed = commands.run("ack-unsupported-target", [script], env=unsupported, cwd=crate, succeeds=False)
    require(observed.returncode != 0 and b"requires x86_64-unknown-linux-gnu host and target" in observed.stderr
            and not any(output.iterdir()), "Unsupported Ack target was not refused before staging")
    result = {"missing_feature": True, "unknown_profile": True, "unsupported_target": True,
              "source_archive_layout_mutations": mutations, "staged_outputs": [], "checkout_untouched": True}
    save(root / "result.json", result)
    return result


def one_profile(commands, cargo, target, env, runtime, mode, static, task_lock_native, baseline):
    ack_selected = mode in ("ack-selfhost", "ack-and-task-lock-selfhost")
    lock_selected = mode == "ack-and-task-lock-selfhost"
    selected = dict(env)
    if ack_selected:
        selected[PROFILE] = "selfhost"
    if lock_selected:
        selected[retained.PROFILE] = "selfhost"

    def inspect(binary, actual_ack, actual_lock):
        return {"ack": inspect_image(binary, static, actual_ack),
                "task_lock": retained.inspect_image(binary, task_lock_native, actual_lock)}

    binaries, _ = built_artifacts(commands, cargo, target, selected, mode)
    worker = binaries["trnm-worker-agent"]
    development = inspect(worker, ack_selected, lock_selected)
    stored_development = preserve(worker, commands.output)
    tests, scripts = built_artifacts(commands, cargo, target, selected, mode, tests=True)
    worker_before = identity(worker)
    testing = inspect(worker, ack_selected, lock_selected)
    stored_testing = preserve(worker, commands.output)
    if baseline is not None:
        for label, observed in (("worker", development), ("cargo_test_worker", testing)):
            require(observed["ack"]["needed"] == baseline[label]["ack"]["needed"],
                    "Ack profile introduced an extra runtime dependency")
    rows = {}
    for name in retained.SUITES:
        binary = tests[name]
        before = identity(binary)
        inspection = inspect(binary, ack_selected and name == "trnm-worker-agent",
                             lock_selected and name == "trnm-worker-agent")
        roster = retained.test_roster(commands, mode + "-" + name, binary, runtime)
        if baseline is not None:
            expected = set(baseline["suites"][name]["roster"])
            if ack_selected and name == "trnm-worker-agent":
                expected |= ADDED_TESTS
            if lock_selected and name == "trnm-worker-agent":
                expected |= retained.ADDED_TESTS
            require(set(roster) == expected, "Original roster or exact Ack/TaskLock additions changed")
            require(inspection["ack"]["needed"] == baseline["suites"][name]["inspection"]["ack"]["needed"],
                    "Ack test profile introduced an extra runtime dependency")
        else:
            require(not set(roster) & (ADDED_TESTS | retained.ADDED_TESTS),
                    "Default Worker selected native-only tests")
        execution = None if mode == "feature-unselected" else retained.execute_suite(
            commands, mode + "-" + name, binary, runtime, roster)
        require(identity(binary) == before and identity(worker) == worker_before,
                "Worker/test image changed during execution")
        rows[name] = {"roster": roster, "inspection": inspection, "execution": execution,
                      "preserved": preserve(binary, commands.output)}
        save(commands.output / (mode + "-suites.json"), rows)
    return {"worker": development, "cargo_test_worker": testing, "suites": rows,
            "preserved_worker": stored_development, "preserved_test_worker": stored_testing,
            "selected_ack_profile": selected.get(PROFILE),
            "selected_task_lock_profile": selected.get(retained.PROFILE)}, scripts


def qualify(output, target, target_preexisting):
    commands = Commands(output)
    started = time.monotonic()
    result = {"schema": "trnm.worker-ack-append-consumer.v1", "status": "FAIL",
              "output": str(output), "target": str(target), "target_preexisting": target_preexisting,
              "whole_worker_native": False, "production_activation": False,
              "allocation_failure_equivalence": False, "panic_source_location_equivalence": False}
    try:
        cargo, env, runtime = retained.fixed_toolchain(commands)
        original = retained.original_sources(commands)
        # The original Ack gate must receive the caller's untouched environment
        # and reject its own forbidden overrides. The Worker toolchain helper's
        # explicit RUSTC/loader/debug settings apply only to Worker compilation.
        static, bridge, manifest = reproduce_ack(commands, dict(os.environ))
        task_lock_native, task_lock_reproduction, _ = retained.reproduce_owner(commands, env)
        profiles, baseline, script = {}, None, None
        for mode in PROFILES:
            profile, scripts = one_profile(commands, cargo, target, env, runtime, mode,
                                          static, task_lock_native, baseline)
            profiles[mode] = profile
            if baseline is None:
                baseline = profile
            if mode == "ack-and-task-lock-selfhost":
                [script] = scripts
            save(output / "profiles.json", profiles)
        require(script is not None and baseline is not None, "Complete ordinary Ack Worker was not built")
        controls = negative_controls(commands, cargo, target, env, script, manifest)
        executions = [row["execution"] for profile in profiles.values()
                      for row in profile["suites"].values() if row["execution"] is not None]
        passed = all(row["status"] == "PASS" for row in executions)
        result.update({"status": "PASS" if passed else "FAIL", "original_source_commit": original["commit"],
                       "profiles": profiles, "complete_rust_bridge": bridge,
                       "reproduced_task_lock": task_lock_reproduction,
                       "negative_controls": controls, "native_ack_added_tests": sorted(ADDED_TESTS),
                       "combined_task_lock_added_tests": sorted(retained.ADDED_TESTS),
                       "all_original_tests_retained": True,
                       "all_original_tests_executed": all(row["complete_roster_executed"] for row in executions)})
        if not passed:
            result["failure"] = "At least one complete original/native Worker suite failed; retained raw streams"
    except Exception as error:
        result["failure"] = repr(error)
        raise
    finally:
        after = inventory()
        save(output / "source-after.json", after)
        result["source_unchanged"] = after == commands.expected
        if not result["source_unchanged"]:
            result["status"] = "FAIL"
            result["failure"] = "Ordinary Ack Worker source changed during qualification"
        result["command_count"] = len(commands.records)
        result["wall_seconds"] = time.monotonic() - started
        save(output / "result.json", result)
    require(result["source_unchanged"], "Ordinary Ack qualification changed its sources")
    require(result["status"] == "PASS", "Ordinary Ack Worker qualification failed: " + str(output / "result.json"))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--target-dir", type=Path)
    args = parser.parse_args()
    if args.output is None:
        parent = Path(os.environ.get("RUNNER_TEMP", tempfile.gettempdir())) / "hia-worker-cli-observations"
        parent.mkdir(parents=True, exist_ok=True)
        output = Path(tempfile.mkdtemp(prefix="worker-ack-consumer-", dir=parent)).resolve()
    else:
        output = args.output.resolve()
        output.mkdir(parents=True, exist_ok=False)
    if args.target_dir is None:
        target = Path(tempfile.mkdtemp(prefix="worker-ack-target-")).resolve()
        preexisting = False
    else:
        preexisting = args.target_dir.exists()
        target = args.target_dir.resolve()
        require(target == args.target_dir.absolute(), "Linked or noncanonical Ack Cargo target")
        target.mkdir(parents=True, exist_ok=True)
    require(not output.is_relative_to(ROOT) and not target.is_relative_to(ROOT),
            "Ack Worker observations and Cargo target must remain outside the checkout")
    result = qualify(output, target, preexisting)
    print(json.dumps({"status": result["status"], "output": str(output),
                      "commands": result["command_count"], "native_ack_tests": len(ADDED_TESTS),
                      "all_original_tests_executed": result["all_original_tests_executed"]}, sort_keys=True))


if __name__ == "__main__":
    main()
