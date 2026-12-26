"""Exact joint shell and seventeen-member initialization source projections.

The preceding merged checkout and older branches are explicit historical byte
payloads. Actual publication sources always come from the current checkout.
"""
from __future__ import annotations
import hashlib
import importlib.util
import json
from pathlib import Path
import stat

ROOT = Path(__file__).absolute().parents[3]
PREFIX = "hia/platform/node_initialization_current_v1/"
CONTRACT = PREFIX + "projection_contract.json"
CONTRACT_PIN = {'bytes': 4202177, 'sha256': '31f7ad3b6195dae96f39d83dc8d0399d46edc678445290c746309575c200b810'}
HISTORICAL_CONTRACT = PREFIX + "projection_contract_before_shell_metadata_v1.json"
HISTORICAL_CONTRACT_PIN = {'bytes': 265213, 'sha256': '42785b7d7dcddfdfafe3d67b11811a5b1e5e9c3c3c602654b426503ab5766a15'}
HISTORICAL_READER = PREFIX + "merged_projection_before_shell_metadata_v1.py"
HISTORICAL_READER_PIN = {'bytes': 11133, 'sha256': '75a015708c81255707c36db30166ddc5332986295f3002785cf191d0715f51aa'}
SOURCE_PINS = {'hia/platform/node_init_schema_validation_v1/store_chain.py': {'bytes': 8338, 'sha256': 'e07a4a818a8b6d150c598bee767bd7ab1a2b14724c24c8aba4c723ac9bcbf0d4'}, 'hia/platform/node_init_schema_validation_v1/install_publication.py': {'bytes': 32627, 'sha256': 'a50792f4c3ae74866d877422e591da1d7aaafc03f206b1e6be718b30487487fc'}, 'hia/platform/node_directory_sync_v1/store_original.py': {'bytes': 1490, 'sha256': '0f02d2fde58df233f15034a2b17409e11669ccaa69f1b4059a0f2f1dfebe8f1f'}, 'hia/platform/node_directory_sync_v1/store_inverse.json': {'bytes': 863, 'sha256': '4191f16a468b1e64305292d104a89f96cb96aa9a4be4f63e05e0a4994de30b85'}, 'hia/platform/node_initialization_current_v1/source_census.py': {'bytes': 7196, 'sha256': 'dbea409beaf58a95f8e99a1a61b7281b46601e8db02675722f590c14999e82d8'}, 'hia/platform/node_initialization_current_v1/merged_projection_before_shell_metadata_v1.py': {'bytes': 11133, 'sha256': '75a015708c81255707c36db30166ddc5332986295f3002785cf191d0715f51aa'}, 'hia/platform/node_initialization_current_v1/projection_contract_before_shell_metadata_v1.json': {'bytes': 265213, 'sha256': '42785b7d7dcddfdfafe3d67b11811a5b1e5e9c3c3c602654b426503ab5766a15'}, 'hia/platform/worker_shell_program_v1/parent_contract.json': {'bytes': 13461, 'sha256': 'caadeefdeec3714c0c57e32092a8c818b989ea688a4c136a39071fa1977e64d5'}}
STORE = "trillionnium/crates/trnm-pon-node/src/store.rs"
LIBRARY = "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs"
BUILD = "trillionnium/crates/trnm-sqlite-io-boundary/build_node_init_io.rs"
REGISTRIES = ("hia/components.json", "config/hia-migration-additions-v2.json")
CHAIN = "hia/platform/node_init_schema_validation_v1/store_chain.py"
PUBLISHER = "hia/platform/node_init_schema_validation_v1/install_publication.py"
DIRECTORY_HELPER = "hia/platform/node_directory_sync_v1/store_original.py"
CENSUS = PREFIX + "source_census.py"
BASE_COMMIT = '4e6de45cde63be5df266388683c2470d046eb5bd'  # Must match the actual published parent admitted by qualification.
HISTORICAL_INCOMING_COMMIT = "8089632b9307882fdade69e20d951bcdcf6d3d15"

def require(value, message):
    if not value:
        raise ValueError(message)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def _frame(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size,
            st.st_mtime_ns, st.st_ctime_ns)

