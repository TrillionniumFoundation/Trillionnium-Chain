"""Publish seven current ARM carriers after fresh original native qualification."""
from __future__ import annotations
import argparse
import copy
import json
import os
from pathlib import Path, PurePosixPath
import tempfile
import traceback
from hia.platform.worker_journal_ack_append_aarch64_v1 import static_build as ack
from hia.platform.worker_journal_log_append_aarch64_v1 import static_build as log
from hia.platform.worker_task_lock_aarch64_v1 import static_build as task
from hia.platform.worker_process_aarch64_v1 import static_build as process
from hia.platform.worker_clock_aarch64_v1 import static_build as clock
from hia.platform.worker_registry_current_v1 import arm_decisions as decisions
from hia.platform.worker_shell_leaf_aarch64_v1 import static_build as leaf
from hia.platform.worker_profiles_dual_arch_v1 import rebind as closure
from hia.platform.worker_collector_aarch64_v1 import support as s
from hia.platform.worker_collector_aarch64_v1 import semantic
from hia.platform.worker_collector_aarch64_v1 import matrix as native_matrix
from hia.platform.worker_collector_aarch64_v1 import task_layout

ROOT = s.ROOT
HERE = "hia/platform/worker_registry_current_v1/arm_collector.py"
WORKER = "trillionnium/crates/trnm-worker-agent/native/"
BOUNDARY = "trillionnium/crates/trnm-worker-task-state-boundary/native/"
PROFILES = {
    "process": (WORKER, "worker_process_aarch64_manifest.json", "worker_process_aarch64_archive.hex", "worker_process_aarch64_binding.rs"),
    "clock": (BOUNDARY, "worker_clock_aarch64_manifest.json", "worker_clock_aarch64_archive.hex", "worker_clock_aarch64_binding.rs"),
    "shell_leaf": (BOUNDARY + "shell_leaf_aarch64_v1/", "shell_leaf_manifest.json", "shell_leaf_archive.hex", "shell_leaf_binding.rs"),
    "decisions": (BOUNDARY, "worker_decisions_aarch64_manifest.json", "worker_decisions_aarch64_archive.hex", "worker_decisions_aarch64_binding.rs"),
    "task": (BOUNDARY + "task_lock_aarch64_v1/", "task_lock_source.json", "task_lock_direct.hex", "task_lock_binding.rs", "task_lock_sections.ld"),
    "ack": (ack.NATIVE + "/", "ack_append_source.json", "ack_append_direct.hex", "ack_append_binding.rs", "ack_append_sections.ld"),
    "log": (log.NATIVE + "/", "log_append_source.json", "log_append_direct.hex", "log_append_binding.rs"),
}
OUTPUTS = tuple(sorted(prefix + name for prefix, *names in PROFILES.values() for name in names))
need = s.need


def unique(rows):
    result = {}
    for key, value in rows:
        need(key not in result, "duplicate publication JSON key")
        result[key] = value
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique)


def safe_name(name):
    need(isinstance(name, str) and name and PurePosixPath(name).as_posix() == name
         and not PurePosixPath(name).is_absolute() and ".." not in PurePosixPath(name).parts
         and not any(char in name for char in ("\\", "\0", "\n", "\r")),
         "canonical relative publication source path required")
    return name


def fixed(reference):
    raw, mode = s.read(Path(reference["path"]))
    need(s.identity(raw) == reference["identity"] and mode == reference["mode"],
         "actual qualification reference changed")
    return raw


def stream_bytes(reference):
    if "identity" in reference:
        return fixed(reference)
    raw, mode = s.read(Path(reference["path"]))
    need(s.identity(raw) == {key: reference[key] for key in ("bytes", "sha256")}
         and ("mode" not in reference or mode == reference["mode"]),
         "retained legacy command stream changed")
    return raw


def commands_pass(rows, *, allowed_failure=None):
    need(rows, "complete real native command roster required")
    for row in rows:
        expected = 1 if allowed_failure is not None and row.get("name") == allowed_failure else 0
        code = row["exit_code"] if "exit_code" in row else row["returncode"]
        need(code == expected and row["timed_out"] is False and row.get("launch_error") is None,
             "retained native command failed")
        for label in ("stdout", "stderr"):
            stream_bytes(row[label])
        if "tool_before" in row:
            need(row["tool_before"] == row["tool_after"], "native command tool interval changed")
            fixed(row["tool_after"])


def current(name, files):
    name = safe_name(name)
    return (files[name], 0o644) if name in files else s.read(ROOT / name)


def check_sources(expected, files=None):
    files = {} if files is None else files
    for name, pin in expected.items():
        raw, mode = current(name, files)
        need(s.identity(raw) == {key: pin[key] for key in ("bytes", "sha256")}
             and ("mode" not in pin or pin["mode"] == mode),
             "actual producer source differs: " + name)


