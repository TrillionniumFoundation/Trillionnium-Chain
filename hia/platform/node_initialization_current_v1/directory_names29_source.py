"""Directory names derived from one independently admitted DirectoryJoint27 parent.

The inherited permissions, mkdir and metadata leaves stay byte-exact. Only the
ordinary initialization enumeration gains the Names HIA step and transport.
This helper checks source bytes and complete inverses; it performs no Git,
process, native publication or product qualification work.
"""
from __future__ import annotations
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import stat

ROOT = Path(__file__).resolve().parents[3]
CONTRACT_PATH = "hia/platform/node_initialization_current_v1/directory_names29_contract.json"
HELPER_PATH = "hia/platform/node_initialization_current_v1/directory_names29_source.py"
CONTRACT_IDENTITY = {'bytes': 17850, 'sha256': 'ffc417769608860d813748446c9ea962670ea7d9ef418b6a6d5e12f81e4c06e6'}
ROLE_PATHS = {
    "store": "trillionnium/crates/trnm-pon-node/src/store.rs",
    "library": "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs",
}
STAGES = (("names", "node_directory_names_v1"),)
RETAINED_PARENT_PATHS = (
    "hia/platform/node_directory_create_all_v1/CONTRACT.md",
    "hia/platform/node_directory_create_all_v1/INHERITANCE.md",
    "hia/platform/node_directory_create_all_v1/consumer_delta_v2.json",
    "hia/platform/node_directory_create_all_v1/consumer_delta_v2.py",
    "hia/platform/node_directory_create_all_v1/linux_x64.S",
    "hia/platform/node_directory_create_all_v1/step.hepta",
    "hia/platform/node_directory_metadata_statx_v1/CONTRACT.md",
    "hia/platform/node_directory_metadata_statx_v1/consumer_inverse.json",
    "hia/platform/node_directory_metadata_statx_v1/consumer_original.py",
    "hia/platform/node_directory_metadata_statx_v1/linux_x64.S",
    "hia/platform/node_directory_metadata_statx_v1/step.hepta",
    "hia/platform/node_directory_permissions_v1/CONTRACT.md",
    "hia/platform/node_directory_permissions_v1/INHERITANCE.md",
    "hia/platform/node_directory_permissions_v1/consumer_delta_v2.json",
    "hia/platform/node_directory_permissions_v1/consumer_delta_v2.py",
    "hia/platform/node_directory_permissions_v1/linux_x64.S",
    "hia/platform/node_directory_permissions_v1/step.hepta",
    "hia/platform/node_initialization_current_v1/DIRECTORY_JOINT27.md",
    "hia/platform/node_initialization_current_v1/directory_joint27_contract.json",
    "hia/platform/node_initialization_current_v1/directory_joint27_source.py",
    "hia/tests/node_directory_create_all_layout.c",
    "hia/tests/node_directory_metadata_statx_layout.c",
    "hia/tests/node_directory_permissions_constants.c",
    "hia/tests/rust_node_directory_create_all_filesystem.rs",
    "hia/tests/rust_node_directory_create_all_mock.rs",
    "hia/tests/rust_node_directory_create_all_step.rs",
    "hia/tests/rust_node_directory_create_all_transport_mock.rs",
    "hia/tests/rust_node_directory_metadata_statx_filesystem.rs",
    "hia/tests/rust_node_directory_metadata_statx_mock.rs",
    "hia/tests/rust_node_directory_metadata_statx_step.rs",
    "hia/tests/rust_node_directory_metadata_statx_transport_mock.rs",
    "hia/tests/rust_node_directory_permissions_filesystem.rs",
    "hia/tests/rust_node_directory_permissions_mock.rs",
    "hia/tests/rust_node_directory_permissions_step.rs",
    "hia/tests/rust_node_directory_permissions_transport_mock.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_create_all.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_metadata_statx.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_directory_permissions.rs",
)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def require(value, message):
    if not value:
        raise ValueError(message)