def _read(root, name, expected=None):
    require(isinstance(name, str) and name and not Path(name).is_absolute()
            and Path(name).as_posix() == name and ".." not in Path(name).parts,
            "merged source path is not canonical")
    path = root / name
    require(root.is_absolute() and root.resolve() == root and path.resolve() == path,
            "merged source path contains a link")
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1,
            "merged source is not one regular file")
    raw = path.read_bytes()
    require(_frame(st) == _frame(path.lstat()), "merged source changed while reading")
    if expected is not None:
        require(identity(raw) == expected, "fixed merged source differs: " + name)
    return raw, _frame(st)

def _module(root, name, raw):
    spec = importlib.util.spec_from_file_location("_current_node_" + Path(name).stem, root / name)
    module = importlib.util.module_from_spec(spec)
    exec(compile(raw, str(root / name), "exec"), module.__dict__)
    return module

def _contract(root):
    raw, frame = _read(root, CONTRACT, CONTRACT_PIN)
    data = json.loads(raw)
    require(data.get("schema") == "trnm.node-initialization-current.exact-projection.v2"
            and data.get("historical_incoming_commit") == HISTORICAL_INCOMING_COMMIT
            and data.get("historical_contract") == {
                "path": HISTORICAL_CONTRACT, "identity": HISTORICAL_CONTRACT_PIN}
            and data.get("historical_reader") == {
                "path": HISTORICAL_READER, "identity": HISTORICAL_READER_PIN}
            and set(data.get("files", {})) == {STORE, LIBRARY, BUILD, *REGISTRIES},
            "merged projection contract differs")
    parent = data.get("actual_parent")
    require((BASE_COMMIT is None and parent is None)
            or (isinstance(BASE_COMMIT, str) and len(BASE_COMMIT) == 40
                and all(c in "0123456789abcdef" for c in BASE_COMMIT)
                and BASE_COMMIT != HISTORICAL_INCOMING_COMMIT
                and isinstance(parent, dict) and parent.get("commit") == BASE_COMMIT
                and parent.get("previous_commit") == HISTORICAL_INCOMING_COMMIT),
            "explicit joint published-parent contract differs")
    worker_ref = data.get("worker_parent_contract")
    require(isinstance(worker_ref, dict) and set(worker_ref) == {"path", "identity"}
            and worker_ref["path"] == "hia/platform/worker_shell_program_v1/parent_contract.json",
            "joint Worker parent-contract reference differs")
    worker_raw, _ = _read(root, worker_ref["path"], worker_ref["identity"])
    worker = json.loads(worker_raw)
    require(worker.get("schema") == "trnm.worker-shell-program.actual-parent-contract.v1",
            "joint Worker parent-contract schema differs")
    if parent is None:
        require(worker.get("actual_parent") is None and worker.get("current_module_pins") is None,
                "pending Node and Worker parent bindings disagree")
    else:
        require(isinstance(worker.get("actual_parent"), dict)
                and all(worker["actual_parent"].get(key) == parent.get(key)
                        for key in ("commit", "tree", "previous_commit")),
                "Node and Worker must bind the same actual published parent")
    return data, (raw, frame)

def _project(raw, description):
    require(identity(raw) == description["source"], "projection source identity differs")
    edits = description["edits"]
    unchanged = description["unchanged"]
    require(isinstance(edits, list) and isinstance(unchanged, list),
            "projection regions differ")
    pieces, cursor, observed = [], 0, []
    for edit in edits:
        require(set(edit) == {"offset", "remove_hex", "insert_hex"}
                and type(edit["offset"]) is int, "projection edit shape differs")
        at = edit["offset"]
        removed = bytes.fromhex(edit["remove_hex"])
        inserted = bytes.fromhex(edit["insert_hex"])
        require(cursor <= at <= len(raw) and at + len(removed) <= len(raw)
                and raw[at:at + len(removed)] == removed, "projection changed region differs")
        retained = raw[cursor:at]
        observed.append({"offset": cursor, **identity(retained)})
        pieces.extend((retained, inserted))
        cursor = at + len(removed)
    retained = raw[cursor:]
    observed.append({"offset": cursor, **identity(retained)})
    require(observed == unchanged, "projection unchanged regions differ")
    pieces.append(retained)
    recovered = b"".join(pieces)
    require(identity(recovered) == description["target"], "complete projected bytes differ")
    return recovered