def typed(profile, manifest, raw, encoded, archive):
    if profile == "process":
        return process.binding_text(manifest["sources"], raw, encoded, archive)
    if profile == "clock":
        return clock.binding_text(manifest["sources"], raw, encoded, archive)
    if profile == "decisions":
        return decisions.binding_text(manifest["sources"], raw, encoded, archive)
    if profile == "shell_leaf":
        return leaf.binding(manifest, raw, encoded, archive)
    return {"task": task, "ack": ack, "log": log}[profile].rust_binding(manifest, raw)


def snapshot(extra_names=()):
    need(len(OUTPUTS) == 23 and len(set(OUTPUTS)) == 23, "exact seven-carrier output roster")
    baseline = {name: s.read(ROOT / name) for name in OUTPUTS}
    previous, names = {}, set()
    for profile, (prefix, manifest_name, *unused) in PROFILES.items():
        raw = baseline[prefix + manifest_name][0]
        value = decode(raw)
        need(value["target"] == s.TARGET and value["profile"] == "aarch64-direct"
             and isinstance(value["sources"], dict) and value["sources"],
             "complete original ARM source roster required")
        previous[profile] = value
        names.update(safe_name(name) for name in value["sources"])
    names.update("hia/platform/worker_collector_aarch64_v1/" + name for name in
        ("support.py", "original.py", "semantic.py", "distance.py", "emit.py", "matrix.py",
         "task.py", "task_layout.py", "publish.py", "constructor.c"))
    names.update(ack.sources())
    names.update(log.sources())
    names.update(safe_name(name) for name in extra_names)
    names, imported = closure.python_inputs(names)
    names.difference_update(OUTPUTS)
    captured = {name: s.read(ROOT / name) for name in sorted(names)}
    need(all(captured[name][0] == raw for name, raw in imported.items()),
         "current ARM publisher imports changed during capture")
    return baseline, previous, captured


def unchanged(captured):
    need(all(s.read(ROOT / name) == row for name, row in captured.items()),
         "current ARM publication source bytes or modes changed")


def read_report(path, status):
    path = Path(path).absolute()
    reference = s.ref(path)
    value = decode(fixed(reference))
    need(value["status"] == status, "required actual native qualification failed: " + str(path))
    return value, reference


def install_files(files, baseline, captured):
    need(set(files) == set(baseline) == set(OUTPUTS), "exact native installation roster")
    staged, installed = {}, []
    try:
        unchanged(captured)
        for name, raw in files.items():
            destination = ROOT / name
            need(s.read(destination) == baseline[name], "ARM destination changed before staging")
            descriptor, temporary = tempfile.mkstemp(prefix=".arm-current-", dir=destination.parent)
            staged[name] = Path(temporary)
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            staged[name].chmod(0o644)
        unchanged(captured)
        for name in sorted(files):
            need(s.read(ROOT / name) == baseline[name], "ARM destination changed during installation")
            os.replace(staged[name], ROOT / name)
            installed.append(name)
        unchanged(captured)
        need(all(s.read(ROOT / name) == (raw, 0o644) for name, raw in files.items()),
             "complete installed ARM publication readback differs")
    except BaseException:
        for name in reversed(installed):
            if s.read(ROOT / name) == (files[name], 0o644):
                descriptor, temporary = tempfile.mkstemp(prefix=".arm-restore-", dir=(ROOT / name).parent)
                rollback = Path(temporary)
                try:
                    with os.fdopen(descriptor, "wb") as stream:
                        stream.write(baseline[name][0])
                        stream.flush()
                        os.fsync(stream.fileno())
                    rollback.chmod(baseline[name][1])
                    os.replace(rollback, ROOT / name)
                finally:
                    rollback.unlink(missing_ok=True)
        raise
    finally:
        for path in staged.values():
            path.unlink(missing_ok=True)


FRESH_STATUS = {
    "process": "EIGHT_NATIVE_OBJECTS_BUILT_NOT_COMPONENT_QUALIFIED",
    "clock": "TWO_NATIVE_CLOCK_OBJECTS_BUILT_NOT_COMPONENT_QUALIFIED",
    "shell_leaf": "NATIVE_LEAF_COMPONENT_EXECUTED",
    "decisions": "THIRTY_NATIVE_DECISION_OBJECTS_BUILT_NOT_COMPONENT_QUALIFIED",
    "task": "PASS_CURRENT_NATIVE_TASK_OWNER",
}