def regular(path, mode=0o644):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path, "canonical source path required")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and stat.S_IMODE(before.st_mode) == mode, "single regular source and exact mode required")
    raw = path.read_bytes()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    require(all(getattr(before, key) == getattr(after, key) for key in fields),
            "source changed during immutable read")
    return raw

def _source_map(value):
    require(isinstance(value, dict) and set(value) == set(ROLE_PATHS.values()),
            "complete store/library source map required")
    for pin in value.values():
        require(isinstance(pin, dict) and set(pin) == {"bytes", "sha256", "mode"}
                and type(pin["bytes"]) is int and pin["bytes"] > 0
                and pin["mode"] == 0o644 and isinstance(pin["sha256"], str)
                and re.fullmatch(r"[0-9a-f]{64}", pin["sha256"]),
                "complete source identity/mode is absent")
    return value

def _relative(value):
    require(isinstance(value, str) and value and not Path(value).is_absolute()
            and Path(value).as_posix() == value and ".." not in Path(value).parts,
            "canonical repository-relative source required")
    return value

def bound_contract(root=ROOT):
    raw = regular(Path(root) / CONTRACT_PATH)
    require(identity(raw) == CONTRACT_IDENTITY, "directory names source contract differs")
    value = json.loads(raw)
    require(value["schema"] == "trnm.node-directory-names29.source-contract.v1"
            and value["required_parent_stage"] == "actual published DirectoryJoint27",
            "directory names parent scope differs")
    require(value["status"] == "BOUND_TO_ACTUAL_PUBLISHED_DIRECTORYJOINT27"
            and value["pending_fields"] == [],
            "actual published DirectoryJoint27 parent is not bound")
    parent = value["actual_published_parent"]
    require(isinstance(parent, dict) and isinstance(parent.get("commit"), str)
            and re.fullmatch(r"[0-9a-f]{40}", parent["commit"])
            and isinstance(parent.get("tree"), str)
            and re.fullmatch(r"[0-9a-f]{40}", parent["tree"]),
            "one actual parent commit/tree must be explicit")
    require(isinstance(value["parent_qualification_evidence"], dict)
            and set(value["parent_qualification_evidence"]) == {"source_commit_binding", "reports"}
            and isinstance(value["parent_qualification_evidence"]["source_commit_binding"], dict)
            and isinstance(value["parent_qualification_evidence"]["reports"], dict)
            and value["parent_qualification_evidence"]["reports"],
            "independent actual parent qualification evidence is absent")
    require(value["publication_scope"] == {
        "parent_initialization_members": 27, "added_initialization_members": 2,
        "current_initialization_members": 29, "separate_directory_members": 2,
        "product_qualification_performed": False},
        "directory names member scope differs")
    require(value["product_scope"] == {
        "node": {"commands": 44, "cargo_elf": 6, "cli": 8, "original_tests_per_profile": 5},
        "worker": {"product_suites": 27, "cargo_elf": 36, "configurations": 9}},
        "original product qualification scope differs")
    prior = _source_map(value["parent_consumers"])
    require(len(value["derived_stages"]) == len(STAGES), "derived stage count differs")
    for stage, (name, namespace) in zip(value["derived_stages"], STAGES):
        require(set(stage) == {"name", "leaf_namespace", "is_git_parent",
                              "input_sources", "output_sources", "consumers"}
                and stage["name"] == name and stage["leaf_namespace"] == namespace
                and stage["is_git_parent"] is False,
                "intermediate stage cannot be a Git parent")
        require(_source_map(stage["input_sources"]) == prior,
                "derived stage does not follow the previous complete source")
        output = _source_map(stage["output_sources"])
        require(set(stage["consumers"]) == set(ROLE_PATHS), "derived consumer roles differ")
        for role, row in stage["consumers"].items():
            require(set(row) == {"path", "mode", "edits"}
                    and row["path"] == ROLE_PATHS[role] and row["mode"] == 0o644
                    and len(row["edits"]) == (2 if role == "store" else 1),
                    "reviewed derived edit scope differs")
            old_pin, new_pin = prior[row["path"]], output[row["path"]]
            old_end = new_end = growth = 0
            for edit in row["edits"]:
                require(set(edit) == {"prior_offset", "current_offset", "before_hex", "after_hex"}
                        and type(edit["prior_offset"]) is int and type(edit["current_offset"]) is int
                        and edit["prior_offset"] >= old_end and edit["current_offset"] >= new_end
                        and edit["current_offset"] == edit["prior_offset"] + growth,
                        "derived source coordinates overlap or differ")
                old = bytes.fromhex(edit["before_hex"])
                new = bytes.fromhex(edit["after_hex"])
                require(old and new and old != new, "empty or unchanged derived edit")
                old_end = edit["prior_offset"] + len(old)
                new_end = edit["current_offset"] + len(new)
                require(old_end <= old_pin["bytes"] and new_end <= new_pin["bytes"],
                        "derived edit exceeds the complete source")
                growth += len(new) - len(old)
            require(old_pin["bytes"] + growth == new_pin["bytes"], "derived source growth differs")
        prior = output
    require(prior == _source_map(value["current_consumers"]), "final derived source map differs")
    require(len(value["leaf_sources"]) == 8
            and set(value["leaf_sources"]) == set(value["leaf_modes"])
            and len(value["retained_support_sources"]) == 4
            and value["document_relative_path"] in value["retained_support_sources"]
            and not (set(value["leaf_sources"]) & set(value["retained_support_sources"])),
            "fixed leaf/support source closure differs")
    for group in (value["leaf_sources"], value["retained_support_sources"]):
        for relative, pin in group.items():
            _relative(relative)
            require(relative not in (*ROLE_PATHS.values(), CONTRACT_PATH, HELPER_PATH)
                    and isinstance(pin, dict) and set(pin) == {"bytes", "sha256"}
                    and type(pin["bytes"]) is int and pin["bytes"] > 0
                    and isinstance(pin["sha256"], str)
                    and re.fullmatch(r"[0-9a-f]{64}", pin["sha256"]),
                    "fixed leaf/support identity differs")
    require(all(mode == 0o644 for mode in value["leaf_modes"].values()),
            "leaf source modes differ")
    require(value["inherited_directory_stages"] == ["permissions", "mkdir", "metadata"]
            and value["retained_parent_source_paths"] == list(RETAINED_PARENT_PATHS),
            "the complete current27 directory inheritance roster differs")
    require(value["migration_scope"] == {
        "retirement_scope_items": 26, "retirement_claims_added": 0,
        "open_global_gates": 9, "whole_chain_native": False,
        "production_activation": False}, "global migration scope was promoted")
    retained = value["retained_parent_sources"]
    require(isinstance(retained, dict) and set(retained) == set(RETAINED_PARENT_PATHS)
            and len(retained) == 38 and not set(retained).intersection(
                set(value["leaf_sources"]) | set(value["retained_support_sources"])
                | set(ROLE_PATHS.values()) | {CONTRACT_PATH, HELPER_PATH}),
            "all actual current27 directory sources must be retained separately")
    for relative, pin in retained.items():
        _relative(relative)
        require(isinstance(pin, dict) and set(pin) == {"bytes", "sha256", "mode"}
                and type(pin["bytes"]) is int and pin["bytes"] > 0 and pin["mode"] == 0o644
                and isinstance(pin["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", pin["sha256"]),
                "actual current27 source identity or mode is absent")
    return value

def _splice(raw, row, before_pin, after_pin, direction):
    require(type(raw) is bytes and direction in ("forward", "inverse"),
            "complete source bytes and known direction required")
    forward = direction == "forward"
    from_pin, to_pin = (before_pin, after_pin) if forward else (after_pin, before_pin)
    from_key, to_key = ("prior_offset", "current_offset") if forward else ("current_offset", "prior_offset")
    require(identity(raw) == {k: from_pin[k] for k in ("bytes", "sha256")},
            "complete derived input identity differs")
    pieces = []; undo = []
    cursor = target_cursor = 0
    for edit in row["edits"]:
        old = bytes.fromhex(edit["before_hex"])
        new = bytes.fromhex(edit["after_hex"])
        before, after = (old, new) if forward else (new, old)
        at = edit[from_key]
        require(type(at) is int and at >= cursor
                and raw.count(before) == 1 and raw[at:at + len(before)] == before,
                "exact unique derived edit range differs")
        gap = raw[cursor:at]
        pieces.append(gap)
        target_cursor += len(gap)
        require(target_cursor == edit[to_key], "unchanged inter-edit bytes differ")
        pieces.append(after)
        undo.append((target_cursor, after, before))
        target_cursor += len(after)
        cursor = at + len(before)
    pieces.append(raw[cursor:])
    result = b"".join(pieces)
    require(identity(result) == {k: to_pin[k] for k in ("bytes", "sha256")},
            "complete derived output identity differs")
    restored = result
    for at, after, before in reversed(undo):
        require(result.count(after) == 1 and restored[at:at + len(after)] == after,
                "derived inverse range is absent or ambiguous")
        restored = restored[:at] + before + restored[at + len(after):]
    require(restored == raw, "full derived source inverse differs")
    return result

def _source_bytes(sources, wanted):
    require(isinstance(sources, dict) and set(sources) == set(ROLE_PATHS.values()),
            "both complete source byte strings required")
    for path, raw in sources.items():
        require(type(raw) is bytes and identity(raw) == {
            k: wanted[path][k] for k in ("bytes", "sha256")},
            "complete source-stage bytes differ")
    return sources

def _stages(sources, value, direction):
    require(direction in ("forward", "inverse"), "unknown stage direction")
    forward = direction == "forward"
    current = dict(_source_bytes(sources, value["parent_consumers"] if forward else value["current_consumers"]))
    traces = []
    sequence = value["derived_stages"] if forward else reversed(value["derived_stages"])
    for stage in sequence:
        before = stage["input_sources"] if forward else stage["output_sources"]
        after = stage["output_sources"] if forward else stage["input_sources"]
        _source_bytes(current, before)
        result = {}
        for row in stage["consumers"].values():
            path = row["path"]
            result[path] = _splice(current[path], row, stage["input_sources"][path],
                                   stage["output_sources"][path], direction)
        _source_bytes(result, after)
        traces.append({"name": stage["name"], "direction": direction, "is_git_parent": False,
                       "input_sources": before, "output_sources": after,
                       "full_source_inverse_verified": True})
        current = result
    return current, traces

def database_source(root=ROOT):
    path = Path(root) / "hia/platform/node_initialization_current_v1/db_metadata_source.py"
    raw = regular(path)
    spec = importlib.util.spec_from_file_location("_names29_database_source", path)
    module = importlib.util.module_from_spec(spec)
    exec(compile(raw, str(path), "exec"), module.__dict__)
    require(regular(path) == raw, "database source helper changed during import")
    return module



def from_actual_parent(parent_sources, *, root=ROOT):
    value = bound_contract(root)
    names29 = _stages(parent_sources, value, "forward")[0]
    return database_source(root).apply_consumers(names29, root=root)

def recover_actual_parent(current_sources, *, root=ROOT):
    value = bound_contract(root)
    names29 = database_source(root).recover_consumers(current_sources, root=root)
    return _stages(names29, value, "inverse")[0]

def source_binding(root=ROOT):
    root = Path(root)
    require(root.is_absolute() and root.resolve(strict=True) == root, "canonical actual source root required")
    value = bound_contract(root)
    current = {path: regular(root / path, pin["mode"])
               for path, pin in value["current_consumers"].items()}
    database = database_source(root)
    db_contract, _ = database.contract(root)
    current_pins = {
        path: (db_contract["namespace_layer"]["after"] if path == database.STORE
               else db_contract["changed_files"][path]["after"])
        for path in current}
    require(all(identity(raw) == current_pins[path] for path, raw in current.items()),
            "complete source-stage bytes differ")
    database_binding = database.consumer_binding(root)
    names29 = database.recover_consumers(current, root=root)
    parent, inverse = _stages(names29, value, "inverse")
    repeated, forward = _stages(parent, value, "forward")
    require(repeated == names29 and database.apply_consumers(repeated, root=root) == current,
            "complete names/database/namespace source roundtrip differs")
    sources = {path: identity(raw) for path, raw in current.items()}
    modes = {path: pin["mode"] for path, pin in value["current_consumers"].items()}
    for group in (value["leaf_sources"], value["retained_support_sources"]):
        for relative, pin in group.items():
            raw = regular(root / relative)
            require(identity(raw) == pin, "actual leaf/support source differs: " + relative)
            sources[relative] = identity(raw)
            modes[relative] = 0o644
    for relative, pin in value["retained_parent_sources"].items():
        raw = regular(root / relative, pin["mode"])
        require(identity(raw) == {k: pin[k] for k in ("bytes", "sha256")},
                "inherited current27 source changed: " + relative)
        sources[relative] = identity(raw)
        modes[relative] = pin["mode"]
    contract_raw = regular(root / CONTRACT_PATH)
    require(identity(contract_raw) == CONTRACT_IDENTITY, "directory names contract changed during source binding")
    helper_raw = regular(root / HELPER_PATH)
    require(helper_raw == regular(Path(__file__).resolve()), "loaded source helper differs from actual source")
    for relative, raw in ((CONTRACT_PATH, contract_raw), (HELPER_PATH, helper_raw)):
        sources[relative] = identity(raw)
        modes[relative] = 0o644
    for relative, expected in database_binding["sources"].items():
        require(relative not in sources or sources[relative] == expected,
                "database and Names source mappings disagree")
        sources[relative] = expected
        modes[relative] = database_binding["source_modes"][relative]
    require(len(sources) == 71 and set(sources) == set(ROLE_PATHS.values())
            | set(value["leaf_sources"]) | set(value["retained_support_sources"])
            | set(RETAINED_PARENT_PATHS) | {CONTRACT_PATH, HELPER_PATH}
            | set(database_binding["sources"]),
            "complete inherited27 and added names source closure differs")
    for relative, expected in sources.items():
        require(identity(regular(root / relative, modes[relative])) == expected,
                "bound source bytes/mode changed during read interval: " + relative)
    return {
        "schema": "trnm.node-directory-names29.source-binding.v1",
        "sources": sources, "source_modes": modes,
        "db_metadata_source_transition": database_binding,
        "actual_published_parent": value["actual_published_parent"],
        "parent_qualification_evidence": value["parent_qualification_evidence"],
        "recovered_parent_consumers": {
            path: {**identity(raw), "mode": value["parent_consumers"][path]["mode"]}
            for path, raw in parent.items()},
        "derived_source_stages": forward, "inverse_source_stages": inverse,
        "contract": {"path": CONTRACT_PATH, "identity": CONTRACT_IDENTITY},
        "publication_scope": value["publication_scope"], "product_scope": value["product_scope"],
        "historical_leaf_evidence": value["historical_leaf_evidence"],
        "inherited_directory_stages": value["inherited_directory_stages"],
        "retained_parent_sources": value["retained_parent_sources"],
        "migration_scope": value["migration_scope"],
        "one_actual_git_parent_only": True,
        "complete_source_gaps_and_roundtrip_verified": True,
        "current_inputs_are_actual_source_bytes": True,
        "bound_source_bytes_and_modes_unchanged": True,
        "independent_published_parent_admission_required": True,
        "git_capture_post_parent_admission_performed_here": False,
        "complete_parent_tree_binding_performed_here": False,
        "product_qualification_claim": False,
    }