def _project_chain(raw, description, expected_stage_count=None):
    require(isinstance(description, dict) and set(description) == {"source", "target", "stages"}
            and identity(raw) == description["source"], "versioned projection source differs")
    stages = description["stages"]
    if expected_stage_count is None:
        require(isinstance(stages, list) and 1 <= len(stages) <= 2,
                "versioned projection must retain one or two exact byte stages")
    else:
        require(type(expected_stage_count) is int and expected_stage_count in (1, 2, 3)
                and isinstance(stages, list) and len(stages) == expected_stage_count,
                "versioned projection exact stage count differs")
    recovered = raw
    for stage in stages:
        recovered = _project(recovered, stage)
    require(identity(recovered) == description["target"], "complete versioned projected bytes differ")
    return recovered


def _historical(root):
    root = Path(root)
    info, contract_before = _contract(root)
    helpers = {name: _read(root, name, pin) for name, pin in SOURCE_PINS.items()}
    current = {name: _read(root, name, row["current"]) for name, row in info["files"].items()}
    for name in current:
        mode = stat.S_IMODE((root / name).lstat().st_mode)
        require(mode & 0o111 == 0 and info["files"][name]["git_mode"] == "100644",
                "merged ordinary source executable mode differs")
    projection_counts = {"published_parent": 1, "prepared20": 2, "incoming": 2}
    # Actual registration binding adds its reviewed inverse only for the migration registry.
    registry_prefix = info["actual_parent"] is not None
    views = {
        version: {
            name: _project_chain(
                current[name][0], row["projections"][version],
                expected_stage_count=projection_counts[version]
                + int(registry_prefix and name == REGISTRIES[1]))
            for name, row in info["files"].items()}
        for version in ("published_parent", "prepared20", "incoming")}
    historical_raw, historical_frame = _read(root, HISTORICAL_CONTRACT, HISTORICAL_CONTRACT_PIN)
    historical_reader = _read(root, HISTORICAL_READER, HISTORICAL_READER_PIN)
    historical = json.loads(historical_raw)
    require(historical.get("schema") == "trnm.node-initialization-current.exact-projection.v1"
            and historical.get("actual_parent", {}).get("commit") == HISTORICAL_INCOMING_COMMIT
            and set(historical.get("files", {})) == set(info["files"]),
            "retained complete historical projection contract differs")
    for name, item in historical["files"].items():
        parent_raw = views["published_parent"][name]
        require(identity(parent_raw) == item["current"],
                "complete preceding merged source was not recovered: " + name)
        if info["actual_parent"] is not None:
            parent_entry = info["actual_parent"]["source_git_blobs"][name]
            parent_blob = hashlib.sha1(b"blob " + str(len(parent_raw)).encode() + b"\0" + parent_raw).hexdigest()
            require(parent_entry["blob"] == parent_blob and parent_entry["git_mode"] == "100644"
                    and parent_entry["identity"] == identity(parent_raw),
                    "preceding merged projection differs from its actual parent Git identity")
        for version in ("prepared20", "incoming"):
            require(_project(parent_raw, item["projections"][version]) == views[version][name],
                    "joint source did not preserve the complete historical projection: " + name)
    chain = _module(root, CHAIN, helpers[CHAIN][0])
    context = chain._context(root)
    try:
        stores = chain._store_chain(context, views["prepared20"][STORE])
        libraries = chain._library_chain(context, views["prepared20"][LIBRARY])
        context["prior_context"]["prior_context"]["prior"]._tests(current[STORE][0])
        require(chain.ORIGINAL_TESTS == info["original_tests"],
                "original initialization test identity differs")
    finally:
        chain._close(context)
    incoming = _module(root, DIRECTORY_HELPER, helpers[DIRECTORY_HELPER][0])
    require(incoming.recover_store(views["incoming"][STORE]) == stores["cleanup"],
            "incoming and prepared store branches do not join")
    lib_add = bytes.fromhex(info["directory_additions"]["library_hex"])
    incoming_library = views["incoming"][LIBRARY]
    require(incoming_library.count(lib_add) == 1
            and incoming_library.replace(lib_add, b"", 1) == libraries["cleanup"],
            "incoming and prepared library branches do not join")
    build = views["incoming"][BUILD]
    for field in ("build_module_hex", "build_call_hex"):
        addition = bytes.fromhex(info["directory_additions"][field])
        require(build.count(addition) == 1, "incoming build region differs")
        build = build.replace(addition, b"", 1)
    require(build == views["prepared20"][BUILD], "incoming build inverse differs")
    pub = _module(root, PUBLISHER, helpers[PUBLISHER][0])
    registration_inputs = {name: _read(root, name) for name in pub.IMMUTABLE}
    historical_registration = {name: value[0] for name, value in registration_inputs.items()}
    historical_registration.update({name: views["prepared20"][name] for name in REGISTRIES})
    registration = pub.validate_registration(historical_registration)
    for name, row in info["files"].items():
        raw = views["incoming"][name]
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(blob == row["incoming_git_blob"], "exact incoming Git blob projection differs")
    for name, value in {**helpers, **current, **registration_inputs}.items():
        require(_read(root, name) == value, "merged projection source interval changed")
    require(_read(root, CONTRACT) == contract_before
            and _read(root, HISTORICAL_CONTRACT) == (historical_raw, historical_frame)
            and _read(root, HISTORICAL_READER) == historical_reader,
            "projection or historical capsule interval changed")
    proof = {
        "schema": "trnm.node-initialization-current.historical-projection.v2",
        "historical_incoming_parent": historical["actual_parent"],
        "published_parent_projection_is_explicit_data": True,
        "actual_parent": info["actual_parent"], "original_tests": info["original_tests"],
        "store_chain": {"merged": identity(current[STORE][0]),
                        "published_parent": identity(views["published_parent"][STORE]),
                        "incoming": identity(views["incoming"][STORE]),
                        **{name: identity(raw) for name, raw in stores.items()}},
        "library_chain": {"merged": identity(current[LIBRARY][0]),
                          "published_parent": identity(views["published_parent"][LIBRARY]),
                          "incoming": identity(views["incoming"][LIBRARY]),
                          **{name: identity(raw) for name, raw in libraries.items()}},
        "historical_sources": {version: {name: identity(raw) for name, raw in rows.items()}
                               for version, rows in views.items()},
        "registration": registration, "registration_merge": info["registration_merge"],
        "historical_bytes_are_compilation_sources": False, "source_interval_unchanged": True,
    }
    return info, views, proof