def fresh_carrier(profile, path, previous, files, baseline, layout_path=None):
    report, reference = read_report(path, FRESH_STATUS[profile])
    directory = Path(path).absolute().parent
    if profile == "task":
        directory /= "native-package"
        packaged, packaged_ref = read_report(directory / "result.json", "PASS")
        need(packaged == report["native_package"] and len(packaged["consumers"]) == 4
             and packaged["source_unchanged"] and packaged["original_static_client_unchanged"],
             "complete unchanged four-consumer native Task qualification required")
        commands_pass(packaged["commands"])
        reference = {"driver": reference, "original_package": packaged_ref}
    prefix, manifest_name, encoded_name, binding_name, *scripts = PROFILES[profile]
    produced = {name: s.read(directory / name)[0] for name in
                (manifest_name, encoded_name, binding_name, *scripts)}
    raw, encoded = produced[manifest_name], produced[encoded_name]
    manifest = decode(raw)
    archive = bytes.fromhex(encoded.decode("ascii"))
    need(manifest["schema"] == previous["schema"] and manifest["target"] == s.TARGET
         and manifest["profile"] == "aarch64-direct" and manifest["archive"] == s.identity(archive),
         "genuinely rebuilt carrier schema, target, profile or archive differs")
    archive_preserved = manifest["archive"] == previous["archive"]
    transition = None
    if not archive_preserved:
        need(profile == "task" and layout_path is not None,
             "changed archive requires the exact qualified Task layout successor")
        transition = task_layout_evidence(layout_path, path, baseline, previous, manifest)
    need(set(previous["sources"]).issubset(manifest["sources"]),
         "a complete prior ARM source-name union was reduced")
    check_sources(manifest["sources"], files)
    need(produced[binding_name] == typed(profile, manifest, raw, encoded, archive),
         "unchanged generated native carrier binding differs")
    if profile == "task":
        need(packaged["binding"] == s.identity(raw)
             and packaged["archive"] == s.identity(archive)
             and packaged["sources"] == manifest["sources"],
             "actual qualified Task package differs from the published carrier")
    if profile in ("process", "clock", "decisions"):
        need(fixed(report["manifest"]) == raw and fixed(report["archive"]) == archive
             and report["source_map"] == manifest["sources"]
             and report["source_bytes_and_modes_unchanged"] and report["installed"] is False,
             "native original production result differs from actual files")
        commands_pass(report["commands"])
    if profile == "shell_leaf":
        need(report["manifest"] == s.identity(raw) and report["archive"] == s.identity(archive)
             and report["source_unchanged"] and len(report["tests"]) == 2
             and report["tests"] == manifest["native_tests"],
             "actual complete native shell leaf Rust tests required")
        commands_pass(report["commands"])
    files.update({prefix + name: body for name, body in produced.items()})
    return {"evidence": reference, "manifest": s.identity(raw),
            "archive": s.identity(archive), "source_count": len(manifest["sources"]),
            "original_archive_bytes_preserved": archive_preserved,
            "archive_layout_transition": transition}


def task_layout_evidence(path, task_result, baseline, previous, current_manifest):
    task_layout.verify(path)
    value, reference = read_report(path, "PASS_EXACT_TASK_LAYOUT_SUCCESSOR")
    need(value["schema"] == "trnm.worker-task-lock-current-layout-successor.v1"
         and value["source_before"] == value["source_after"]
         and value["original_consumer_executions_verified"] == 4,
         "complete exact Task layout proof and original consumers required")
    check_sources(value["source_before"])
    prefix, manifest_name, encoded_name, *unused = PROFILES["task"]
    expected_inputs = {baseline[prefix + manifest_name][0], baseline[prefix + encoded_name][0],
                       fixed(s.ref(Path(task_result).absolute()))}
    need(len(value["inputs"]) == 3
         and {fixed(row) for row in value["inputs"].values()} == expected_inputs,
         "Task layout successor must bind this exact predecessor and genuine native production")
    return {"schema": value["schema"], "evidence": reference,
            "previous_archive": previous["archive"], "current_archive": current_manifest["archive"]}


def emission_evidence(path):
    value, reference = read_report(path, "PASS_CURRENT_NATIVE_ARM_EMISSION")
    need(value["schema"] == "trnm.worker-collector-current-arm-emission.v1"
         and value["source_before"] == value["source_after"] and value["source_unchanged"],
         "complete current native emission source interval required")
    check_sources(value["source_before"])
    commands_pass(value["commands"])
    expected = dict(ack.EXPECTED_OBJECTS, **log.EXPECTED_OBJECTS)
    need(set(value["objects"]) == set(expected), "all eight exact original ARM objects required")
    objects = {role: fixed(row) for role, row in value["objects"].items()}
    need({role: s.identity(raw) for role, raw in objects.items()} == expected,
         "complete original ARM object identity differs")
    for owner, module in (("ack", ack), ("log", log)):
        raw = fixed(value[owner + "_archive"])
        members = clock.archive_members(raw)
        need(s.identity(raw) == module.EXPECTED_ARCHIVE
             and list(members) == [role + ".o" for role in module.MEMBERS]
             and all(members[role + ".o"] == objects[role] for role in module.MEMBERS),
             "complete actual ordered native archive differs")
    ack.reader.inspect_image(fixed(value["reader"]))
    fixed(value["clock_fixture"])
    constructors = value["native_constructors"]
    need(value["native_constructor_executions"] == 5
         and set(constructors) == {"file", "reader", "ack-adapter", "append-shared", "log-adapter"},
         "all five original native HIA constructors required")
    for row in constructors.values():
        fixed(row["executable"])
        for name in ("input", "object", "receipt", "core"):
            fixed(row[name])
        need(row["native_execution"] == {"status": "PASS", "constructor_return": len(fixed(row["product"])),
             "input_preserved": True, "output_guards": True, "scratch_preserved": True},
             "complete actual native constructor observation differs")
    return _direct_program_evidence(value), reference


