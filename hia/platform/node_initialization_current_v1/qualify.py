"""Qualify the original Node initialization scope on the actual merged source."""
from __future__ import annotations
import argparse
import json
import importlib.util
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import struct
import sys
import traceback

from node_init_elf import (ARCHIVE_PIN, COMPILER_SHA, Elf, MEMBERS, PUBLIC, STEP, CLEANUP_STEP, MARKER_ENTRY, PATH_ENTRY, GUARD_ENTRY, SCHEMA_ENTRY, CALLS,
                           NINE, ELEVEN, METADATA_MEMBERS, METADATA_ENTRY, METADATA_STEP,
                           OPEN_MEMBERS, OPEN_ENTRY, OPEN_STEP,
                           THIRTEEN, PATH_METADATA_MEMBERS, PATH_METADATA_ENTRY, PATH_METADATA_STEP,
                           FIFTEEN, OWNER_LOCK_MEMBERS, OWNER_LOCK_ENTRY, OWNER_LOCK_STEP,
                           SEVENTEEN, CREATE_MEMBERS, CREATE_ENTRY, CREATE_STEP,
                           NINETEEN, EXISTS_MEMBERS, EXISTS_ENTRY, EXISTS_STEP,
                           exact_refusal, identity, inspect_elf, require, validate_archive)
import db_metadata_archive as database
import owner_metadata_archive as ownermetadata
import path_primitives_archive as pathprimitives
import existing_owner_archive as existingowner
from directory_joint27_qualification import mutation_controls as joint27_mutation_controls
from directory_names29_qualification import mutation_controls as names29_mutation_controls
from directory_archive import (validate_directory_archive, inspect_directory_elf,
                               directory_mutation_controls)
from qualification_common import (DIRECTORY_HEX, DIRECTORY_MANIFEST, current_binding, metadata_consumer_binding, open_consumer_binding, path_metadata_consumer_binding, owner_lock_consumer_binding, create_consumer_binding, exists_consumer_binding, directory_permissions_consumer_binding, directory_create_all_consumer_binding, directory_metadata_consumer_binding, directory_names_consumer_binding, db_metadata_consumer_binding, owner_metadata_consumer_binding, path_primitives_consumer_binding, existing_owner_consumer_binding, existing_io_consumer_binding, mode_snapshot,
                                  BOUNDARY, CALLERS, CUTS, FEATURE, HEX, INTEGRATION,
                                  MANIFEST, NODE, PLATFORM, PROFILE, RUSTFMT_PATHS,
                                  RUNNER_PATHS, UNIT_ACTIVE, UNIT_CHILD, UNIT_PREFIX,
                                  Commands, artifact_event, cargo_argv, environment,
                                  events, file_identity, metadata_contract, regular,
                                  require_roster, require_test_pass, save, snapshot,
                                  source_path, validate_source_contract, validate_status)

SCHEMA = "trnm.fixed4fa.node-initialization-qualification.v1"
LIBRARY = "trnm_node_init_io_hia_" + ARCHIVE_PIN[1][:16]
MODE_ROLES = ("ordinary", "unit", "integration")
CLI_BACKENDS = ("legacy-v2", "authenticated-v1")

BINDING_TEST_NAMES = ("test_identical_duplicate_retains_actual_event", "test_distinct_paths_and_alias_spellings_are_refused", "test_extra_duplicate_missing_witness_and_default_are_refused", "test_exact_single_search_is_preserved", "test_actual_archives_keep_nine_plus_two_members", "test_directory_manifest_refuses_stale_emission_or_modified_archive", "test_generated_outputs_cannot_enter_shared_input_map", "test_original_process_scope_and_implementation_are_retained", "test_selected_build_binds_both_real_archives_without_rewriting_event", "test_changed_directory_link_and_distinct_search_are_refused", "test_default_build_refuses_directory_archive_selection", "test_merged_binding_names_real_remote_parent_and_original_tests", "test_metadata_step_transport_and_private_cache_contract_are_bound", "test_metadata_manifest_rejects_old_or_unbound_inputs", "test_metadata_manifest_rejects_transport_and_symbol_changes", "test_metadata_consumer_binding_refuses_changed_or_unselected_sources", "test_open_step_transport_and_owned_descriptor_contract_are_bound", "test_open_manifest_rejects_old_or_unbound_inputs", "test_open_manifest_rejects_transport_symbols_or_wrong_members", "test_open_consumer_binding_refuses_changed_or_unselected_sources", "test_path_metadata_step_transport_and_no_follow_contract_are_bound", "test_path_metadata_manifest_rejects_old_or_unbound_inputs", "test_path_metadata_manifest_rejects_transport_symbols_or_wrong_members", "test_path_metadata_consumer_and_original_test_injection_are_bound", "test_owner_step_transport_and_owned_writer_contract_are_bound", "test_owner_manifest_rejects_old_or_unbound_inputs", "test_owner_manifest_rejects_transport_symbols_or_wrong_members", "test_owner_consumer_preserves_original_routes_and_error_split", "test_create_step_transport_and_exclusive_marker_contract_are_bound", "test_create_manifest_rejects_old_or_unbound_inputs", "test_create_manifest_rejects_transport_symbols_or_wrong_members", "test_create_consumer_preserves_original_creation_and_followup_order", "test_exists_step_transport_and_following_metadata_contract_are_bound", "test_exists_manifest_rejects_old_or_unbound_inputs", "test_exists_manifest_rejects_transport_symbols_or_wrong_members", "test_exists_consumer_preserves_original_false_and_ordinary_routes", "test_directory_permissions_step_transport_and_source_chain_are_bound", "test_directory_permissions_manifest_rejects_old_or_unbound_inputs", "test_directory_permissions_manifest_rejects_transport_symbols_or_wrong_members", "test_directory_permissions_consumer_preserves_complete_ordinary_source_inverse", "test_directory_create_all_step_transport_and_source_chain_are_bound", "test_directory_create_all_manifest_rejects_old_or_unbound_inputs", "test_directory_create_all_manifest_rejects_transport_symbols_or_wrong_members", "test_directory_create_all_consumer_preserves_complete_ordinary_source_inverse", "test_directory_metadata_step_transport_and_source_chain_are_bound", "test_directory_metadata_manifest_rejects_old_or_unbound_inputs", "test_directory_metadata_manifest_rejects_transport_symbols_or_wrong_members", "test_directory_metadata_consumer_preserves_complete_ordinary_source_inverse", "test_directory_names_step_transport_and_source_chain_are_bound", "test_directory_names_manifest_rejects_old_or_unbound_inputs", "test_directory_names_manifest_rejects_transport_symbols_or_wrong_members", "test_directory_names_consumer_preserves_complete_ordinary_source_inverse",)

def require_binding_regressions(record):
    text = regular(Path(record["stderr"]["path"])).read_bytes().decode("utf-8")
    names = re.findall(r"^(test_[a-z0-9_]+) \([^\n]+\) \.\.\. ok$", text, re.MULTILINE)
    count = len(BINDING_TEST_NAMES)
    require(len(names) == count and len(set(names)) == count and set(names) == set(BINDING_TEST_NAMES)
            and len(re.findall(r"^Ran " + str(count) + r" tests in [0-9.]+s$", text, re.MULTILINE)) == 1
            and text.rstrip().endswith("\nOK"),
            "versioned binding regression roster did not completely pass")
    return {"tests_started": count, "tests_finished": count, "tests_passed": count,
            "tests": names, "original_directory_tests_retained": 4,
            "current_merge_tests": 8, "metadata_binding_tests": 4, "open_binding_tests": 4,
            "path_metadata_binding_tests": 4, "owner_lock_binding_tests": 4,
            "marker_create_binding_tests": 4, "path_exists_binding_tests": 4,
            "directory_permissions_binding_tests": 4, "directory_create_all_binding_tests": 4,
            "directory_metadata_binding_tests": 4, "directory_names_binding_tests": 4,
            "native_or_cargo_execution": False}

def tool_snapshot(settings):
    rust = Path(settings["rust_bin"])
    names = ("rustc", "rustdoc", "cargo", "cargo-clippy", "clippy-driver", "rustfmt")
    paths = [rust / name for name in names] + [Path(settings["hia_compiler"]), Path(sys.executable).resolve()]
    result = {str(path): file_identity(path, single_link=False) for path in paths}
    require(result[settings["hia_compiler"]]["sha256"] == COMPILER_SHA, "HIA compiler differs from the pinned emitter")
    return result

def git_snapshot(root, commands, env, prefix):
    outputs = {}
    for name, argv in (
        ("head", ["rev-parse", "--verify", "HEAD"]),
        ("index", ["ls-files", "--stage", "-z"]),
        ("tracked-status", ["status", "--porcelain=v1", "--untracked-files=no"]),
    ):
        outputs[name] = commands.run(prefix + "-git-" + name, ["/usr/bin/git", "--no-optional-locks", *argv], env, timeout=60)
    require(re.fullmatch(rb"[0-9a-f]{40}\n", outputs["head"]) is not None, "Git HEAD is not one exact commit")
    return {"head": outputs["head"].decode().strip(),
            "index": identity(outputs["index"]), "tracked_status": identity(outputs["tracked-status"])}

