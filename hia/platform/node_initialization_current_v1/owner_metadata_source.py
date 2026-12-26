"""Complete Names29 -> namespace metadata -> entry-presence byte layers.

This module observes exact current bytes and reverses every changed byte. It
does not admit a Git parent or turn retained qualification into a current PASS.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import re
import stat

PREFIX = "hia/platform/node_initialization_current_v1/"
CONTRACT_PATH = PREFIX + "owner_metadata_source_contract.json"
HELPER_PATH = PREFIX + "owner_metadata_source.py"
CONTRACT_PIN = {'bytes': 14991, 'sha256': 'be1bf67be231afaedb04f096391a178fd2f40d1f27eb796d81e036cf32393fab'}
STORE = "trillionnium/crates/trnm-pon-node/src/store.rs"
LIBRARY = "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs"
BUILD = "trillionnium/crates/trnm-sqlite-io-boundary/build_node_init_io.rs"
CENSUS = PREFIX + "source_census.py"
CHANGED = (STORE, LIBRARY, BUILD, CENSUS)
CONSUMERS = (STORE, LIBRARY)
ADDED = (
    "hia/platform/node_owner_metadata_statx_v1/CONTRACT.md",
    "hia/platform/node_owner_metadata_statx_v1/linux_x64.S",
    "hia/platform/node_owner_metadata_statx_v1/static_build.py",
    "hia/platform/node_owner_metadata_statx_v1/step.hepta",
    "hia/tests/rust_node_owner_metadata_statx_filesystem.rs",
    "hia/tests/rust_node_owner_metadata_statx_step.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build_node_owner_metadata_statx.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_owner_metadata_statx.rs",
    PREFIX + "owner_metadata_archive.py",
)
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
            "owner source path is not canonical")
    path = root / name
    require(path.resolve(strict=True) == path, "owner source path is linked")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and stat.S_IMODE(before.st_mode) == mode,
            "owner source is not one regular file with the reviewed mode")
    raw = path.read_bytes()
    require(_frame(path.lstat()) == _frame(before), "owner source changed while reading")
    return raw, _frame(before)


def _pin(value):
    require(isinstance(value, dict) and set(value) == {"bytes", "sha256"}
            and type(value["bytes"]) is int and value["bytes"] > 0
            and isinstance(value["sha256"], str)
            and re.fullmatch("[0-9a-f]{64}", value["sha256"]) is not None,
            "complete owner source identity differs")
    return value


def contract(root=ROOT):
    raw, frame = read(root, CONTRACT_PATH)
    require(identity(raw) == CONTRACT_PIN, "owner source transition contract differs")
    value = json.loads(raw)
    require(value["schema"] == "trnm.node-owner35.consumer-source-transition.v1"
            and value["status"] == "SOURCE_ONLY_NOT_QUALIFIED"
            and value["actual_parent"] is None
            and value["source_view_is_git_parent"] is False
            and value["global_gates_open"] == 9 and value["retired"] == 0
            and set(value["changed_files"]) == set(CHANGED)
            and set(value["added_inputs"]) == set(ADDED)
            and value["store_layer_order"] == ["names29", "namespace_metadata", "entry_presence"],
            "owner source-only transition scope differs")
    entry = value["entry_layer"]
    require(set(entry) == {"path", "before", "after", "mode", "edits"}
            and entry["path"] == STORE and entry["mode"] == 0o644
            and entry["before"] == value["changed_files"][STORE]["after"]
            and len(entry["edits"]) == 6,
            "entry-presence layer does not follow the complete namespace metadata caller")
    require(len(value["changed_files"][STORE]["edits"]) == 6,
            "namespace metadata must contain its exact six edit ranges")
    for row in [*value["changed_files"].values(), entry]:
        _pin(row["before"]); _pin(row["after"])
        require(row["mode"] == 0o644 and isinstance(row["edits"], list) and row["edits"],
                "owner source mode or edit roster differs")
        old_end = new_end = growth = 0
        for edit in row["edits"]:
            require(set(edit) == {"before_offset", "after_offset", "before_hex", "after_hex"}
                    and type(edit["before_offset"]) is int and type(edit["after_offset"]) is int
                    and edit["before_offset"] >= old_end and edit["after_offset"] >= new_end
                    and edit["after_offset"] == edit["before_offset"] + growth,
                    "owner source edits overlap or their coordinates differ")
            old, new = bytes.fromhex(edit["before_hex"]), bytes.fromhex(edit["after_hex"])
            require((old or new) and old != new, "owner source edit is empty")
            old_end, new_end = edit["before_offset"] + len(old), edit["after_offset"] + len(new)
            require(old_end <= row["before"]["bytes"] and new_end <= row["after"]["bytes"],
                    "owner source edit exceeds the complete file")
            growth += len(new) - len(old)
        require(row["before"]["bytes"] + growth == row["after"]["bytes"],
                "owner source complete length differs")
    return value, (raw, frame)


def splice(raw, row, direction):
    require(direction in ("forward", "inverse"), "unknown owner source direction")
    forward = direction == "forward"
    before, after = (row["before"], row["after"]) if forward else (row["after"], row["before"])
    require(type(raw) is bytes and identity(raw) == before,
            "complete owner source layer input differs")
    result, cursor = [], 0
    for edit in row["edits"]:
        offset = edit["before_offset" if forward else "after_offset"]
        wanted = bytes.fromhex(edit["before_hex" if forward else "after_hex"])
        replacement = bytes.fromhex(edit["after_hex" if forward else "before_hex"])
        require(offset >= cursor and raw[offset:offset + len(wanted)] == wanted,
                "owner source edit span differs")
        result.extend((raw[cursor:offset], replacement)); cursor = offset + len(wanted)
    result.append(raw[cursor:])
    complete = b"".join(result)
    require(identity(complete) == after, "complete owner source layer output differs")
    return complete


def recover_file(name, raw, *, root=ROOT):
    value, _ = contract(root)
    if name not in value["changed_files"]:
        return raw
    if name == STORE:
        raw = splice(raw, value["entry_layer"], "inverse")
    return splice(raw, value["changed_files"][name], "inverse")


def apply_file(name, raw, *, root=ROOT):
    value, _ = contract(root)
    if name not in value["changed_files"]:
        return raw
    raw = splice(raw, value["changed_files"][name], "forward")
    if name == STORE:
        raw = splice(raw, value["entry_layer"], "forward")
    return raw


def recover_consumers(current, *, root=ROOT):
    require(isinstance(current, dict) and set(current) == set(CONSUMERS),
            "complete owner consumer roster differs")
    return {name: recover_file(name, raw, root=root) for name, raw in current.items()}


def apply_consumers(parent, *, root=ROOT):
    require(isinstance(parent, dict) and set(parent) == set(CONSUMERS),
            "complete Names29 consumer roster differs")
    return {name: apply_file(name, raw, root=root) for name, raw in parent.items()}


def consumer_binding(root=ROOT):
    root = Path(root); value, authority = contract(root)
    observed = {CONTRACT_PATH: authority}; recovered, layers = {}, []
    for name, row in value["changed_files"].items():
        actual = read(root, name, row["mode"]); observed[name] = actual
        previous = recover_file(name, actual[0], root=root)
        require(apply_file(name, previous, root=root) == actual[0],
                "owner complete source inverse/forward roundtrip differs")
        recovered[name] = {**identity(previous), "mode": row["mode"]}
        layers.append({"path": name, "before": row["before"], "namespace_metadata_after": row["after"],
                       "current": identity(actual[0]), "complete_gaps_and_roundtrip_verified": True})
    for name, pin in value["added_inputs"].items():
        require(name not in observed and set(pin) == {"bytes", "sha256", "mode"} and pin["mode"] == 0o644,
                "owner added source collides or differs")
        actual = read(root, name, pin["mode"])
        require(identity(actual[0]) == _pin({key: pin[key] for key in ("bytes", "sha256")}),
                "owner added source differs: " + name)
        observed[name] = actual
    helper = read(root, HELPER_PATH)
    require(helper[0] == Path(__file__).read_bytes(), "loaded owner helper differs from actual source")
    observed[HELPER_PATH] = helper
    store = observed[STORE][0].decode("utf-8")
    expected = {
        "trnm_sqlite_io_boundary::node_owner_metadata_statx::observe(file)?": 1,
        "initialization_owner_identity(&self.owner, self.ordinary_namespace_io)?": 1,
        "initialization_migration_pending(&self.directory, self.ordinary_namespace_io)?": 1,
        "initialization_owner_marker_present(path, true)?": 2,
        "initialization_migration_pending(path, ordinary_initialization_precheck)?": 1,
        "ordinary_namespace_io: ordinary_initialization_precheck,": 1,
    }
    require(all(store.count(fragment) == count for fragment, count in expected.items()),
            "owner and entry ordinary routes differ from the reviewed complete caller")
    require(len(observed) == 15 and {name: read(root, name) for name in observed} == observed,
            "owner source closure or interval changed")
    return {
        "schema": "trnm.node-owner35.consumer-binding.v1",
        "sources": {name: identity(row[0]) for name, row in observed.items()},
        "source_modes": {name: stat.S_IMODE(row[1][2]) for name, row in observed.items()},
        "recovered_names29_sources": recovered, "source_layers": layers,
        "store_layer_order": value["store_layer_order"],
        "entry_layer": {key: value["entry_layer"][key] for key in ("path", "before", "after", "mode")},
        "complete_source_inverses_verified": True, "source_interval_unchanged": True,
        "namespace_metadata_observations": 5, "entry_presence_observations": 3,
        "borrowed_owner_hia_routes": 1, "independent_path_and_held_fd_observation_order_preserved": True,
        "borrowed_descriptor_ownership_seek_close_dup_unchanged": True,
        "device_and_inode_full_u64": True, "default_and_nonordinary_routes_preserved": True,
        "new_file_type_or_link_count_policy_added": False,
        "actual_parent_admitted_here": False, "source_view_is_git_parent": False,
        "old_qualification_used_as_current": False, "whole_node_qualified": False,
    }