def _direct_program_evidence(value):
    need(set(value["direct_programs"]) == {"append-policy", "ack-encoder", "log-encoder", "clock-millis"},
         "complete native direct program roster differs")
    for row in value["direct_programs"].values():
        raw, receipt = fixed(row["object"]), decode(fixed(row["receipt"]))
        fixed(row["core"])
        need(receipt["target"] == s.TARGET and receipt["ok"] is True
             and receipt["artifact_bytes"] == len(raw)
             and receipt["artifact_sha256"] == s.identity(raw)["sha256"]
             and receipt["claims"]["direct_machine_code"] is True
             and receipt["claims"]["self_hosted"] is False
             and receipt["claims"]["fallback_used"] is False,
             "actual native direct compiler receipt differs")
    return value


def distance_evidence(path, emitted):
    value, reference = read_report(path, "PASS_CURRENT_NATIVE_TWO_MIB_OLD_REFUSAL_NEW_COMPLETE_CONSUMER")
    before, after = decode(fixed(value["source_before"])), decode(fixed(value["source_after"]))
    need(before == after and value["source_interval_unchanged"], "complete native linker source interval")
    check_sources(before)
    commands_pass(value["commands"], allowed_failure="old-layout-actual-adr-range-refusal")
    need(value["command_count"] == len(value["commands"]) == 14
         and value["old_linker_adr_failure_observed"]
         and value["native_complete_consumer_executed"]
         and value["actual_padding_bytes"] == 2 * 1024 * 1024,
         "actual old refusal and complete new padded consumer required")
    need(set(value["actual_objects"]) == set(ack.EXPECTED_OBJECTS)
         and all(fixed(row) == fixed(emitted["objects"][role])
                 for role, row in value["actual_objects"].items())
         and fixed(value["actual_archive"]) == fixed(emitted["ack_archive"])
         and fixed(value["embedded_reader"]) == fixed(emitted["reader"]),
         "distance qualification used different actual native objects")
    fixed(value["actual_binary"])
    fixed(value["complete_static_inspection"])
    need(fixed(value["new_script"]) == s.read(ROOT / ack.qualified_linker_layout.SCRIPT_NAME)[0],
         "actual qualified linker script differs from current source")
    for row in value["actual_owned_files"].values():
        fixed(row)
    return value, reference, before


def semantic_evidence(path, emitted):
    value, reference = read_report(path, "PASS")
    need(value["schema"] == "trnm.worker-current-arm-original-semantics.v1"
         and value["environment"] == {"system": "Linux", "machine": "aarch64", "page_bytes": 4096}
         and value["actual_observation_processes"] == 209
         and value["actual_public_caller_processes"] == 4
         and value["semantic_event_count"] == len(value["events"]) == 64
         and all(row["status"] == "PASS" for row in value["events"])
         and value["complete_original_ack_and_log_bodies_executed"]
         and value["source_and_artifact_interval_unchanged"],
         "complete actual native original/Rust semantic execution required")
    check_sources(value["source_inputs"])
    commands_pass(value["public_caller_commands"])
    directory = Path(path).absolute().parent
    need(semantic._observations(directory) == value["observations"],
         "all retained complete original/native observations must read back")
    original_build = decode(fixed(value["original_build"]))
    need(original_build["schema"] == "trnm.worker-arm-original-references.v1"
         and original_build["status"] == "PASS"
         and {key: original_build["clock_fixture"][key] for key in ("bytes", "sha256")}
             == emitted["clock_fixture"]["identity"],
         "same actual original clock fixture required")
    for row in value["artifact_inputs"].values():
        fixed(row["source"])
        need(semantic.original.native_elf(row["elf"]["path"]) == row["elf"],
             "actual native semantic executable changed")
    if value["input_mapping"] is not None:
        fixed(value["input_mapping"])
    return value, reference


