"""Qualify real Event/Progress calls with every original Worker test retained.

The same branch tests execute original and native imports. Sources, commands,
all test outcomes, complete native instructions and shared state are observed.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import time
from unittest.mock import patch

from hia.tests import check_worker_task_lock_consumer as retained
from hia.tests import check_worker_ack_append_consumer as ack
from hia.platform.worker_journal_log_append import static_build
from hia.platform.worker_journal_write.contract import elf

ROOT, WORKSPACE, AGENT, BOUNDARY = retained.ROOT, retained.WORKSPACE, retained.AGENT, retained.BOUNDARY
require, identity, save = retained.require, retained.identity, retained.save
PROFILE, FEATURE = "TRNM_WORKER_LOG_APPEND_PROFILE", ack.FEATURE
PROFILES = ("default", "feature-unselected", "ack-selfhost", "log-and-ack-selfhost",
            "log-ack-task-lock-selfhost")
BASE_INVENTORY = ack.inventory
ADDED_TESTS = {
    "flush_submission::native_log_append::consumer_tests::" + name
    for name in (
        "flush_all_early_progress_branches_match_original_bytes_and_clock_counts",
        "flush_all_early_progress_errors_preserve_original_effect_order",
        "flush_processing_error_prevents_command_ack_and_later_timestamps",
        "flush_terminal_states_write_event_final_progress_and_three_original_timestamps",
        "flush_ingress_failure_keeps_ack_and_prevents_event_and_final_progress",
        "flush_event_failure_keeps_ack_and_ingress_before_final_progress",
        "flush_final_progress_failure_keeps_ack_ingress_event_and_three_calls",
    )
}
EXPECTED_OBSERVATIONS = {
    name + "-" + outcome
    for name in ("already_acked_skip", "dry_run_only", "concurrent_replay_skip", "already_acked_after_lock")
    for outcome in ("success", "error")
} | {"processing-error", "terminal-ok", "terminal-reject", "terminal-nohash",
     "ingress-error", "event-error", "final-progress-error"}
ORIGINAL_TEST_COUNTS = {"trnm-worker-agent": 383, "flush_bounded_runtime": 5, "private_submit_stdio": 5}
LOG_FILES = ("log_append_source.json", "log_append_binding.rs", "log_append_selfhost.hex")
ACK_FILES = ("ack_append_source.json", "ack_append_binding.rs", "ack_append_selfhost.hex", "ack_append_sections.ld")


def inventory():
    result = BASE_INVENTORY()
    result.update(static_build.sources())
    for name in ("hia/tests/check_worker_log_append_consumer.py",
                 "hia/tests/check_worker_log_rust_bridge.py",
                 "hia/tests/rust_worker_log_native_bridge.rs"):
        result[name] = identity(ROOT / name)
    return dict(sorted(result.items()))


class Commands(retained.Commands):
    """Use the retained command contract with its strict source superset."""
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
                row, env = self.records[-1], kwargs.get("env") or os.environ
                row.update({"selected_log_append_profile": env.get(PROFILE),
                            "selected_ack_append_profile": env.get(ack.PROFILE)})
                save(Path(row["directory"]) / "command.json",
                     {key: value for key, value in row.items() if key != "directory"})
                save(self.output / "commands.json", self.records)


def features(mode):
    require(mode in PROFILES, "Unknown ordinary Log Worker profile")
    return [] if mode == "default" else sorted(
        [FEATURE, retained.FEATURE] if mode == PROFILES[-1] else [FEATURE])


def selected_environment(env, mode):
    selected = dict(env)
    require(not any(name in selected for name in (PROFILE, ack.PROFILE, retained.PROFILE)),
            "Uncleared native Worker selection in fixed compile environment")
    if mode in PROFILES[2:]:
        selected[ack.PROFILE] = "selfhost"
    if mode in PROFILES[3:]:
        selected[PROFILE] = "selfhost"
    if mode == PROFILES[-1]:
        selected[retained.PROFILE] = "selfhost"
    return selected


def cargo_argv(cargo, target, mode, *, tests=False):
    args = [cargo, "test" if tests else "build", "--locked", "--offline",
            "--manifest-path", WORKSPACE / "Cargo.toml", "-p", "trnm-worker-agent",
            "--target-dir", target, "--message-format=json"]
    args += ["--no-run"] if tests else ["--bin", "trnm-worker-agent"]
    if features(mode):
        args += ["--features", ",".join(features(mode))]
    return args


def built_artifacts(commands, cargo, target, env, mode, *, tests=False):
    # The existing helper checks exact ordinary Cargo artifacts, feature lists
    # and target paths; only this gate's explicit profile mapping is supplied.
    with patch.object(ack, "features", features):
        return ack.built_artifacts(commands, cargo, target, env, mode, tests=tests)


def inspect_image(binary, static, ack_selected, log_selected):
    require(not log_selected or ack_selected, "A Log consumer must use the shared Ack owner")
    shared = ack.inspect_image(binary, static / "ack", ack_selected)
    raw = Path(binary).read_bytes()
    _, _, symbols, _ = elf(raw)
    names = {row["name"] for row in symbols(".symtab") if row["section"]}
    if not log_selected:
        require(not any(name.startswith(("trnm_worker_journal_append_log_",
                                         "trnm_worker_journal_log_append_", "wjla_")) for name in names),
                "Unselected Worker unexpectedly contains the native Log owner")
        return {"ack": shared, "log_symbols": [], "complete_log_native_objects": 0}
    objects = {name: static / "objects" / name for name, _ in static_build.MEMBERS}
    contract = static_build.inspect_thin_objects(objects)
    text = static_build.inspect_thin_text(raw, objects)
    require(not any(row["name"] in static_build.DEFINITIONS and not row["section"]
                    for row in symbols(".dynsym")), "Log owner became a dynamic runtime import")
    count = len(shared["text"]) + len(text)
    relocations = sum(len(row["relocations"]) for row in [*shared["text"].values(), *text.values()])
    require(count == 8 and relocations == 25, "Complete shared Log/Ack instruction roster differs")
    return {"ack": shared, "log_text": text, "thin_contract": contract,
            "complete_log_native_objects": count, "complete_relocations": relocations,
            "one_shared_append_reader_cache": True, "caller_supplied_timestamp": True}


def execute_suite(commands, name, binary, env, roster):
    # show-output preserves complete libtest result lines and also records
    # successful observations. No test is filtered, ignored or retried.
    observed = commands.run(name + "-run", [binary, "--test-threads=1", "--format=pretty", "--show-output"],
                            env=env, cwd=AGENT, succeeds=False, keep_timeout=True)
    result = retained.suite_observation(observed.stdout, roster, observed.returncode,
                                        commands.records[-1]["timed_out"])
    rows = {}
    for raw in re.findall(rb"^TRNM_LOG_FLUSH_OBSERVATION (.+)$", observed.stdout, re.MULTILINE):
        row = json.loads(raw)
        require(isinstance(row, dict) and row.get("case") in EXPECTED_OBSERVATIONS
                and row["case"] not in rows, "Duplicate or unreviewed Log branch observation")
        rows[row["case"]] = row
    result["log_branch_observations"] = rows
    return result


def one_profile(commands, cargo, target, env, runtime, mode, static, task_lock_native, baseline):
    selected = selected_environment(env, mode)
    ack_selected, log_selected = mode in PROFILES[2:], mode in PROFILES[3:]
    lock_selected = mode == PROFILES[-1]

    def inspect(binary, owner=True):
        return {"journal": inspect_image(binary, static, owner and ack_selected, owner and log_selected),
                "task_lock": retained.inspect_image(binary, task_lock_native, owner and lock_selected)}

    binaries, _ = built_artifacts(commands, cargo, target, selected, mode)
    worker = binaries["trnm-worker-agent"]
    development = inspect(worker)
    stored_development = ack.preserve(worker, commands.output)
    tests, scripts = built_artifacts(commands, cargo, target, selected, mode, tests=True)
    worker_before = identity(worker)
    testing = inspect(worker)
    stored_testing = ack.preserve(worker, commands.output)
    if baseline is not None:
        for label, observed in (("worker", development), ("cargo_test_worker", testing)):
            require(observed["journal"]["ack"]["needed"] == baseline[label]["journal"]["ack"]["needed"],
                    "Log profile introduced an extra runtime dependency")
    rows = {}
    for name in retained.SUITES:
        binary = tests[name]
        before = identity(binary)
        inspection = inspect(binary, name == "trnm-worker-agent")
        roster = retained.test_roster(commands, mode + "-" + name, binary, runtime)
        if baseline is None:
            additions = ADDED_TESTS if name == "trnm-worker-agent" else set()
            require(additions <= set(roster) and len(roster) - len(additions) == ORIGINAL_TEST_COUNTS[name]
                    and not set(roster) & (ack.ADDED_TESTS | retained.ADDED_TESTS),
                    "The complete original Worker roster or exact paired Log tests changed")
        else:
            expected = set(baseline["suites"][name]["roster"])
            if ack_selected and name == "trnm-worker-agent":
                expected |= ack.ADDED_TESTS
            if lock_selected and name == "trnm-worker-agent":
                expected |= retained.ADDED_TESTS
            require(set(roster) == expected, "Original or exact Ack/Log/TaskLock test additions changed")
            require(inspection["journal"]["ack"]["needed"] ==
                    baseline["suites"][name]["inspection"]["journal"]["ack"]["needed"],
                    "Log test profile introduced an extra runtime dependency")
        execution = None if mode == "feature-unselected" else execute_suite(
            commands, mode + "-" + name, binary, runtime, roster)
        require(identity(binary) == before and identity(worker) == worker_before,
                "Worker or test ELF changed during Log execution")
        rows[name] = {"roster": roster, "inspection": inspection, "execution": execution,
                      "preserved": ack.preserve(binary, commands.output)}
        save(commands.output / (mode + "-suites.json"), rows)
    return {"worker": development, "cargo_test_worker": testing, "suites": rows,
            "preserved_worker": stored_development, "preserved_test_worker": stored_testing,
            "selected_log_profile": selected.get(PROFILE), "selected_ack_profile": selected.get(ack.PROFILE),
            "selected_task_lock_profile": selected.get(retained.PROFILE)}, scripts


def compare_branches(profiles):
    observed = {name: profile["suites"]["trnm-worker-agent"]["execution"]["log_branch_observations"]
                for name, profile in profiles.items() if name != "feature-unselected"}
    baseline = observed["default"]
    comparisons = {}
    for name, rows in observed.items():
        comparisons[name] = {
            "observed_cases": sorted(rows), "missing_cases": sorted(EXPECTED_OBSERVATIONS - rows.keys()),
            "same_cases_as_original": rows.keys() == baseline.keys(),
            "different_cases": sorted(case for case in rows.keys() & baseline.keys() if rows[case] != baseline[case]),
            "complete_original_comparison": rows == baseline and rows.keys() == EXPECTED_OBSERVATIONS,
        }
    return {"expected_cases": sorted(EXPECTED_OBSERVATIONS), "profiles": comparisons,
            "status": "PASS" if all(row["complete_original_comparison"] for row in comparisons.values()) else "FAIL"}


def negative_controls(commands, cargo, target, env, script, manifest):
    for name, mode, values, diagnostic in (
        ("log-missing-feature", "default", {PROFILE: "selfhost"},
         b"requires --features worker-task-state-candidate"),
        ("log-missing-shared-owner", "feature-unselected", {PROFILE: "selfhost"},
         b"native Worker Log append requires the shared Ack selfhost owner"),
        ("log-unknown-profile", "feature-unselected", {PROFILE: "unknown", ack.PROFILE: "selfhost"},
         b"unsupported Worker Log append profile"),
    ):
        selected = dict(env, **values)
        retained.rust_tools.check_cargo_context(WORKSPACE, selected)
        observed = commands.run(name, cargo_argv(cargo, target, mode), env=selected,
                                cwd=WORKSPACE, succeeds=False)
        retained.rust_tools.check_cargo_context(WORKSPACE, selected)
        require(observed.returncode != 0 and diagnostic in observed.stderr,
                "Native Log selection did not refuse " + name)
    root = commands.output / "source-refusal"
    for name in manifest["sources"]:
        destination = root / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, destination)
    crate = root / BOUNDARY.relative_to(ROOT)
    for name in (*LOG_FILES, *ACK_FILES):
        destination = crate / "native" / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(BOUNDARY / "native" / name, destination)
    output = root / "out"
    output.mkdir()
    selected = dict(env, **{PROFILE: "selfhost", ack.PROFILE: "selfhost"},
                    CARGO_MANIFEST_DIR=str(crate), OUT_DIR=str(output),
                    HOST="x86_64-unknown-linux-gnu", TARGET="x86_64-unknown-linux-gnu")
    mutations = []
    for name, path, diagnostic in (
        ("stale-log-hia", root / "hia/src/worker_agent/journal_log_record_encode.hepta",
         b"native Worker Log append source/artifact identity differs"),
        ("stale-log-archive", crate / "native/log_append_selfhost.hex",
         b"native Worker Log append source/artifact identity differs"),
        ("stale-log-manifest", crate / "native/log_append_source.json",
         b"reviewed native Worker Log append binding identity differs"),
        ("stale-shared-ack-archive", crate / "native/ack_append_selfhost.hex",
         b"native Worker Log append source/artifact identity differs"),
        ("stale-shared-ack-manifest", crate / "native/ack_append_source.json",
         b"Log append shared Ack manifest identity differs"),
        ("stale-shared-layout", crate / "native/ack_append_sections.ld",
         b"native Worker Log append source/artifact identity differs"),
    ):
        original = path.read_bytes()
        changed = (b"1" if original[:1] == b"0" else b"0") + original[1:]
        path.write_bytes(changed)
        mutation = root / (name + ".raw")
        mutation.write_bytes(changed)
        try:
            observed = commands.run(name, [script], env=selected, cwd=crate, succeeds=False)
            require(observed.returncode != 0 and diagnostic in observed.stderr
                    and not any(output.iterdir()) and path.read_bytes() == changed,
                    "Changed Log/shared source was not refused before staging: " + name)
            mutations.append({"name": name, "path": str(path), "mutated_bytes": identity(mutation)})
        finally:
            path.write_bytes(original)
    observed = commands.run("log-unsupported-target", [script],
                            env=dict(selected, TARGET="aarch64-unknown-linux-gnu"), cwd=crate, succeeds=False)
    require(observed.returncode != 0 and b"requires x86_64-unknown-linux-gnu host and target" in observed.stderr
            and not any(output.iterdir()), "Unsupported Log target was not refused before staging")
    result = {"missing_feature": True, "missing_shared_ack": True, "unknown_profile": True,
              "unsupported_target": True, "source_archive_layout_mutations": mutations,
              "staged_outputs": [], "checkout_untouched": True}
    save(root / "result.json", result)
    return result


def reproduce_log(commands):
    output = commands.output / "rust-bridge"
    # The complete original oracle receives the caller's untouched environment.
    # Worker-only RUSTC/loader/debug overrides must not enter its stricter gate.
    commands.run("complete-rust-log-bridge", [
        sys.executable, "-B", "-m", "hia.tests.check_worker_log_rust_bridge", "--output", output,
    ], env=dict(os.environ), timeout=900)
    return verify_log_bridge(output)


def verify_log_bridge(output):
    """Read the complete bridge receipt against its current source and files."""
    from hia.tests import check_worker_log_rust_bridge as complete

    output = Path(output)
    static = output / "static"
    for name in LOG_FILES:
        require((static / name).read_bytes() == (BOUNDARY / "native" / name).read_bytes(),
                "Tracked thin Log owner cannot be reproduced: " + name)
    for name in ACK_FILES:
        require((static / "ack" / name).read_bytes() == (BOUNDARY / "native" / name).read_bytes(),
                "Log reproduction changed the frozen shared Ack owner: " + name)
    raw = (static / "log_append_source.json").read_bytes()
    manifest = json.loads(raw)
    require(static_build.rust_binding(manifest, raw) == (BOUNDARY / "native/log_append_binding.rs").read_bytes()
            and manifest["sources"] == static_build.sources(), "Actual Log source binding differs")
    require(manifest["archive"] == identity(static / "libtrnm_worker_log_append_hia.a")
            and manifest["members"] == {name: identity(static / "objects" / name) for name, _ in static_build.MEMBERS},
            "Retained real Log archive/member bytes differ")
    bridge = json.loads((output / "result.json").read_bytes())
    sources = complete.source_inputs()
    require(bridge["status"] == "PASS" and bridge["source_unchanged"]
            and bridge["source_inputs"] == sources
            and json.loads((output / "source-before.json").read_bytes()) == sources
            and json.loads((output / "source-after.json").read_bytes()) == sources,
            "Complete original Rust Log bridge did not pass on these exact sources")
    expected = {"bridge_tests::" + name for name in complete.BRIDGE_TESTS}
    expected.update(name.removeprefix("flush_submission::") for name in ack.DIAGNOSTIC_TESTS | ack.ERROR_TESTS)
    require(bridge["comparison_groups"] == len(bridge["pairs"]) == 54
            and bridge["ordinary_requests"] == 116 and bridge["private_observer_refusals"] == 42
            and bridge["filesystem_pairs"] == 35 and bridge["capacity_pairs"] == 17
            and set(bridge["component_test_roster"]) == expected
            and bridge["original_error_classifier_unchanged"]
            and bridge["complete_before_after_files_compared"] and bridge["complete_file_contents_retained"]
            and bridge["supplied_timestamp_does_not_read_realtime_clock"]
            and bridge["serde_json_error_type_equivalence"], "Complete original Log comparison scope changed")
    require(bridge["native"] == identity(output / "native-rust-observer")
            and bridge["native_linked_text"] == complete.inspect_native(output / "native-rust-observer", static)
            and bridge["test_linked_text"] == complete.inspect_native(output / "rust-bridge-tests", static,
                                                                     clock_fixture=True),
            "Complete bridge final images differ from the retained observation")
    return static, bridge, manifest


def decoder_checks(commands, env, runtime):
    directory = commands.output / "decoder"
    directory.mkdir()
    source = directory / "harness.rs"
    source.write_text("#![allow(dead_code)]\n" + "".join(
        f'#[path="{BOUNDARY / "src" / name}"] mod {Path(name).stem};\n'
        for name in ("ack_append.rs", "log_append.rs")))
    binary = directory / "decoder-tests"
    commands.run("log-decoder-compile", [env["RUSTC"], "--edition=2021", "--test", "-Dwarnings",
                                         source, "-o", binary], env=env)
    roster = retained.test_roster(commands, "log-decoder", binary, runtime)
    require(roster == sorted("log_append::tests::" + name for name in (
        "complete_log_phases_preserve_the_shared_append_diagnostic",
        "typed_log_response_refuses_wrong_phase_and_impossible_clock_or_encoder_errors",
        "borrowed_log_header_preserves_full_timestamp_and_progress_reserved_words")),
        "Exact independent Log decoder test roster changed")
    result = retained.execute_suite(commands, "log-decoder", binary, runtime, roster)
    require(result["status"] == "PASS", "Independent typed Log decoder did not pass")
    return result


def qualify(output, target, target_preexisting):
    commands = Commands(output)
    started = time.monotonic()
    result = {"schema": "trnm.worker-log-append-consumer.v1", "status": "FAIL",
              "output": str(output), "target": str(target), "target_preexisting": target_preexisting,
              "whole_worker_native": False, "production_activation": False,
              "allocation_failure_equivalence": False, "panic_source_location_equivalence": False}
    try:
        cargo, env, runtime = retained.fixed_toolchain(commands)
        original = retained.original_sources(commands)
        static, bridge, manifest = reproduce_log(commands)
        task_lock_native, task_lock_reproduction, _ = retained.reproduce_owner(commands, env)
        decoder = decoder_checks(commands, env, runtime)
        profiles, baseline, script = {}, None, None
        for mode in PROFILES:
            profile, scripts = one_profile(commands, cargo, target, env, runtime, mode,
                                          static, task_lock_native, baseline)
            profiles[mode] = profile
            if baseline is None:
                baseline = profile
            if mode == PROFILES[-1]:
                [script] = scripts
            save(output / "profiles.json", profiles)
        require(script is not None and baseline is not None, "Complete ordinary Log Worker was not built")
        comparisons = compare_branches(profiles)
        save(output / "paired-branch-observations.json", comparisons)
        controls = negative_controls(commands, cargo, target, env, script, manifest)
        executions = [row["execution"] for profile in profiles.values()
                      for row in profile["suites"].values() if row["execution"] is not None]
        passed = all(row["status"] == "PASS" for row in executions) and comparisons["status"] == "PASS"
        result.update({"status": "PASS" if passed else "FAIL", "original_source_commit": original["commit"],
                       "profiles": profiles, "complete_rust_bridge": bridge,
                       "reproduced_task_lock": task_lock_reproduction, "decoder_tests": decoder,
                       "negative_controls": controls, "paired_branch_observations": comparisons,
                       "original_rust_unit_tests": ORIGINAL_TEST_COUNTS["trnm-worker-agent"],
                       "paired_log_added_tests": sorted(ADDED_TESTS),
                       "native_ack_added_tests": sorted(ack.ADDED_TESTS),
                       "combined_task_lock_added_tests": sorted(retained.ADDED_TESTS),
                       "all_original_tests_retained": True,
                       "all_original_tests_executed": all(row["complete_roster_executed"] for row in executions)})
        if not passed:
            result["failure"] = "Complete original/native Worker suite or paired branch comparison failed; raw streams retained"
    except Exception as error:
        result["failure"] = repr(error)
        raise
    finally:
        after = inventory()
        save(output / "source-after.json", after)
        result["source_unchanged"] = after == commands.expected
        if not result["source_unchanged"]:
            result["status"] = "FAIL"
            result["failure"] = "Ordinary Log Worker qualification changed its sources"
        result["command_count"] = len(commands.records)
        result["wall_seconds"] = time.monotonic() - started
        save(output / "result.json", result)
    require(result["source_unchanged"], "Ordinary Log qualification changed its sources")
    require(result["status"] == "PASS", "Ordinary Log Worker qualification failed: " + str(output / "result.json"))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--target-dir", type=Path)
    args = parser.parse_args()
    if args.output is None:
        parent = Path(os.environ.get("RUNNER_TEMP", tempfile.gettempdir())) / "hia-worker-cli-observations"
        parent.mkdir(parents=True, exist_ok=True)
        output = Path(tempfile.mkdtemp(prefix="worker-log-consumer-", dir=parent)).resolve()
    else:
        output = args.output.resolve()
        output.mkdir(parents=True, exist_ok=False)
    if args.target_dir is None:
        target = Path(tempfile.mkdtemp(prefix="worker-log-target-")).resolve()
        preexisting = False
    else:
        preexisting = args.target_dir.exists()
        target = args.target_dir.resolve()
        require(target == args.target_dir.absolute(), "Linked or noncanonical Log Cargo target")
        target.mkdir(parents=True, exist_ok=True)
    require(not output.is_relative_to(ROOT) and not target.is_relative_to(ROOT),
            "Log Worker observations and Cargo target must remain outside the checkout")
    result = qualify(output, target, preexisting)
    print(json.dumps({"status": result["status"], "output": str(output),
                      "commands": result["command_count"], "paired_log_tests": len(ADDED_TESTS),
                      "all_original_tests_executed": result["all_original_tests_executed"]}, sort_keys=True))


if __name__ == "__main__":
    main()
