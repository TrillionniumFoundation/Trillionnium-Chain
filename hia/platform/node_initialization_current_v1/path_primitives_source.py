"""Complete owner35 -> path canonicalization source transition.

The inverse restores all four complete parent files. Current sources remain
current compilation inputs; this helper admits no Git parent or prior PASS.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import re
import stat

PREFIX = "hia/platform/node_initialization_current_v1/"
CONTRACT_PATH = PREFIX + "path_primitives_source_contract.json"
HELPER_PATH = PREFIX + "path_primitives_source.py"
CONTRACT_PIN = {'bytes': 15173, 'sha256': '7087d6d6f9e5910fa140820eb3a93a32e8feca08a2d642759644decec387ca46'}
STORE = "trillionnium/crates/trnm-pon-node/src/store.rs"
LIBRARY = "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs"
BUILD = "trillionnium/crates/trnm-sqlite-io-boundary/build_node_init_io.rs"
CENSUS = "hia/platform/node_initialization_current_v1/source_census.py"
CHANGED = (STORE, LIBRARY, BUILD, CENSUS)
CONSUMERS = (STORE, LIBRARY)
ADDED = (
    "hia/platform/node_canonicalize_suffix_v1/CONTRACT.md",
    "hia/platform/node_canonicalize_suffix_v1/step.hepta",
    "hia/platform/node_canonicalize_v1/CONTRACT.md",
    "hia/platform/node_canonicalize_v1/step.hepta",
    "hia/platform/node_effective_access_v1/CONTRACT.md",
    "hia/platform/node_effective_access_v1/linux_x64.S",
    "hia/platform/node_effective_access_v1/step.hepta",
    "hia/platform/node_getcwd_entries_v1/linux_x64.S",
    "hia/platform/node_getcwd_entries_v1/step.hepta",
    "hia/platform/node_getcwd_fallback_v1/CONTRACT.md",
    "hia/platform/node_getcwd_fallback_v1/linux_x64.S",
    "hia/platform/node_getcwd_fallback_v1/step.hepta",
    "hia/platform/node_getcwd_v1/CONTRACT.md",
    "hia/platform/node_getcwd_v1/linux_x64.S",
    "hia/platform/node_getcwd_v1/step.hepta",
    "hia/platform/node_initialization_current_v1/path_primitives_archive.py",
    "hia/platform/node_path_primitives_v1/CONTRACT.md",
    "hia/platform/node_path_primitives_v1/static_build.py",
    "hia/platform/node_readlink_v1/CONTRACT.md",
    "hia/platform/node_readlink_v1/linux_x64.S",
    "hia/platform/node_readlink_v1/step.hepta",
    "hia/tests/c_node_canonicalize_suffix_oracle.c",
    "hia/tests/getcwd_reference/config.h",
    "hia/tests/getcwd_reference/glibc_generic_getcwd.c",
    "hia/tests/getcwd_reference/pathmax.h",
    "hia/tests/rust_node_canonicalize_filesystem.rs",
    "hia/tests/rust_node_canonicalize_step.rs",
    "hia/tests/rust_node_canonicalize_suffix.rs",
    "hia/tests/rust_node_effective_access_filesystem.rs",
    "hia/tests/rust_node_effective_access_step.rs",
    "hia/tests/rust_node_getcwd_fallback_filesystem.rs",
    "hia/tests/rust_node_getcwd_fallback_step.rs",
    "hia/tests/rust_node_getcwd_filesystem.rs",
    "hia/tests/rust_node_getcwd_step.rs",
    "hia/tests/rust_node_readlink_filesystem.rs",
    "hia/tests/rust_node_readlink_step.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build_node_path_primitives.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_canonicalize.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_canonicalize_suffix.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_effective_access.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_getcwd.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_getcwd_fallback.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_readlink.rs",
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
            "path47 source path is not canonical")
    path = root / name
    require(path.resolve(strict=True) == path, "path47 source path is linked")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and stat.S_IMODE(before.st_mode) == mode,
            "path47 source is not one regular file with the reviewed mode")
    raw = path.read_bytes()
    require(_frame(path.lstat()) == _frame(before), "path47 source changed while reading")
    return raw, _frame(before)


def _pin(value):
    require(isinstance(value, dict) and set(value) == {"bytes", "sha256"}
            and type(value["bytes"]) is int and value["bytes"] > 0
            and isinstance(value["sha256"], str)
            and re.fullmatch("[0-9a-f]{64}", value["sha256"]) is not None,
            "complete path47 source identity differs")
    return value


def contract(root=ROOT):
    raw, frame = read(root, CONTRACT_PATH)
    require(identity(raw) == CONTRACT_PIN, "path47 source transition contract differs")
    value = json.loads(raw)
    require(value["schema"] == "trnm.node-path47.consumer-source-transition.v1"
            and value["status"] == "SOURCE_ONLY_NOT_QUALIFIED"
            and value["actual_parent"] is None
            and value["source_view_is_git_parent"] is False
            and value["global_gates_open"] == 9 and value["retired"] == 0
            and set(value["changed_files"]) == set(CHANGED)
            and set(value["added_inputs"]) == set(ADDED)
            and value["store_layer_order"] == ["owner35", "path_canonicalize"]
            and value["native_archive_members"] == 12
            and value["whole_node_qualified"] is False,
            "path47 source-only transition scope differs")
    for row in value["changed_files"].values():
        _pin(row["before"]); _pin(row["after"])
        require(set(row) == {"before", "after", "mode", "edits"}
                and row["mode"] == 0o644 and isinstance(row["edits"], list) and row["edits"],
                "path47 source mode or edit roster differs")
        old_end = new_end = growth = 0
        for edit in row["edits"]:
            require(set(edit) == {"before_offset", "after_offset", "before_hex", "after_hex"}
                    and type(edit["before_offset"]) is int and type(edit["after_offset"]) is int
                    and edit["before_offset"] >= old_end and edit["after_offset"] >= new_end
                    and edit["after_offset"] == edit["before_offset"] + growth,
                    "path47 source edits overlap or their coordinates differ")
            old, new = bytes.fromhex(edit["before_hex"]), bytes.fromhex(edit["after_hex"])
            require((old or new) and old != new, "path47 source edit is empty")
            old_end, new_end = edit["before_offset"] + len(old), edit["after_offset"] + len(new)
            require(old_end <= row["before"]["bytes"] and new_end <= row["after"]["bytes"],
                    "path47 source edit exceeds the complete file")
            growth += len(new) - len(old)
        require(row["before"]["bytes"] + growth == row["after"]["bytes"],
                "path47 source complete length differs")
    require(len(value["added_inputs"]) == 43, "path47 added source count differs")
    for name, pin in value["added_inputs"].items():
        require(set(pin) == {"bytes", "sha256", "mode"} and pin["mode"] == 0o644,
                "path47 added source mode differs")
        _pin({key: pin[key] for key in ("bytes", "sha256")})
    return value, (raw, frame)


def splice(raw, row, direction):
    require(direction in ("forward", "inverse"), "unknown path47 source direction")
    forward = direction == "forward"
    before, after = (row["before"], row["after"]) if forward else (row["after"], row["before"])
    require(type(raw) is bytes and identity(raw) == before,
            "complete path47 source layer input differs")
    result, cursor = [], 0
    for edit in row["edits"]:
        offset = edit["before_offset" if forward else "after_offset"]
        wanted = bytes.fromhex(edit["before_hex" if forward else "after_hex"])
        replacement = bytes.fromhex(edit["after_hex" if forward else "before_hex"])
        require(offset >= cursor and raw[offset:offset + len(wanted)] == wanted,
                "path47 source edit span differs")
        result.extend((raw[cursor:offset], replacement)); cursor = offset + len(wanted)
    result.append(raw[cursor:])
    complete = b"".join(result)
    require(identity(complete) == after, "complete path47 source layer output differs")
    return complete


def recover_file(name, raw, *, root=ROOT):
    value, _ = contract(root)
    if name not in value["changed_files"]:
        return raw
    return splice(raw, value["changed_files"][name], "inverse")


def apply_file(name, raw, *, root=ROOT):
    value, _ = contract(root)
    if name not in value["changed_files"]:
        return raw
    return splice(raw, value["changed_files"][name], "forward")


def recover_consumers(current, *, root=ROOT):
    require(isinstance(current, dict) and set(current) == set(CONSUMERS),
            "complete path47 consumer roster differs")
    return {name: recover_file(name, raw, root=root) for name, raw in current.items()}


def apply_consumers(parent, *, root=ROOT):
    require(isinstance(parent, dict) and set(parent) == set(CONSUMERS),
            "complete owner35 consumer roster differs")
    return {name: apply_file(name, raw, root=root) for name, raw in parent.items()}


def consumer_binding(root=ROOT):
    root = Path(root); value, authority = contract(root)
    observed = {CONTRACT_PATH: authority}; recovered, layers = {}, []
    for name, row in value["changed_files"].items():
        actual = read(root, name, row["mode"]); observed[name] = actual
        previous = recover_file(name, actual[0], root=root)
        require(apply_file(name, previous, root=root) == actual[0],
                "path47 complete source inverse/forward roundtrip differs")
        recovered[name] = {**identity(previous), "mode": row["mode"]}
        layers.append({"path": name, "before": row["before"], "after": row["after"],
                       "complete_gaps_and_roundtrip_verified": True})
    for name, pin in value["added_inputs"].items():
        require(name not in observed, "path47 added source collides")
        actual = read(root, name, pin["mode"])
        require(identity(actual[0]) == {key: pin[key] for key in ("bytes", "sha256")},
                "path47 added source differs: " + name)
        observed[name] = actual
    helper = read(root, HELPER_PATH)
    require(helper[0] == Path(__file__).read_bytes(), "loaded path47 helper differs from actual source")
    observed[HELPER_PATH] = helper
    store = observed[STORE][0].decode("utf-8")
    expected = {
        "fn initialization_canonical_directory(path: &Path, ordinary: bool) -> std::io::Result<PathBuf>": 1,
        "initialization_canonical_directory(path, ordinary_initialization_precheck)?": 1,
        "trnm_sqlite_io_boundary::node_canonicalize::canonicalize_with_fallback(": 1,
        "trnm_sqlite_io_boundary::node_getcwd_fallback::getcwd_fallback,": 1,
    }
    require(all(store.count(fragment) == count for fragment, count in expected.items()),
            "path47 ordinary canonicalization route differs")
    library = observed[LIBRARY][0].decode("utf-8")
    for module in ("canonicalize", "canonicalize_suffix", "effective_access", "getcwd",
                   "getcwd_fallback", "readlink"):
        export = '#[cfg(all(feature = "hia-node-init-io-native", node_init_io_hia))]\npub mod node_' + module + ';'
        require(library.count(export) == 1, "path47 gated bridge export differs: " + module)
    build = observed[BUILD][0].decode("utf-8")
    require(build.count('include!("build_node_path_primitives.rs");') == 1
            and build.count("path_primitives::configure(root, &directory, &output);") == 1
            and build.index("path_primitives::configure(root, &directory, &output);")
                < build.index('println!("cargo:rustc-cfg=node_init_io_hia");'),
            "path47 archive builder selection differs")
    require(len(observed) == 49 and {name: read(root, name) for name in observed} == observed,
            "path47 source closure or interval changed")
    return {
        "schema": "trnm.node-path47.consumer-binding.v1",
        "sources": {name: identity(row[0]) for name, row in observed.items()},
        "source_modes": {name: stat.S_IMODE(row[1][2]) for name, row in observed.items()},
        "recovered_owner35_sources": recovered, "source_layers": layers,
        "store_layer_order": value["store_layer_order"],
        "complete_source_inverses_verified": True, "source_interval_unchanged": True,
        "ordinary_canonicalize_routes": 1, "generic_cwd_callback_routes": 1,
        "path_archive_members": 12, "default_and_nonordinary_routes_preserved": True,
        "actual_parent_admitted_here": False, "source_view_is_git_parent": False,
        "old_qualification_used_as_current": False, "whole_node_qualified": False,
    }
