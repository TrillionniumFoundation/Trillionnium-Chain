"""Source and ELF qualification for Names29 and the retained three directory leaves.

All consumer checks bind current29 bytes. Historical joint27 stages are applied
only to the complete recovered27 consumers, never to current29 as if it were27.
No native entry or product command executes in this module.
"""
from __future__ import annotations
from pathlib import Path
import struct

import directory_names29_source as source
import directory_joint27_source as parent_source
import directory_joint27_qualification as retained_directory
from node_init_elf import (NAMES_LEAF, DIRECTORY_METADATA_MEMBERS, CALLS, Elf,
                           exact_refusal, identity, inspect_elf, require)

LEAF_SCHEMAS = retained_directory.LEAF_SCHEMAS
LEAF_FACTS = retained_directory.LEAF_FACTS
NAMES_FACTS = {
    "ordinary_initialization_only": True,
    "only_second_initialization_enumeration_selected": True,
    "default_nonordinary_and_policy_enumeration_preserved": True,
    "directory_record_decisions_in_hia": True,
    "arbitrary_unix_name_bytes_preserved": True,
    "existing_guard_order_and_error_propagation_preserved": True,
    "owned_iterator_descriptor_closed_once_on_drop": True,
    "read_error_returned_once_then_fused": True,
    "entry_metadata_queries_unchanged": True,
}

def _current_proof(root):
    root = Path(root)
    proof = source.source_binding(root)
    require(proof["schema"] == "trnm.node-directory-names29.source-binding.v1"
            and proof["one_actual_git_parent_only"] is True
            and proof["complete_source_gaps_and_roundtrip_verified"] is True
            and proof["current_inputs_are_actual_source_bytes"] is True
            and proof["bound_source_bytes_and_modes_unchanged"] is True,
            "Names consumer requires its complete actual source binding")
    require(len(proof["sources"]) == len(proof["source_modes"]) == 71
            and len(proof["retained_parent_sources"]) == 38
            and proof["inherited_directory_stages"] == ["permissions", "mkdir", "metadata"],
            "Names complete current/retained source roster differs")
    require(proof["db_metadata_source_transition"]["complete_source_inverses_verified"] is True
            and proof["db_metadata_source_transition"]["store_layer_order"]
                == ["names29", "db_metadata", "namespace"],
            "Names database/namespace source inverse is incomplete")
    stages = proof["derived_source_stages"]
    require(len(stages) == 1 and stages[0]["name"] == "names"
            and stages[0]["is_git_parent"] is False
            and stages[0]["full_source_inverse_verified"] is True,
            "Names derived-stage source contract differs")
    return root, proof

def recover_twentyone_consumers(current_sources, *, root=source.ROOT):
    recovered27 = source.recover_actual_parent(current_sources, root=root)
    return parent_source.recover_actual_parent(recovered27, root=root)

def _inherited_view(root, proof):
    value = source.bound_contract(root)
    current = {path: source.regular(root / path, pin["mode"])
               for path, pin in value["current_consumers"].items()}
    require({path: {**identity(raw), "mode": value["current_consumers"][path]["mode"]}
             for path, raw in current.items()} ==
            {path: {**proof["sources"][path], "mode": proof["source_modes"][path]}
             for path in current}, "Names actual consumer bytes changed")
    recovered27 = source.recover_actual_parent(current, root=root)
    inherited = parent_source.bound_contract(root)
    require({path: {**identity(raw), "mode": inherited["current_consumers"][path]["mode"]}
             for path, raw in recovered27.items()} == proof["recovered_parent_consumers"],
            "Names recovered consumers differ from the retained actual27 contract")
    recovered21, inverse = parent_source._stages(recovered27, inherited, "inverse")
    repeated27, forward = parent_source._stages(recovered21, inherited, "forward")
    require(repeated27 == recovered27 and [row["name"] for row in forward] ==
            ["permissions", "mkdir", "metadata"]
            and all(row["is_git_parent"] is False and row["full_source_inverse_verified"] is True
                    for row in forward + inverse),
            "retained three directory stages did not close their full source roundtrip")
    require(source.source_binding(root) == proof, "Names bound source interval changed")
    return {
        "schema": "trnm.node-directory-names29.inherited-directory-source-view.v1",
        "recovered_actual27_consumers": proof["recovered_parent_consumers"],
        "retained_actual27_sources": proof["retained_parent_sources"],
        "historical_actual21_parent": inherited["actual_published_parent"],
        "historical_parent_qualification_evidence": inherited["parent_qualification_evidence"],
        "recovered_actual21_consumers": {path: {**identity(raw),
            "mode": inherited["parent_consumers"][path]["mode"]} for path, raw in recovered21.items()},
        "derived_source_stages": forward, "inverse_source_stages": inverse,
        "derived_views_are_git_parents": False,
        "current29_bytes_used_as_historical27": False,
        "full_three_stage_inverse_verified": True,
    }