def journal_carrier(profile, previous, baseline, files, emitted, evidence, source_names, generated_inputs):
    module = {"ack": ack, "log": log}[profile]
    prefix, manifest_name, encoded_name, binding_name, *scripts = PROFILES[profile]
    value = copy.deepcopy(previous)
    archive = fixed(emitted[profile + "_archive"])
    need(s.identity(archive) == previous["archive"] == module.EXPECTED_ARCHIVE,
         "current native journal archive differs from exact original bytes")
    compact = archive.hex()
    encoded = ("\n".join(compact[index:index + 96] for index in range(0, len(compact), 96)) + "\n").encode()
    names = set(previous["sources"]) | set(module.sources()) | set(source_names) | {HERE}
    names.difference_update(OUTPUTS)
    if profile == "log":
        names.update(log.SHARED_CARRIERS)
    pins = {}
    for name in sorted(names):
        body, mode = current(name, files)
        pins[name] = {**s.identity(body), "mode": mode}
    need(set(previous["sources"]).issubset(pins), "complete original journal source union reduced")
    value["sources"] = pins
    value["archive_hex"] = s.identity(encoded)
    value["current_native_qualification"] = {
        "schema": "trnm.worker-current-arm-journal-qualification.v1",
        "publisher": {"path": HERE, **s.identity(s.read(ROOT / HERE)[0])},
        "predecessor_manifest": s.identity(baseline[prefix + manifest_name][0]),
        "predecessor_source_map": s.identity(s.jb(previous["sources"])),
        "historical_fields_preserved": True, "reports": evidence,
        "native_evidence_source_phase": "before-generated-carrier-publication",
        "prepublication_generated_inputs": generated_inputs,
        "complete_original_objects_preserved": True, "ordinary_worker_cargo_qualified": False,
    }
    if profile == "ack":
        script = s.read(ROOT / ack.qualified_linker_layout.SCRIPT_NAME)[0]
        need(value["linker_script"] == {"path": prefix + scripts[0], **s.identity(script)},
             "current source-owned Ack linker layout differs")
        files[prefix + scripts[0]] = script
    else:
        shared_raw = files[log.SHARED_MANIFEST]
        shared = decode(shared_raw)
        need(shared["archive"] == ack.EXPECTED_ARCHIVE, "exact generated shared Ack archive")
        value["shared_ack"].update(manifest=s.identity(shared_raw), archive=shared["archive"],
            reader=shared["reader"], linker_script=shared["linker_script"])
    raw = s.jb(value)
    binding = module.rust_binding(value, raw)
    files.update({prefix + manifest_name: raw, prefix + encoded_name: encoded,
                  prefix + binding_name: binding})
    check_sources(pins, files)
    return {"manifest": s.identity(raw), "archive": s.identity(archive), "source_count": len(pins),
            "original_archive_bytes_preserved": True, "archive_layout_transition": None}


def matrix_evidence(path, emitted, emission_ref, semantics):
    value, reference = read_report(path, "PASS_CURRENT_NATIVE_ARM_CONSUMERS")
    need(value["schema"] == "trnm.worker-collector-current-arm-matrix.v1"
         and value["source_before"] == value["source_after"]
         and value["final_elf_count"] == 20 and value["native_consumer_executions"] == 24
         and value["semantic_executable_count"] == 9 and value["source_unchanged"]
         and value["environment_before"] == value["environment_after"]
         and value["native_host"] == {"system": "Linux", "machine": "aarch64", "page_bytes": 4096}
         and value["only_command_logging_dependency_replaced"]
         and value["original_assertion_code_reused"]
         and value["legacy_roster_guard_reused"] is False
         and value["historical_validators_changed"] is False,
         "complete native ARM consumer matrix required")
    check_sources(value["source_before"])
    commands_pass(value["commands"])
    need(fixed(value["emission"]) == fixed(emission_ref), "actual matrix emission report differs")
    need(set(value["objects"]) == set(emitted["objects"])
         and all(fixed(row) == fixed(emitted["objects"][role]) for role, row in value["objects"].items())
         and fixed(value["reader"]) == fixed(emitted["reader"])
         and fixed(value["clock_fixture"]) == fixed(emitted["clock_fixture"])
         and all(fixed(value[name]) == fixed(emitted[name]) for name in ("ack_archive", "log_archive"))
         and fixed(value["linker_script"]) == s.read(ROOT / ack.qualified_linker_layout.SCRIPT_NAME)[0],
         "actual matrix inputs differ from the newly emitted objects")
    directory = Path(path).absolute().parent
    kinds = {"ack-framed": ("framed",), "ack-borrowed": ("borrowed",),
        "ack-fault": ("clock-allocation",), "log-framed": ("framed",),
        "log-borrowed": ("borrowed", "allocation"), "ack-observer": (), "log-caller": ()}
    expected = {kind + "-" + name: (kind, modes) for kind, modes in kinds.items()
                for name in native_matrix.ROSTER}
    expected["log-observer-c11-O2"] = ("log-observer", ())
    need(set(value["final_elf_records"]) == set(expected), "exact twenty-nine inspected native ELF roster")
    executed, command_refs = [], []
    project_audit(value["actual_project_audit"])
    for name, (kind, modes) in expected.items():
        record = value["final_elf_records"][name]
        artifact = record["artifact"]
        executable = directory / "binaries" / name
        need(artifact == s.ref(executable) and record["kind"] == kind
             and tuple(row["mode"] for row in record["actual_executions"]) == modes,
             "complete native artifact kind or execution roster differs")
        semantic.original.native_elf(executable)
        inspection = decode(fixed(record["inspection"]))
        need(inspection["artifact"] == artifact, "actual complete static inspection artifact differs")
        for execution in record["actual_executions"]:
            verify_consumer_command(execution, artifact, value["source_before"], kind)
            command_refs.append(execution["command"])
            executed.append(str(executable))
    need(len(executed) == 24 and len(set(executed)) == 20,
         "actual consumer process commands differ from the complete native roster")
    need(sorted(command_refs, key=lambda row: row["path"])
         == sorted(value["consumer_commands"], key=lambda row: row["path"]),
         "separately retained native consumer command roster differs")
    captures = native_matrix.verify_captures(directory)
    need(len(captures) == 48 and captures == value["retained_file_manifests"],
         "complete before/after consumer file captures differ")
    need(value["ack_borrowed_refusals"] == 424 and value["log_borrowed_refusals"] == 448
         and value["ack_actual_mmap_enomem_controls"] == value["log_actual_mmap_enomem_controls"] == 8,
         "complete unchanged native refusal and allocation-control roster required")
    originals = [s.ref(Path(module.__file__).resolve()) for module in
                 (native_matrix.ack_borrowed, native_matrix.log_borrowed)]
    need(value["original_execute_functions"] == originals,
         "unchanged original consumer assertion modules required")
    return _semantic_products(value, semantics), reference


