"""Exact merged source projections; historical bytes are explicit data only."""
from __future__ import annotations
import hashlib
import importlib.util
import json
from pathlib import Path
import stat

ROOT = Path(__file__).absolute().parents[3]
PREFIX = "hia/platform/node_initialization_current_v1/"
CONTRACT = PREFIX + "projection_contract.json"
CONTRACT_PIN = {'bytes': 265213, 'sha256': '42785b7d7dcddfdfafe3d67b11811a5b1e5e9c3c3c602654b426503ab5766a15'}
SOURCE_PINS = {'hia/platform/node_init_schema_validation_v1/store_chain.py': {'bytes': 8338, 'sha256': 'e07a4a818a8b6d150c598bee767bd7ab1a2b14724c24c8aba4c723ac9bcbf0d4'}, 'hia/platform/node_init_schema_validation_v1/install_publication.py': {'bytes': 32627, 'sha256': '82b3f177ef3aba5ef2a43b1662cfb6446d1239384a2cdf1a7ba1d51cfe1cdd8d'}, 'hia/platform/node_directory_sync_v1/store_original.py': {'bytes': 1490, 'sha256': '0f02d2fde58df233f15034a2b17409e11669ccaa69f1b4059a0f2f1dfebe8f1f'}, 'hia/platform/node_directory_sync_v1/store_inverse.json': {'bytes': 863, 'sha256': '4191f16a468b1e64305292d104a89f96cb96aa9a4be4f63e05e0a4994de30b85'}, 'hia/platform/node_initialization_current_v1/source_census.py': {'bytes': 7027, 'sha256': '8614e626ca28d44d5c7bc7d5a2ce39c33539953293499975b9f966788c8aa78a'}}
STORE = "trillionnium/crates/trnm-pon-node/src/store.rs"
LIBRARY = "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs"
BUILD = "trillionnium/crates/trnm-sqlite-io-boundary/build_node_init_io.rs"
REGISTRIES = ("hia/components.json", "config/hia-migration-additions-v2.json")
CHAIN = "hia/platform/node_init_schema_validation_v1/store_chain.py"
PUBLISHER = "hia/platform/node_init_schema_validation_v1/install_publication.py"
DIRECTORY_HELPER = "hia/platform/node_directory_sync_v1/store_original.py"
CENSUS = PREFIX + "source_census.py"
BASE_COMMIT = "8089632b9307882fdade69e20d951bcdcf6d3d15"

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
    require(data.get("schema") == "trnm.node-initialization-current.exact-projection.v1"
            and data.get("actual_parent", {}).get("commit") == BASE_COMMIT
            and set(data.get("files", {})) == {STORE, LIBRARY, BUILD, *REGISTRIES},
            "merged projection contract differs")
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

def _historical(root):
    root = Path(root)
    info, contract_before = _contract(root)
    helpers = {name: _read(root, name, pin) for name, pin in SOURCE_PINS.items()}
    current = {name: _read(root, name, row["current"]) for name, row in info["files"].items()}
    for name in current:
        mode = stat.S_IMODE((root / name).lstat().st_mode)
        require(mode & 0o111 == 0 and info["files"][name]["git_mode"] == "100644",
                "merged ordinary source executable mode differs")
    views = {version: {name: _project(current[name][0], row["projections"][version])
                       for name, row in info["files"].items()}
             for version in ("prepared20", "incoming")}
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
    require(_read(root, CONTRACT) == contract_before, "projection contract interval changed")
    proof = {
        "schema": "trnm.node-initialization-current.historical-projection.v1",
        "actual_parent": info["actual_parent"], "original_tests": info["original_tests"],
        "store_chain": {"merged": identity(current[STORE][0]),
                        "incoming": identity(views["incoming"][STORE]),
                        **{name: identity(raw) for name, raw in stores.items()}},
        "library_chain": {"merged": identity(current[LIBRARY][0]),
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
    return {"prepared20": views["prepared20"], "incoming": views["incoming"], "proof": proof}

def current_binding(root=ROOT):
    root = Path(root)
    info, contract_before = _contract(root)
    census_raw, census_frame = _read(root, CENSUS, SOURCE_PINS[CENSUS])
    census = _module(root, CENSUS, census_raw)
    require(set(census.GENERATED) == set(info["generated_publications"]),
            "dual publication exclusion roster differs")
    names = census.caller_sources(root, info["required_callers"])
    require(not set(names).intersection(census.GENERATED), "generated publication input cycle")
    before = {name: _read(root, name) for name in names}
    _, _, proof = _historical(root)
    require(set(info["files"]) | set(SOURCE_PINS) | {CONTRACT, PREFIX + "merged_projection.py"} <= set(before),
            "actual source census omits a projection input")
    after = {name: _read(root, name) for name in names}
    require(before == after, "complete actual source interval changed")
    require(census.caller_sources(root, info["required_callers"]) == names,
            "complete actual source inventory changed")
    require(_read(root, CONTRACT) == contract_before
            and _read(root, CENSUS) == (census_raw, census_frame),
            "projection authority changed during actual capture")
    return {
        "schema": "trnm.node-initialization-current.merged-source-binding.v1",
        "sources": {name: identity(value[0]) for name, value in before.items()},
        "source_modes": {name: stat.S_IMODE(value[1][2]) for name, value in before.items()},
        "store_chain": proof["store_chain"], "library_chain": proof["library_chain"],
        "original_tests": proof["original_tests"], "actual_parent": proof["actual_parent"],
        "historical_projection": proof, "source_interval_unchanged": True,
        "whole_node_qualified": False, "production_activation": False,
    }