def consumer_binding(root, leaf_name):
    require(leaf_name in LEAF_SCHEMAS, "unknown inherited joint27 directory leaf")
    root, proof = _current_proof(root)
    inherited = _inherited_view(root, proof)
    selected = next(row for row in inherited["derived_source_stages"] if row["name"] == leaf_name)
    return {
        "schema": LEAF_SCHEMAS[leaf_name], "leaf": leaf_name,
        "sources": proof["sources"], "source_modes": proof["source_modes"],
        "names_source_binding": proof, "inherited_directory_source_view": inherited,
        "derived_stage": selected, "actual_parent": proof["actual_published_parent"],
        "only_the_published_directory_joint27_is_a_git_parent": True,
        **LEAF_FACTS[leaf_name], "source_interval_unchanged": True,
        "shared_std_statx_cache_claimed": False,
        "libc_interposition_equivalence_claimed": False,
        "whole_process_error_history_equivalence_claimed": False,
        "product_qualification_claim": False,
    }

def names_consumer_binding(root):
    root, proof = _current_proof(root)
    inherited = _inherited_view(root, proof)
    return {
        "schema": "trnm.node-directory-names.consumer-binding.v1", "leaf": "names",
        "sources": proof["sources"], "source_modes": proof["source_modes"],
        "names_source_binding": proof, "inherited_directory_source_view": inherited,
        "derived_stage": proof["derived_source_stages"][0],
        "actual_parent": proof["actual_published_parent"],
        "only_the_published_directory_joint27_is_a_git_parent": True,
        **NAMES_FACTS, "source_interval_unchanged": True,
        "libc_interposition_equivalence_claimed": False,
        "whole_process_error_history_equivalence_claimed": False,
        "product_qualification_claim": False,
    }

def mutation_controls(raw, members, retained):
    baseline = inspect_elf(raw, members, "selected")
    original = retained(raw, members)
    records = list(original["cases"])
    require(len(records) == 85 and original["mutants_executed"] == 0,
            "retained joint27 negative-control roster differs")
    for leaf in (NAMES_LEAF,):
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
        for name, other in zip(leaf["members"], DIRECTORY_METADATA_MEMBERS):
            changed_members = dict(members)
            changed_members[name] = members[other]
            record = exact_refusal(
                lambda inputs=changed_members: inspect_elf(raw, inputs, "selected"),
                "reviewed native object bytes differ: " + name)
            records.append({"name": "wrong-member-" + name, "replacement_member": other,
                            "original_elf": identity(raw), "original_object": identity(members[name]),
                            "mutant_object": identity(members[other]), **record})
    require(len(records) == 92 and len({row["name"] for row in records}) == 92,
            "joint27 negative-control roster differs")
    return {
        **original, "schema": "trnm.node-directory-names29.elf-controls.v1",
        "status": "PASS", "cases": records,
        "retained_initialization_controls": 85,
        "additional_directory_names_controls": 7,
        "mutants_executed": 0, "original_elf_unchanged": identity(raw),
    }