def project_audit(value):
    need(value["result"] == "PASS" and value["mode"] == "--audit"
         and value["project"] == "trillionnium-chain" and value["packages"] == 30
         and value["remote_policy_mutated"] is False,
         "actual unchanged thirty-package project audit required")


def verify_consumer_command(execution, artifact, source_names, kind):
    row = decode(fixed(execution["command"]))
    observation = decode(fixed(execution["observation"]))
    need(row["schema"] == "trnm.current-arm-borrowed-command.v1"
         and row["exit_code"] == 0 and row["timed_out"] is False
         and row["launch_error"] is None and row["timeout_seconds"] == 60
         and row["current_source_unchanged"]
         and row["inputs_before"] == row["inputs_after"]
         and row["environment_before"] == row["environment_after"]
         and row["legacy_roster_guard_reused"] is False
         and row["argv"][0] == artifact["path"],
         "actual unchanged native consumer process interval differs")
    project_audit(row["actual_project_audit"])
    need(decode(fixed(row["source_before"])) == decode(fixed(row["source_after"])) == source_names,
         "complete actual native consumer source interval differs")
    for name, reference in row["inputs_after"].items():
        need(name == reference["path"], "actual native consumer input path differs")
        fixed(reference)
    need(row["inputs_after"][artifact["path"]] == artifact,
         "actual native consumer executable input differs")
    for reference in row["environment_after"]["tools"].values():
        fixed(reference)
    need(not fixed(row["stderr"]), "complete native consumer stderr must be empty")
    output = [decode(line) for line in fixed(row["stdout"]).splitlines()]
    summaries = {
        ("ack-framed", "framed"): native_matrix.ACK_SUMMARY,
        ("ack-borrowed", "borrowed"): native_matrix.ack_borrowed.NORMAL_SUMMARY,
        ("ack-fault", "clock-allocation"): native_matrix.ack_borrowed.FAULT_SUMMARY,
        ("log-framed", "framed"): native_matrix.log_static.NORMAL_SUMMARY,
        ("log-borrowed", "borrowed"): native_matrix.log_borrowed.NORMAL_SUMMARY,
        ("log-borrowed", "allocation"): native_matrix.log_borrowed.ALLOCATION_SUMMARY,
    }
    need(output and output[-1] == observation["summary"] == summaries[(kind, execution["mode"])],
         "complete actual unchanged native consumer summary differs")
    stdout = observation["raw_stdout"]
    need((stdout["identity"] if "identity" in stdout else stdout) == row["stdout"]["identity"],
         "retained actual consumer output identity differs")
    directory = Path(execution["command"]["path"]).parent.parent
    need(s.ref(directory / "observation.json") == execution["observation"]
         and decode(s.read(directory / "files-after/files.json")[0]) == observation["retained_files"],
         "retained actual consumer observation/filesystem capture differs")


