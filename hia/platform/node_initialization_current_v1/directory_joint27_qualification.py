"""Qualification of three ordinary directory leaves on the actual joint27 sources.

This module checks source bindings and ELF bytes. It never executes a native
entry, changes a product command, or admits a published parent by itself.
"""
from __future__ import annotations
from pathlib import Path
import struct

import directory_joint27_source as source
from node_init_elf import (DIRECTORY_LEAVES, EXISTS_MEMBERS, CALLS, Elf,
                           exact_refusal, identity, inspect_elf, require)

LEAF_SCHEMAS = {
    "permissions": "trnm.node-directory-permissions.consumer-binding.v1",
    "mkdir": "trnm.node-directory-create-all.consumer-binding.v1",
    "metadata": "trnm.node-directory-metadata-statx.consumer-binding.v1",
}
LEAF_FACTS = {
    "permissions": {
        "ordinary_initialization_only": True,
        "mode_0700_after_creation": True,
        "follow_symlinks_and_kernel_errno": True,
        "no_eintr_retry": True,
        "default_and_nonordinary_routes_preserved": True,
    },
    "mkdir": {
        "ordinary_initialization_only": True,
        "original_ancestor_order_and_existing_directory_handling": True,
        "mode_0777_subject_to_umask": True,
        "completed_parent_creation_is_not_rolled_back": True,
        "no_eintr_retry": True,
        "default_and_nonordinary_routes_preserved": True,
    },
    "metadata": {
        "ordinary_initialization_only": True,
        "no_follow_path_observation": True,
        "full_u64_device_inode_and_links": True,
        "statx_probe_and_newfstatat_fallback": True,
        "private_availability_cache": True,
        "no_eintr_retry": True,
        "default_and_nonordinary_routes_preserved": True,
    },
}

def consumer_binding(root, leaf_name):
    require(leaf_name in LEAF_SCHEMAS, "unknown joint27 directory leaf")
    root = Path(root)
    proof = source.source_binding(root)
    require(proof["schema"] == "trnm.node-directory-joint27.source-binding.v1"
            and proof["one_actual_git_parent_only"] is True
            and proof["complete_source_gaps_and_roundtrip_verified"] is True
            and proof["current_inputs_are_actual_source_bytes"] is True
            and proof["bound_source_bytes_and_modes_unchanged"] is True,
            "directory leaf requires the complete actual joint source binding")
    stages = proof["derived_source_stages"]
    require([stage["name"] for stage in stages] == ["permissions", "mkdir", "metadata"]
            and all(stage["is_git_parent"] is False
                    and stage["full_source_inverse_verified"] is True for stage in stages),
            "directory derived-stage source order differs")
    selected = next(stage for stage in stages if stage["name"] == leaf_name)
    return {
        "schema": LEAF_SCHEMAS[leaf_name], "leaf": leaf_name,
        "sources": proof["sources"], "source_modes": proof["source_modes"],
        "joint_source_binding": proof, "derived_stage": selected,
        "actual_parent": proof["actual_published_parent"],
        "only_the_published_pathexists21_is_a_git_parent": True,
        **LEAF_FACTS[leaf_name],
        "source_interval_unchanged": True,
        "shared_std_statx_cache_claimed": False,
        "libc_interposition_equivalence_claimed": False,
        "whole_process_error_history_equivalence_claimed": False,
        "product_qualification_claim": False,
    }

def recover_twentyone_consumers(current_sources):
    # The immutable contract belongs to this loaded checkout. Local negative
    # consumer fixtures still present exactly the current bound consumer bytes.
    return source.recover_actual_parent(current_sources)

def mutation_controls(raw, members, retained):
    baseline = inspect_elf(raw, members, "selected")
    original = retained(raw, members)
    records = list(original["cases"])
    require(len(records) == 64 and original["mutants_executed"] == 0,
            "retained path-exists negative-control roster differs")
    for leaf in DIRECTORY_LEAVES:
        selected = {row["member"]: row for row in baseline["objects"]
                    if row["member"] in leaf["members"]}
        require(tuple(selected) == tuple(leaf["members"]),
                "directory negative-control input roster differs")
        for name, item in selected.items():
            changed = bytearray(raw)
            changed[item["file_offset"]] ^= 1
            record = exact_refusal(
                lambda data=bytes(changed): inspect_elf(data, members, "selected"),
                "native text differs: " + name)
            records.append({"name": "complete-text-" + name,
                            "mutation_offset": item["file_offset"],
                            "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
        transport = leaf["members"][1]
        item = selected[transport]
        offset = item["file_offset"] + CALLS[transport]["offset"]
        changed = bytearray(raw)
        changed[offset] ^= 1
        record = exact_refusal(
            lambda data=bytes(changed): inspect_elf(data, members, "selected"),
            "native text differs: " + transport)
        records.append({"name": "resolved-call-" + transport, "mutation_offset": offset,
                        "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
        parsed = Elf(raw)
        symtab = parsed.section(".symtab")
        for name in (leaf["step"], leaf["entry"]):
            symbol = parsed.symbol(name)
            changed = bytearray(raw)
            offset = symtab["offset"] + 24 * symbol["index"]
            struct.pack_into("<I", changed, offset, 0)
            record = exact_refusal(
                lambda data=bytes(changed): inspect_elf(data, members, "selected"),
                "ELF symbol missing or duplicated: " + name)
            records.append({"name": "missing-" + name, "mutation_offset": offset,
                            "original_elf": identity(raw), "mutant": identity(bytes(changed)), **record})
        for name, other in zip(leaf["members"], EXISTS_MEMBERS):
            changed_members = dict(members)
            changed_members[name] = members[other]
            record = exact_refusal(
                lambda inputs=changed_members: inspect_elf(raw, inputs, "selected"),
                "reviewed native object bytes differ: " + name)
            records.append({"name": "wrong-member-" + name, "replacement_member": other,
                            "original_elf": identity(raw), "original_object": identity(members[name]),
                            "mutant_object": identity(members[other]), **record})
    require(len(records) == 85 and len({row["name"] for row in records}) == 85,
            "joint27 negative-control roster differs")
    return {
        **original, "schema": "trnm.node-directory-joint27.elf-controls.v1",
        "status": "PASS", "cases": records,
        "retained_initialization_controls": 64,
        "additional_directory_permissions_controls": 7,
        "additional_directory_create_all_controls": 7,
        "additional_directory_metadata_controls": 7,
        "mutants_executed": 0, "original_elf_unchanged": identity(raw),
    }
