"""Qualify native ingress updates in the ordinary, complete Worker.

Original tests and native instructions are retained. Allocation/unwind parity,
whole-Worker retirement and production activation remain separate obligations.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
from unittest.mock import patch

from hia.tests import check_worker_task_lock_consumer as retained
from hia.tests import check_worker_ack_append_consumer as ack
from hia.tests import check_worker_log_append_consumer as log
from hia.platform.worker_ingress_flush_update import static_build
from hia.platform.worker_journal_write.contract import elf

ROOT, WORKSPACE, AGENT, BOUNDARY = retained.ROOT, retained.WORKSPACE, retained.AGENT, retained.BOUNDARY
require, identity, save = retained.require, retained.identity, retained.save
PROFILE = "TRNM_WORKER_INGRESS_FLUSH_UPDATE_PROFILE"
PROFILES = ("default", "feature-unselected", "ingress-selfhost",
            "ingress-log-ack-task-lock-selfhost")
FILES = ("ingress_flush_update_source.json", "ingress_flush_update_binding.rs",
         "ingress_flush_update_selfhost.hex")
ADDED_TESTS = {
    "flush_submission::native_ingress_flush_update::tests::" + name
    for name in (
        "native_ingress_all_terminal_transitions_match_original_errors",
        "native_ingress_preserves_all_fields_and_provenance_options",
        "native_ingress_none_and_empty_fields_remain_distinct",
        "native_ingress_no_match_leaves_snapshot_and_digest_unchanged",
        "native_ingress_first_state_error_and_long_display_are_exact",
        "native_ingress_flush_keeps_durable_ack_before_state_failure",
    )
}


def inventory():
    # Extend this gate's closure without modifying frozen 109/138/167 inputs.
    result = log.inventory()
    result.update(static_build.sources())
    result["hia/tests/check_worker_ingress_flush_update_consumer.py"] = identity(Path(__file__))
    return dict(sorted(result.items()))


class Commands(retained.Commands):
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
                row.update({"selected_ingress_flush_update_profile": env.get(PROFILE),
                            "selected_log_append_profile": env.get(log.PROFILE),
                            "selected_ack_append_profile": env.get(ack.PROFILE)})
                save(Path(row["directory"]) / "command.json",
                     {key: value for key, value in row.items() if key != "directory"})
                save(self.output / "commands.json", self.records)


def features(mode):
    require(mode in PROFILES, "Unknown ordinary ingress Worker profile")
    return [] if mode == "default" else sorted(
        [ack.FEATURE, retained.FEATURE] if mode == PROFILES[-1] else [ack.FEATURE])


def selected_environment(env, mode):
    require(mode in PROFILES, "Unknown ordinary ingress Worker profile")
    selected = dict(env)
    require(not any(name in selected for name in (PROFILE, log.PROFILE, ack.PROFILE, retained.PROFILE)),
            "Uncleared native Worker selection in fixed compile environment")
    if mode in PROFILES[2:]:
        selected[PROFILE] = "selfhost"
    if mode == PROFILES[-1]:
        selected.update({log.PROFILE: "selfhost", ack.PROFILE: "selfhost", retained.PROFILE: "selfhost"})
    return selected


def cargo_argv(cargo, target, mode, *, tests=False):
    with patch.object(ack, "features", features):
        return ack.cargo_argv(cargo, target, mode, tests=tests)


def built_artifacts(commands, cargo, target, env, mode, *, tests=False):
    with patch.object(ack, "features", features):
        return ack.built_artifacts(commands, cargo, target, env, mode, tests=tests)


def inspect_image(binary, native, selected):
    raw = Path(binary).read_bytes()
    header, _, symbols, _ = elf(raw)
    require(header[1] in (2, 3), "Ingress Worker image is not an ELF executable")
    if selected:
        return {"artifact": identity(binary), "complete_native_objects": 1,
                "text": static_build.inspect_linked_text(raw, native)}
    require(not any(row["name"].startswith("trnm_worker_ingress_flush_update_")
                    for row in symbols(".symtab") if row["section"]),
            "Unselected Worker unexpectedly contains the native ingress update")
    return {"artifact": identity(binary), "complete_native_objects": 0, "symbols": []}


def reproduce_ingress(commands):
    output = commands.output / "native-ingress"
    commands.run("reproduce-native-ingress", [
        sys.executable, "-B", "-m", "hia.platform.worker_ingress_flush_update.static_build",
        "--output", output,
    ], env=dict(os.environ))
    for name in FILES:
        require((output / name).read_bytes() == (BOUNDARY / "native" / name).read_bytes(),
                "Tracked native ingress cannot be reproduced: " + name)
    manifest = json.loads((output / FILES[0]).read_bytes())
    proof = json.loads((output / "result.json").read_bytes())
    sources = static_build.sources()
    require(manifest["schema"] == "trnm.worker-ingress-flush-update-static.v1"
            and manifest["compiler_sha256"] == static_build.COMPILER
            and manifest["toolchain_commit"] == static_build.TOOLCHAIN
            and manifest["backend"] == "selfhost" and manifest["self_hosted"]
            and not manifest["fallback_used"] and manifest["imports"] == []
            and manifest["symbol"] == static_build.SYMBOL
            and manifest["target"] == "x86_64-unknown-linux-gnu"
            and manifest["sources"] == sources
            and manifest["archive"] == identity(output / "libtrnm_worker_ingress_flush_update_hia.a")
            and proof["status"] == "PASS" and proof["source_unchanged"]
            and proof["manifest"] == manifest
            and json.loads((output / "source-before.json").read_bytes()) == sources
            and json.loads((output / "source-after.json").read_bytes()) == sources,
            "Reproduced native ingress source/archive binding differs")
    return output, proof, manifest


def one_profile(commands, cargo, target, env, runtime, mode, native, journal, task_lock, baseline):
    selected = selected_environment(env, mode)
    ingress_selected, combined = mode in PROFILES[2:], mode == PROFILES[-1]

    def inspect(binary, owner=True):
        return {"ingress": inspect_image(binary, native, owner and ingress_selected),
                "journal": log.inspect_image(binary, journal, owner and combined, owner and combined),
                "task_lock": retained.inspect_image(binary, task_lock, owner and combined)}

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
                    "Ingress profile introduced an extra runtime dependency")
    rows = {}
    for name in retained.SUITES:
        binary = tests[name]
        before = identity(binary)
        inspection = inspect(binary, name == "trnm-worker-agent")
        roster = retained.test_roster(commands, mode + "-" + name, binary, runtime)
        if baseline is None:
            additions = log.ADDED_TESTS if name == "trnm-worker-agent" else set()
            require(additions <= set(roster)
                    and len(roster) - len(additions) == log.ORIGINAL_TEST_COUNTS[name]
                    and not set(roster) & (ADDED_TESTS | ack.ADDED_TESTS | retained.ADDED_TESTS),
                    "Complete original Worker roster or exact paired Log tests changed")
        else:
            expected = set(baseline["suites"][name]["roster"])
            if ingress_selected and name == "trnm-worker-agent":
                expected |= ADDED_TESTS
            if combined and name == "trnm-worker-agent":
                expected |= ack.ADDED_TESTS | retained.ADDED_TESTS
            require(set(roster) == expected, "Original or exact native ingress/owner tests changed")
            require(inspection["journal"]["ack"]["needed"] ==
                    baseline["suites"][name]["inspection"]["journal"]["ack"]["needed"],
                    "Ingress test profile introduced an extra runtime dependency")
        execution = None if mode == "feature-unselected" else log.execute_suite(
            commands, mode + "-" + name, binary, runtime, roster)
        require(identity(binary) == before and identity(worker) == worker_before,
                "Worker or test image changed during ingress execution")
        rows[name] = {"roster": roster, "inspection": inspection, "execution": execution,
                      "preserved": ack.preserve(binary, commands.output)}
        save(commands.output / (mode + "-suites.json"), rows)
    return {"worker": development, "cargo_test_worker": testing, "suites": rows,
            "preserved_worker": stored_development, "preserved_test_worker": stored_testing,
            "selected_ingress_profile": selected.get(PROFILE),
            "selected_log_profile": selected.get(log.PROFILE),
            "selected_ack_profile": selected.get(ack.PROFILE),
            "selected_task_lock_profile": selected.get(retained.PROFILE)}, scripts


def negative_controls(commands, cargo, target, env, script, manifest):
    for name, mode, profile, diagnostic in (
        ("ingress-missing-feature", "default", "selfhost",
         b"Worker ingress update profile requires --features worker-task-state-candidate"),
        ("ingress-unknown-profile", "feature-unselected", "unknown",
         b"unsupported Worker ingress update profile"),
    ):
        selected = dict(env, **{PROFILE: profile})
        retained.rust_tools.check_cargo_context(WORKSPACE, selected)
        observed = commands.run(name, cargo_argv(cargo, target, mode), env=selected,
                                cwd=WORKSPACE, succeeds=False)
        retained.rust_tools.check_cargo_context(WORKSPACE, selected)
        require(observed.returncode != 0 and diagnostic in observed.stderr,
                "Native ingress selection did not refuse " + name)
    root = commands.output / "source-refusal"
    for name in manifest["sources"]:
        destination = root / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, destination)
    crate = root / BOUNDARY.relative_to(ROOT)
    for name in FILES:
        destination = crate / "native" / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(BOUNDARY / "native" / name, destination)
    output = root / "out"
    output.mkdir()
    selected = dict(env, **{PROFILE: "selfhost"}, CARGO_MANIFEST_DIR=str(crate), OUT_DIR=str(output),
                    HOST="x86_64-unknown-linux-gnu", TARGET="x86_64-unknown-linux-gnu")
    mutations = []
    for name, path in (
        ("stale-ingress-hia", root / "hia/platform/worker_ingress_flush_update/update.hepta"),
        ("stale-ingress-generator", root / "hia/platform/worker_ingress_flush_update/authoring/generate_update.py"),
        ("stale-ingress-archive", crate / "native/ingress_flush_update_selfhost.hex"),
        ("stale-ingress-manifest", crate / "native/ingress_flush_update_source.json"),
    ):
        original = path.read_bytes()
        changed = (b"1" if original[:1] == b"0" else b"0") + original[1:]
        path.write_bytes(changed)
        mutation = root / (name + ".raw")
        mutation.write_bytes(changed)
        try:
            observed = commands.run(name, [script], env=selected, cwd=crate, succeeds=False)
            require(observed.returncode != 0 and b"native ingress input identity differs" in observed.stderr
                    and not any(output.iterdir()) and path.read_bytes() == changed,
                    "Changed ingress input was not refused before staging: " + name)
            mutations.append({"name": name, "path": str(path), "mutated_bytes": identity(mutation)})
        finally:
            path.write_bytes(original)
    observed = commands.run("ingress-unsupported-target", [script],
                            env=dict(selected, TARGET="aarch64-unknown-linux-gnu"), cwd=crate, succeeds=False)
    require(observed.returncode != 0
            and b"native Worker ingress update requires x86_64-unknown-linux-gnu host and target" in observed.stderr
            and not any(output.iterdir()), "Unsupported ingress target was not refused before staging")
    result = {"missing_feature": True, "unknown_profile": True, "unsupported_target": True,
              "source_archive_mutations": mutations, "staged_outputs": [], "checkout_untouched": True}
    save(root / "result.json", result)
    return result


def qualify(output, target, target_preexisting):
    commands = Commands(output)
    start = time.monotonic()
    result = {"schema": "trnm.worker-ingress-flush-update-consumer.v1", "status": "FAIL",
              "output": str(output), "target": str(target), "target_preexisting": target_preexisting,
              "whole_worker_native": False, "production_activation": False,
              "allocation_failure_equivalence": False, "panic_unwind_equivalence": False}
    try:
        cargo, env, runtime = retained.fixed_toolchain(commands)
        original = retained.original_sources(commands)
        native, reproduction, manifest = reproduce_ingress(commands)
        journal, journal_proof, journal_manifest = log.reproduce_log(commands)
        task_lock, task_lock_proof, task_lock_manifest = retained.reproduce_owner(commands, env)
        require(len(task_lock_manifest["sources"]) == 109 and len(journal_manifest["sources"]) == 167
                and len(json.loads((journal / "ack/ack_append_source.json").read_bytes())["sources"]) == 138,
                "Frozen TaskLock/Ack/Log source closure changed")
        profiles, baseline, script = {}, None, None
        for mode in PROFILES:
            profile, scripts = one_profile(commands, cargo, target, env, runtime, mode,
                                           native, journal, task_lock, baseline)
            profiles[mode] = profile
            if baseline is None:
                baseline = profile
            if mode == PROFILES[-1]:
                [script] = scripts
            save(output / "profiles.json", profiles)
        require(script is not None and baseline is not None, "Complete native ingress Worker was not constructed")
        comparisons = log.compare_branches(profiles)
        save(output / "branch-comparisons.json", comparisons)
        controls = negative_controls(commands, cargo, target, env, script, manifest)
        executions = [row["execution"] for profile in profiles.values()
                      for row in profile["suites"].values() if row["execution"] is not None]
        passed = all(row["status"] == "PASS" for row in executions) and comparisons["status"] == "PASS"
        result.update({"status": "PASS" if passed else "FAIL", "original_source_commit": original["commit"],
                       "profiles": profiles, "reproduced_native_ingress": reproduction,
                       "reproduced_journal_owner": journal_proof, "reproduced_task_lock_owner": task_lock_proof,
                       "negative_controls": controls, "branch_comparisons": comparisons,
                       "native_added_tests": sorted(ADDED_TESTS), "all_original_tests_retained": True,
                       "all_original_tests_executed": all(row["complete_roster_executed"] for row in executions),
                       "frozen_owner_source_counts": {"task_lock": 109, "ack": 138, "log": 167}})
        if not passed:
            result["failure"] = "A complete Worker suite or original/native flush observation failed; see retained streams"
    except Exception as error:
        result["failure"] = repr(error)
        raise
    finally:
        after = inventory()
        save(output / "source-after.json", after)
        result["source_unchanged"] = after == commands.expected
        if not result["source_unchanged"]:
            result["status"] = "FAIL"
            result["failure"] = "Ordinary Worker ingress qualification source changed"
        result["command_count"] = len(commands.records)
        result["wall_seconds"] = time.monotonic() - start
        save(output / "result.json", result)
    require(result["source_unchanged"], "Ordinary Worker ingress qualification changed its sources")
    require(result["status"] == "PASS", "Ordinary Worker ingress qualification failed: " + str(output / "result.json"))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--target-dir", type=Path)
    args = parser.parse_args()
    if args.output is None:
        parent = Path(os.environ.get("RUNNER_TEMP", tempfile.gettempdir())) / "hia-worker-cli-observations"
        parent.mkdir(parents=True, exist_ok=True)
        output = Path(tempfile.mkdtemp(prefix="worker-ingress-consumer-", dir=parent)).resolve()
    else:
        output = args.output.resolve()
        output.mkdir(parents=True, exist_ok=False)
    if args.target_dir is None:
        target = Path(tempfile.mkdtemp(prefix="worker-ingress-target-")).resolve()
        target_preexisting = False
    else:
        target_preexisting = args.target_dir.exists()
        target = args.target_dir.resolve()
        require(target == args.target_dir.absolute(), "Linked or noncanonical Cargo target directory")
        target.mkdir(parents=True, exist_ok=True)
    require(not output.is_relative_to(ROOT) and not target.is_relative_to(ROOT),
            "Worker evidence and build target must be outside the source checkout")
    result = qualify(output, target, target_preexisting)
    print(json.dumps({key: value for key, value in result.items() if key != "profiles"}, sort_keys=True))


if __name__ == "__main__":
    main()