def _semantic_products(value, semantics):
    advertised = value["semantic_artifacts"]
    need(set(advertised) == {"ack_clients", "log_callers", "log_observer"}
         and set(advertised["ack_clients"]) == set(advertised["log_callers"]) == set(semantic.CLIENTS),
         "exact nine semantic observer/caller products required")
    outputs = {**{"ack-" + name: row for name, row in advertised["ack_clients"].items()},
        **{"log-public-" + name: row for name, row in advertised["log_callers"].items()},
        "log-observer": advertised["log_observer"]}
    need(len({row["path"] for row in outputs.values()}) == 9, "nine distinct semantic ELF products")
    for name, row in outputs.items():
        fixed(row)
        need(row == semantics["artifact_inputs"][name]["source"],
             "semantic comparison did not execute the actual inspected matrix product")
    return value


def generated_input_phase(baseline, source_maps):
    names = set(log.SHARED_CARRIERS)
    qualified = set().union(*(set(rows) & set(OUTPUTS) for rows in source_maps.values()))
    need(qualified == names and len(names) == 4,
         "exact four prepublication shared Ack carrier inputs required")
    pins = {name: {**s.identity(baseline[name][0]), "mode": baseline[name][1]}
            for name in sorted(names)}
    for label, sources in source_maps.items():
        for name in set(sources) & names:
            pin = sources[name]
            need({key: pin[key] for key in ("bytes", "sha256")} ==
                 {key: pins[name][key] for key in ("bytes", "sha256")}
                 and ("mode" not in pin or pin["mode"] == pins[name]["mode"]),
                 "native qualification used a different prepublication carrier: " + label)
    need(all(names.issubset(source_maps[label]) for label in ("emission", "matrix")),
         "emission and consumer matrix must retain all shared Ack input identities")
    return pins


def generated_transition(output, files, qualified_inputs):
    published = {name: {**s.identity(files[name]), "mode": 0o644}
                 for name in qualified_inputs}
    prefix = PROFILES["ack"][0]
    stable = (prefix + "ack_append_direct.hex", prefix + "ack_append_sections.ld")
    need(all(qualified_inputs[name] == published[name] for name in stable),
         "shared qualified archive or linker script changed during publication")
    changed = sorted(name for name in qualified_inputs if qualified_inputs[name] != published[name])
    need(changed == sorted((prefix + "ack_append_source.json", prefix + "ack_append_binding.rs")),
         "only current Ack source metadata and its generated binding may change")
    value = {"schema": "trnm.worker-current-arm-generated-dependency-transition.v1",
        "qualified_phase": "before-generated-carrier-publication",
        "published_phase": "after-generated-carrier-publication",
        "qualified_inputs": qualified_inputs, "published_inputs": published,
        "changed_files": changed, "qualified_archive_and_linker_bytes_preserved": True,
        "qualified_source_maps_preserved": True, "native_execution_on_published_metadata": False}
    return s.save(output / "ack-generated-dependency-transition.json", value)


def build(output, inputs, *, install=False, input_mapping=None):
    environment = s.native()
    semantic.check_environment(ROOT, os.environ)
    expected = set(FRESH_STATUS) | {"emission", "matrix", "semantic", "distance"}
    need(set(inputs) in (expected, expected | {"task_layout"}),
         "nine native reports and the exact Task layout proof when its archive changes are required")
    output = Path(output).absolute()
    need(output.resolve() == output and not output.exists() and not output.is_relative_to(ROOT),
         "fresh external ARM publication output required")
    output.mkdir(parents=True, mode=0o700)
    commands = s.Commands(output)
    result = {"schema": "trnm.worker-collector-current-arm-publication.v1", "status": "FAIL",
        "environment": environment, "installed": False, "whole_worker_qualified": False,
        "cargo_qualified": False, "production_activation": False, "commands": commands.rows}
    try:
        commands.ok("actual-current-project-preflight", ["bash", "scripts/project-preflight.sh", "--audit"],
                    cwd=ROOT, timeout=60)
        reports = {name: s.ref(Path(path).absolute()) for name, path in inputs.items()}
        preliminary = {name: decode(fixed(row)) for name, row in reports.items()}
        source_names = (set(preliminary["emission"]["source_before"])
            | set(preliminary["matrix"]["source_before"])
            | set(preliminary["semantic"]["source_inputs"])
            | set(decode(fixed(preliminary["distance"]["source_before"]))))
        if "task_layout" in preliminary:
            source_names.update(preliminary["task_layout"]["source_before"])
        baseline, previous, captured = snapshot(source_names)
        result["source_before"] = s.save(output / "source-before.json",
            {name: {**s.identity(raw), "mode": mode} for name, (raw, mode) in captured.items()})
        for name, (raw, mode) in baseline.items():
            s.put(output / "predecessor" / name, raw, mode)
        emitted, emission_ref = emission_evidence(inputs["emission"])
        distanced, distance_ref, distance_sources = distance_evidence(inputs["distance"], emitted)
        semantics, semantic_ref = semantic_evidence(inputs["semantic"], emitted)
        matrix, matrix_ref = matrix_evidence(inputs["matrix"], emitted, emission_ref, semantics)
        generated_inputs = generated_input_phase(baseline, {
            "emission": emitted["source_before"], "matrix": matrix["source_before"],
            "semantic": semantics["source_inputs"], "distance": distance_sources})
        need(all(s.ref(Path(inputs[name]).absolute()) == row for name, row in reports.items()),
             "native evidence input changed during verification")
        evidence = {name: {"report": row["identity"], "schema": preliminary[name]["schema"],
                          "status": preliminary[name]["status"]}
                    for name, row in reports.items() if name not in FRESH_STATUS}
        files, produced = {}, {}
        for profile in ("process", "clock", "shell_leaf", "decisions", "task"):
            produced[profile] = fresh_carrier(profile, inputs[profile], previous[profile], files,
                baseline, inputs.get("task_layout") if profile == "task" else None)
        need("task_layout" not in inputs or produced["task"]["archive_layout_transition"] is not None,
             "a Task layout proof must authorize the actual recorded archive transition")
        for profile in ("ack", "log"):
            produced[profile] = journal_carrier(profile, previous[profile], baseline, files,
                emitted, evidence, source_names, generated_inputs)
        result["generated_dependency_transition"] = generated_transition(output, files, generated_inputs)
        return _finish(output, files, baseline, captured, reports, produced, result, install, input_mapping)
    except BaseException:
        result["error"] = traceback.format_exc()
        raise
    finally:
        s.save(output / "result.json", result)


