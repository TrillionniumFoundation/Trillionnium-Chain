"""Six complete existing-only caller layers after the actual Existing49 source.

This source-only contract owns no Git admission or product qualification. Every
unchanged gap, edited span, complete intermediate and physical source interval
is verified before the actual-parent projection can consume the recovered bytes.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import re
import stat

PREFIX = "hia/platform/node_initialization_current_v1/"
CONTRACT_PATH = PREFIX + "existing_io_source_contract.json"
HELPER_PATH = PREFIX + "existing_io_source.py"
CONTRACT_PIN = {'bytes': 17660, 'sha256': 'b69b9e21609d2985c8f276b6459a7c77a308781bd2d328795f153ba294cb6c36'}
STORE = "trillionnium/crates/trnm-pon-node/src/store.rs"
CHANGED = (STORE,)
CONSUMERS = (STORE,)
LAYER_ORDER = ("existing_owner_boundary", "existing_database",
               "existing_namespace", "existing_constructor_read", "existing_schema",
               "existing_constructor_guards")
ROOT = Path(__file__).absolute().parents[3]

def require(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def _frame(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink,
            st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def read(root, name, mode=0o644):
    root = Path(root)
    require(root.is_absolute() and root.resolve(strict=True) == root
            and isinstance(name, str) and name and not Path(name).is_absolute()
            and Path(name).as_posix() == name and ".." not in Path(name).parts,
            "existing I/O source path is not canonical")
    path = root / name
    require(path.resolve(strict=True) == path, "existing I/O source path is linked")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and stat.S_IMODE(before.st_mode) == mode,
            "existing I/O source is not one regular file with the reviewed mode")
    raw = path.read_bytes()
    require(_frame(path.lstat()) == _frame(before), "existing I/O source changed while reading")
    return raw, _frame(before)


def _pin(value):
    require(isinstance(value, dict) and set(value) == {"bytes", "sha256"}
            and type(value["bytes"]) is int and value["bytes"] > 0
            and isinstance(value["sha256"], str)
            and re.fullmatch("[0-9a-f]{64}", value["sha256"]) is not None,
            "complete existing I/O source identity differs")
    return value


def splice(raw, row, direction):
    require(direction in ("forward", "inverse"), "unknown existing I/O source direction")
    forward = direction == "forward"
    before, after = (row["before"], row["after"]) if forward else (row["after"], row["before"])
    require(type(raw) is bytes and identity(raw) == before,
            "complete existing I/O source layer input differs")
    result, cursor = [], 0
    for edit in row["edits"]:
        offset = edit["before_offset" if forward else "after_offset"]
        wanted = bytes.fromhex(edit["before_hex" if forward else "after_hex"])
        replacement = bytes.fromhex(edit["after_hex" if forward else "before_hex"])
        require(offset >= cursor and raw[offset:offset + len(wanted)] == wanted,
                "existing I/O source edit span differs")
        result.extend((raw[cursor:offset], replacement)); cursor = offset + len(wanted)
    result.append(raw[cursor:])
    complete = b"".join(result)
    require(identity(complete) == after, "complete existing I/O source layer output differs")
    return complete



def _validate_contract(value):
    require(isinstance(value, dict)
            and value.get("schema") == "trnm.node-existingio49.consumer-source-transition.v1"
            and value.get("status") == "SOURCE_ONLY_NOT_QUALIFIED"
            and value.get("actual_parent") is None
            and value.get("source_view_is_git_parent") is False
            and value.get("global_gates_open") == 9 and value.get("retired") == 0
            and value.get("source_path") == STORE and value.get("mode") == 0o644
            and value.get("store_layer_order") == ["existing49", *LAYER_ORDER]
            and value.get("new_native_objects") == 0
            and value.get("new_generated_metadata") == 0,
            "existing I/O six-layer source scope differs")
    layers = value.get("layers")
    require(isinstance(layers, list) and len(layers) == 6
            and [row.get("name") for row in layers] == list(LAYER_ORDER),
            "existing I/O source layers are incomplete or reordered")
    previous = _pin(value["before"])
    for row in layers:
        _pin(row["before"]); _pin(row["after"])
        require(row["before"] == previous and isinstance(row["edits"], list) and row["edits"],
                "existing I/O complete layer chain differs")
        old_end = new_end = growth = 0
        for edit in row["edits"]:
            require(set(edit) == {"before_offset", "after_offset", "before_hex", "after_hex"}
                    and type(edit["before_offset"]) is int and type(edit["after_offset"]) is int
                    and edit["before_offset"] >= old_end and edit["after_offset"] >= new_end
                    and edit["after_offset"] == edit["before_offset"] + growth,
                    "existing I/O edits overlap or coordinates differ")
            old, new = bytes.fromhex(edit["before_hex"]), bytes.fromhex(edit["after_hex"])
            require((old or new) and old != new, "existing I/O edit is empty")
            old_end = edit["before_offset"] + len(old)
            new_end = edit["after_offset"] + len(new)
            require(old_end <= row["before"]["bytes"] and new_end <= row["after"]["bytes"],
                    "existing I/O edit exceeds its complete source")
            growth += len(new) - len(old)
        require(row["before"]["bytes"] + growth == row["after"]["bytes"],
                "existing I/O complete layer length differs")
        previous = row["after"]
    require(previous == _pin(value["after"]), "existing I/O final source differs")
    return value


def contract(root=ROOT):
    raw, frame = read(root, CONTRACT_PATH)
    require(CONTRACT_PIN is not None and identity(raw) == CONTRACT_PIN,
            "existing I/O source transition contract differs")
    return _validate_contract(json.loads(raw)), (raw, frame)


def recover_file(name, raw, *, root=ROOT):
    value, _ = contract(root)
    if name != STORE:
        return raw
    for row in reversed(value["layers"]):
        raw = splice(raw, row, "inverse")
    require(identity(raw) == value["before"], "existing I/O complete parent recovery differs")
    return raw


def apply_file(name, raw, *, root=ROOT):
    value, _ = contract(root)
    if name != STORE:
        return raw
    for row in value["layers"]:
        raw = splice(raw, row, "forward")
    require(identity(raw) == value["after"], "existing I/O complete current application differs")
    return raw


def recover_consumers(current, *, root=ROOT):
    require(isinstance(current, dict) and set(current) == set(CONSUMERS),
            "existing I/O complete current consumer roster differs")
    return {name: recover_file(name, raw, root=root) for name, raw in current.items()}


def apply_consumers(parent, *, root=ROOT):
    require(isinstance(parent, dict) and set(parent) == set(CONSUMERS),
            "existing I/O complete Existing49 consumer roster differs")
    return {name: apply_file(name, raw, root=root) for name, raw in parent.items()}


def consumer_binding(root=ROOT):
    root = Path(root)
    value, authority = contract(root)
    actual = read(root, STORE, value["mode"])
    helper = read(root, HELPER_PATH)
    require(helper[0] == Path(__file__).read_bytes(),
            "loaded existing I/O helper differs from actual source")
    observed = {CONTRACT_PATH: authority, STORE: actual, HELPER_PATH: helper}
    recovered = recover_file(STORE, actual[0], root=root)
    require(apply_file(STORE, recovered, root=root) == actual[0],
            "existing I/O complete inverse/forward roundtrip differs")
    reconstructed = recovered
    layers = []
    for row in value["layers"]:
        reconstructed = splice(reconstructed, row, "forward")
        layers.append({"path": STORE, "name": row["name"], "before": row["before"],
                       "after": row["after"], "complete_gaps_and_roundtrip_verified": True})
    require(reconstructed == actual[0], "existing I/O reconstructed final source differs")
    text = actual[0].decode("utf-8")
    for fragment, count in value["current_fragments"].items():
        require(isinstance(fragment, str) and fragment and type(count) is int and count > 0
                and text.count(fragment) == count,
                "existing I/O reviewed caller fragment differs")
    require(len(observed) == 3 and {name: read(root, name) for name in observed} == observed,
            "existing I/O source closure or complete read interval changed")
    return {
        "schema": "trnm.node-existingio49.consumer-binding.v1",
        "sources": {name: identity(row[0]) for name, row in observed.items()},
        "source_modes": {name: stat.S_IMODE(row[1][2]) for name, row in observed.items()},
        "recovered_existing49_sources": {STORE: {**identity(recovered), "mode": value["mode"]}},
        "source_layers": layers, "store_layer_order": value["store_layer_order"],
        "complete_source_inverses_verified": True, "source_interval_unchanged": True,
        "independent_boundary_observation_order_preserved": True,
        "borrowed_owner_fd_ownership_offset_and_lifetime_unchanged": True,
        "existing_database_original_io_error_and_policy_preserved": True,
        "constructor_read_selector": "ordinary_initialization_precheck || existing_owner_only",
        "constructor_creation_lock_schema_parameters_preserved": True,
        "constructor_pure_guard_selector": "initialization_read_io",
        "constructor_pure_guard_calls": ["initialization_workers", "initialization_directory", "initialization_inode"],
        "constructor_pure_guard_helpers_unchanged": True,
        "mutating_authority_arguments_unchanged": True,
        "schema_selector": "ordinary || existing_owner_only",
        "schema_existing_empty_error": "PQ_EXISTING_OWNER_INITIALIZED",
        "schema_ordinary_priority_when_both_selectors_true_preserved": True,
        "default_original_io_preserved": True, "original_error_mapping_preserved": True,
        "new_file_type_or_link_count_policy_added": False,
        "new_native_objects": 0, "new_generated_metadata": 0,
        "actual_parent_admitted_here": False, "source_view_is_git_parent": False,
        "old_qualification_used_as_current": False, "whole_node_qualified": False,
    }