def initialization_build_binding(rows, metadata, mode, target_root, archive, evidence):
    selected = [row for row in rows if row.get("reason") == "build-script-executed"
                and row.get("package_id") == metadata["boundary"]]
    require(len(selected) == 1, "boundary build-script receipt is absent or duplicated")
    row = selected[0]
    output_dir = Path(row["out_dir"])
    require(output_dir.is_absolute() and output_dir.resolve() == output_dir
            and output_dir.is_relative_to(target_root), "boundary OUT_DIR leaves the dedicated target")
    output_path = regular(output_dir.parent / "output")
    raw = output_path.read_bytes()
    (evidence / "build-script-output.raw").write_bytes(raw)
    cfg = "node_init_io_hia"
    links = [item for item in row.get("linked_libs", []) if "trnm_node_init_io_hia_" in item]
    lines = raw.decode("utf-8").splitlines()
    marker_lines = [line for line in lines if "node_init_io_hia" in line
                    or line.startswith("cargo:metadata=node_init_io=")]
    record = {"event": row, "output": {"path": str(output_path), **identity(raw)},
              "captured_output": str(evidence / "build-script-output.raw")}
    if mode == "default":
        require(cfg not in row.get("cfgs", []) and not links
                and not any(line.startswith(("cargo:rustc-cfg=node_init_io_hia",
                                             "cargo:metadata=node_init_io=",
                                             "cargo:rustc-link-lib=static=trnm_node_init_io_hia_"))
                            for line in lines), "default build selected Node native initialization")
        record["native_selection_absent"] = True
    else:
        require(cfg in row.get("cfgs", []) and links == ["static=" + LIBRARY],
                "selected build cfg or native library differs")
        required = {"cargo:rustc-cfg=" + cfg,
                    "cargo:metadata=node_init_io=selfhost",
                    "cargo:rustc-link-lib=static=" + LIBRARY}
        require(required <= set(lines)
                and all(lines.count(line) == 1 for line in required),
                "selected build stdout lacks the exact cfg/profile/archive binding")
        require(not any(line.startswith("cargo:metadata=node_init_io=")
                        and line != "cargo:metadata=node_init_io=selfhost" for line in marker_lines),
                "selected build metadata names another profile")
        candidates = []
        for item in row.get("linked_paths", []):
            path = Path(item[7:] if item.startswith("native=") else item)
            require(path.is_absolute() and path.resolve() == path and path.is_relative_to(target_root),
                    "native link search path leaves dedicated target")
            candidate = path / ("lib" + LIBRARY + ".a")
            if candidate.exists():
                candidate = regular(candidate)
                if candidate not in candidates:
                    candidates.append(candidate)
        require(len(candidates) == 1, "selected build native archive path is missing or duplicated")
        actual = candidates[0].read_bytes()
        require(actual == archive, "actual linked archive differs from source-bound publication")
        copied = evidence / "linked-native.a"
        copied.write_bytes(actual)
        record["archive"] = {"path": str(candidates[0]), "captured_path": str(copied), **identity(actual)}
    return record

def reviewed_link_searches(mode, event):
    paths = event.get("linked_paths")
    expected = "native=" + event["out_dir"]
    if mode not in ("default", "selected") or not isinstance(paths, list):
        raise ValueError("unreviewed Cargo link search shape")
    if paths == [expected] or mode == "default" and paths == []:
        return list(paths)
    if (mode == "selected" and paths == [expected, expected]
        and "trnm_sqlite_layout_witness" in event.get("cfgs", [])
        and event.get("linked_libs", []).count("static=trnm_sqlite_layout_witness") == 1):
        return [expected]
    if (mode == "selected" and paths == [expected, expected, expected]
        and event.get("cfgs", []).count("trnm_sqlite_layout_witness") == 1
        and event.get("cfgs", []).count("tcp_frame_io_hia") == 1
        and event.get("linked_libs", []).count("static=trnm_sqlite_layout_witness") == 1
        and event.get("linked_libs", []).count("static=trnm_tcp_frame_io") == 1):
        return [expected]
    raise ValueError("unreviewed repeated or distinct Cargo link search path")

def build_binding(rows, metadata, mode, target_root, archive, evidence,
                  directory_archive, directory_manifest):
    selected = [row for row in rows if row.get("reason") == "build-script-executed"
                and row.get("package_id") == metadata["boundary"]]
    require(len(selected) == 1, "boundary build-script receipt is absent or duplicated")
    event = selected[0]
    searches = reviewed_link_searches(mode, event)
    record = initialization_build_binding(rows, metadata, mode, target_root, archive, evidence)
    record["link_search_provenance"] = {
        "actual": list(event["linked_paths"]), "unique": searches,
        "identical_witness_repeat": len(event["linked_paths"]) in (2, 3),
        "identical_tcp_repeat": len(event["linked_paths"]) == 3,
        "actual_event_preserved": True,
    }
    library = "trnm_node_directory_sync_hia_" + directory_manifest["archive"]["sha256"][:16]
    links = [name for name in event.get("linked_libs", [])
             if "trnm_node_directory_sync_hia_" in name]
    output = regular(Path(record["output"]["path"])).read_bytes().decode("utf-8").splitlines()
    prefix = "cargo:rustc-link-lib=static=trnm_node_directory_sync_hia_"
    lines = [line for line in output if line.startswith(prefix)]
    if mode == "default":
        require(not links and not lines, "default build selected directory-sync native archive")
        record["directory_sync"] = {"native_selection_absent": True}
        return record
    expected = "cargo:rustc-link-lib=static=" + library
    require(links == ["static=" + library] and lines == [expected],
            "directory-sync selected library or raw build stdout differs")
    candidates = []
    for search in searches:
        path = Path(search.removeprefix("native="))
        require(path.is_absolute() and path.resolve() == path
                and path.is_relative_to(target_root),
                "directory-sync link search leaves dedicated target")
        candidate = path / ("lib" + library + ".a")
        if candidate.exists():
            candidate = regular(candidate)
            if candidate not in candidates:
                candidates.append(candidate)
    require(len(candidates) == 1, "directory-sync linked archive is missing or duplicated")
    raw = candidates[0].read_bytes()
    require(raw == directory_archive, "actual linked directory-sync archive differs")
    copied = evidence / "linked-directory-native.a"
    copied.write_bytes(raw)
    record["directory_sync"] = {
        "library": library, "archive": {
            "path": str(candidates[0]), "captured_path": str(copied), **identity(raw)},
    }
    return record