def _finish(output, files, baseline, captured, reports, produced, result, install, input_mapping):
    need(set(files) == set(OUTPUTS) and set(produced) == set(PROFILES),
         "all seven genuine native carriers and all 23 files required")
    layout_changes = {name: row["archive_layout_transition"] for name, row in produced.items()
                      if row["archive_layout_transition"] is not None}
    need(set(layout_changes).issubset({"task"})
         and all(row["original_archive_bytes_preserved"] == (name not in layout_changes)
                 for name, row in produced.items()),
         "only the exact independently qualified Task layout identity may advance")
    need(all(mode == 0o644 for unused, mode in baseline.values()),
         "native carriers require canonical Git non-executable modes before publication")
    unchanged(captured)
    for profile, (prefix, manifest_name, encoded_name, binding_name, *scripts) in PROFILES.items():
        raw, encoded = files[prefix + manifest_name], files[prefix + encoded_name]
        manifest = decode(raw)
        archive = bytes.fromhex(encoded.decode("ascii"))
        need(manifest["archive"] == s.identity(archive)
             and files[prefix + binding_name] == typed(profile, manifest, raw, encoded, archive),
             "complete final source/archive/typed binding consistency")
        check_sources(manifest["sources"], files)
        for name in scripts:
            need(manifest["linker_script"] == {"path": prefix + name, **s.identity(files[prefix + name])},
                 "complete source-owned native linker script binding")
    for name, raw in files.items():
        s.put(output / "publication" / name, raw, 0o644)
    need(all(s.read(output / "publication" / name) == (raw, 0o644) for name, raw in files.items()),
         "complete generated ARM publication readback differs")
    for row in reports.values():
        fixed(row)
    if input_mapping is not None:
        fixed(input_mapping)
    unchanged(captured)
    if install:
        install_files(files, baseline, captured)
    after = {name: {**s.identity(raw), "mode": mode} for name, (raw, mode) in captured.items()}
    result.update(status="SEVEN_CURRENT_ARM_CARRIERS_PUBLISHED", installed=install,
        profiles=produced, file_count=23, files={name: s.identity(raw) for name, raw in files.items()},
        source_after=s.save(output / "source-after.json", after), source_interval_unchanged=True,
        qualification_reports=reports, input_mapping=input_mapping,
        original_source_name_unions_preserved=True,
        original_archive_bytes_preserved=not layout_changes,
        archive_layout_transitions=layout_changes,
        unchanged_archive_profiles=sorted(name for name in produced if name not in layout_changes),
        historical_validators_changed=False, historical_reports_substituted=False)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--install", action="store_true")
    parser.add_argument("--check-inputs", action="store_true")
    args = parser.parse_args()
    if args.check_inputs:
        need(not any((args.inputs, args.output, args.install)), "source admission is a separate operation")
        baseline, previous, captured = snapshot()
        print(json.dumps({"status": "SOURCE_ADMISSION_PASS", "source_inputs": len(captured),
                          "output_files": len(baseline), "native_execution": False}))
        return
    need(args.inputs is not None and args.output is not None, "actual input mapping and output required")
    binding = s.ref(args.inputs.absolute())
    result = build(args.output, decode(fixed(binding)), install=args.install, input_mapping=binding)
    print(json.dumps({"schema": result["schema"], "status": result["status"], "installed": result["installed"]}))


if __name__ == "__main__":
    main()
