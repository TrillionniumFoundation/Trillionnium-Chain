"""Execute the published ninth numeric/clock profile with native task state.

The legacy five-entry roster and composition verifier remain byte-identical.
Clock is inspected as its own two-object platform archive; the pure decision
library keeps its original zero-import and zero-relocation requirements.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import struct
import sys
import traceback

from hia.platform.worker_clock import ordinary_qualify as clock_observer
from hia.platform.worker_clock import static_build as clock_native
from hia.platform.worker_journal_write.contract import elf
from . import qualify_composition as legacy

single, native = legacy.single, legacy.native
ROOT, WORKSPACE, AGENT = legacy.ROOT, legacy.WORKSPACE, legacy.AGENT
require, identity, save = legacy.require, legacy.identity, legacy.save
FEATURES, PROFILES, SUITES = legacy.FEATURES, legacy.PROFILES, legacy.SUITES
SCHEMA = "trnm.worker-decisions-numeric-clock-state-composition.v2"
REFERENCE_SCHEMA = "trnm.worker-decisions-numeric-clock-consumer-qualification.v2"
CLOCK_COMPOSITION_IDENTITY = {"bytes": 36878, "sha256":
    "779204c5b88c1515548dab2ef5bca9eced2d86d32693bea976a4c708b5532a68"}
LEGACY_IDENTITY = {"bytes": 35475, "sha256":
    "da59e1bf0003ca811a04bed19bec3cc5745845ec48afa5c9a5ac4fec56346c0c"}
DECISIONS_ARCHIVE = {"bytes": 155602, "sha256":
    "498786a57ffe76523fc1193630125d7354775d33250db96a49f5a24b4cbfea1a"}
DECISIONS_LINK_NAME = "libtrnm_worker_decisions_hia_" + DECISIONS_ARCHIVE["sha256"][:16] + ".a"
CLOCK_ARCHIVE = {"bytes": 8992, "sha256":
    "db6018ba7491f6fe02496a3c04e1f26b895f5d97b97de42ac6d75f70b0a03704"}
PURE_ROLES = ("model_output", "assigned_eligibility", "adapter_retry_policy",
              "workflow_templates", "adapter_error_truncate_v2", "ack_flush_verdict",
              "adapter_terminal_strip", "adapter_retry_config_v2")
CLI_PINS = {
    "hia/tests/check_worker_task_state_normal_cli.py": {"bytes": 9656, "sha256":
        "8e270b9005cb41eac6334d66a3e0fe69998c7f99cea7374ce67664114ce83a79"},
    "hia/tests/check_worker_task_state_advance_cli.py": {"bytes": 12739, "sha256":
        "9278fc227bb4188353183b507e3c1280dc87af3fc352f034fd0946b374295bda"},
    "hia/tests/check_worker_workflow_display_cli.py": {"bytes": 11922, "sha256":
        "c513d132098db1a956340e476c624c8d7389259493df0e9c3ab4a4e7321a9b7d"},
    "hia/platform/auth_delta_candidate/run_signed_h1.py": {"bytes": 10544, "sha256":
        "1f6da3939168883f361ba1e6e7474bc03c74a96b9a32a78c7770bcd4fb59fb4a"},
}
OWN_FILES = (
    "hia/platform/worker_decisions/qualify_composition.py",
    "hia/platform/worker_decisions/composition_five_entry_roster.json",
    "hia/platform/worker_decisions/COMPOSITION.md",
    "hia/platform/worker_decisions/qualify_clock_composition.py",
    "hia/platform/worker_decisions/CLOCK_COMPOSITION.md",
    "hia/tests/test_worker_clock_composition.py",
    "hia/tests/worker_clock_composition_context.py",
    "hia/platform/worker_decisions/qualify_clock_composition_v2.py",
    "hia/platform/worker_decisions/NUMERIC_CLOCK_COMPOSITION.md",
    "hia/tests/test_worker_numeric_clock_composition.py",
    "hia/tests/worker_journal_original_v2.py",
    "hia/tests/test_worker_journal_original_v2.py",
)


def frozen_inputs():
    require(single.file_identity(Path(legacy.__file__), source=True) == LEGACY_IDENTITY,
            "The retained composition verifier changed")
    require(single.file_identity(ROOT / "hia/platform/worker_decisions/qualify_clock_composition.py",
                                 source=True) == CLOCK_COMPOSITION_IDENTITY,
            "The retained eighth composition verifier changed")
    require(tuple(row[0] for row in native.ENTRIES) == PURE_ROLES,
            "This qualification requires the exact eight pure decision owners")
    require(all(single.file_identity(ROOT / name, source=True) == expected
                for name, expected in CLI_PINS.items()),
            "An unchanged 25-process task-state CLI helper changed")
    return legacy.baseline_rosters()


def reference_rosters(report):
    """Validate complete actual observations; test counts alone are insufficient."""
    fifth = legacy.baseline_rosters()
    require(report["schema"] == REFERENCE_SCHEMA and single.SCHEMA == REFERENCE_SCHEMA
            and report["status"] == "PASS" and report["source_unchanged"]
            and report["native_artifacts_unchanged"] and report["clock_inputs_unchanged"]
            and report["all_six_full_suites_executed"] and report["locked_cargo_commands"]
            and report["fmt"]["status"] == "PASS" and report["commands"]
            and all(row["exit_code"] == 0 and not row["timed_out"] for row in report["commands"]),
            "Reference is not a complete actual published clock qualification")
    require(set(report["modes"]) == {"default", "selfhost"}, "Reference mode roster differs")
    for mode, value in report["modes"].items():
        expected_profiles = {} if mode == "default" else {single.PROFILE: "selfhost"}
        require(value["status"] == "PASS" and value["selected_profiles"] == expected_profiles
                and value["strict_clippy"]["status"] == "PASS" and set(value["suites"]) == set(SUITES),
                "Reference ordinary profile or strict gate differs: " + mode)
        clock = value["clock_observations"]
        require(clock["status"] == "PASS" and clock["inputs_unchanged"]
                and clock["actual_crate_root_function"] == "now_ms"
                and [row["request"] for row in clock["observations"]] == clock_observer.vectors()
                and all(row["clock_gettime_calls"] == 1 for row in clock["observations"]),
                "Reference did not execute every original clock input exactly once: " + mode)
        for name, row in value["suites"].items():
            execution = row["execution"]
            require(row["roster"] and row["roster"] == sorted(set(row["roster"]))
                    and row["filtered"] is False and execution["status"] == "PASS"
                    and execution["complete_roster_executed"]
                    and execution["passed"] == len(row["roster"]) and execution["failed"] == 0
                    and execution["exit_code"] == 0 and not execution["timed_out"],
                    "Reference did not execute its exact complete roster: " + mode + "/" + name)
    single.compare_rosters(report["modes"])
    require(report["numeric_comparisons_in_both_profiles"] == sorted(single.NUMERIC_TESTS),
            "Reference omitted an actual numeric configuration comparison")
    require(report.get("journal_directory_sync_tests_in_both_profiles") == sorted(single.JOURNAL_TESTS),
            "Reference omitted an actual task identity directory sync regression")
    require(report.get("complete_original_worker_journal") == single.journal_binding(),
            "Reference journal current/original source binding differs")
    require(report["clock_comparison"] == clock_observer.compare(report["modes"]),
            "Reference clock comparisons do not match its actual paired observations")
    selected = report["modes"]["selfhost"]["suites"]
    for name, names in fifth["suites"].items():
        require(set(names) <= set(selected[name]["roster"]),
                "Published clock qualification removed a frozen fifth test: " + name)
    return {name: row["roster"] for name, row in selected.items()}


def baseline(reference, report_sha, commit, reference_clock):
    require(re.fullmatch(r"[0-9a-f]{64}", report_sha or "")
            and re.fullmatch(r"[0-9a-f]{40}", commit or ""),
            "Actual published commit and independently reviewed report SHA256 are required")
    reference, reference_clock = Path(reference).absolute(), Path(reference_clock).absolute()
    require(reference.resolve() == reference and reference_clock.resolve() == reference_clock,
            "Use canonical actual reference evidence paths")
    files = {name: reference / name for name in (
        "result.json", "source-before.json", "source-after.json", "native-before.json",
        "native-after.json", "clock-before.json", "clock-after.json")}
    files["clock-owner-build.json"] = reference_clock / "owner/build.json"
    identities = {name: single.file_identity(path, source=True) for name, path in files.items()}
    require(identities["result.json"]["sha256"] == report_sha,
            "Actual published clock qualification report identity differs")
    report = json.loads(files["result.json"].read_bytes())
    rosters = reference_rosters(report)
    source_before = json.loads(files["source-before.json"].read_bytes())
    require(source_before == json.loads(files["source-after.json"].read_bytes())
            and source_before and all(not Path(name).is_absolute() and ".." not in Path(name).parts
                and single.file_identity(ROOT / name, source=True) == expected
                for name, expected in source_before.items()),
            "Formal reference source bytes differ from this published checkout")
    for source_map in (native.source_map(), clock_native.source_map()):
        require(all(source_before.get(name) == expected for name, expected in source_map.items()),
                "Formal reference omitted or changed a native source input")
    pure_before = json.loads(files["native-before.json"].read_bytes())
    require(pure_before == json.loads(files["native-after.json"].read_bytes())
            and all(pure_before.get(name) == single.file_identity(native.BOUNDARY / "native" / name)
                    for name in native.PUBLICATION),
            "Formal reference pure publication differs")
    clock_before = json.loads(files["clock-before.json"].read_bytes())
    require(clock_before == json.loads(files["clock-after.json"].read_bytes())
            == single.clock_inputs(reference_clock), "Formal clock native inputs differ")
    require(clock_before[clock_native.ARCHIVE_NAME] == CLOCK_ARCHIVE,
            "Previously qualified full clock archive changed")
    return {"base_commit": commit, "source_report": identities["result.json"], "suites": rosters,
            "reference_files": files, "reference_identities": identities,
            "native_objects": report["modes"]["selfhost"]["worker_dev"]["objects"],
            "later_published_baseline": True, "reference_clock_directory": reference_clock,
            "clock_inputs": clock_before,
            "clock_modes": {mode: value["clock_observations"] for mode, value in report["modes"].items()},
            "original_bindings": {name: report[name] for name in (
                "complete_original_worker_main", "complete_original_flush_submission",
                "complete_original_proof_adapter", "retained_numeric_configuration",
                "complete_original_worker_journal")}}


def sources(reference):
    result = legacy.sources(reference)
    for name in OWN_FILES:
        result[name] = single.file_identity(ROOT / name, source=True)
    return dict(sorted(result.items()))


def materialize_clock(commands, directory, env, reference):
    """Extract published bytes; reuse the original source-bound owner receipt."""
    directory.mkdir()
    for name in clock_native.PUBLICATION:
        raw = (native.BOUNDARY / "native" / name).read_bytes()
        require(identity(raw) == reference["clock_inputs"][name], "Published clock input changed: " + name)
        (directory / name).write_bytes(raw)
    manifest = json.loads((directory / clock_native.PUBLICATION[0]).read_bytes())
    raw = bytes.fromhex((directory / clock_native.PUBLICATION[2]).read_text("ascii"))
    require(identity(raw) == manifest["archive"] == CLOCK_ARCHIVE, "Published clock archive differs")
    archive = directory / clock_native.ARCHIVE_NAME
    archive.write_bytes(raw)
    expected_names = [name for _, name, _, _ in clock_native.OBJECTS]
    names = commands.run("clock-archive-members", ["ar", "t", archive], env=env,
                         timeout=30).stdout.decode("ascii").splitlines()
    require(names == expected_names, "Separate clock archive member roster differs")
    for index, (role, name, symbol, sha) in enumerate(clock_native.OBJECTS):
        raw = commands.run("clock-archive-object-" + str(index), ["ar", "p", archive, name],
                           env=env, timeout=30).stdout
        require(identity(raw) == reference["clock_inputs"][name] and identity(raw)["sha256"] == sha,
                "Separate clock object differs from its frozen qualification")
        observed = clock_native.object_record(raw, role, symbol)
        expected = manifest["objects"][index]
        require(all(observed[key] == expected[key] for key in observed), "Clock object metadata differs")
        (directory / name).write_bytes(raw)
    owner = (reference["reference_clock_directory"] / "owner/build.json").read_bytes()
    require(identity(owner) == manifest["owner_build"] == reference["clock_inputs"]["owner/build.json"]
            and json.loads(owner)["status"] == "PASS", "Actual original clock owner receipt differs")
    (directory / "owner").mkdir()
    (directory / "owner/build.json").write_bytes(owner)
    require(single.clock_inputs(directory) == reference["clock_inputs"],
            "Extracted clock inputs differ from the actual formal qualification")
    return {"archive": CLOCK_ARCHIVE, "members": names, "recompiled": False,
            "publication_replaced": False, "clock_source_receipt_reused_exactly": True}


def archive_roster(native_directory, clock_directory):
    expected = {name: single.file_identity(native_directory / name) for name in legacy.ARCHIVES}
    decisions = expected.pop("libtrnm_worker_decisions_hia.a")
    require(decisions == DECISIONS_ARCHIVE, "Published eight-owner decisions archive identity differs")
    expected[DECISIONS_LINK_NAME] = decisions
    clock_id = single.file_identity(clock_directory / clock_native.ARCHIVE_NAME)
    require(clock_id == CLOCK_ARCHIVE, "Separate clock archive identity differs")
    clock_name = "libtrnm_worker_clock_hia_" + clock_id["sha256"][:16] + ".a"
    expected[clock_name] = clock_id
    return expected


def selection_guard(events, package_ids, target, archives):
    expected_names = {DECISIONS_LINK_NAME, "libtrnm_worker_task_state_hia.a",
        "libtrnm_worker_clock_hia_" + CLOCK_ARCHIVE["sha256"][:16] + ".a"}
    require(set(archives) == expected_names, "Composed archive declaration roster differs")
    expected_cfg = {
        "trnm-worker-agent": {"worker_decisions_hia", "worker_task_state_hia", "worker_log_consumer_tests"},
        "trnm-worker-task-state-boundary": {"worker_decisions_hia", "worker_task_state_hia", "worker_clock_hia"},
    }
    expected_links = sorted("static=" + name.removeprefix("lib").removesuffix(".a") for name in archives)
    observed = {}
    for package, cfgs in expected_cfg.items():
        rows = [row for row in events if row.get("reason") == "build-script-executed"
                and row["package_id"] == package_ids[package]]
        require(len(rows) == 1 and len(rows[0]["cfgs"]) == len(cfgs) and set(rows[0]["cfgs"]) == cfgs,
                "Actual Cargo build did not select every composed owner: " + package)
        row = rows[0]
        out = Path(row["out_dir"])
        require(out.resolve(strict=True) == out and out.is_relative_to(target),
                "Actual build-script output escaped the private Cargo target")
        if package == "trnm-worker-task-state-boundary":
            require(sorted(row["linked_libs"]) == expected_links and row["linked_paths"]
                    and all(path == "native=" + str(out) for path in row["linked_paths"]),
                    "Actual Cargo boundary did not link exactly the three declared archives")
            staged = {name: single.file_identity(out / name) for name in archives}
            require(staged == archives, "Actual staged native archives differ from published bytes")
            observed[package] = {"event": row, "staged_archives": staged}
        else:
            require(not row["linked_libs"] and not row["linked_paths"],
                    "Ordinary Worker selected an unrelated archive")
            observed[package] = {"event": row}
    return observed


def inspect_image(binary, native_directory, clock_directory):
    result = single.inspect_image(binary, native_directory, True, clock_directory)
    raw = Path(binary).read_bytes()
    state = legacy.inspect_state(raw, (native_directory / "task_state.o").read_bytes())
    pure_and_state = [*result["objects"], state]
    for row in pure_and_state:
        segment = row["load_segment"]
        offset = segment["file_offset"] + row["text_address"] - segment["address"]
        require(identity(raw[offset:offset + row["code"]["bytes"]]) == row["code"],
                "Actual executable segment differs from the complete zero-relocation owner")
    clock = result["clock"]
    require(len(result["objects"]) == 8 and len(clock["objects"]) == 2
            and [row["symbol"] for row in clock["calls"]]
            == ["clock_gettime", "wnow_millis_hia", "__errno_location"]
            and clock["full_genuine_conversion_text"] and not clock["undeclared_instruction_changes"],
            "Separate clock complete objects or actual call edges differ")
    all_objects = [*pure_and_state, *clock["objects"]]
    ranges = sorted((row["text_address"], row["text_address"] + row["code"]["bytes"])
                    for row in all_objects)
    require(all(a[1] <= b[0] for a, b in zip(ranges, ranges[1:])),
            "Composed native owners have overlapping complete text")
    result.update(objects=pure_and_state, exact_pure_decisions=8, exact_task_state=1,
                  exact_clock_objects=2, complete_native_objects=11, complete_text_compared=True,
                  pure_library_zero_imports_preserved=True)
    return result


def build_artifacts(commands, cargo, target, env, package_ids, archives, *, tests=False):
    label = "composition-" + ("complete-tests-build" if tests else "ordinary-worker-build")
    args = [cargo, "test" if tests else "build", "--locked", "--offline", "--manifest-path",
            WORKSPACE / "Cargo.toml", "-p", "trnm-worker-agent", "--target-dir", target,
            "--features", ",".join(FEATURES), "--message-format=json"]
    args += ["--no-run"] if tests else ["--bin", "trnm-worker-agent"]
    single.retained.rust_tools.check_cargo_context(WORKSPACE, env)
    process = commands.run(label, args, env=env, cwd=WORKSPACE, timeout=600)
    single.retained.rust_tools.check_cargo_context(WORKSPACE, env)
    events = [json.loads(line) for line in process.stdout.splitlines()]
    require(events and events[-1] == {"reason": "build-finished", "success": True},
            "Actual composed Cargo build did not finish successfully")
    selected = selection_guard(events, package_ids, target, archives)
    outputs, artifacts = {}, {}
    for event in events:
        if (event.get("reason") != "compiler-artifact" or not event.get("executable")
                or event["manifest_path"] != str(AGENT / "Cargo.toml") or event["profile"]["test"] != tests):
            continue
        name = event["target"]["name"]
        binary = Path(event["executable"])
        source = AGENT / ("src/main.rs" if name == "trnm-worker-agent" else "tests/" + name + ".rs")
        require(name in SUITES and name not in outputs and event["target"]["src_path"] == str(source)
                and event["target"]["kind"] == (["bin"] if name == "trnm-worker-agent" else ["test"])
                and event["features"] == list(FEATURES) and binary.resolve(strict=True).is_relative_to(target),
                "Actual composed artifact target, features or source differ")
        outputs[name], artifacts[name] = binary, event
    require(set(outputs) == (set(SUITES) if tests else {"trnm-worker-agent"}),
            "Actual complete ordinary Worker artifact roster differs")
    save(commands.output / (label + "-artifacts.json"), artifacts)
    save(commands.output / (label + "-selection.json"), selected)
    return outputs, selected


def compare_clock_reference(observed, reference_modes):
    require(observed["status"] == "PASS" and observed["inputs_unchanged"]
            and observed["actual_crate_root_function"] == "now_ms"
            and len(observed["observations"]) == len(clock_observer.vectors()) == 52
            and [row["request"] for row in observed["observations"]] == clock_observer.vectors()
            and set(reference_modes) == {"default", "selfhost"},
            "Actual composed clock observation roster differs")
    for mode, original in reference_modes.items():
        require(original["status"] == "PASS" and original["inputs_unchanged"]
                and len(original["observations"]) == 52, "Formal original clock observations are incomplete")
        for old, new in zip(original["observations"], observed["observations"]):
            require(old["request"] == new["request"] and old["observation"] == new["observation"]
                    and old["clock_gettime_calls"] == new["clock_gettime_calls"] == 1,
                    "Composed clock differs from the formal actual " + mode + " observation")
    return {"status": "PASS", "actual_composed_cases": 52, "formal_reference_modes": ["default", "selfhost"],
            "exact_values_and_panic_payloads": True, "one_acquisition_each": True,
            "panic_location_equivalence_claimed": False}


def integrity_controls(binary, native_directory, clock_directory, selected, package_ids, target, archives):
    """Corrupt only in-memory evidence; no mutated binary or native object executes."""
    raw = Path(binary).read_bytes()
    state_object = (native_directory / "task_state.o").read_bytes()
    state = legacy.inspect_state(raw, state_object)
    pure = native.inspect_linked_text(raw, native_directory)
    clock = clock_native.inspect_linked_text(raw, clock_directory)
    header, _, _, _ = elf(raw)
    observations = {}

    def refuse(name, operation):
        try:
            operation()
        except ValueError as error:
            observations[name] = {"status": "PASS", "refusal": str(error)}
        else:
            raise ValueError("Composed verifier accepted altered evidence: " + name)

    numeric = [row for row in pure if row["symbol"] == "trnm_worker_adapter_retry_config_hia_v2"]
    require(len(numeric) == 1, "Complete numeric configuration object is absent")
    row = numeric[0]
    segment = legacy.executable_segment(raw, header, row["text_address"], row["code"]["bytes"])
    at = segment["file_offset"] + row["text_address"] - segment["address"]
    changed_numeric = bytearray(raw)
    changed_numeric[at + row["code"]["bytes"] - 1] ^= 1
    refuse("numeric-configuration-full-text",
           lambda: native.inspect_linked_text(changed_numeric, native_directory))
    mutated = bytearray(raw)
    mutated[state["text_file_offset"] + state["code"]["bytes"] - 1] ^= 1
    refuse("state-full-helper-text", lambda: legacy.inspect_state(mutated, state_object))
    changed_flags = bytearray(raw)
    struct.pack_into("<I", changed_flags,
        header[5] + state["load_segment"]["index"] * header[9] + 4, 7)
    refuse("state-writable-load", lambda: legacy.inspect_state(changed_flags, state_object))
    changed_offset = bytearray(raw)
    struct.pack_into("<Q", changed_offset, header[5] + state["load_segment"]["index"] * header[9] + 8,
                     state["load_segment"]["file_offset"] + 8)
    refuse("state-file-mapping", lambda: legacy.inspect_state(changed_offset, state_object))
    for row in clock["objects"]:
        corrupted = bytearray(raw)
        segment = row["load_segment"]
        at = segment["file_offset"] + row["text_address"] - segment["address"]
        corrupted[at + row["code"]["bytes"] - 1] ^= 1
        refuse(row["role"] + "-full-text",
               lambda corrupted=corrupted: clock_native.inspect_linked_text(corrupted, clock_directory))
    for edge in clock["calls"]:
        corrupted = bytearray(raw)
        segment = legacy.executable_segment(raw, header, edge["call_address"], 5)
        at = segment["file_offset"] + edge["call_address"] - segment["address"] + 1
        displacement = struct.unpack_from("<i", corrupted, at)[0]
        struct.pack_into("<i", corrupted, at, displacement + 1)
        refuse("clock-call-" + edge["symbol"],
               lambda corrupted=corrupted: clock_native.inspect_linked_text(corrupted, clock_directory))
    for package, cfg in (("trnm-worker-agent", "worker_task_state_hia"),
                         ("trnm-worker-task-state-boundary", "worker_clock_hia")):
        events = [json.loads(json.dumps(row["event"])) for row in selected.values()]
        for event in events:
            if event["package_id"] == package_ids[package]:
                event["cfgs"].remove(cfg)
        refuse("missing-" + cfg, lambda events=events: selection_guard(events, package_ids, target, archives))
    events = [json.loads(json.dumps(row["event"])) for row in selected.values()]
    for event in events:
        if event["package_id"] == package_ids["trnm-worker-task-state-boundary"]:
            event["linked_libs"] = [name for name in event["linked_libs"] if "worker_clock" not in name]
    refuse("missing-clock-archive", lambda: selection_guard(events, package_ids, target, archives))
    return observations


def qualify(output, target, temporary, reference_directory, report_sha, commit, reference_clock):
    require(Path.cwd().resolve() == ROOT == single.retained.ROOT,
            "Run from the actual published composition checkout")
    output, target, temporary = (Path(p).absolute() for p in (output, target, temporary))
    paths = (output, target, temporary)
    require(all(path.resolve() == path and not path.is_relative_to(ROOT) for path in paths)
            and len(set(paths)) == 3 and not output.exists() and not temporary.exists()
            and all(not a.is_relative_to(b) for a in paths for b in paths if a != b),
            "Use distinct new external evidence and short temporary paths")
    inherited = os.umask(0o077)
    output.mkdir(parents=True)
    temporary.mkdir(mode=0o700)
    target_existed = target.exists()
    target.mkdir(parents=True, exist_ok=True)
    commands = single.Commands(output / "commands")
    native_directory, clock_directory = output / "native", output / "clock-native"
    before = native_before = clock_before = None
    result = {"schema": SCHEMA, "status": "FAIL", "published_commit": commit,
              "selected_profiles": PROFILES, "features": list(FEATURES),
              "source_unchanged": False, "native_artifacts_unchanged": False, "clock_inputs_unchanged": False,
              "cargo_target_preexisting": target_existed, "temporary_directory": str(temporary),
              "inherited_umask": oct(inherited), "effective_umask": "0o077", "suites": {},
              "whole_worker_native": False, "production_activation": False, "package_retirement_accepted": False,
              "internal_concurrency_changed": False, "journal_deadline_changed": False}
    try:
        commands.run("project-preflight", ["bash", ROOT / "scripts/project-preflight.sh", "--dev"], timeout=60)
        native.pinned_toolchain()
        frozen_inputs()
        cargo, env, runtime = single.retained.fixed_toolchain(commands)
        single.retry_reference.active_functions((ROOT / single.retry_reference.WORKER_MAIN).read_bytes())
        single.truncate_reference.original_functions((ROOT / single.truncate_reference.MAIN).read_bytes())
        originals = {
            "complete_original_worker_main": single.main_reference.original_main_binding(ROOT),
            "complete_original_flush_submission": single.ack_reference.original_ack_binding(ROOT),
            "complete_original_proof_adapter": single.terminal_reference.original_terminal_binding(ROOT),
            "retained_numeric_configuration": single.numeric_reference.binding(ROOT),
            "complete_original_worker_journal": single.journal_binding(),
        }
        reference = baseline(reference_directory, report_sha, commit, reference_clock)
        require(originals == reference["original_bindings"], "Original-source binding differs from formal reference")
        result.update(originals)
        result["baseline_report"] = reference["source_report"]
        result["checkout_before"] = legacy.checkout_guard(commands, "before", commit)
        before = sources(reference)
        save(output / "source-before.json", before)
        env = {key: value for key, value in env.items()
               if not (key.startswith("TRNM_") and key.endswith("_PROFILE"))}
        env.update(PROFILES)
        env.update(CARGO_TARGET_DIR=str(target), CARGO_NET_OFFLINE="true", RUSTDOC=str(cargo.parent / "rustdoc"),
                   PATH=str(cargo.parent) + ":/usr/bin:/bin", TMPDIR=str(temporary),
                   LC_ALL="C.UTF-8", LANG="C.UTF-8", LANGUAGE="C")
        runtime.update(TMPDIR=str(temporary), LC_ALL="C.UTF-8", LANG="C.UTF-8", LANGUAGE="C")
        require({key: value for key, value in env.items() if key.startswith("TRNM_") and key.endswith("_PROFILE")}
                == PROFILES, "Composition inherited an unrelated profile")
        save(output / "build-environment.json", {key: env[key] for key in (
            "PATH", "CARGO_HOME", "CARGO_NET_OFFLINE", "CARGO_BUILD_JOBS", "CARGO_INCREMENTAL",
            "CARGO_PROFILE_DEV_DEBUG", "CARGO_TARGET_DIR", "RUSTC", "RUSTDOC", "LD_LIBRARY_PATH", "TMPDIR",
            *PROFILES) if key in env})
        result["published_archives"] = legacy.materialize_archives(commands, native_directory, env, reference)
        result["published_clock_archive"] = materialize_clock(commands, clock_directory, env, reference)
        native_before, clock_before = legacy.native_inputs(native_directory), single.clock_inputs(clock_directory)
        save(output / "native-before.json", native_before)
        save(output / "clock-before.json", clock_before)
        archives = archive_roster(native_directory, clock_directory)
        args = [cargo, "metadata", "--locked", "--offline", "--format-version=1", "--manifest-path",
                WORKSPACE / "Cargo.toml", "--features", ",".join("trnm-worker-agent/" + name for name in FEATURES)]
        single.retained.rust_tools.check_cargo_context(WORKSPACE, env)
        metadata = json.loads(commands.run("composition-locked-metadata", args, env=env,
                                           cwd=WORKSPACE, timeout=60).stdout)
        single.retained.rust_tools.check_cargo_context(WORKSPACE, env)
        require(metadata["workspace_root"] == str(WORKSPACE) and metadata.get("resolve"),
                "Actual composition metadata describes another workspace")
        result["locked_workspace_members"] = len(metadata["workspace_members"])
        result["local_dependency_roster"] = single.local_dependency_roster(metadata)
        package_ids = {row["name"]: row["id"] for row in metadata["packages"]
                       if row["source"] is None and row["name"] in single.PACKAGES}
        workers, _ = build_artifacts(commands, cargo, target, env, package_ids, archives)
        worker = workers["trnm-worker-agent"]
        result["worker_dev"] = inspect_image(worker, native_directory, clock_directory)
        artifacts = output / "artifacts"
        artifacts.mkdir()
        shutil.copyfile(worker, artifacts / "worker-dev")
        tests, selected = build_artifacts(commands, cargo, target, env, package_ids, archives, tests=True)
        result["worker_test_profile"] = inspect_image(worker, native_directory, clock_directory)
        shutil.copyfile(worker, artifacts / "worker-test-profile")
        worker_before = single.file_identity(worker)
        result["integrity_controls"] = integrity_controls(
            worker, native_directory, clock_directory, selected, package_ids, target, archives)
        for name in SUITES:
            binary = tests[name]
            binary_before = single.file_identity(binary)
            shutil.copyfile(binary, artifacts / name)
            inspection = (inspect_image(binary, native_directory, clock_directory) if name == "trnm-worker-agent"
                          else {"artifact": binary_before, "role": "ordinary integration harness"})
            roster = single.retained.test_roster(commands, "composition-" + name, binary, runtime)
            require(roster == reference["suites"][name],
                    "Composition changed the exact complete published test roster: " + name)
            process = commands.run("composition-" + name + "-full-suite",
                [binary, "--test-threads=1", "--format=pretty", "--show-output"],
                env=runtime, cwd=AGENT, timeout=240, succeeds=False, keep_timeout=True)
            observation = single.retained.suite_observation(process.stdout, roster,
                process.returncode, commands.records[-1]["timed_out"])
            require(single.file_identity(binary) == binary_before and single.file_identity(worker) == worker_before,
                    "Actual Worker or complete test executable changed during execution")
            result["suites"][name] = {"roster": roster, "exact_baseline_roster": True,
                                      "inspection": inspection, "execution": observation, "filtered": False}
            save(output / "result.json", result)
        cli = commands.run("composition-actual-task-state-cli",
            [sys.executable, "-B", "-m", "hia.platform.worker_decisions.qualify_clock_composition_v2",
             "--run-cli", worker, "--cli-output", temporary / "state-cli"],
            env=runtime, timeout=180, succeeds=False, keep_timeout=True)
        result["task_state_cli"] = ({"status": "FAIL", "exit_code": cli.returncode}
                                   if cli.returncode else json.loads(cli.stdout))
        require(single.file_identity(worker) == worker_before, "Actual Worker changed during normal CLI cases")
        fixture = clock_observer.prepare(commands, output / "clock-fixture")
        actual_clock = clock_observer.observe(commands, output / "clock-observations",
            tests["trnm-worker-agent"], runtime, "composition", fixture)
        result["clock_observations"] = actual_clock
        result["clock_reference_comparison"] = compare_clock_reference(actual_clock, reference["clock_modes"])
        clippy = [cargo, "clippy", "--locked", "--offline", "--manifest-path", WORKSPACE / "Cargo.toml",
                  "-p", "trnm-worker-agent", "--target-dir", target, "--all-targets",
                  "--features", ",".join(FEATURES), "--", "-D", "warnings"]
        result["strict_clippy"] = single.command_gate(commands, "composition-strict-clippy", clippy, env, 600)
        result["fmt"] = single.command_gate(commands, "workspace-rustfmt",
            [cargo, "fmt", "--manifest-path", WORKSPACE / "Cargo.toml", "--all", "--", "--check"], env, 60)
        require(result["strict_clippy"]["status"] == result["fmt"]["status"] == "PASS"
                and all(row["execution"]["status"] == "PASS" for row in result["suites"].values())
                and result["task_state_cli"]["status"] == "PASS"
                and result["clock_reference_comparison"]["status"] == "PASS",
                "A complete original suite, actual CLI, clock comparison or strict gate failed")
        require(all(row["exit_code"] == 0 and not row["timed_out"] for row in commands.records),
                "Composition contains an unsuccessful actual command")
        result.update(status="PASS", complete_three_suites_executed=True,
                      exact_baseline_test_count=sum(map(len, reference["suites"].values())),
                      native_fallback_used=False, locked_cargo_commands=True,
                      complete_native_objects=11, actual_task_state_cli_processes=25,
                      actual_clock_observations=52, runtime_failure_relabelled_as_pass=False)
        result["journal_directory_sync_tests"] = sorted(single.JOURNAL_TESTS)
    except Exception as error:
        result.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        if before is not None:
            try:
                after = sources(reference)
                save(output / "source-after.json", after)
                result["source_unchanged"] = before == after
                result["checkout_after"] = legacy.checkout_guard(commands, "after", commit)
                require(before == after, "A composition source or formal reference changed")
                if native_before is not None:
                    native_after, clock_after = legacy.native_inputs(native_directory), single.clock_inputs(clock_directory)
                    save(output / "native-after.json", native_after)
                    save(output / "clock-after.json", clock_after)
                    result["native_artifacts_unchanged"] = native_before == native_after
                    result["clock_inputs_unchanged"] = clock_before == clock_after
                    require(native_before == native_after and clock_before == clock_after,
                            "A published native input changed during composition")
            except Exception as error:
                result.update(status="FAIL", source_failure=repr(error))
        result["commands"] = commands.records
        save(output / "result.json", result)
        os.umask(inherited)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--target-dir", type=Path)
    parser.add_argument("--temporary-dir", type=Path)
    parser.add_argument("--reference-qualification", type=Path)
    parser.add_argument("--reference-report-sha256")
    parser.add_argument("--reference-commit")
    parser.add_argument("--reference-clock-native", type=Path)
    parser.add_argument("--run-cli", type=Path)
    parser.add_argument("--cli-output", type=Path)
    args = parser.parse_args()
    if args.run_cli:
        require(args.cli_output is not None, "Actual CLI evidence path is required")
        frozen_inputs()
        print(json.dumps(legacy.execute_cli(args.run_cli, args.cli_output), sort_keys=True))
    else:
        require(all((args.output, args.target_dir, args.temporary_dir, args.reference_qualification,
                     args.reference_report_sha256, args.reference_commit, args.reference_clock_native)),
                "Actual reference identities, native clock receipt and private output paths are required")
        report = qualify(args.output, args.target_dir, args.temporary_dir, args.reference_qualification,
                         args.reference_report_sha256, args.reference_commit, args.reference_clock_native)
        print(json.dumps({name: report[name] for name in ("schema", "status", "source_unchanged")}, sort_keys=True))
        raise SystemExit(0 if report["status"] == "PASS" else 1)