def historical_projection(root=ROOT):
    """Return history as explicit byte payloads, never as an actual source root."""
    _, views, proof = _historical(Path(root))
    return {"published_parent": views["published_parent"], "prepared20": views["prepared20"],
            "incoming": views["incoming"], "proof": proof}

def current_binding(root=ROOT):
    root = Path(root)
    info, contract_before = _contract(root)
    require(BASE_COMMIT is not None and isinstance(info["actual_parent"], dict)
            and info["actual_parent"].get("commit") == BASE_COMMIT,
            "joint Node publication awaits its actual published parent")
    census_raw, census_frame = _read(root, CENSUS, SOURCE_PINS[CENSUS])
    census = _module(root, CENSUS, census_raw)
    require(set(census.GENERATED) == set(info["generated_publications"]),
            "dual publication exclusion roster differs")
    names = census.caller_sources(root, info["required_callers"], bound_inputs=info["bound_inputs"])
    require(not set(names).intersection(census.GENERATED), "generated publication input cycle")
    before = {name: _read(root, name) for name in names}
    _, _, proof = _historical(root)
    require(set(info["files"]) | set(SOURCE_PINS) | {CONTRACT, PREFIX + "merged_projection.py"} <= set(before),
            "actual source census omits a projection input")
    after = {name: _read(root, name) for name in names}
    require(before == after, "complete actual source interval changed")
    require(census.caller_sources(root, info["required_callers"], bound_inputs=info["bound_inputs"]) == names,
            "complete actual source inventory changed")
    require(_read(root, CONTRACT) == contract_before
            and _read(root, CENSUS) == (census_raw, census_frame),
            "projection authority changed during actual capture")
    return {
        "schema": "trnm.node-initialization-current.merged-source-binding.v2",
        "sources": {name: identity(value[0]) for name, value in before.items()},
        "source_modes": {name: stat.S_IMODE(value[1][2]) for name, value in before.items()},
        "store_chain": proof["store_chain"], "library_chain": proof["library_chain"],
        "original_tests": proof["original_tests"], "actual_parent": proof["actual_parent"],
        "historical_projection": proof, "source_interval_unchanged": True,
        "whole_node_qualified": False, "production_activation": False,
    }