def nine_mutation_controls(raw, members):
    """Mutate copies in memory only; no mutant is written or executed."""
    Elf, inspect_elf = NINE.Elf, NINE.inspect_elf
    MEMBERS, PUBLIC, CALLS = NINE.MEMBERS, NINE.PUBLIC, NINE.CALLS
    STEP, CLEANUP_STEP = NINE.STEP, NINE.CLEANUP_STEP
    MARKER_ENTRY, PATH_ENTRY = NINE.MARKER_ENTRY, NINE.PATH_ENTRY
    GUARD_ENTRY, SCHEMA_ENTRY = NINE.GUARD_ENTRY, NINE.SCHEMA_ENTRY
    baseline = inspect_elf(raw, members, "selected")
    parsed = Elf(raw)
    records = []
    for item in baseline["objects"]:
        changed = bytearray(raw)
        changed[item["file_offset"]] ^= 1
        diagnostic = "native text differs: " + item["member"]
        record = exact_refusal(lambda data=bytes(changed): inspect_elf(data, members, "selected"), diagnostic)
        records.append({"name": "complete-text-" + item["member"], "mutation_offset": item["file_offset"],
                        "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
    for item in baseline["objects"]:
        if item["member"] not in CALLS:
            continue
        changed = bytearray(raw)
        offset = item["file_offset"] + CALLS[item["member"]]["offset"]
        changed[offset] ^= 1
        record = exact_refusal(lambda data=bytes(changed): inspect_elf(data, members, "selected"),
                               "native text differs: " + item["member"])
        records.append({"name": "resolved-call-" + item["member"], "mutation_offset": offset,
                        "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
    symtab = parsed.section(".symtab")
    for name in (STEP, PUBLIC[3], *PUBLIC[:3], CLEANUP_STEP, PUBLIC[4], MARKER_ENTRY, PATH_ENTRY, GUARD_ENTRY, SCHEMA_ENTRY):
        symbol = parsed.symbol(name)
        changed = bytearray(raw)
        offset = symtab["offset"] + 24 * symbol["index"]
        struct.pack_into("<I", changed, offset, 0)
        record = exact_refusal(lambda data=bytes(changed): inspect_elf(data, members, "selected"),
                               "ELF symbol missing or duplicated: " + name)
        records.append({"name": "missing-" + name, "mutation_offset": offset,
                        "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
    record = exact_refusal(lambda: inspect_elf(raw, members, "default"),
                           "default ELF contains Node initialization HIA symbols")
    records.append({"name": "selected-elf-as-default", "original_elf": identity(raw), **record})
    first = baseline["objects"][0]
    segment = first["segment"]
    changed = bytearray(raw)
    delta = 1 if segment["offset"] + segment["filesz"] + 1 <= len(raw) else -1
    require(segment["offset"] + delta >= 0, "cannot construct bounded PT_LOAD control")
    struct.pack_into("<Q", changed, segment["header_offset"] + 8, segment["offset"] + delta)
    record = exact_refusal(lambda: inspect_elf(bytes(changed), members, "selected"),
                           "native actual PT_LOAD bytes differ: " + MEMBERS[0])
    records.append({"name": "actual-PT_LOAD-mapping", "mutation_offset": segment["header_offset"] + 8,
                    "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
    require(len(records) == 24 and len({row["name"] for row in records}) == 24,
            "native negative-control roster differs")
    return {"schema": "trnm.node-init-schema.elf-controls.v6", "status": "PASS",
            "cases": records, "mutants_executed": 0, "original_elf_unchanged": identity(raw)}

def metadata_mutation_controls(raw, members):
    """Retain all twenty-four predecessor controls and add five metadata controls."""
    baseline = inspect_elf(raw, members, "selected")
    original = nine_mutation_controls(raw, {name: members[name] for name in NINE.MEMBERS})
    records = list(original["cases"])
    require(len(records) == 24, "retained nine-member negative-control roster differs")
    metadata = {row["member"]: row for row in baseline["objects"] if row["member"] in METADATA_MEMBERS}
    require(tuple(metadata) == METADATA_MEMBERS, "metadata negative-control input roster differs")
    for name, item in metadata.items():
        changed = bytearray(raw)
        changed[item["file_offset"]] ^= 1
        record = exact_refusal(lambda data=bytes(changed): inspect_elf(data, members, "selected"),
                               "native text differs: " + name)
        records.append({"name": "complete-text-" + name, "mutation_offset": item["file_offset"],
                        "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
    item = metadata[METADATA_MEMBERS[1]]
    offset = item["file_offset"] + CALLS[METADATA_MEMBERS[1]]["offset"]
    changed = bytearray(raw)
    changed[offset] ^= 1
    record = exact_refusal(lambda: inspect_elf(bytes(changed), members, "selected"),
                           "native text differs: " + METADATA_MEMBERS[1])
    records.append({"name": "resolved-call-" + METADATA_MEMBERS[1], "mutation_offset": offset,
                    "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
    parsed = Elf(raw)
    symtab = parsed.section(".symtab")
    for name in (METADATA_STEP, METADATA_ENTRY):
        symbol = parsed.symbol(name)
        changed = bytearray(raw)
        offset = symtab["offset"] + 24 * symbol["index"]
        struct.pack_into("<I", changed, offset, 0)
        record = exact_refusal(lambda data=bytes(changed): inspect_elf(data, members, "selected"),
                               "ELF symbol missing or duplicated: " + name)
        records.append({"name": "missing-" + name, "mutation_offset": offset,
                        "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
    require(len(records) == 29 and len({row["name"] for row in records}) == 29,
            "metadata negative-control roster differs")
    return {"schema": "trnm.node-marker-metadata-statx.elf-controls.v1", "status": "PASS",
            "cases": records, "retained_nine_controls": 24, "additional_metadata_controls": 5,
            "mutants_executed": 0, "original_elf_unchanged": identity(raw)}

def open_mutation_controls(raw, members):
    """Retain all twenty-nine controls and add seven nonexecuting open controls."""
    baseline = inspect_elf(raw, members, "selected")
    original = metadata_mutation_controls(raw, members)
    records = list(original["cases"])
    require(len(records) == 29, "retained metadata negative-control roster differs")
    opened = {row["member"]: row for row in baseline["objects"] if row["member"] in OPEN_MEMBERS}
    require(tuple(opened) == OPEN_MEMBERS, "open negative-control input roster differs")
    for name, item in opened.items():
        changed = bytearray(raw)
        changed[item["file_offset"]] ^= 1
        record = exact_refusal(lambda data=bytes(changed): inspect_elf(data, members, "selected"),
                               "native text differs: " + name)
        records.append({"name": "complete-text-" + name, "mutation_offset": item["file_offset"],
                        "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
    item = opened[OPEN_MEMBERS[1]]
    offset = item["file_offset"] + CALLS[OPEN_MEMBERS[1]]["offset"]
    changed = bytearray(raw)
    changed[offset] ^= 1
    record = exact_refusal(lambda: inspect_elf(bytes(changed), members, "selected"),
                           "native text differs: " + OPEN_MEMBERS[1])
    records.append({"name": "resolved-call-" + OPEN_MEMBERS[1], "mutation_offset": offset,
                    "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
    parsed = Elf(raw)
    symtab = parsed.section(".symtab")
    for name in (OPEN_STEP, OPEN_ENTRY):
        symbol = parsed.symbol(name)
        changed = bytearray(raw)
        offset = symtab["offset"] + 24 * symbol["index"]
        struct.pack_into("<I", changed, offset, 0)
        record = exact_refusal(lambda data=bytes(changed): inspect_elf(data, members, "selected"),
                               "ELF symbol missing or duplicated: " + name)
        records.append({"name": "missing-" + name, "mutation_offset": offset,
                        "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
    for name, other in zip(OPEN_MEMBERS, METADATA_MEMBERS):
        changed_members = dict(members)
        changed_members[name] = members[other]
        record = exact_refusal(
            lambda inputs=changed_members: inspect_elf(raw, inputs, "selected"),
            "reviewed native object bytes differ: " + name)
        records.append({"name": "wrong-member-" + name, "replacement_member": other,
                        "original_elf": identity(raw), "original_object": identity(members[name]),
                        "mutant_object": identity(members[other]), **record})
    require(len(records) == 36 and len({row["name"] for row in records}) == 36,
            "open negative-control roster differs")
    return {"schema": "trnm.node-marker-open.elf-controls.v1", "status": "PASS",
            "cases": records, "retained_nine_controls": 24, "retained_metadata_controls": 5,
            "additional_open_controls": 7, "mutants_executed": 0,
            "original_elf_unchanged": identity(raw)}

def path_metadata_mutation_controls(raw, members):
    """Retain all thirty-six controls and add seven nonexecuting pathname controls."""
    baseline = inspect_elf(raw, members, "selected")
    original = open_mutation_controls(raw, members)
    records = list(original["cases"])
    require(len(records) == 36, "retained marker-open negative-control roster differs")
    path_metadata = {row["member"]: row for row in baseline["objects"] if row["member"] in PATH_METADATA_MEMBERS}
    require(tuple(path_metadata) == PATH_METADATA_MEMBERS, "pathname-metadata negative-control input roster differs")
    for name, item in path_metadata.items():
        changed = bytearray(raw)
        changed[item["file_offset"]] ^= 1
        record = exact_refusal(lambda data=bytes(changed): inspect_elf(data, members, "selected"),
                               "native text differs: " + name)
        records.append({"name": "complete-text-" + name, "mutation_offset": item["file_offset"],
                        "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
    item = path_metadata[PATH_METADATA_MEMBERS[1]]
    offset = item["file_offset"] + CALLS[PATH_METADATA_MEMBERS[1]]["offset"]
    changed = bytearray(raw)
    changed[offset] ^= 1
    record = exact_refusal(lambda: inspect_elf(bytes(changed), members, "selected"),
                           "native text differs: " + PATH_METADATA_MEMBERS[1])
    records.append({"name": "resolved-call-" + PATH_METADATA_MEMBERS[1], "mutation_offset": offset,
                    "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
    parsed = Elf(raw)
    symtab = parsed.section(".symtab")
    for name in (PATH_METADATA_STEP, PATH_METADATA_ENTRY):
        symbol = parsed.symbol(name)
        changed = bytearray(raw)
        offset = symtab["offset"] + 24 * symbol["index"]
        struct.pack_into("<I", changed, offset, 0)
        record = exact_refusal(lambda data=bytes(changed): inspect_elf(data, members, "selected"),
                               "ELF symbol missing or duplicated: " + name)
        records.append({"name": "missing-" + name, "mutation_offset": offset,
                        "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
    for name, other in zip(PATH_METADATA_MEMBERS, OPEN_MEMBERS):
        changed_members = dict(members)
        changed_members[name] = members[other]
        record = exact_refusal(
            lambda inputs=changed_members: inspect_elf(raw, inputs, "selected"),
            "reviewed native object bytes differ: " + name)
        records.append({"name": "wrong-member-" + name, "replacement_member": other,
                        "original_elf": identity(raw), "original_object": identity(members[name]),
                        "mutant_object": identity(members[other]), **record})
    require(len(records) == 43 and len({row["name"] for row in records}) == 43,
            "pathname-metadata negative-control roster differs")
    return {"schema": "trnm.node-path-metadata-statx.elf-controls.v1", "status": "PASS",
            "cases": records, "retained_nine_controls": 24, "retained_metadata_controls": 5,
            "retained_open_controls": 7, "additional_path_metadata_controls": 7,
            "mutants_executed": 0,
            "original_elf_unchanged": identity(raw)}

def owner_lock_mutation_controls(raw, members):
    """Retain all forty-three controls and add seven nonexecuting owner-lock controls."""
    baseline = inspect_elf(raw, members, "selected")
    original = path_metadata_mutation_controls(raw, members)
    records = list(original["cases"])
    require(len(records) == 43, "retained pathname-metadata negative-control roster differs")
    owner_lock = {row["member"]: row for row in baseline["objects"] if row["member"] in OWNER_LOCK_MEMBERS}
    require(tuple(owner_lock) == OWNER_LOCK_MEMBERS, "owner-lock negative-control input roster differs")
    for name, item in owner_lock.items():
        changed = bytearray(raw)
        changed[item["file_offset"]] ^= 1
        record = exact_refusal(lambda data=bytes(changed): inspect_elf(data, members, "selected"),
                               "native text differs: " + name)
        records.append({"name": "complete-text-" + name, "mutation_offset": item["file_offset"],
                        "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
    item = owner_lock[OWNER_LOCK_MEMBERS[1]]
    offset = item["file_offset"] + CALLS[OWNER_LOCK_MEMBERS[1]]["offset"]
    changed = bytearray(raw)
    changed[offset] ^= 1
    record = exact_refusal(lambda: inspect_elf(bytes(changed), members, "selected"),
                           "native text differs: " + OWNER_LOCK_MEMBERS[1])
    records.append({"name": "resolved-call-" + OWNER_LOCK_MEMBERS[1], "mutation_offset": offset,
                    "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
    parsed = Elf(raw)
    symtab = parsed.section(".symtab")
    for name in (OWNER_LOCK_STEP, OWNER_LOCK_ENTRY):
        symbol = parsed.symbol(name)
        changed = bytearray(raw)
        offset = symtab["offset"] + 24 * symbol["index"]
        struct.pack_into("<I", changed, offset, 0)
        record = exact_refusal(lambda data=bytes(changed): inspect_elf(data, members, "selected"),
                               "ELF symbol missing or duplicated: " + name)
        records.append({"name": "missing-" + name, "mutation_offset": offset,
                        "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
    for name, other in zip(OWNER_LOCK_MEMBERS, PATH_METADATA_MEMBERS):
        changed_members = dict(members)
        changed_members[name] = members[other]
        record = exact_refusal(
            lambda inputs=changed_members: inspect_elf(raw, inputs, "selected"),
            "reviewed native object bytes differ: " + name)
        records.append({"name": "wrong-member-" + name, "replacement_member": other,
                        "original_elf": identity(raw), "original_object": identity(members[name]),
                        "mutant_object": identity(members[other]), **record})
    require(len(records) == 50 and len({row["name"] for row in records}) == 50,
            "owner-lock negative-control roster differs")
    return {"schema": "trnm.node-owner-lock.elf-controls.v1", "status": "PASS",
            "cases": records, "retained_nine_controls": 24, "retained_metadata_controls": 5,
            "retained_open_controls": 7, "retained_path_metadata_controls": 7,
            "additional_owner_lock_controls": 7,
            "mutants_executed": 0,
            "original_elf_unchanged": identity(raw)}

def create_mutation_controls(raw, members):
    """Retain all fifty controls and add seven nonexecuting marker-create controls."""
    baseline = inspect_elf(raw, members, "selected")
    original = owner_lock_mutation_controls(raw, members)
    records = list(original["cases"])
    require(len(records) == 50, "retained owner-lock negative-control roster differs")
    marker_create = {row["member"]: row for row in baseline["objects"] if row["member"] in CREATE_MEMBERS}
    require(tuple(marker_create) == CREATE_MEMBERS, "marker-create negative-control input roster differs")
    for name, item in marker_create.items():
        changed = bytearray(raw)
        changed[item["file_offset"]] ^= 1
        record = exact_refusal(lambda data=bytes(changed): inspect_elf(data, members, "selected"),
                               "native text differs: " + name)
        records.append({"name": "complete-text-" + name, "mutation_offset": item["file_offset"],
                        "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
    item = marker_create[CREATE_MEMBERS[1]]
    offset = item["file_offset"] + CALLS[CREATE_MEMBERS[1]]["offset"]
    changed = bytearray(raw)
    changed[offset] ^= 1
    record = exact_refusal(lambda: inspect_elf(bytes(changed), members, "selected"),
                           "native text differs: " + CREATE_MEMBERS[1])
    records.append({"name": "resolved-call-" + CREATE_MEMBERS[1], "mutation_offset": offset,
                    "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
    parsed = Elf(raw)
    symtab = parsed.section(".symtab")
    for name in (CREATE_STEP, CREATE_ENTRY):
        symbol = parsed.symbol(name)
        changed = bytearray(raw)
        offset = symtab["offset"] + 24 * symbol["index"]
        struct.pack_into("<I", changed, offset, 0)
        record = exact_refusal(lambda data=bytes(changed): inspect_elf(data, members, "selected"),
                               "ELF symbol missing or duplicated: " + name)
        records.append({"name": "missing-" + name, "mutation_offset": offset,
                        "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
    for name, other in zip(CREATE_MEMBERS, OWNER_LOCK_MEMBERS):
        changed_members = dict(members)
        changed_members[name] = members[other]
        record = exact_refusal(
            lambda inputs=changed_members: inspect_elf(raw, inputs, "selected"),
            "reviewed native object bytes differ: " + name)
        records.append({"name": "wrong-member-" + name, "replacement_member": other,
                        "original_elf": identity(raw), "original_object": identity(members[name]),
                        "mutant_object": identity(members[other]), **record})
    require(len(records) == 57 and len({row["name"] for row in records}) == 57,
            "marker-create negative-control roster differs")
    return {"schema": "trnm.node-marker-create.elf-controls.v1", "status": "PASS",
            "cases": records, "retained_nine_controls": 24, "retained_metadata_controls": 5,
            "retained_open_controls": 7, "retained_path_metadata_controls": 7,
            "retained_owner_lock_controls": 7, "additional_marker_create_controls": 7,
            "mutants_executed": 0,
            "original_elf_unchanged": identity(raw)}

def exists_mutation_controls(raw, members):
    """Retain all fifty-seven controls and add seven nonexecuting path-exists controls."""
    baseline = inspect_elf(raw, members, "selected")
    original = create_mutation_controls(raw, members)
    records = list(original["cases"])
    require(len(records) == 57, "retained marker-create negative-control roster differs")
    path_exists = {row["member"]: row for row in baseline["objects"] if row["member"] in EXISTS_MEMBERS}
    require(tuple(path_exists) == EXISTS_MEMBERS, "path-exists negative-control input roster differs")
    for name, item in path_exists.items():
        changed = bytearray(raw)
        changed[item["file_offset"]] ^= 1
        record = exact_refusal(lambda data=bytes(changed): inspect_elf(data, members, "selected"),
                               "native text differs: " + name)
        records.append({"name": "complete-text-" + name, "mutation_offset": item["file_offset"],
                        "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
    item = path_exists[EXISTS_MEMBERS[1]]
    offset = item["file_offset"] + CALLS[EXISTS_MEMBERS[1]]["offset"]
    changed = bytearray(raw)
    changed[offset] ^= 1
    record = exact_refusal(lambda: inspect_elf(bytes(changed), members, "selected"),
                           "native text differs: " + EXISTS_MEMBERS[1])
    records.append({"name": "resolved-call-" + EXISTS_MEMBERS[1], "mutation_offset": offset,
                    "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
    parsed = Elf(raw)
    symtab = parsed.section(".symtab")
    for name in (EXISTS_STEP, EXISTS_ENTRY):
        symbol = parsed.symbol(name)
        changed = bytearray(raw)
        offset = symtab["offset"] + 24 * symbol["index"]
        struct.pack_into("<I", changed, offset, 0)
        record = exact_refusal(lambda data=bytes(changed): inspect_elf(data, members, "selected"),
                               "ELF symbol missing or duplicated: " + name)
        records.append({"name": "missing-" + name, "mutation_offset": offset,
                        "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
    for name, other in zip(EXISTS_MEMBERS, CREATE_MEMBERS):
        changed_members = dict(members)
        changed_members[name] = members[other]
        record = exact_refusal(
            lambda inputs=changed_members: inspect_elf(raw, inputs, "selected"),
            "reviewed native object bytes differ: " + name)
        records.append({"name": "wrong-member-" + name, "replacement_member": other,
                        "original_elf": identity(raw), "original_object": identity(members[name]),
                        "mutant_object": identity(members[other]), **record})
    require(len(records) == 64 and len({row["name"] for row in records}) == 64,
            "path-exists negative-control roster differs")
    return {"schema": "trnm.node-path-exists.elf-controls.v1", "status": "PASS",
            "cases": records, "retained_nine_controls": 24, "retained_metadata_controls": 5,
            "retained_open_controls": 7, "retained_path_metadata_controls": 7,
            "retained_owner_lock_controls": 7, "retained_marker_create_controls": 7,
            "additional_path_exists_controls": 7,
            "mutants_executed": 0,
            "original_elf_unchanged": identity(raw)}

def mutation_controls(raw, members):
    return names29_mutation_controls(raw, members, lambda data, inputs:
        joint27_mutation_controls(data, inputs, exists_mutation_controls))

def cargo_environment(settings, output, mode, action):
    """Give every artifact-producing action its own immutable target namespace."""
    roles = {"ordinary-build": "ordinary", "unit-build": "unit",
             "integration-build": "integration", "clippy": "clippy"}
    require(action == "metadata" or action in roles, "unapproved Cargo environment action")
    env = environment(settings, output, mode)
    if action != "metadata":
        env["CARGO_TARGET_DIR"] = str(Path(env["CARGO_TARGET_DIR"]) / roles[action])
    return env


def execute_mode(root, output, settings, commands, mode, archive, members,
                 directory_archive, directory_members, directory_manifest,
                 db_archive, db_members, db_manifest,
                 owner_archive, owner_members, owner_manifest,
                 path_archive, path_members, path_manifest,
                 existing_archive, existing_members, existing_manifest):
    env = environment(settings, output, mode)
    for name in ("CARGO_TARGET_DIR", "TMPDIR"):
        Path(env[name]).mkdir(parents=True, mode=0o700, exist_ok=True)
    mode_dir = output / mode
    mode_dir.mkdir(mode=0o700)
    metadata_raw = commands.run(mode + "-metadata", cargo_argv(root, settings["rust_bin"], mode, "metadata"), env)
    metadata = metadata_contract(root, json.loads(metadata_raw), mode)
    save(mode_dir / "cargo-metadata.json", json.loads(metadata_raw))
    artifacts, bindings = {}, []
    actions = {"ordinary": "ordinary-build", "unit": "unit-build", "integration": "integration-build"}
    for role in MODE_ROLES:
        build_env = cargo_environment(settings, output, mode, actions[role])
        Path(build_env["CARGO_TARGET_DIR"]).mkdir(parents=True, mode=0o700, exist_ok=True)
        raw = commands.run(mode + "-" + actions[role], cargo_argv(root, settings["rust_bin"], mode, actions[role]), build_env)
        rows = events(raw)
        path, event = artifact_event(root, rows, metadata, mode, role, Path(build_env["CARGO_TARGET_DIR"]))
        content = path.read_bytes()
        inspection = inspect_elf(content, members, mode)
        directory_inspection = inspect_directory_elf(content, directory_members, mode)
        db_inspection = database.inspect_db_elf(content, db_members, mode)
        owner_inspection = ownermetadata.inspect_owner_elf(content, owner_members, mode)
        path_inspection = pathprimitives.inspect_path_elf(content, path_members, mode)
        existing_inspection = existingowner.inspect_existing_owner_elf(content, existing_members, mode)
        copied = mode_dir / (role + ".elf")
        copied.write_bytes(content)
        copied.chmod(0o700)
        role_evidence = mode_dir / role
        role_evidence.mkdir()
        binding = build_binding(rows, metadata, mode, Path(build_env["CARGO_TARGET_DIR"]),
                                archive, role_evidence, directory_archive, directory_manifest)
        binding["database_metadata"] = database.bind_cargo_archive(
            binding["event"], regular(Path(binding["output"]["path"])).read_bytes(),
            mode, Path(build_env["CARGO_TARGET_DIR"]), db_archive, db_manifest,
            role_evidence, binding["link_search_provenance"]["unique"], regular)
        binding["owner_metadata"] = ownermetadata.bind_cargo_archive(
            binding["event"], regular(Path(binding["output"]["path"])).read_bytes(),
            mode, Path(build_env["CARGO_TARGET_DIR"]), owner_archive, owner_manifest,
            role_evidence, binding["link_search_provenance"]["unique"], regular)
        binding["path_primitives"] = pathprimitives.bind_cargo_archive(
            binding["event"], regular(Path(binding["output"]["path"])).read_bytes(),
            mode, Path(build_env["CARGO_TARGET_DIR"]), path_archive, path_manifest,
            role_evidence, binding["link_search_provenance"]["unique"], regular)
        binding["existing_owner"] = existingowner.bind_cargo_archive(
            binding["event"], regular(Path(binding["output"]["path"])).read_bytes(),
            mode, Path(build_env["CARGO_TARGET_DIR"]), existing_archive, existing_manifest,
            role_evidence, binding["link_search_provenance"]["unique"], regular)
        bindings.append(binding)
        artifacts[role] = {"cargo_path": str(path), "path": str(copied), **identity(content),
                           "cargo_event": event, "inspection": inspection,
                           "directory_inspection": directory_inspection,
                           "database_metadata_inspection": db_inspection,
                           "owner_metadata_inspection": owner_inspection,
                           "path_primitives_inspection": path_inspection,
                           "existing_owner_inspection": existing_inspection}
    unit = artifacts["unit"]["path"]
    integration = artifacts["integration"]["path"]
    unit_roster = commands.run(mode + "-unit-roster", [unit, UNIT_PREFIX, "--list"], env, timeout=120)
    require_roster(unit_roster, (*UNIT_ACTIVE, UNIT_CHILD))
    ignored_roster = commands.run(mode + "-ignored-child-roster",
                                 [unit, "--ignored", "--exact", UNIT_CHILD, "--list"], env, timeout=120)
    require_roster(ignored_roster, (UNIT_CHILD,))
    integration_roster = commands.run(mode + "-integration-roster",
                                     [integration, "--exact", INTEGRATION, "--list"], env, timeout=120)
    require_roster(integration_roster, (INTEGRATION,))
    executed = []
    for number, name in enumerate(UNIT_ACTIVE):
        stdout = commands.run(mode + "-unit-test-" + str(number),
                              [unit, "--exact", name, "--nocapture", "--test-threads=1"], env, timeout=300)
        require_test_pass(stdout, name)
        executed.append(name)
    stdout = commands.run(mode + "-initialization-process-cuts",
                          [integration, "--exact", INTEGRATION, "--nocapture", "--test-threads=1"], env, timeout=300)
    require_test_pass(stdout, INTEGRATION)
    clippy_env = cargo_environment(settings, output, mode, "clippy")
    Path(clippy_env["CARGO_TARGET_DIR"]).mkdir(parents=True, mode=0o700, exist_ok=True)
    clippy = commands.run(mode + "-strict-clippy", cargo_argv(root, settings["rust_bin"], mode, "clippy"), clippy_env)
    clippy_rows = events(clippy)
    for row in clippy_rows:
        if row.get("reason") == "compiler-artifact" and row.get("package_id") == metadata["node"]:
            kind, name = row["target"]["kind"], row["target"]["name"]
            require((kind == ["lib"] and name == "trnm_pon_node")
                    or (kind == ["bin"] and name == "trnm-pon-node")
                    or (kind == ["test"] and name == "native_node"), "Clippy compiled an unapproved Node target")
    return {"mode": mode, "metadata_packages": len(metadata["packages"]),
            "node_features": metadata["features"], "boundary_features": metadata["boundary_features"],
            "artifacts": artifacts, "build_bindings": bindings, "original_unit_roster": list(UNIT_ACTIVE) + [UNIT_CHILD],
            "executed_original_unit_tests": executed, "ignored_child_executed_by_original_parent": True,
            "original_integration_tests": [INTEGRATION], "original_process_cuts": list(CUTS),
            "strict_clippy": "PASS", "scope": "initialization and cold recovery only"}

def store_snapshot(directory, copy_to=None):
    require(directory.is_dir() and directory.resolve() == directory, "CLI store is not a canonical directory")
    entries = {}
    if copy_to is not None:
        copy_to.mkdir(mode=0o700)
    for path in sorted(directory.rglob("*")):
        relative = path.relative_to(directory).as_posix()
        require(path.is_file(), "CLI store contains a nonregular descendant")
        regular(path)
        st = path.stat()
        raw = path.read_bytes()
        item = {"mode": stat.S_IMODE(st.st_mode), "nlink": st.st_nlink, **identity(raw)}
        if copy_to is not None:
            copy = copy_to / relative
            copy.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            copy.write_bytes(raw)
            item["captured_path"] = str(copy)
        entries[relative] = item
    require("native.sqlite" in entries and "owner.lock" in entries
            and "initializing.json" not in entries, "CLI initialization did not close the original marker lifecycle")
    return entries

def comparable_store(entries):
    return {name: {key: row[key] for key in ("mode", "nlink", "bytes", "sha256")} for name, row in entries.items()}

def cli_argv(binary, command, store, backend):
    require(command in ("status", "recover") and backend in CLI_BACKENDS, "unapproved Node CLI operation")
    return [str(binary), command, "--development", "--store", str(store),
            "--state-backend", backend, "--genesis-time", "1", "--workers", "1", "--logical-now", "1800010000"]

def execute_cli(root, output, settings, commands, modes):
    fixtures = output / "cli"
    fixtures.mkdir(mode=0o700)
    observations, stores = [], {}
    for backend in CLI_BACKENDS:
        expected_stdout, expected_files = None, None
        for creator in ("default", "selected"):
            other = "selected" if creator == "default" else "default"
            directory = fixtures / (backend + "-" + creator + "-created")
            directory.mkdir(mode=0o700)
            store = directory / "store"
            for sequence, (profile, command) in enumerate(((creator, "status"), (other, "recover"))):
                env = environment(settings, output, profile)
                binary = Path(modes[profile]["artifacts"]["ordinary"]["path"])
                label = "cli-" + backend + "-" + creator + "-" + command
                before = comparable_store(store_snapshot(store)) if store.exists() else None
                stdout = commands.run(label, cli_argv(binary, command, store, backend), env, timeout=120)
                record = commands.records[-1]
                require(record["stderr"]["bytes"] == 0, "successful initialization CLI wrote stderr")
                parsed = validate_status(stdout)
                observed = store_snapshot(store, directory / ("snapshot-" + str(sequence)))
                compared = comparable_store(observed)
                if expected_stdout is None:
                    expected_stdout, expected_files = stdout, compared
                else:
                    require(stdout == expected_stdout, "original/selected complete initialization stdout differs")
                    require(compared == expected_files, "original/selected complete persistent initialization bytes differ")
                if before is not None:
                    require(compared == before, "cold reopen changed original persistent state bytes")
                observations.append({"label": label, "backend": backend, "profile": profile, "command": command,
                                     "store": str(store), "process_label": record["label"],
                                     "stdout": identity(stdout), "parsed": parsed, "before": before, "after": observed})
                stores[str(store)] = compared
    require(len(observations) == 8, "CLI initialization roster differs")
    return {"schema": "trnm.node-init-marker.initialization-cli.v3", "status": "PASS", "invocations": observations,
            "stores": stores, "complete_stdout_bytes_equal": True, "complete_store_bytes_equal": True,
            "both_cross_profile_cold_reopen_directions": True}

def require_interval(before, after, diagnostic):
    require(before == after, diagnostic)

FINAL_PRODUCT_SELECTION_PIN = {"bytes": 42613, "sha256": "40593fd27a1c9f88c5a394aee45331e9193861a0a9edb8a6ff543949f9f3c82f"}
TCP_BEHAVIOR_TESTS = ("ingress::tcp_frame_composition_tests::eof_and_frame_limits_keep_real_error_identity", "ingress::tcp_frame_composition_tests::exact_read_preserves_partial_buffer_and_final_empty_check", "ingress::tcp_frame_composition_tests::expired_deadline_and_invalid_write_keep_first_error_and_no_bytes", "ingress::tcp_frame_composition_tests::maximum_frame_roundtrip_preserves_allocation_and_payload", "ingress::tcp_frame_composition_tests::os_errors_remain_boxed_io_errors_and_do_not_become_deadline_codes", "ingress::tcp_frame_composition_tests::prefix_body_progress_and_socket_borrow_are_preserved", "ingress::tcp_frame_composition_tests::reference::original_wrappers_preserve_five_second_budget", "ingress::tests::test_slow_partial_frame_cannot_extend_the_absolute_deadline",)

def execute_tcp_scope(root, output, settings, modes, original_commands, fresh_native_refs):
    """Additional behavior tests use this batch's existing, complete Node unit ELFs."""
    path = source_path(root, "hia/platform/final_product_selection_v1/verify.py")
    raw = path.read_bytes()
    require(identity(raw) == FINAL_PRODUCT_SELECTION_PIN, "final selection verifier source differs")
    spec = importlib.util.spec_from_file_location("_combined4fa_final_selection", path)
    audit = importlib.util.module_from_spec(spec)
    exec(compile(raw, str(path), "exec"), audit.__dict__)
    extra_output = output / "tcp-behavior"
    extra_output.mkdir(mode=0o700)
    extra = Commands(root, extra_output)
    result = {"schema": "trnm.fixed4fa.additional-tcp-product-scope.v1", "status": "FAIL",
              "commands": extra.records, "modes": {}, "tests_per_mode": 8,
              "original_44_command_records_reused_or_relabelled": False,
              "existing_current_unit_artifacts_used": True}
    save(extra_output / "initial-result.json", result)
    try:
        for mode in ("default", "selected"):
            unit = modes[mode]["artifacts"]["unit"]["path"]
            env = environment(settings, output, mode)
            listed = extra.run(mode + "-tcp-unit-roster",
                               [unit, "ingress::tcp_frame_composition_tests::", "--list"], env, timeout=120)
            require_roster(listed, TCP_BEHAVIOR_TESTS[:7])
            listed = extra.run(mode + "-original-slow-frame-roster",
                               [unit, "--exact", TCP_BEHAVIOR_TESTS[7], "--list"], env, timeout=120)
            require_roster(listed, TCP_BEHAVIOR_TESTS[7:])
            executed = []
            for index, name in enumerate(TCP_BEHAVIOR_TESTS):
                stdout = extra.run(mode + "-tcp-behavior-" + str(index),
                                   [unit, "--exact", name, "--nocapture", "--test-threads=1"],
                                   env, timeout=300)
                require_test_pass(stdout, name)
                executed.append(name)
            selection = audit.audit_node_mode(root, modes[mode], original_commands, fresh_native_refs)
            result["modes"][mode] = {"executed_tests": executed, "selection_and_loaded_text": selection}
        require(len(extra.records) == 20, "additional TCP command roster differs")
        extra.reread()
        require(path.read_bytes() == raw, "final selection verifier changed during execution")
        result.update(status="PASS_ADDITIONAL_CURRENT_TCP_SCOPE", actual_commands=20,
                      actual_tests=16, selected_native_objects=2,
                      original_44_command_scope_preserved=True)
    except BaseException as error:
        result["error"] = {"type": type(error).__name__, "message": str(error),
                           "traceback": traceback.format_exc()}
        save(extra_output / "result.json", result)
        raise
    save(extra_output / "result.json", result)
    return result

def qualify(root, output, contract_path, contract_sha256):
    root, output, contract_path = Path(root), Path(output), Path(contract_path)
    require(root.is_absolute() and root.resolve() == root, "checkout path is not canonical")
    require(output.is_absolute() and output.parent.resolve() == output.parent and not output.exists(),
            "qualification output must be a fresh canonical directory")
    require(not output.is_relative_to(root), "qualification output must be outside the checkout")
    output.mkdir(mode=0o700)
    commands = Commands(root, output)
    report = {"schema": SCHEMA, "status": "FAIL", "whole_node_qualified": False,
              "production_activation": False, "research_targets_executed": 0, "node_cleanup_qualified": False,
              "node_marker_validation_qualified": False, "node_path_validation_qualified": False,
              "node_guard_validation_qualified": False, "node_schema_validation_qualified": False,
              "node_directory_sync_qualified": False, "node_marker_metadata_statx_qualified": False,
              "node_marker_open_qualified": False, "node_path_metadata_statx_qualified": False,
              "node_owner_lock_qualified": False, "node_marker_create_qualified": False,
              "node_path_exists_qualified": False,
              "node_directory_permissions_qualified": False,
              "node_directory_create_all_qualified": False,
              "node_directory_metadata_statx_qualified": False,
              "node_directory_names_qualified": False, "node_db_metadata_statx_qualified": False,
              "node_owner_metadata_statx_qualified": False, "node_path_primitives_qualified": False,
              "node_canonicalize_qualified": False, "node_existing_owner_lock_qualified": False,
              "node_existing_io_routing_qualified": False, "tcp_frame_io_qualified": False,
              "root": str(root), "output": str(output), "modes": {}, "commands": commands.records}
    before = None
    try:
        require(Path(__file__).resolve() == root / PLATFORM / "qualify.py", "qualifier must be the bound checkout source")
        raw_contract = regular(contract_path).read_bytes()
        require(identity(raw_contract)["sha256"] == contract_sha256, "qualification source contract identity differs")
        contract = json.loads(raw_contract)
        report["source_contract"] = {"path": str(contract_path), **identity(raw_contract)}
        require(platform.system() == "Linux" and platform.machine() == "x86_64"
                and struct.calcsize("P") == 8 and sys.byteorder == "little", "unsupported qualification platform")
        settings = contract["environment"]
        manifest_raw = source_path(root, MANIFEST).read_bytes()
        manifest = json.loads(manifest_raw)
        archive, members = validate_archive(source_path(root, HEX).read_bytes(), manifest)
        directory_manifest_raw = source_path(root, DIRECTORY_MANIFEST).read_bytes()
        directory_manifest = json.loads(directory_manifest_raw)
        directory_archive, directory_members = validate_directory_archive(
            source_path(root, DIRECTORY_HEX).read_bytes(), directory_manifest)
        db_manifest_raw = source_path(root, database.DB_MANIFEST_PATH).read_bytes()
        db_manifest = json.loads(db_manifest_raw)
        db_archive, db_members = database.validate_db_archive(
            source_path(root, database.DB_HEX_PATH).read_bytes(), db_manifest)
        require(source_path(root, database.DB_BINDING_PATH).read_bytes()
                == database.render_binding(db_manifest_raw),
                "database metadata generated Rust binding differs")
        owner_manifest_raw = source_path(root, ownermetadata.OWNER_MANIFEST_PATH).read_bytes()
        owner_manifest = json.loads(owner_manifest_raw)
        owner_archive, owner_members = ownermetadata.validate_owner_archive(
            source_path(root, ownermetadata.OWNER_HEX_PATH).read_bytes(), owner_manifest)
        require(source_path(root, ownermetadata.OWNER_BINDING_PATH).read_bytes()
                == ownermetadata.render_binding(owner_manifest_raw),
                "owner metadata generated Rust binding differs")
        path_manifest_raw = source_path(root, pathprimitives.PATH_MANIFEST_PATH).read_bytes()
        path_manifest = json.loads(path_manifest_raw)
        path_archive, path_members = pathprimitives.validate_path_archive(
            source_path(root, pathprimitives.PATH_HEX_PATH).read_bytes(), path_manifest)
        require(source_path(root, pathprimitives.PATH_BINDING_PATH).read_bytes()
                == pathprimitives.render_binding(path_manifest_raw),
                "path primitives generated Rust binding differs")
        existing_manifest_raw = source_path(root, existingowner.EXISTING_OWNER_MANIFEST_PATH).read_bytes()
        existing_manifest = json.loads(existing_manifest_raw)
        existing_archive, existing_members = existingowner.validate_existing_owner_archive(
            source_path(root, existingowner.EXISTING_OWNER_HEX_PATH).read_bytes(), existing_manifest)
        require(source_path(root, existingowner.EXISTING_OWNER_BINDING_PATH).read_bytes()
                == existingowner.render_binding(existing_manifest_raw),
                "existing owner generated Rust binding differs")
        before = validate_source_contract(root, contract, manifest, directory_manifest,
                                          db_manifest, owner_manifest, path_manifest, existing_manifest)
        report["source_before"] = before
        tools_before = tool_snapshot(settings)
        require(tools_before == contract["tools"], "qualification tool identities differ")
        report["tools_before"] = tools_before
        report["archive"] = identity(archive)
        report["native_manifest"] = identity(manifest_raw)
        report["directory_archive"] = identity(directory_archive)
        report["directory_manifest"] = identity(directory_manifest_raw)
        report["database_metadata_archive"] = identity(db_archive)
        report["database_metadata_manifest"] = identity(db_manifest_raw)
        report["db_metadata_consumer_binding"] = contract["db_metadata_consumer_binding"]
        report["owner_metadata_archive"] = identity(owner_archive)
        report["owner_metadata_manifest"] = identity(owner_manifest_raw)
        report["owner_metadata_consumer_binding"] = contract["owner_metadata_consumer_binding"]
        report["path_primitives_archive"] = identity(path_archive)
        report["path_primitives_manifest"] = identity(path_manifest_raw)
        report["path_primitives_consumer_binding"] = contract["path_primitives_consumer_binding"]
        report["existing_owner_archive"] = identity(existing_archive)
        report["existing_owner_manifest"] = identity(existing_manifest_raw)
        report["existing_owner_consumer_binding"] = contract["existing_owner_consumer_binding"]
        report["existing_io_consumer_binding"] = contract["existing_io_consumer_binding"]
        report["merged_source_binding"] = contract["merged_source_binding"]
        report["metadata_consumer_binding"] = contract["metadata_consumer_binding"]
        report["open_consumer_binding"] = contract["open_consumer_binding"]
        report["path_metadata_consumer_binding"] = contract["path_metadata_consumer_binding"]
        report["owner_lock_consumer_binding"] = contract["owner_lock_consumer_binding"]
        report["create_consumer_binding"] = contract["create_consumer_binding"]
        report["exists_consumer_binding"] = contract["exists_consumer_binding"]
        report["directory_permissions_consumer_binding"] = contract["directory_permissions_consumer_binding"]
        report["directory_create_all_consumer_binding"] = contract["directory_create_all_consumer_binding"]
        report["directory_metadata_consumer_binding"] = contract["directory_metadata_consumer_binding"]
        report["directory_names_consumer_binding"] = contract["directory_names_consumer_binding"]
        report["source_modes_before"] = contract["source_modes"]
        base_env = environment(settings, output, "default")
        Path(base_env["TMPDIR"]).mkdir(parents=True, mode=0o700)
        git_before = git_snapshot(root, commands, base_env, "before")
        require(git_before == contract["git"], "checkout commit/index differs from reviewed contract")
        require(git_before["head"] == contract["actual_parent"]["commit"],
                "qualification HEAD differs from admitted remote parent")
        report["actual_parent"] = contract["actual_parent"]
        report["git_before"] = git_before
        commands.run("original-project-preflight", ["/usr/bin/bash", "scripts/project-preflight.sh", "--dev"], base_env, timeout=120)
        version = commands.run("rustc-version", [str(Path(settings["rust_bin"]) / "rustc"), "-vV"], base_env, timeout=60)
        require(b"release: 1.95.0\n" in version and b"host: x86_64-unknown-linux-gnu\n" in version,
                "Rust version or target differs")
        commands.run("versioned-binding-regressions",
                     [sys.executable, "-B", "-m", "unittest", "-v",
                      "hia.tests.test_node_directory_sync_qualification",
                      "hia.tests.test_node_initialization_current_qualification"], base_env, timeout=600)
        report["binding_regressions"] = require_binding_regressions(commands.records[-1])
        for mode in ("default", "selected"):
            report["modes"][mode] = execute_mode(
                root, output, settings, commands, mode, archive, members,
                directory_archive, directory_members, directory_manifest,
                db_archive, db_members, db_manifest,
                owner_archive, owner_members, owner_manifest,
                path_archive, path_members, path_manifest,
                existing_archive, existing_members, existing_manifest)
        report["additional_tcp_scope"] = execute_tcp_scope(
            root, output, settings, report["modes"], commands.records, contract["fresh_native_refs"])
        selected = Path(report["modes"]["selected"]["artifacts"]["ordinary"]["path"]).read_bytes()
        report["elf_controls"] = mutation_controls(selected, members)
        report["directory_elf_controls"] = directory_mutation_controls(selected, directory_members)
        report["database_metadata_elf_controls"] = database.db_mutation_controls(selected, db_members)
        report["owner_metadata_elf_controls"] = ownermetadata.owner_mutation_controls(selected, owner_members)
        report["path_primitives_elf_controls"] = pathprimitives.path_mutation_controls(selected, path_members)
        report["existing_owner_elf_controls"] = existingowner.existing_owner_mutation_controls(selected, existing_members)
        commands.run("scoped-rustfmt", [str(Path(settings["rust_bin"]) / "rustfmt"), "--edition", "2021",
                     "--config", "skip_children=true", "--check", *[str(root / path) for path in RUSTFMT_PATHS]], base_env)
        report["scoped_rustfmt"] = "PASS"
        report["cli"] = execute_cli(root, output, settings, commands, report["modes"])
        after = snapshot(root, before)
        require_interval(before, after, "source bytes changed during qualification")
        report["source_after"] = after
        report["source_modes_after"] = mode_snapshot(root, before)
        require_interval(contract["source_modes"], report["source_modes_after"],
                         "source modes changed during qualification")
        require_interval(contract["merged_source_binding"], current_binding(root),
                         "merged source projection changed during qualification")
        require_interval(contract["metadata_consumer_binding"], metadata_consumer_binding(root),
                         "metadata consumer binding changed during qualification")
        require_interval(contract["open_consumer_binding"], open_consumer_binding(root),
                         "open consumer binding changed during qualification")
        require_interval(contract["path_metadata_consumer_binding"], path_metadata_consumer_binding(root),
                         "pathname-metadata consumer binding changed during qualification")
        require_interval(contract["owner_lock_consumer_binding"], owner_lock_consumer_binding(root),
                         "owner-lock consumer binding changed during qualification")
        require_interval(contract["create_consumer_binding"], create_consumer_binding(root),
                         "marker-create consumer binding changed during qualification")
        require_interval(contract["exists_consumer_binding"], exists_consumer_binding(root),
                         "path-exists consumer binding changed during qualification")
        require_interval(contract["directory_permissions_consumer_binding"], directory_permissions_consumer_binding(root),
                         "directory_permissions_consumer_binding changed during qualification")
        require_interval(contract["directory_create_all_consumer_binding"], directory_create_all_consumer_binding(root),
                         "directory_create_all_consumer_binding changed during qualification")
        require_interval(contract["directory_metadata_consumer_binding"], directory_metadata_consumer_binding(root),
                         "directory_metadata_consumer_binding changed during qualification")
        require_interval(contract["db_metadata_consumer_binding"], db_metadata_consumer_binding(root),
                         "database metadata consumer binding changed during qualification")
        require_interval(contract["owner_metadata_consumer_binding"], owner_metadata_consumer_binding(root),
                         "owner metadata/entry consumer binding changed during qualification")
        require_interval(contract["path_primitives_consumer_binding"], path_primitives_consumer_binding(root),
                         "path primitives/canonicalize consumer binding changed during qualification")
        require_interval(contract["existing_owner_consumer_binding"], existing_owner_consumer_binding(root),
                         "existing-only owner consumer binding changed during qualification")
        require_interval(contract["existing_io_consumer_binding"], existing_io_consumer_binding(root),
                         "six-layer existing I/O consumer source changed during qualification")
        report["tools_after"] = tool_snapshot(settings)
        require_interval(tools_before, report["tools_after"], "tool bytes changed during qualification")
        report["git_after"] = git_snapshot(root, commands, base_env, "after")
        require_interval(git_before, report["git_after"], "Git HEAD/index changed during qualification")
        for mode in report["modes"].values():
            for role, artifact in mode["artifacts"].items():
                expected = {key: artifact[key] for key in ("bytes", "sha256")}
                require(file_identity(Path(artifact["path"])) == expected
                        and file_identity(Path(artifact["cargo_path"]), single_link=False) == expected,
                        "actual or copied Cargo executable changed")
                inspect_elf(Path(artifact["path"]).read_bytes(), members, mode["mode"])
                inspect_directory_elf(Path(artifact["path"]).read_bytes(), directory_members, mode["mode"])
                database.inspect_db_elf(Path(artifact["path"]).read_bytes(), db_members, mode["mode"])
                ownermetadata.inspect_owner_elf(Path(artifact["path"]).read_bytes(), owner_members, mode["mode"])
                pathprimitives.inspect_path_elf(Path(artifact["path"]).read_bytes(), path_members, mode["mode"])
                existingowner.inspect_existing_owner_elf(Path(artifact["path"]).read_bytes(), existing_members, mode["mode"])
            for binding in mode["build_bindings"]:
                require(file_identity(Path(binding["output"]["path"])) ==
                        {key: binding["output"][key] for key in ("bytes", "sha256")},
                        "actual build-script stdout changed")
                require(file_identity(Path(binding["captured_output"])) ==
                        {key: binding["output"][key] for key in ("bytes", "sha256")},
                        "captured build-script stdout changed")
                if "archive" in binding:
                    item = binding["archive"]
                    require(Path(item["path"]).read_bytes() == archive
                            and Path(item["captured_path"]).read_bytes() == archive, "linked archive changed")
                if "archive" in binding["directory_sync"]:
                    item = binding["directory_sync"]["archive"]
                    require(regular(Path(item["path"])).read_bytes() == directory_archive
                            and regular(Path(item["captured_path"])).read_bytes() == directory_archive,
                            "linked directory-sync archive changed")
                if "archive" in binding["database_metadata"]:
                    item = binding["database_metadata"]["archive"]
                    require(regular(Path(item["path"])).read_bytes() == db_archive
                            and regular(Path(item["captured_path"])).read_bytes() == db_archive,
                            "linked database metadata archive changed")
                if "archive" in binding["owner_metadata"]:
                    item = binding["owner_metadata"]["archive"]
                    require(regular(Path(item["path"])).read_bytes() == owner_archive
                            and regular(Path(item["captured_path"])).read_bytes() == owner_archive,
                            "linked owner metadata archive changed")
                if "archive" in binding["path_primitives"]:
                    item = binding["path_primitives"]["archive"]
                    require(regular(Path(item["path"])).read_bytes() == path_archive
                            and regular(Path(item["captured_path"])).read_bytes() == path_archive,
                            "linked path primitives archive changed")
                if "archive" in binding["existing_owner"]:
                    item = binding["existing_owner"]["archive"]
                    require(regular(Path(item["path"])).read_bytes() == existing_archive
                            and regular(Path(item["captured_path"])).read_bytes() == existing_archive,
                            "linked existing owner archive changed")
        for path, expected in report["cli"]["stores"].items():
            require(comparable_store(store_snapshot(Path(path))) == expected, "final CLI store bytes changed")
        for call in report["cli"]["invocations"]:
            for item in call["after"].values():
                require(file_identity(Path(item["captured_path"])) == {key: item[key] for key in ("bytes", "sha256")},
                        "captured CLI store file changed")
        commands.reread()
        require(len(commands.records) == 44, "original merged command roster differs")
        require(regular(contract_path).read_bytes() == raw_contract, "source contract changed during qualification")
        report.update(status="PASS", node_initialization_qualified=True, node_cleanup_qualified=True,
                      node_marker_validation_qualified=True, node_path_validation_qualified=True,
                      node_guard_validation_qualified=True, node_schema_validation_qualified=True,
                      node_directory_sync_qualified=True, node_marker_metadata_statx_qualified=True,
                      node_marker_open_qualified=True, node_path_metadata_statx_qualified=True,
                      node_owner_lock_qualified=True, node_marker_create_qualified=True,
                      node_path_exists_qualified=True,
                      node_directory_permissions_qualified=True,
                      node_directory_create_all_qualified=True,
                      node_directory_metadata_statx_qualified=True,
                      node_directory_names_qualified=True, node_db_metadata_statx_qualified=True,
                      node_owner_metadata_statx_qualified=True,
                      node_path_primitives_qualified=True, node_canonicalize_qualified=True,
                      node_existing_owner_lock_qualified=True, node_existing_io_routing_qualified=True,
                      tcp_frame_io_qualified=True, additional_tcp_archive_members_verified=2,
                      original_command_count=44, additional_command_count=20, total_command_count=64,
                      std_private_cache_shared=False, whole_process_std_error_history_equivalent=False,
                      original_tests_per_profile=5, original_ignored_child_in_unit_roster=1,
                      actual_cli_invocations=8, actual_cargo_artifacts=6,
                      full_archive_members_verified=49, initialization_archive_members_verified=29,
                      database_metadata_archive_members_verified=2,
                      owner_metadata_archive_members_verified=2,
                      path_primitives_archive_members_verified=12,
                      existing_owner_archive_members_verified=2,
                      directory_archive_members_verified=2, predecessor_three_members_unchanged=True,
                      predecessor_five_members_unchanged=True, predecessor_six_members_unchanged=True,
                      predecessor_seven_members_unchanged=True, predecessor_eight_members_unchanged=True,
                      predecessor_nine_members_unchanged=True, predecessor_eleven_members_unchanged=True,
                      predecessor_thirteen_members_unchanged=True, predecessor_fifteen_members_unchanged=True,
                      predecessor_seventeen_members_unchanged=True,
                      predecessor_nineteen_members_unchanged=True,
                      predecessor_twentyone_members_unchanged=True,
                      predecessor_twentyseven_members_unchanged=True,
                      source_interval_unchanged=True,
                      native_interval_unchanged=True, whole_node_qualified=False)
    except BaseException as error:
        report["error"] = {"type": type(error).__name__, "message": str(error),
                           "traceback": traceback.format_exc()}
        report["node_initialization_qualified"] = False
        if before is not None:
            try:
                report["source_after_failure"] = snapshot(root, before)
                report["source_interval_unchanged"] = report["source_after_failure"] == before
            except BaseException as later:
                report["source_after_failure_error"] = type(later).__name__ + ": " + str(later)
        save(output / "result.json", report)
        raise
    save(output / "result.json", report)
    return report

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--source-contract", required=True, type=Path)
    parser.add_argument("--source-contract-sha256", required=True)
    args = parser.parse_args()
    require(re.fullmatch(r"[0-9a-f]{64}", args.source_contract_sha256) is not None, "invalid source contract digest")
    result = qualify(args.root, args.output, args.source_contract, args.source_contract_sha256)
    print(json.dumps({"status": result["status"], "report": str(args.output / "result.json"),
                      "whole_node_qualified": False}, sort_keys=True))

if __name__ == "__main__":
    main()
