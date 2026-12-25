"""Exact Names29 -> DB metadata -> namespace source layers.

These are complete byte inverses inside one pending Names29 derivation. They
never create a Git parent, admit a capture, or reuse an earlier product PASS.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import re
import stat

PREFIX = "hia/platform/node_initialization_current_v1/"
CONTRACT_PATH = PREFIX + "db_metadata_source_contract.json"
HELPER_PATH = PREFIX + "db_metadata_source.py"
CONTRACT_PIN = {'bytes': 11465, 'sha256': '8b1a95b3e6262aa7497f52360a0faddbf63e7ca915d5d3c285bac909822066f7'}
STORE = "trillionnium/crates/trnm-pon-node/src/store.rs"
LIBRARY = "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs"
BUILD = "trillionnium/crates/trnm-sqlite-io-boundary/build_node_init_io.rs"
CENSUS = PREFIX + "source_census.py"
NAMESPACE_CONSTRUCTOR = "trillionnium/crates/trnm-pon-node/src/store/authenticated_migration/growth_rehearsal.rs"
CHANGED = (STORE, LIBRARY, BUILD, CENSUS, NAMESPACE_CONSTRUCTOR)
CONSUMERS = (STORE, LIBRARY)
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
    require(root.is_absolute() and root.resolve() == root
            and isinstance(name, str) and name and not Path(name).is_absolute()
            and Path(name).as_posix() == name and ".." not in Path(name).parts,
            "database source path is not canonical")
    path = root / name
    require(path.resolve() == path, "database source path is linked")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and stat.S_IMODE(before.st_mode) == mode,
            "database source is not one regular file with the reviewed mode")
    raw = path.read_bytes()
    require(_frame(path.lstat()) == _frame(before), "database source changed while reading")
    return raw, _frame(before)


def _pin(value):
    require(isinstance(value, dict) and set(value) == {"bytes", "sha256"}
            and type(value["bytes"]) is int and value["bytes"] > 0
            and isinstance(value["sha256"], str)
            and re.fullmatch("[0-9a-f]{64}", value["sha256"]) is not None,
            "database complete source identity differs")
    return value


def contract(root=ROOT):
    raw, frame = read(root, CONTRACT_PATH)
    require(identity(raw) == CONTRACT_PIN, "database source transition contract differs")
    value = json.loads(raw)
    require(value["schema"] == "trnm.node-db-metadata.consumer-source-transition.v1"
            and value["status"] == "SOURCE_ONLY_NOT_QUALIFIED"
            and value["actual_parent"] is None
            and value["source_view_is_git_parent"] is False
            and value["global_gates_open"] == 9 and value["retired"] == 0
            and set(value["changed_files"]) == set(CHANGED)
            and len(value["added_and_retained_inputs"]) == 12
            and value["namespace_constructor_path"] == NAMESPACE_CONSTRUCTOR
            and value["changed_files"][NAMESPACE_CONSTRUCTOR]["source_layer"] == "namespace_constructor",
            "database source-only transition scope differs")
    namespace = value["namespace_layer"]
    require(set(namespace) == {"path", "before", "after", "mode", "edits"}
            and namespace["path"] == STORE and namespace["mode"] == 0o644
            and namespace["before"] == value["changed_files"][STORE]["after"]
            and len(namespace["edits"]) == 3,
            "namespace source layer does not follow the complete DB caller")
    for row in [*value["changed_files"].values(), namespace]:
        _pin(row["before"])
        _pin(row["after"])
        require(row["mode"] == 0o644 and isinstance(row["edits"], list) and row["edits"],
                "database source layer mode or edit roster differs")
        old_end = new_end = growth = 0
        for edit in row["edits"]:
            require(set(edit) == {"before_offset", "after_offset", "before_hex", "after_hex"}
                    and type(edit["before_offset"]) is int and type(edit["after_offset"]) is int
                    and edit["before_offset"] >= old_end and edit["after_offset"] >= new_end
                    and edit["after_offset"] == edit["before_offset"] + growth,
                    "database source edits overlap or their coordinates differ")
            old = bytes.fromhex(edit["before_hex"])
            new = bytes.fromhex(edit["after_hex"])
            require((old or new) and old != new, "database source edit is empty")
            old_end = edit["before_offset"] + len(old)
            new_end = edit["after_offset"] + len(new)
            require(old_end <= row["before"]["bytes"] and new_end <= row["after"]["bytes"],
                    "database source edit exceeds the complete file")
            growth += len(new) - len(old)
        require(row["before"]["bytes"] + growth == row["after"]["bytes"],
                "database source layer complete length differs")
    return value, (raw, frame)


def splice(raw, row, direction):
    require(direction in ("forward", "inverse"), "unknown database source direction")
    forward = direction == "forward"
    before, after = (row["before"], row["after"]) if forward else (row["after"], row["before"])
    require(type(raw) is bytes and identity(raw) == before,
            "complete database source layer input differs")
    result, cursor = [], 0
    for edit in row["edits"]:
        offset = edit["before_offset" if forward else "after_offset"]
        wanted = bytes.fromhex(edit["before_hex" if forward else "after_hex"])
        replacement = bytes.fromhex(edit["after_hex" if forward else "before_hex"])
        require(offset >= cursor and raw[offset:offset + len(wanted)] == wanted,
                "database source edit span differs")
        result.extend((raw[cursor:offset], replacement))
        cursor = offset + len(wanted)
    result.append(raw[cursor:])
    complete = b"".join(result)
    require(identity(complete) == after, "complete database source layer output differs")
    return complete


def recover_file(name, raw, *, root=ROOT):
    value, _ = contract(root)
    if name not in value["changed_files"]:
        return raw
    if name == STORE:
        raw = splice(raw, value["namespace_layer"], "inverse")
    return splice(raw, value["changed_files"][name], "inverse")


def apply_file(name, raw, *, root=ROOT):
    value, _ = contract(root)
    if name not in value["changed_files"]:
        return raw
    raw = splice(raw, value["changed_files"][name], "forward")
    if name == STORE:
        raw = splice(raw, value["namespace_layer"], "forward")
    return raw


def recover_consumers(current, *, root=ROOT):
    require(isinstance(current, dict) and set(current) == set(CONSUMERS),
            "complete database consumer roster differs")
    return {name: recover_file(name, raw, root=root) for name, raw in current.items()}


def apply_consumers(names29, *, root=ROOT):
    require(isinstance(names29, dict) and set(names29) == set(CONSUMERS),
            "complete recovered Names29 consumer roster differs")
    return {name: apply_file(name, raw, root=root) for name, raw in names29.items()}


def consumer_binding(root=ROOT):
    root = Path(root)
    value, authority = contract(root)
    observed = {CONTRACT_PATH: authority}
    recovered, layers = {}, []
    for name, row in value["changed_files"].items():
        actual = read(root, name, row["mode"])
        observed[name] = actual
        old = recover_file(name, actual[0], root=root)
        require(apply_file(name, old, root=root) == actual[0],
                "database complete source inverse/forward roundtrip differs")
        recovered[name] = {**identity(old), "mode": row["mode"]}
        layer = {"path": name, "before": row["before"], "current": identity(actual[0]),
                 "complete_gaps_and_roundtrip_verified": True}
        if name == NAMESPACE_CONSTRUCTOR:
            layer.update(source_layer="namespace_constructor", namespace_after=row["after"])
        else:
            layer.update(source_layer="db_metadata", db_after=row["after"])
        layers.append(layer)
    for name, row in value["added_and_retained_inputs"].items():
        require(name not in observed and set(row) == {"bytes", "sha256", "mode"},
                "database support source collides or differs")
        actual = read(root, name, row["mode"])
        require(identity(actual[0]) == _pin({key: row[key] for key in ("bytes", "sha256")}),
                "database added/retained source differs: " + name)
        observed[name] = actual
    helper = read(root, HELPER_PATH)
    require(helper[0] == Path(__file__).read_bytes(),
            "loaded database source helper differs from the actual source")
    observed[HELPER_PATH] = helper
    store = observed[STORE][0].decode("utf-8")
    require(store.count("initialization_database_identity(&dbpath, ordinary_initialization_precheck)") == 2
            and store.count("trnm_sqlite_io_boundary::node_db_metadata_statx::observe(path)?") == 1,
            "both database snapshot calls and their selected HIA route are required")
    require(store.count("initialization_plain(&self.directory.join(name), self.ordinary_namespace_io)?;") == 1
            and store.count("ordinary_namespace_io: ordinary_initialization_precheck,") == 1
            and store.count("ordinary_namespace_io: bool,") == 1,
            "namespace recheck must retain and use the original ordinary selection")
    constructor = observed[NAMESPACE_CONSTRUCTOR][0].decode("utf-8")
    require(constructor.count("ordinary_namespace_io: false,") == 1,
            "read-only archive constructor must preserve its namespace I/O bypass")
    require({name: read(root, name) for name in observed} == observed,
            "database source interval changed")
    return {
        "schema": "trnm.node-db-metadata.consumer-binding.v1",
        "sources": {name: identity(row[0]) for name, row in observed.items()},
        "source_modes": {name: stat.S_IMODE(row[1][2]) for name, row in observed.items()},
        "recovered_names29_sources": recovered,
        "source_layers": layers, "store_layer_order": ["names29", "db_metadata", "namespace"],
        "namespace_layer": {key: value["namespace_layer"][key] for key in ("path", "before", "after", "mode")},
        "complete_source_inverses_verified": True, "source_interval_unchanged": True,
        "database_snapshot_call_sites": 2, "selected_hia_route_count": 1,
        "namespace_recheck_uses_constructor_selection": True,
        "namespace_constructor_path": NAMESPACE_CONSTRUCTOR,
        "namespace_read_only_archive_bypass_retained": True,
        "follow_symlinks": True, "device_and_inode_full_u64": True,
        "default_and_nonordinary_routes_preserved": True,
        "new_file_type_or_link_count_policy_added": False,
        "actual_parent_admitted_here": False, "source_view_is_git_parent": False,
        "old_qualification_used_as_current": False, "whole_node_qualified": False,
    }
