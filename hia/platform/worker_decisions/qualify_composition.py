"""Qualify the published five Worker decisions together with native task state.

This independently drives the ordinary Cargo package with both explicit features.
It does not change the existing single-profile qualifier, native publications,
Rust sources, test roster, journal deadlines, or internal concurrency settings.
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

from hia.platform.worker_journal_write.contract import elf
from hia.tests import check_worker_task_state_normal_cli as state_cli
from . import qualify as single
from . import static_build as native

ROOT, WORKSPACE, AGENT = single.ROOT, single.WORKSPACE, single.AGENT
require, identity, save = native.require, native.identity, native.save
SCHEMA = "trnm.worker-decisions-state-composition.v1"
BASE = "67345bda1c653d9d706f137b56837b9d2df19cca"
FEATURES = ("worker-decisions-candidate", "worker-task-state-candidate")
PROFILES = {"TRNM_WORKER_DECISIONS_PROFILE": "selfhost",
            "TRNM_WORKER_TASK_STATE_PROFILE": "selfhost"}
ROSTER = Path(__file__).with_name("composition_five_entry_roster.json")
ROSTER_IDENTITY = {"bytes": 42401,
                   "sha256": "42cc137f50a7bbee43613394ce1c95ceb38752dcb6a8ff8147f924c40009ceae"}
STATE_SOURCE = ROOT / "hia/src/worker_agent/task_state_advance.hepta"
STATE_SOURCE_SHA = "c2d98be27ead133f92716cbab7ecb4cc00626e2cc4b3143e5d4423500b38fbd9"
STATE_SYMBOL = "trnm_worker_task_state_hia_v1"
STATE_ARCHIVE = "libtrnm_worker_task_state_hia.a"
STATE_ARCHIVE_IDENTITY = {"bytes": 5006,
                          "sha256": "35032eac69ec1de97556e53bbbfd2821f3cd7e8581308b91eba9d3eb91b15786"}
STATE_OBJECT_IDENTITY = {"bytes": 4840,
                         "sha256": "e9f711abf2585175039f4f90fed593e591adbb8ffcc4889e725899d3317211da"}
STATE_TEXT_SHA = "a36a57ea6f09a9bcec4dd5e25d4e41045f3b5b9ab55e547d0fca6cf14ab38578"
ARCHIVES = ("libtrnm_worker_decisions_hia.a", STATE_ARCHIVE)
SUITES = single.SUITES


def baseline_rosters(reference=None, report_sha=None, commit=None):
    if reference is not None:
        require(report_sha is not None and re.fullmatch(r"[0-9a-f]{64}", report_sha)
                and commit is not None and re.fullmatch(r"[0-9a-f]{40}", commit),
                "A later baseline requires its exact report SHA256 and published Git commit")
        reference = Path(reference).absolute()
        paths = {name: reference / name for name in (
            "result.json", "source-before.json", "source-after.json", "native-before.json", "native-after.json")}
        identities = {name: single.file_identity(path, source=True) for name, path in paths.items()}
        require(identities["result.json"]["sha256"] == report_sha,
                "Actual baseline qualification report identity differs")
        report = json.loads(paths["result.json"].read_bytes())
        require(report["schema"] == single.SCHEMA and report["status"] == "PASS"
                and report["source_unchanged"] and report["native_artifacts_unchanged"]
                and report["all_six_full_suites_executed"] and report["locked_cargo_commands"]
                and report["commands"] and all(row["exit_code"] == 0 and not row["timed_out"]
                                                for row in report["commands"]),
                "Later baseline is not a complete actual ordinary Worker qualification")
        selected = report["modes"]["selfhost"]
        require(selected["status"] == "PASS" and selected["selected_profiles"] == {
            "TRNM_WORKER_DECISIONS_PROFILE": "selfhost"}, "Baseline selected profile differs")
        before = json.loads(paths["source-before.json"].read_bytes())
        require(before == json.loads(paths["source-after.json"].read_bytes())
                and all(before.get(name) == info for name, info in native.source_map().items()),
                "Baseline source closure differs from the actual native consumer")
        old_native = json.loads(paths["native-before.json"].read_bytes())
        require(old_native == json.loads(paths["native-after.json"].read_bytes())
                and all(old_native.get(name) == single.file_identity(native.BOUNDARY / "native" / name)
                        for name in native.PUBLICATION),
                "Baseline native publication differs from the actual native consumer")
        require(set(selected["suites"]) == set(SUITES), "Actual baseline suite roster differs")
        fifth = baseline_rosters()
        suites = {}
        for name, row in selected["suites"].items():
            require(row["roster"] and row["roster"] == sorted(set(row["roster"]))
                    and row["execution"]["status"] == "PASS"
                    and row["execution"]["complete_roster_executed"] and row["filtered"] is False
                    and row["execution"]["passed"] == len(row["roster"])
                    and row["execution"]["failed"] == 0 and row["execution"]["exit_code"] == 0
                    and not row["execution"]["timed_out"],
                    "Actual baseline did not execute its complete test roster: " + name)
            require(set(fifth["suites"][name]) <= set(row["roster"]),
                    "Later baseline removed a published fifth test: " + name)
            suites[name] = row["roster"]
        return {"base_commit": commit, "source_report": identities["result.json"],
                "suites": suites, "reference_files": paths, "reference_identities": identities,
                "native_objects": selected["worker_dev"]["objects"], "later_published_baseline": True}
    require(report_sha is None and commit is None,
            "Baseline report identity and commit require a qualification directory")
    require(single.file_identity(ROSTER, source=True) == ROSTER_IDENTITY,
            "Published fifth qualification roster identity differs")
    report = json.loads(ROSTER.read_bytes())
    require(report["schema"] == "trnm.worker-decisions-state-composition-roster.v1"
            and report["base_commit"] == BASE
            and report["baseline_features"] == [FEATURES[0]]
            and report["baseline_profiles"] == {"TRNM_WORKER_DECISIONS_PROFILE": "selfhost"}
            and report["source_report"] == {
                "bytes": 138382,
                "sha256": "c136cd738a8e23460549c67d8335f9715b1385064c05ec64e6af8b114c150190"},
            "Composition reference is not the actual fifth PASS report")
    require(set(report["suites"]) == set(SUITES), "Reference suite roster differs")
    for name, count in zip(SUITES, (402, 5, 5)):
        names = report["suites"][name]
        require(len(names) == count and names == sorted(set(names)),
                "Reference test roster is incomplete or duplicated: " + name)
    return report


def checkout_guard(commands, label, expected_base=BASE):
    head = commands.run(label + "-head", ["git", "rev-parse", "HEAD"], timeout=30).stdout
    require(head.decode().strip() == expected_base, "Use the exact published baseline checkout")
    changes = commands.run(label + "-tracked-diff",
                           ["git", "diff", "--name-only", expected_base, "--"], timeout=30).stdout
    require(changes == b"", "Published tracked sources were changed in the composition checkout")
    return {"head": expected_base, "tracked_source_changes": []}


def sources(baseline=None):
    result = single.sources()
    for path in (Path(__file__), ROSTER, STATE_SOURCE):
        result[path.relative_to(ROOT).as_posix()] = single.file_identity(path, source=True)
    if baseline:
        for name, path in baseline.get("reference_files", {}).items():
            result["@baseline/" + name] = single.file_identity(path, source=True)
    return dict(sorted(result.items()))


def materialize_archives(commands, directory, env, baseline=None):
    """Extract the published bytes without rebuilding or replacing any object."""
    directory.mkdir()
    manifest = json.loads((native.BOUNDARY / "native" / native.PUBLICATION[0]).read_bytes())
    require(len(native.ENTRIES) == len(manifest["objects"]), "Native roster extent differs")
    if baseline and baseline.get("later_published_baseline"):
        require([(row["symbol"], row["code"]) for row in manifest["objects"]]
                == [(row["symbol"], row["code"]) for row in baseline["native_objects"]],
                "Native roster differs from the actual later baseline executable")
    else:
        require(len(native.ENTRIES) == 5, "The default reference covers exactly the published fifth roster")
    historical = commands.run("published-fifth-native-manifest",
        ["git", "--no-replace-objects", "show", BASE + ":" +
         (native.BOUNDARY / "native" / native.PUBLICATION[0]).relative_to(ROOT).as_posix()],
        env=env, timeout=30).stdout
    require(identity(historical) == {"bytes": 8688,
        "sha256": "e744f8dfe70da44bdcb605d985c355e63923e2b68cfea9bdd4c734daa5394791"},
        "Historical fifth native manifest differs")
    require(manifest["objects"][:5] == json.loads(historical)["objects"],
            "The original five native objects were changed by composition")
    require([(row["role"], row["source"], row["symbol"]) for row in manifest["objects"]]
            == list(native.ENTRIES), "Published native object roster differs")
    for name in native.PUBLICATION:
        shutil.copyfile(native.BOUNDARY / "native" / name, directory / name)
    entries = [(ARCHIVES[0], native.PUBLICATION[2], manifest["archive"],
                [(row["object_name"], row["object"]) for row in manifest["objects"]]),
               (STATE_ARCHIVE, "selfhost.hex", STATE_ARCHIVE_IDENTITY,
                [("task_state.o", STATE_OBJECT_IDENTITY)])]
    observations = {}
    for index, (archive_name, encoded_name, expected, objects) in enumerate(entries):
        encoded = native.BOUNDARY / "native" / encoded_name
        single.file_identity(encoded, source=True)
        content = bytes.fromhex(encoded.read_text("ascii"))
        require(identity(content) == expected, "Published archive identity differs: " + archive_name)
        archive = directory / archive_name
        archive.write_bytes(content)
        names = commands.run(f"archive-{index}-members", ["ar", "t", archive], env=env,
                             timeout=30).stdout.decode("ascii").splitlines()
        require(names == [name for name, _ in objects] and len(names) == len(set(names)),
                "Native archive member roster differs")
        for number, (name, expected_object) in enumerate(objects):
            require(Path(name).name == name and name.endswith(".o"), "Unsafe native member name")
            raw = commands.run(f"archive-{index}-object-{number}", ["ar", "p", archive, name],
                               env=env, timeout=30).stdout
            require(identity(raw) == expected_object, "Published native member bytes differ: " + name)
            (directory / name).write_bytes(raw)
        observations[archive_name] = {"archive": expected, "members": names,
                                      "recompiled": False, "publication_replaced": False}
    single.native_inputs(directory)
    require(single.file_identity(STATE_SOURCE, source=True)["sha256"] == STATE_SOURCE_SHA,
            "Native task-state source identity differs")
    return observations


def native_inputs(directory):
    result = single.native_inputs(directory)
    for name, expected in ((STATE_ARCHIVE, STATE_ARCHIVE_IDENTITY),
                           ("task_state.o", STATE_OBJECT_IDENTITY)):
        result[name] = single.file_identity(directory / name)
        require(result[name] == expected, "Native task-state artifact changed: " + name)
    return result


def executable_segment(raw, header, start, extent):
    phoff, phentsize, phnum = header[5], header[9], header[10]
    require(phentsize == 56 and phnum > 0 and phoff + phnum * phentsize <= len(raw),
            "Composition ELF program headers are incomplete")
    segments = [(index, struct.unpack_from("<IIQQQQQQ", raw, phoff + index * phentsize))
                for index in range(phnum)]
    covering = [(index, row) for index, row in segments if row[0] == 1
                and row[3] <= start and start + extent <= row[3] + row[5]]
    require(len(covering) == 1 and covering[0][1][1] == 5,
            "Native task-state text is not in one read-only executable load segment")
    index, row = covering[0]
    require(row[2] + row[5] <= len(raw) and row[5] <= row[6],
            "Native task-state load segment is outside the ELF")
    return {"index": index, "address": row[3], "file_offset": row[2],
            "file_bytes": row[5], "memory_bytes": row[6], "flags": "R-X"}


def inspect_state(raw, obj):
    """Independently bind all task-state helper text, its entry, and its load segment."""
    require(identity(obj) == STATE_OBJECT_IDENTITY, "Native task-state object bytes differ")
    oh, sections, symbols, _ = elf(obj)
    require(oh[1] == 1, "Native task-state object is not relocatable")
    table = symbols(".symtab")
    require(not any(row["name"] and not row["section"] for row in table)
            and not any(row["bytes"] for row in sections.values() if row["type"] in (4, 9)),
            "Native task-state object has an import or relocation")
    exports = [row for row in table if row["section"] and row["info"] >> 4 == 1]
    require(len(exports) == 1 and exports[0]["name"] == STATE_SYMBOL,
            "Native task-state object public entry differs")
    text = sections[".text"]
    require(text["flags"] == 6 and exports[0]["section"] == text["index"]
            and identity(text["data"])["sha256"] == STATE_TEXT_SHA,
            "Native task-state complete object text differs")
    header, linked_sections, linked_symbols, _ = elf(raw)
    require(header[1] in (2, 3), "Ordinary Worker is not an executable ELF")
    matches = [row for row in linked_symbols(".symtab")
               if row["name"] == STATE_SYMBOL and row["section"]]
    require(len(matches) == 1, "Native task-state entry is absent or duplicated")
    entry = matches[0]
    targets = [row for row in linked_sections.values() if row["index"] == entry["section"]]
    require(len(targets) == 1 and targets[0]["flags"] == 6,
            "Native task-state entry is outside read-only executable text")
    target = targets[0]
    address = entry["value"] - exports[0]["value"]
    offset = address - target["address"]
    require(offset >= 0 and offset + text["bytes"] <= target["bytes"]
            and target["data"][offset:offset + text["bytes"]] == text["data"],
            "Ordinary Worker changed the complete native task-state text")
    if ".dynsym" in linked_sections:
        require(not any(row["name"] == STATE_SYMBOL for row in linked_symbols(".dynsym")),
                "Native task-state entry is dynamically exported")
    segment = executable_segment(raw, header, address, text["bytes"])
    require(segment["file_offset"] + address - segment["address"] == target["offset"] + offset,
            "Native task-state executable segment does not map its verified section bytes")
    return {"symbol": STATE_SYMBOL, "code": identity(text["data"]),
            "text_address": address, "text_file_offset": target["offset"] + offset,
            "complete_native_object": True, "load_segment": segment}


def inspect_image(binary, directory):
    result = single.inspect_image(binary, directory, True)
    raw = Path(binary).read_bytes()
    state = inspect_state(raw, (directory / "task_state.o").read_bytes())
    objects = [*result["objects"], state]
    for row in objects:
        segment = row["load_segment"]
        offset = segment["file_offset"] + row["text_address"] - segment["address"]
        require(identity(raw[offset:offset + row["code"]["bytes"]]) == row["code"],
                "Executable load bytes differ from the complete verified native owner")
    ranges = sorted((row["text_address"], row["text_address"] + row["code"]["bytes"])
                    for row in objects)
    require(all(left[1] <= right[0] for left, right in zip(ranges, ranges[1:])),
            "Different native owners have overlapping complete text")
    result.update(objects=objects, exact_decisions=len(native.ENTRIES), exact_task_state=1,
                  complete_text_compared=True)
    return result


def selection_guard(events, package_ids, target, native_directory):
    expected_cfg = {
        "trnm-worker-agent": {"worker_decisions_hia", "worker_task_state_hia", "worker_log_consumer_tests"},
        "trnm-worker-task-state-boundary": {"worker_decisions_hia", "worker_task_state_hia"},
    }
    observed = {}
    for package, cfgs in expected_cfg.items():
        rows = [row for row in events if row.get("reason") == "build-script-executed"
                and row["package_id"] == package_ids[package]]
        require(len(rows) == 1 and len(rows[0]["cfgs"]) == len(cfgs)
                and set(rows[0]["cfgs"]) == cfgs,
                "Actual Cargo build did not select both native owners: " + package)
        row = rows[0]
        out = Path(row["out_dir"])
        require(out.resolve(strict=True) == out and out.is_relative_to(target),
                "Build-script output escaped the private Cargo target")
        if package == "trnm-worker-task-state-boundary":
            require(sorted(row["linked_libs"]) == ["static=trnm_worker_decisions_hia",
                                                    "static=trnm_worker_task_state_hia"]
                    and row["linked_paths"]
                    and all(path == "native=" + str(out) for path in row["linked_paths"]),
                    "Actual Cargo boundary did not link exactly both static archives")
            archives = {name: single.file_identity(out / name) for name in ARCHIVES}
            require(all(info == single.file_identity(native_directory / name)
                        for name, info in archives.items()),
                    "Actual Cargo staged archive differs from the frozen publication")
            observed[package] = {"event": row, "staged_archives": archives}
        else:
            require(not row["linked_libs"] and not row["linked_paths"],
                    "Ordinary Worker build selected an unrelated native owner")
            observed[package] = {"event": row}
    return observed


def build_artifacts(commands, cargo, target, env, package_ids, directory, *, tests=False):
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
            "Composition Cargo build did not finish successfully")
    selection = selection_guard(events, package_ids, target, directory)
    outputs, observations = {}, {}
    for event in events:
        if (event.get("reason") != "compiler-artifact" or not event.get("executable")
                or event["manifest_path"] != str(AGENT / "Cargo.toml")
                or event["profile"]["test"] != tests):
            continue
        name = event["target"]["name"]
        binary = Path(event["executable"])
        source = AGENT / ("src/main.rs" if name == "trnm-worker-agent" else "tests/" + name + ".rs")
        require(name in SUITES and name not in outputs and event["target"]["src_path"] == str(source)
                and event["target"]["kind"] == (["bin"] if name == "trnm-worker-agent" else ["test"])
                and event["features"] == list(FEATURES)
                and binary.resolve(strict=True).is_relative_to(target),
                "Unexpected ordinary Worker artifact or incomplete combined feature selection")
        outputs[name], observations[name] = binary, event
    require(set(outputs) == (set(SUITES) if tests else {"trnm-worker-agent"}),
            "Complete ordinary Worker executable/test roster differs")
    save(commands.output / (label + "-artifacts.json"), observations)
    save(commands.output / (label + "-selection.json"), selection)
    return outputs, selection


def integrity_controls(binary, directory, selection, package_ids, target):
    """Reject altered evidence in memory; no changed native image is executed."""
    raw = Path(binary).read_bytes()
    obj = (directory / "task_state.o").read_bytes()
    state = inspect_state(raw, obj)
    controls = {}

    def refuses(name, operation):
        try:
            operation()
        except ValueError as error:
            controls[name] = {"status": "PASS", "refusal": str(error)}
        else:
            raise ValueError("Composition verifier accepted altered evidence: " + name)

    changed = bytearray(raw)
    changed[state["text_file_offset"] + state["code"]["bytes"] - 1] ^= 1
    refuses("complete-state-helper-text", lambda: inspect_state(changed, obj))
    header, _, _, _ = elf(raw)
    changed_flags = bytearray(raw)
    struct.pack_into("<I", changed_flags,
                     header[5] + state["load_segment"]["index"] * header[9] + 4, 7)
    refuses("state-writable-executable-segment", lambda: inspect_state(changed_flags, obj))
    changed_offset = bytearray(raw)
    struct.pack_into("<Q", changed_offset,
                     header[5] + state["load_segment"]["index"] * header[9] + 8,
                     state["load_segment"]["file_offset"] + 8)
    refuses("state-executable-file-mapping", lambda: inspect_state(changed_offset, obj))
    events = [json.loads(json.dumps(row["event"])) for row in selection.values()]
    for event in events:
        if event["package_id"] == package_ids["trnm-worker-agent"]:
            event["cfgs"].remove("worker_task_state_hia")
    refuses("missing-selected-state-cfg",
            lambda: selection_guard(events, package_ids, target, directory))
    return controls


def execute_cli(binary, directory):
    """Execute unchanged normal-CLI cases against the actual combined executable."""
    runtime = {key: value for key, value in os.environ.items() if not key.startswith("TRNM_")}
    runtime["PATH"] = ""
    before = single.file_identity(binary)
    rows = state_cli.cases(binary, directory, runtime)
    require(single.file_identity(binary) == before, "Actual Worker changed during CLI cases")
    transcript = identity(json.dumps(rows).encode())
    require(transcript["sha256"] == state_cli.FROZEN_TRANSCRIPT_SHA,
            "Combined native Worker differs from the frozen original task-state transcript")
    return {"status": "PASS", "actual_worker": before, "processes": 25,
            "transcript": rows, "transcript_identity": transcript,
            "unchanged_cli_cases": True, "internal_parallel_workers": 8,
            "journal_deadline_changed": False, "no_source_splice": True}


def qualify(output, target, temporary, *, build_only=False, reference=None, report_sha=None, commit=None):
    require(Path.cwd().resolve() == ROOT == single.retained.ROOT,
            "Run from the actual composition checkout")
    output, target, temporary = (Path(value).absolute() for value in (output, target, temporary))
    paths = (output, target, temporary)
    require(all(path.resolve() == path and not path.is_relative_to(ROOT) for path in paths)
            and len(set(paths)) == 3 and not output.exists() and not temporary.exists()
            and all(not a.is_relative_to(b) for a in paths for b in paths if a != b),
            "Use distinct new external evidence and short temporary paths")
    inherited_mask = os.umask(0o077)
    output.mkdir(parents=True)
    temporary.mkdir(mode=0o700)
    target_existed = target.exists()
    target.mkdir(parents=True, exist_ok=True)
    commands = single.Commands(output / "commands")
    directory = output / "native"
    before = native_before = None
    result = {"schema": SCHEMA, "status": "FAIL", "base_commit": BASE,
              "selected_profiles": PROFILES, "features": list(FEATURES),
              "source_unchanged": False, "native_artifacts_unchanged": False,
              "cargo_target_preexisting": target_existed,
              "inherited_umask": oct(inherited_mask), "effective_umask": "0o077",
              "temporary_directory": str(temporary), "build_only": build_only,
              "whole_worker_native": False, "production_activation": False,
              "package_retirement_accepted": False, "suites": {}}
    try:
        commands.run("project-preflight", ["bash", ROOT / "scripts/project-preflight.sh", "--dev"], timeout=60)
        native.pinned_toolchain()
        baseline = baseline_rosters(reference, report_sha, commit)
        result["base_commit"] = baseline["base_commit"]
        result["baseline_report"] = baseline["source_report"]
        result["later_published_baseline"] = baseline.get("later_published_baseline", False)
        result["checkout_before"] = checkout_guard(commands, "before", baseline["base_commit"])
        cargo, env, runtime = single.retained.fixed_toolchain(commands)
        single.retry_reference.active_functions((ROOT / single.retry_reference.WORKER_MAIN).read_bytes())
        single.truncate_reference.original_functions((ROOT / single.truncate_reference.MAIN).read_bytes())
        result["complete_original_worker_main"] = single.main_reference.original_main_binding(ROOT)
        # Complete all lazy source-recovery initialization before the first snapshot.
        before = sources(baseline)
        save(output / "source-before.json", before)
        env = {key: value for key, value in env.items()
               if not (key.startswith("TRNM_") and key.endswith("_PROFILE"))}
        env.update(PROFILES)
        env.update(CARGO_TARGET_DIR=str(target), CARGO_NET_OFFLINE="true",
                   RUSTDOC=str(cargo.parent / "rustdoc"), PATH=str(cargo.parent) + ":/usr/bin:/bin",
                   TMPDIR=str(temporary), LC_ALL="C.UTF-8", LANG="C.UTF-8", LANGUAGE="C")
        runtime.update(TMPDIR=str(temporary), LC_ALL="C.UTF-8", LANG="C.UTF-8", LANGUAGE="C")
        require({key: value for key, value in env.items()
                 if key.startswith("TRNM_") and key.endswith("_PROFILE")} == PROFILES,
                "Composition selected an unrelated native profile")
        save(output / "build-environment.json", {key: env[key] for key in (
            "PATH", "CARGO_HOME", "CARGO_NET_OFFLINE", "CARGO_BUILD_JOBS", "CARGO_INCREMENTAL",
            "CARGO_TARGET_DIR", "RUSTC", "RUSTDOC", "LD_LIBRARY_PATH", "TMPDIR", *PROFILES) if key in env})
        result["published_archives"] = materialize_archives(commands, directory, env, baseline)
        native_before = native_inputs(directory)
        save(output / "native-before.json", native_before)
        args = [cargo, "metadata", "--locked", "--offline", "--format-version=1", "--manifest-path",
                WORKSPACE / "Cargo.toml", "--features", ",".join("trnm-worker-agent/" + name for name in FEATURES)]
        single.retained.rust_tools.check_cargo_context(WORKSPACE, env)
        metadata = json.loads(commands.run("composition-locked-metadata", args, env=env,
                                           cwd=WORKSPACE, timeout=60).stdout)
        require(metadata["workspace_root"] == str(WORKSPACE) and metadata.get("resolve"),
                "Composition metadata does not describe the actual workspace")
        result["locked_workspace_members"] = len(metadata["workspace_members"])
        result["local_dependency_roster"] = single.local_dependency_roster(metadata)
        package_ids = {row["name"]: row["id"] for row in metadata["packages"]
                       if row["source"] is None and row["name"] in single.PACKAGES}
        worker_outputs, _ = build_artifacts(commands, cargo, target, env, package_ids, directory)
        worker = worker_outputs["trnm-worker-agent"]
        result["worker_dev"] = inspect_image(worker, directory)
        artifacts = output / "artifacts"
        artifacts.mkdir()
        shutil.copyfile(worker, artifacts / "worker-dev")
        tests, selected = build_artifacts(commands, cargo, target, env, package_ids, directory, tests=True)
        result["worker_test_profile"] = inspect_image(worker, directory)
        shutil.copyfile(worker, artifacts / "worker-test-profile")
        worker_before = single.file_identity(worker)
        result["integrity_controls"] = integrity_controls(worker, directory, selected, package_ids, target)
        for name in SUITES:
            binary = tests[name]
            binary_before = single.file_identity(binary)
            shutil.copyfile(binary, artifacts / name)
            inspection = (inspect_image(binary, directory) if name == "trnm-worker-agent"
                          else {"artifact": binary_before, "role": "ordinary integration harness"})
            roster = single.retained.test_roster(commands, "composition-" + name, binary, runtime)
            require(roster == baseline["suites"][name],
                    "Composition changed the complete published baseline test roster: " + name)
            row = {"roster": roster, "exact_baseline_roster": True,
                   "inspection": inspection, "filtered": False}
            if not build_only:
                process = commands.run("composition-" + name + "-full-suite",
                    [binary, "--test-threads=1", "--format=pretty", "--show-output"], env=runtime,
                    cwd=AGENT, timeout=240, succeeds=False, keep_timeout=True)
                row["execution"] = single.retained.suite_observation(process.stdout, roster,
                    process.returncode, commands.records[-1]["timed_out"])
                require(single.file_identity(binary) == binary_before
                        and single.file_identity(worker) == worker_before,
                        "Actual Worker or test executable changed during its full suite")
            result["suites"][name] = row
            save(output / "result.json", result)
        if not build_only:
            cli = commands.run("composition-actual-task-state-cli",
                [sys.executable, "-B", "-m", "hia.platform.worker_decisions.qualify_composition",
                 "--run-cli", worker, "--cli-output", temporary / "state-cli"],
                env=runtime, timeout=180, succeeds=False, keep_timeout=True)
            result["task_state_cli"] = ({"status": "FAIL", "exit_code": cli.returncode}
                if cli.returncode else json.loads(cli.stdout))
            require(single.file_identity(worker) == worker_before,
                    "Actual Worker changed during task-state CLI replay")
        clippy = [cargo, "clippy", "--locked", "--offline", "--manifest-path", WORKSPACE / "Cargo.toml",
                  "-p", "trnm-worker-agent", "--target-dir", target, "--all-targets",
                  "--features", ",".join(FEATURES), "--", "-D", "warnings"]
        result["strict_clippy"] = single.command_gate(commands, "composition-strict-clippy", clippy, env, 600)
        result["fmt"] = single.command_gate(commands, "workspace-rustfmt",
            [cargo, "fmt", "--manifest-path", WORKSPACE / "Cargo.toml", "--all", "--", "--check"], env, 60)
        require(result["strict_clippy"]["status"] == result["fmt"]["status"] == "PASS",
                "A strict composition gate failed; its actual failure is retained")
        if not build_only:
            require(all(row["execution"]["status"] == "PASS" for row in result["suites"].values())
                    and result["task_state_cli"]["status"] == "PASS",
                    "A complete ordinary Worker suite or task-state CLI replay failed")
        require(all(row["exit_code"] == 0 and not row["timed_out"] for row in commands.records),
                "Composition qualification contains an unsuccessful actual command")
        result.update(status="BUILT_NOT_EXECUTED" if build_only else "PASS",
                      complete_three_suites_executed=not build_only,
                      exact_baseline_test_count=sum(len(row) for row in baseline["suites"].values()),
                      native_fallback_used=False, internal_concurrency_changed=False,
                      journal_deadline_changed=False, locked_cargo_commands=True)
    except Exception as error:
        result.update(status="FAIL", failure=repr(error))
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        if before is not None:
            try:
                after = sources(baseline)
                save(output / "source-after.json", after)
                result["source_unchanged"] = before == after
                result["checkout_after"] = checkout_guard(commands, "after", baseline["base_commit"])
                require(before == after, "Actual composition sources changed during qualification")
                if native_before is not None:
                    native_after = native_inputs(directory)
                    save(output / "native-after.json", native_after)
                    result["native_artifacts_unchanged"] = native_before == native_after
                    require(native_before == native_after,
                            "Actual composition native artifacts changed during qualification")
            except Exception as error:
                result.update(status="FAIL", source_failure=repr(error))
        result["commands"] = commands.records
        save(output / "result.json", result)
        os.umask(inherited_mask)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--target-dir", type=Path)
    parser.add_argument("--temporary-dir", type=Path)
    parser.add_argument("--build-only", action="store_true")
    parser.add_argument("--reference-qualification", type=Path)
    parser.add_argument("--reference-report-sha256")
    parser.add_argument("--reference-commit")
    parser.add_argument("--run-cli", type=Path)
    parser.add_argument("--cli-output", type=Path)
    arguments = parser.parse_args()
    if arguments.run_cli:
        require(arguments.cli_output is not None, "CLI evidence directory is required")
        print(json.dumps(execute_cli(arguments.run_cli, arguments.cli_output), sort_keys=True))
    else:
        require(all((arguments.output, arguments.target_dir, arguments.temporary_dir)),
                "Output, Cargo target and short temporary paths are required")
        report = qualify(arguments.output, arguments.target_dir, arguments.temporary_dir,
                         build_only=arguments.build_only, reference=arguments.reference_qualification,
                         report_sha=arguments.reference_report_sha256, commit=arguments.reference_commit)
        print(json.dumps({key: report[key] for key in ("schema", "status", "source_unchanged")}, sort_keys=True))
        raise SystemExit(0 if report["status"] in ("PASS", "BUILT_NOT_EXECUTED") else 1)
