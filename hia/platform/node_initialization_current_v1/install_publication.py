"""Publish six ordinary Node initialization archives against one actual source map.

Historical source bytes are inverse proofs only. All builders use the actual
joint checkout, and installation requires its explicit fixed 4fa source admission.
Emission and installation do not execute Node, Cargo, or a native entry.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import threading
import traceback

ROOT = Path(__file__).absolute().parents[3]
PREFIX = "hia/platform/node_initialization_current_v1/"
HISTORY = "hia/platform/node_init_schema_validation_v1/"
DIRECTORY = "hia/platform/node_directory_sync_v1/"
NATIVE = "trillionnium/crates/trnm-sqlite-io-boundary/native/"
SCHEMA = "trnm.fixed4fa.node-six-source-bound-installation.v1"
BASE_COMMIT = "4fa93f305488edd3adb7192d3d4683c93f53e6af"
METADATA = "hia/platform/node_marker_metadata_statx_v1/"
MARKER_OPEN = "hia/platform/node_marker_open_v1/"
PATH_METADATA = "hia/platform/node_path_metadata_statx_v1/"
OWNER_LOCK = "hia/platform/node_owner_lock_v1/"
MARKER_CREATE = "hia/platform/node_marker_create_v1/"
PATH_EXISTS = "hia/platform/node_path_exists_v1/"
DIRECTORY_JOINT27 = "hia/platform/node_directory_joint27_v1/"
DIRECTORY_NAMES29 = "hia/platform/node_directory_names29_v1/"
COMPILER = {"bytes": 673903, "sha256": "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"}
TOOLCHAIN_COMMIT = "f33d8da316de8fdf27b504371f1a5310997ff548"
INIT_NAMES = ("node_init_io_selfhost.hex", "node_init_io_selfhost.manifest.json", "node_init_io_binding.rs")
DIRECTORY_NAMES = ("node_directory_sync_selfhost.hex", "node_directory_sync_selfhost.manifest.json",
                   "node_directory_sync_binding.rs")
DATABASE = "hia/platform/node_db_metadata_statx_v1/"
DB_NAMES = ("node_db_metadata_statx_selfhost.hex", "node_db_metadata_statx_selfhost.manifest.json",
            "node_db_metadata_statx_binding.rs")
OWNER_METADATA = "hia/platform/node_owner_metadata_statx_v1/"
OWNER_NAMES = ("node_owner_metadata_statx_selfhost.hex", "node_owner_metadata_statx_selfhost.manifest.json",
               "node_owner_metadata_statx_binding.rs")
CORE_PUBLICATION_NAMES = INIT_NAMES + DIRECTORY_NAMES
PATH_PRIMITIVES = "hia/platform/node_path_primitives_v1/"
PATH_NAMES = ("node_path_primitives_selfhost.hex", "node_path_primitives_selfhost.manifest.json",
              "node_path_primitives_binding.rs")
EXISTING_OWNER = "hia/platform/node_existing_owner_lock_v1/"
EXISTING_NAMES = ("node_existing_owner_lock_selfhost.hex", "node_existing_owner_lock_selfhost.manifest.json",
                  "node_existing_owner_lock_binding.rs")
PARENT_PUBLICATION_NAMES = CORE_PUBLICATION_NAMES + DB_NAMES + OWNER_NAMES + PATH_NAMES + EXISTING_NAMES
PUBLICATION_NAMES = PARENT_PUBLICATION_NAMES
GENERATED = tuple(NATIVE + name for name in PUBLICATION_NAMES)
ADDITIONAL_GENERATED = tuple(NATIVE + "tcp_frame_io_" + suffix
    for suffix in ("archive.hex", "manifest.json", "binding.rs")) + tuple(
    "trillionnium/crates/trnm-worker-agent/native/worker_pipe_drain_" + suffix
    for suffix in ("archive.hex", "manifest.json", "binding.rs"))
PROJECTION_PATH = PREFIX + "combined4fa_projection.py"
PROJECTION_PIN = {'bytes': 22353, 'sha256': '36d30a52440c2a8b756ea1ab11eb7116d9616bec4d686c09fd941fde1460061e'}
SUPPORT_PINS = {'hia/platform/node_directory_joint27_v1/merged_projection.py': {'bytes': 53595, 'sha256': 'dbe54e7d2679eb392ca30a0f55d7ec259cd0926ba7e45a7e8fb1bfd1085f3304'}, 'hia/platform/node_directory_joint27_v1/node_init_elf.py': {'bytes': 29127, 'sha256': '7f6cdbe1995edb5e7cd931438580f2425a659ee4f18fb59f59084632c249ca15'}, 'hia/platform/node_directory_joint27_v1/static_build.py': {'bytes': 22472, 'sha256': 'fddb6e32da183b281881f90bfd37b13a7115427775c0c4126e031236f4def8d4'}, 'hia/platform/node_directory_names29_v1/merged_projection.py': {'bytes': 66366, 'sha256': 'a20a0bd26bd9babda88b507fe2374f880528b6a50922c7ebad9e76081fc3589d'}, 'hia/platform/node_directory_names29_v1/static_build.py': {'bytes': 20243, 'sha256': '9db3a40df687e44f96c46e67b7eb31ce39f7051407cc222f690f8dde6e950612'}, 'hia/platform/node_directory_sync_v1/static_build.py': {'bytes': 8797, 'sha256': '22abafe9b00e7b89728a54fa44c66b30be9c87b4c86f5b150beb170d1368b3fb'}, 'hia/platform/node_init_schema_validation_v1/install_publication.py': {'bytes': 32627, 'sha256': 'a50792f4c3ae74866d877422e591da1d7aaafc03f206b1e6be718b30487487fc'}, 'hia/platform/node_init_schema_validation_v1/static_build.py': {'bytes': 12266, 'sha256': '517dd61e20a30189b4f980b90697ed06bc597ab3e053ed38afca6477bcbe3d37'}, 'hia/platform/node_initialization_current_v1/directory_archive.py': {'bytes': 16395, 'sha256': '04e3c576b550343d2c3b28c9d384393650508e6c23cf134b3b985db06101f2b6'}, 'hia/platform/node_initialization_current_v1/directory_joint27_contract.json': {'bytes': 26140, 'sha256': 'ba89a5a2c08afaa66a8e7609003714b86bb9af50f7d966651343408044295a0e'}, 'hia/platform/node_initialization_current_v1/directory_joint27_source.py': {'bytes': 14861, 'sha256': '745c06d05e01e9ddbf3dc11b2fe97fd0b32f24f051fe3b780a825b0527ed73ca'}, 'hia/platform/node_initialization_current_v1/directory_names29_contract.json': {'bytes': 17850, 'sha256': 'ffc417769608860d813748446c9ea962670ea7d9ef418b6a6d5e12f81e4c06e6'}, 'hia/platform/node_initialization_current_v1/directory_names29_source.py': {'bytes': 21487, 'sha256': '54ac6812a3b91b0fcab8b99dc93780fcfb621004c255f29e5625c8fa4f643c84'}, 'hia/platform/node_initialization_current_v1/node_init_elf.py': {'bytes': 25733, 'sha256': '55fa9032f4bc617f1342e8dfa1b12f092db5c01732985ac3d1799b9a500820aa'}, 'hia/platform/node_marker_create_v1/node_init_elf.py': {'bytes': 21821, 'sha256': '450fe2e4df803ebfbba0465366298a6c772abb69b540679625e07aa16775e32e'}, 'hia/platform/node_marker_create_v1/static_build.py': {'bytes': 16237, 'sha256': '125d8e033202bc0d01305213d969214c6932101b74dbb1e9384ccb5d3efe2aea'}, 'hia/platform/node_marker_metadata_statx_v1/node_init_elf.py': {'bytes': 18475, 'sha256': '5510bae0d9ffb8f24c08ed76a0ccd4168b5ae4091adbc4441da2aa3872e7eb51'}, 'hia/platform/node_marker_metadata_statx_v1/static_build.py': {'bytes': 15126, 'sha256': 'cc7f9a54c881ebc960e7505eff4d85527a872af6af54d7e5d1190f50f7c0cb7e'}, 'hia/platform/node_marker_open_v1/node_init_elf.py': {'bytes': 18927, 'sha256': '54318fb01ea5870f8ae0250a90b214b431d5c84498f3f166b4e097e7875e4960'}, 'hia/platform/node_marker_open_v1/static_build.py': {'bytes': 15250, 'sha256': '06a9318d2853353408df2a646dc13aa83f434604576d814992348128e352dae5'}, 'hia/platform/node_owner_lock_v1/node_init_elf.py': {'bytes': 20717, 'sha256': 'b58db2144ae0506596ade78406f7c8c8c841b7a39163dc1c86811f5f44110bdd'}, 'hia/platform/node_owner_lock_v1/static_build.py': {'bytes': 15834, 'sha256': '1ea742b8131ad995a984cab099d68b407d7a1efd8839dc5caa49f0efeee97fd3'}, 'hia/platform/node_path_exists_v1/merged_projection.py': {'bytes': 46653, 'sha256': '6a0af63c26619ebb44f943d633ff1784a08c59e4669440de0a024f926063c188'}, 'hia/platform/node_path_exists_v1/node_init_elf.py': {'bytes': 22407, 'sha256': 'ce5aaa7f7d4ca08856e7274bcc7562baa5fb84a39b4eeb0b075bc71fb86a54b3'}, 'hia/platform/node_path_exists_v1/static_build.py': {'bytes': 16411, 'sha256': 'b7d2c18862153145368319f9376b8343af61858c65593ad309cddefd4929527b'}, 'hia/platform/node_path_metadata_statx_v1/node_init_elf.py': {'bytes': 20187, 'sha256': '2d1a84c8b81308ebd049df13ccfa33e831888911c164b6278edf9fc1ea08219d'}, 'hia/platform/node_path_metadata_statx_v1/static_build.py': {'bytes': 15821, 'sha256': 'd52829d9c415e3f33d088443fea4aefe09c43aade92ad1217e4bfe42e7703817'}, 'hia/platform/node_initialization_current_v1/db_metadata_source.py': {'bytes': 11339, 'sha256': '1c5539253f72ccda635e9fb6bd1485dbec9898f2553c16f1084da71e199e9e7d'}, 'hia/platform/node_initialization_current_v1/db_metadata_source_contract.json': {'bytes': 11465, 'sha256': '8b1a95b3e6262aa7497f52360a0faddbf63e7ca915d5d3c285bac909822066f7'}, 'hia/platform/node_initialization_current_v1/db_metadata_archive.py': {'bytes': 21944, 'sha256': 'a14bd86360d31b02d3a1418c069ad969116114bb43cb3357ec01922250916080'}, 'hia/platform/node_db_metadata_statx_v1/static_build.py': {'bytes': 10781, 'sha256': '14e457d506e7028d6cdbab51398edddce4b776f6847b2c1ee5e72de25e505933'}, 'trillionnium/crates/trnm-pon-node/src/store/authenticated_migration/growth_rehearsal.rs': {'bytes': 36687, 'sha256': 'be118acc6415ade00ab7686c5a8adc4ab40afe0474b53561176e7e5de5a14f9b'}, 'hia/platform/node_initialization_current_v1/owner35_projection.py': {'bytes': 47710, 'sha256': '7372c6906fa716efb1571239bf729ecb710f632db833c12406901ab2a6dd48fe'}, 'hia/platform/node_initialization_current_v1/owner_metadata_archive.py': {'bytes': 22083, 'sha256': '3fc02f2d81a41de7c0d2c15d767b71cf2a900a40ee04ebbf9ea700869eb25945'}, 'hia/platform/node_initialization_current_v1/path47_projection.py': {'bytes': 49630, 'sha256': 'bd2da413b45b23c8509ffa04183e40aa483e02c16d043d16e435bb1b85c626ff'}, 'hia/platform/node_initialization_current_v1/path_primitives_archive.py': {'bytes': 55177, 'sha256': 'c4d240d6c83b4b2b7c3e83fc6873f0f248685cfaed8e0e8f8cd8de06909e450b'}, 'hia/platform/node_initialization_current_v1/existing49_projection.py': {'bytes': 54650, 'sha256': '62fbe10622f2d48c3368a77368e5bf14920442572499a396c93a8ea8accd5cb4'}, 'hia/platform/node_initialization_current_v1/existing_owner_archive.py': {'bytes': 23281, 'sha256': 'be0d1ee9fb8af15bea23ed2c985b8324a90d2a21383b9a1bb3510cec4ee3d6a9'}, 'hia/platform/node_initialization_current_v1/existing_owner_source.py': {'bytes': 10457, 'sha256': '13acf98a231a8a88ae4312808cfafd9be22009f5961b6bf902427143bc3ce460'}, 'hia/platform/node_initialization_current_v1/existing_owner_source_contract.json': {'bytes': 8941, 'sha256': 'f638bc32055ced93fdaef5994050c5f0bbec7f844a48caad1412bb7f31f6c758'}, 'hia/platform/node_initialization_current_v1/existingio49_projection.py': {'bytes': 55065, 'sha256': 'eaa16b85b6e6c0c621514d60991f997012c7859bd38eb39cc4095bdc24aaedb0'}, 'hia/platform/node_initialization_current_v1/existingio49_parent_contract.json': {'bytes': 10062, 'sha256': 'f1e9d6c51359dff61b26d140cad852d49b3258472d9420a990a2ac594963a122'}, 'hia/platform/node_initialization_current_v1/existing_io_source.py': {'bytes': 10821, 'sha256': '2f78274220356c0ec5aba23f0201f191f284ab75de1418557a896b0d36bcdcf5'}, 'hia/platform/node_initialization_current_v1/existing_io_source_contract.json': {'bytes': 17660, 'sha256': 'b69b9e21609d2985c8f276b6459a7c77a308781bd2d328795f153ba294cb6c36'}}

_MODULE_LOCK = threading.RLock()

def require(value, message):
    if not value:
        raise ValueError(message)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def canonical_json(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode("utf-8")

def _frame(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size,
            st.st_mtime_ns, st.st_ctime_ns)

def root_path(path):
    path = Path(path).absolute()
    require(path.resolve() == path and path.is_dir(), "canonical existing directory required")
    return path

def relative_name(name):
    require(isinstance(name, str) and name and not Path(name).is_absolute()
            and Path(name).as_posix() == name and ".." not in Path(name).parts,
            "canonical relative source path required")
    return name

def read_regular(root, name, expected=None):
    path = root_path(root) / relative_name(name)
    require(path.resolve() == path, "linked publication input")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            "publication input must be one regular file")
    raw = path.read_bytes()
    require(_frame(before) == _frame(path.lstat()), "publication input changed while reading")
    if expected is not None:
        require(identity(raw) == expected, "fixed publication input differs: " + name)
    return raw

def _capture(root, names):
    result = {}
    for name in names:
        path = root / relative_name(name)
        before = path.lstat()
        raw = read_regular(root, name)
        require(_frame(before) == _frame(path.lstat()), "capture interval changed")
        result[name] = (raw, _frame(before))
    return result

def _module(root, name, expected):
    raw = read_regular(root, name, expected)
    spec = importlib.util.spec_from_file_location("_current_dual_" + Path(name).stem, root / name)
    module = importlib.util.module_from_spec(spec)
    exec(compile(raw, str(root / name), "exec"), module.__dict__)
    require(read_regular(root, name, expected) == raw, "support source changed during import")
    return module

def _modules(root):
    root = root_path(root)
    before = _capture(root, SUPPORT_PINS)
    for name, row in before.items():
        require(identity(row[0]) == SUPPORT_PINS[name], "dual support identity differs")
    projection = _module(root, PROJECTION_PATH, PROJECTION_PIN)
    historical = _module(root, HISTORY + "install_publication.py",
                         SUPPORT_PINS[HISTORY + "install_publication.py"])
    with _MODULE_LOCK:
        missing = object()
        saved = sys.modules.get("node_init_elf", missing)
        try:
            elf = _module(root, PREFIX + "node_init_elf.py", SUPPORT_PINS[PREFIX + "node_init_elf.py"])
            sys.modules["node_init_elf"] = elf
            directory = _module(root, PREFIX + "directory_archive.py",
                                SUPPORT_PINS[PREFIX + "directory_archive.py"])
        finally:
            if saved is missing:
                sys.modules.pop("node_init_elf", None)
            else:
                sys.modules["node_init_elf"] = saved
    require(_capture(root, SUPPORT_PINS) == before, "dual support source interval changed")
    return projection, historical, elf, directory

def _database_module(root):
    _, _, elf, _ = _modules(root)
    with _MODULE_LOCK:
        missing = object()
        saved = sys.modules.get("node_init_elf", missing)
        try:
            sys.modules["node_init_elf"] = elf
            database = _module(root, PREFIX + "db_metadata_archive.py",
                               SUPPORT_PINS[PREFIX + "db_metadata_archive.py"])
        finally:
            if saved is missing:
                sys.modules.pop("node_init_elf", None)
            else:
                sys.modules["node_init_elf"] = saved
    return database



def _owner_module(root):
    _, _, elf, _ = _modules(root)
    with _MODULE_LOCK:
        missing = object()
        saved = sys.modules.get("node_init_elf", missing)
        try:
            sys.modules["node_init_elf"] = elf
            ownermetadata = _module(root, PREFIX + "owner_metadata_archive.py",
                               SUPPORT_PINS[PREFIX + "owner_metadata_archive.py"])
        finally:
            if saved is missing:
                sys.modules.pop("node_init_elf", None)
            else:
                sys.modules["node_init_elf"] = saved
    return ownermetadata


def _existing_module(root):
    _, _, elf, _ = _modules(root)
    with _MODULE_LOCK:
        missing = object()
        saved = sys.modules.get("node_init_elf", missing)
        try:
            sys.modules["node_init_elf"] = elf
            existingowner = _module(root, PREFIX + "existing_owner_archive.py",
                               SUPPORT_PINS[PREFIX + "existing_owner_archive.py"])
        finally:
            if saved is missing:
                sys.modules.pop("node_init_elf", None)
            else:
                sys.modules["node_init_elf"] = saved
    return existingowner


def _path_module(root):
    _, _, elf, _ = _modules(root)
    with _MODULE_LOCK:
        missing = object()
        saved = sys.modules.get("node_init_elf", missing)
        try:
            sys.modules["node_init_elf"] = elf
            pathprimitives = _module(root, PREFIX + "path_primitives_archive.py",
                               SUPPORT_PINS[PREFIX + "path_primitives_archive.py"])
        finally:
            if saved is missing:
                sys.modules.pop("node_init_elf", None)
            else:
                sys.modules["node_init_elf"] = saved
    return pathprimitives



def _source_map(value):
    require(isinstance(value, dict) and value, "complete source map required")
    for name, row in value.items():
        relative_name(name)
        require(isinstance(row, dict) and set(row) == {"bytes", "sha256"}
                and type(row["bytes"]) is int and row["bytes"] >= 0
                and isinstance(row["sha256"], str)
                and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]) is not None,
                "source identity shape differs")
    require(not set(value).intersection(GENERATED + ADDITIONAL_GENERATED),
            "generated publication source cycle")
    return value

def current_binding(root=ROOT):
    require(isinstance(BASE_COMMIT, str) and re.fullmatch(r"[0-9a-f]{40}", BASE_COMMIT) is not None,
            "joint publication awaits its actual published parent")
    executed = Path(__file__).absolute()
    require(read_regular(executed.parent, executed.name)
            == read_regular(root, PREFIX + "install_publication.py"),
            "executing dual publisher differs from the actual captured source")
    projection, _, _, _ = _modules(root)
    binding = projection.current_binding(root_path(root))
    _source_map(binding["sources"])
    require(binding.get("schema") == "trnm.fixed4fa.merged-source-binding.v1"
            and binding.get("actual_parent", {}).get("commit") == BASE_COMMIT
            and binding.get("source_interval_unchanged") is True
            and set(binding.get("source_modes", {})) == set(binding["sources"]),
            "actual merged source binding differs")
    require(set(SUPPORT_PINS) | {PREFIX + "install_publication.py", PREFIX + "PUBLICATION.md"}
            <= set(binding["sources"]), "actual map omits dual publication support")
    return binding

def caller_sources(root, additional=()):
    # Do not re-seed already expanded include_str/include_bytes data as Rust code.
    binding = current_binding(root)
    names = tuple(sorted(binding["sources"]))
    require(all(relative_name(name) in binding["sources"] for name in additional),
            "additional caller is outside the explicit actual census")
    return names

def capture_sources(root, callers):
    binding = current_binding(root)
    require(tuple(callers) == tuple(sorted(binding["sources"])),
            "complete dual caller roster differs")
    return binding["sources"], binding

def _json(raw, label):
    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, label + " contains a duplicate key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs)

def render_directory_binding(manifest_raw, source_map, directory):
    _source_map(source_map)
    lines = [
        "// Generated by hia/platform/node_initialization_current_v1/install_publication.py.",
        "// Source/archive binding only; emission is not Node qualification.",
        'pub const COMPILER_SHA256: &str = "' + COMPILER["sha256"] + '";',
    ]
    for name, value in (
        ("MANIFEST", identity(manifest_raw)),
        ("ARCHIVE", {"bytes": directory.DIRECTORY_ARCHIVE[0], "sha256": directory.DIRECTORY_ARCHIVE[1]}),
        ("ARCHIVE_HEX", {"bytes": directory.DIRECTORY_HEX[0], "sha256": directory.DIRECTORY_HEX[1]}),
    ):
        lines.extend(("pub const " + name + "_BYTES: usize = " + str(value["bytes"]) + ";",
                      'pub const ' + name + '_SHA256: &str = "' + value["sha256"] + '";'))
    lines.append("pub const SOURCES: &[(&str, usize, &str)] = &[")
    for name, value in sorted(source_map.items()):
        lines.extend(("    (", "        " + json.dumps(name, ensure_ascii=False) + ",",
                      "        " + str(value["bytes"]) + ",",
                      '        "' + value["sha256"] + '",', "    ),"))
    lines.extend(("];", ""))
    return re.sub(
        r'(?m)^(pub const [A-Z0-9_]+: &str =) ("[0-9a-f]{64}";)$',
        lambda match: match[1] + "\n    " + match[2] if len(match[0]) > 100 else match[0],
        "\n".join(lines)).encode("utf-8")

def render_initialization_binding(manifest_raw, source_map, elf):
    _source_map(source_map)
    manifest = _json(manifest_raw, "initialization manifest")
    require(manifest["archive"] == {"bytes": elf.ARCHIVE_PIN[0], "sha256": elf.ARCHIVE_PIN[1]}
            and manifest["archive_hex"] == {"bytes": elf.HEX_PIN[0], "sha256": elf.HEX_PIN[1]},
            "twenty-nine-member initialization binding archive differs")
    mid, archive, archive_hex = identity(manifest_raw), manifest["archive"], manifest["archive_hex"]
    lines = [
        "// Generated by hia/platform/node_initialization_current_v1/install_publication.py.",
        "// Source/archive binding only; emission is not Node qualification.",
        "pub const MANIFEST_BYTES: usize = " + str(mid["bytes"]) + ";",
        'pub const MANIFEST_SHA256: &str = "' + mid["sha256"] + '";',
        "pub const ARCHIVE_BYTES: usize = " + str(archive["bytes"]) + ";",
        'pub const ARCHIVE_SHA256: &str = "' + archive["sha256"] + '";',
        "pub const ARCHIVE_HEX_BYTES: usize = " + str(archive_hex["bytes"]) + ";",
        'pub const ARCHIVE_HEX_SHA256: &str = "' + archive_hex["sha256"] + '";',
        'pub const COMPILER_SHA256: &str = "' + COMPILER["sha256"] + '";',
        'pub const TOOLCHAIN_COMMIT: &str = "' + TOOLCHAIN_COMMIT + '";',
        "pub const SOURCES: &[(&str, usize, &str)] = &[",
    ]
    for name, value in sorted(source_map.items()):
        lines.extend(("    (", "        " + json.dumps(name, ensure_ascii=False) + ",",
                      "        " + str(value["bytes"]) + ",",
                      '        "' + value["sha256"] + '",', "    ),"))
    lines.extend(("];", ""))
    return re.sub(
        r'(?m)^(pub const [A-Z0-9_]+: &str =) ("[0-9a-f]{64}";)$',
        lambda match: match[1] + "\n    " + match[2] if len(match[0]) > 100 else match[0],
        "\n".join(lines)).encode("utf-8")

def validate_metadata_manifest(manifest, actual_map, historical, elf):
    fields = {
        "schema", "status", "profile", "target", "source_files", "support_files", "tooling_files",
        "compiler", "archive", "archive_hex", "archive_members", "member_order", "public_symbols",
        "private_step_symbols", "transport_calls", "build_records", "caller_sources",
        "minimum_caller_binding_present", "source_interval_unchanged", "native_io_executed_by_this_build",
        "whole_node_qualified", "production_activation", "actual_published_parent",
        "prior_nine_manifest", "prior_nine_archive_unchanged",
    }
    require(isinstance(manifest, dict) and set(manifest) == fields,
            "complete eleven-member manifest fields differ")
    require(manifest["schema"] == elf.SCHEMA and manifest["status"] == "EMITTED_NOT_EXECUTED"
            and manifest["profile"] == "selfhost" and manifest["target"] == "x86_64-unknown-linux-gnu"
            and manifest["compiler"] == COMPILER and manifest["actual_published_parent"] is None,
            "eleven-member manifest backend or scope differs")
    for key, expected in (
        ("minimum_caller_binding_present", True), ("source_interval_unchanged", True),
        ("prior_nine_archive_unchanged", True), ("native_io_executed_by_this_build", False),
        ("whole_node_qualified", False), ("production_activation", False),
    ):
        require(manifest[key] is expected, "eleven-member manifest claim differs: " + key)
    callers = tuple(sorted(actual_map))
    historical.validate_static_manifest(manifest["prior_nine_manifest"], actual_map, callers)
    require(manifest["caller_sources"] == actual_map,
            "initialization caller map does not bind the complete actual source map")
    merged = {}
    for group in ("source_files", "support_files", "tooling_files", "caller_sources"):
        rows = _source_map(manifest[group])
        for name, pin in rows.items():
            require(name in actual_map and pin == actual_map[name]
                    and (name not in merged or merged[name] == pin),
                    "eleven-member actual source groups disagree")
            merged[name] = pin
    require(merged == actual_map, "eleven-member source union differs")
    elf.validate_nine_predecessor(manifest)


def validate_marker_open_manifest(manifest, actual_map, historical, elf):
    fields = {
        "schema", "status", "profile", "target", "source_files", "support_files", "tooling_files",
        "compiler", "archive", "archive_hex", "archive_members", "member_order", "public_symbols",
        "private_step_symbols", "transport_calls", "build_records", "caller_sources",
        "minimum_caller_binding_present", "source_interval_unchanged", "native_io_executed_by_this_build",
        "whole_node_qualified", "production_activation", "actual_published_parent",
        "prior_eleven_manifest", "prior_eleven_archive_unchanged",
    }
    require(isinstance(manifest, dict) and set(manifest) == fields,
            "complete thirteen-member manifest fields differ")
    require(manifest["schema"] == elf.SCHEMA and manifest["status"] == "EMITTED_NOT_EXECUTED"
            and manifest["profile"] == "selfhost" and manifest["target"] == "x86_64-unknown-linux-gnu"
            and manifest["compiler"] == COMPILER and manifest["actual_published_parent"] is None,
            "thirteen-member manifest backend or scope differs")
    for key, expected in (
        ("minimum_caller_binding_present", True), ("source_interval_unchanged", True),
        ("prior_eleven_archive_unchanged", True), ("native_io_executed_by_this_build", False),
        ("whole_node_qualified", False), ("production_activation", False),
    ):
        require(manifest[key] is expected, "thirteen-member manifest claim differs: " + key)
    validate_metadata_manifest(manifest["prior_eleven_manifest"], actual_map, historical, elf.ELEVEN)
    require(manifest["caller_sources"] == actual_map,
            "marker-open caller map does not bind the complete actual source map")
    merged = {}
    for group in ("source_files", "support_files", "tooling_files", "caller_sources"):
        rows = _source_map(manifest[group])
        for name, pin in rows.items():
            require(name in actual_map and pin == actual_map[name]
                    and (name not in merged or merged[name] == pin),
                    "thirteen-member actual source groups disagree")
            merged[name] = pin
    require(merged == actual_map, "thirteen-member source union differs")
    elf.validate_eleven_predecessor(manifest)


def validate_path_metadata_manifest(manifest, actual_map, historical, elf):
    fields = {
        "schema", "status", "profile", "target", "source_files", "support_files", "tooling_files",
        "compiler", "archive", "archive_hex", "archive_members", "member_order", "public_symbols",
        "private_step_symbols", "transport_calls", "build_records", "caller_sources",
        "minimum_caller_binding_present", "source_interval_unchanged", "native_io_executed_by_this_build",
        "whole_node_qualified", "production_activation", "actual_published_parent",
        "prior_thirteen_manifest", "prior_thirteen_archive_unchanged",
    }
    require(isinstance(manifest, dict) and set(manifest) == fields,
            "complete fifteen-member manifest fields differ")
    require(manifest["schema"] == elf.SCHEMA and manifest["status"] == "EMITTED_NOT_EXECUTED"
            and manifest["profile"] == "selfhost" and manifest["target"] == "x86_64-unknown-linux-gnu"
            and manifest["compiler"] == COMPILER and manifest["actual_published_parent"] is None,
            "fifteen-member manifest backend or scope differs")
    for key, expected in (
        ("minimum_caller_binding_present", True), ("source_interval_unchanged", True),
        ("prior_thirteen_archive_unchanged", True), ("native_io_executed_by_this_build", False),
        ("whole_node_qualified", False), ("production_activation", False),
    ):
        require(manifest[key] is expected, "fifteen-member manifest claim differs: " + key)
    validate_marker_open_manifest(manifest["prior_thirteen_manifest"], actual_map, historical, elf.THIRTEEN)
    require(manifest["caller_sources"] == actual_map,
            "pathname-metadata caller map does not bind the complete actual source map")
    merged = {}
    for group in ("source_files", "support_files", "tooling_files", "caller_sources"):
        rows = _source_map(manifest[group])
        for name, pin in rows.items():
            require(name in actual_map and pin == actual_map[name]
                    and (name not in merged or merged[name] == pin),
                    "fifteen-member actual source groups disagree")
            merged[name] = pin
    require(merged == actual_map, "fifteen-member source union differs")
    elf.validate_thirteen_predecessor(manifest)



def validate_owner_lock_manifest(manifest, actual_map, historical, elf):
    fields = {
        "schema", "status", "profile", "target", "source_files", "support_files", "tooling_files",
        "compiler", "archive", "archive_hex", "archive_members", "member_order", "public_symbols",
        "private_step_symbols", "transport_calls", "build_records", "caller_sources",
        "minimum_caller_binding_present", "source_interval_unchanged", "native_io_executed_by_this_build",
        "whole_node_qualified", "production_activation", "actual_published_parent",
        "prior_fifteen_manifest", "prior_fifteen_archive_unchanged",
    }
    require(isinstance(manifest, dict) and set(manifest) == fields,
            "complete seventeen-member manifest fields differ")
    require(manifest["schema"] == elf.SCHEMA and manifest["status"] == "EMITTED_NOT_EXECUTED"
            and manifest["profile"] == "selfhost" and manifest["target"] == "x86_64-unknown-linux-gnu"
            and manifest["compiler"] == COMPILER and manifest["actual_published_parent"] is None,
            "seventeen-member manifest backend or scope differs")
    for key, expected in (
        ("minimum_caller_binding_present", True), ("source_interval_unchanged", True),
        ("prior_fifteen_archive_unchanged", True), ("native_io_executed_by_this_build", False),
        ("whole_node_qualified", False), ("production_activation", False),
    ):
        require(manifest[key] is expected, "seventeen-member manifest claim differs: " + key)
    validate_path_metadata_manifest(manifest["prior_fifteen_manifest"], actual_map, historical, elf.FIFTEEN)
    require(manifest["caller_sources"] == actual_map,
            "owner-lock caller map does not bind the complete actual source map")
    merged = {}
    for group in ("source_files", "support_files", "tooling_files", "caller_sources"):
        rows = _source_map(manifest[group])
        for name, pin in rows.items():
            require(name in actual_map and pin == actual_map[name]
                    and (name not in merged or merged[name] == pin),
                    "seventeen-member actual source groups disagree")
            merged[name] = pin
    require(merged == actual_map, "seventeen-member source union differs")
    elf.validate_fifteen_predecessor(manifest)


def validate_marker_create_manifest(manifest, actual_map, historical, elf):
    fields = {
        "schema", "status", "profile", "target", "source_files", "support_files", "tooling_files",
        "compiler", "archive", "archive_hex", "archive_members", "member_order", "public_symbols",
        "private_step_symbols", "transport_calls", "build_records", "caller_sources",
        "minimum_caller_binding_present", "source_interval_unchanged", "native_io_executed_by_this_build",
        "whole_node_qualified", "production_activation", "actual_published_parent",
        "prior_seventeen_manifest", "prior_seventeen_archive_unchanged",
    }
    require(isinstance(manifest, dict) and set(manifest) == fields,
            "complete nineteen-member manifest fields differ")
    require(manifest["schema"] == elf.SCHEMA and manifest["status"] == "EMITTED_NOT_EXECUTED"
            and manifest["profile"] == "selfhost" and manifest["target"] == "x86_64-unknown-linux-gnu"
            and manifest["compiler"] == COMPILER and manifest["actual_published_parent"] is None,
            "nineteen-member manifest backend or scope differs")
    for key, expected in (
        ("minimum_caller_binding_present", True), ("source_interval_unchanged", True),
        ("prior_seventeen_archive_unchanged", True), ("native_io_executed_by_this_build", False),
        ("whole_node_qualified", False), ("production_activation", False),
    ):
        require(manifest[key] is expected, "nineteen-member manifest claim differs: " + key)
    validate_owner_lock_manifest(manifest["prior_seventeen_manifest"], actual_map, historical, elf.SEVENTEEN)
    require(manifest["caller_sources"] == actual_map,
            "marker-create caller map does not bind the complete actual source map")
    merged = {}
    for group in ("source_files", "support_files", "tooling_files", "caller_sources"):
        rows = _source_map(manifest[group])
        for name, pin in rows.items():
            require(name in actual_map and pin == actual_map[name]
                    and (name not in merged or merged[name] == pin),
                    "nineteen-member actual source groups disagree")
            merged[name] = pin
    require(merged == actual_map, "nineteen-member source union differs")
    elf.validate_seventeen_predecessor(manifest)

def validate_path_exists_manifest(manifest, actual_map, historical, elf):
    fields = {
        "schema", "status", "profile", "target", "source_files", "support_files", "tooling_files",
        "compiler", "archive", "archive_hex", "archive_members", "member_order", "public_symbols",
        "private_step_symbols", "transport_calls", "build_records", "caller_sources",
        "minimum_caller_binding_present", "source_interval_unchanged", "native_io_executed_by_this_build",
        "whole_node_qualified", "production_activation", "actual_published_parent",
        "prior_nineteen_manifest", "prior_nineteen_archive_unchanged",
    }
    require(isinstance(manifest, dict) and set(manifest) == fields,
            "complete twenty-one-member manifest fields differ")
    require(manifest["schema"] == elf.SCHEMA and manifest["status"] == "EMITTED_NOT_EXECUTED"
            and manifest["profile"] == "selfhost" and manifest["target"] == "x86_64-unknown-linux-gnu"
            and manifest["compiler"] == COMPILER and manifest["actual_published_parent"] is None,
            "twenty-one-member manifest backend or scope differs")
    for key, expected in (
        ("minimum_caller_binding_present", True), ("source_interval_unchanged", True),
        ("prior_nineteen_archive_unchanged", True), ("native_io_executed_by_this_build", False),
        ("whole_node_qualified", False), ("production_activation", False),
    ):
        require(manifest[key] is expected, "twenty-one-member manifest claim differs: " + key)
    validate_marker_create_manifest(manifest["prior_nineteen_manifest"], actual_map, historical, elf.NINETEEN)
    require(manifest["caller_sources"] == actual_map,
            "path-exists caller map does not bind the complete actual source map")
    merged = {}
    for group in ("source_files", "support_files", "tooling_files", "caller_sources"):
        rows = _source_map(manifest[group])
        for name, pin in rows.items():
            require(name in actual_map and pin == actual_map[name]
                    and (name not in merged or merged[name] == pin),
                    "twenty-one-member actual source groups disagree")
            merged[name] = pin
    require(merged == actual_map, "twenty-one-member source union differs")
    elf.validate_nineteen_predecessor(manifest)

def validate_directory_joint27_manifest(manifest, actual_map, historical, elf):
    fields = {
        "schema", "status", "profile", "target", "source_files", "support_files", "tooling_files",
        "compiler", "archive", "archive_hex", "archive_members", "member_order", "public_symbols",
        "private_step_symbols", "transport_calls", "build_records", "caller_sources",
        "minimum_caller_binding_present", "source_interval_unchanged", "native_io_executed_by_this_build",
        "whole_node_qualified", "production_activation", "actual_published_parent",
        "prior_twentyone_manifest", "prior_twentyone_archive_unchanged",
        "three_directory_leaves_freshly_emitted",
    }
    require(isinstance(manifest, dict) and set(manifest) == fields,
            "complete twenty-seven-member manifest fields differ")
    require(manifest["schema"] == elf.SCHEMA and manifest["status"] == "EMITTED_NOT_EXECUTED"
            and manifest["profile"] == "selfhost" and manifest["target"] == "x86_64-unknown-linux-gnu"
            and manifest["compiler"] == COMPILER and manifest["actual_published_parent"] is None,
            "twenty-seven-member manifest backend or scope differs")
    for key, expected in (
        ("minimum_caller_binding_present", True), ("source_interval_unchanged", True),
        ("prior_twentyone_archive_unchanged", True), ("native_io_executed_by_this_build", False),
        ("whole_node_qualified", False), ("production_activation", False),
    ):
        require(manifest[key] is expected, "twenty-seven-member manifest claim differs: " + key)
    validate_path_exists_manifest(manifest["prior_twentyone_manifest"], actual_map, historical, elf.TWENTYONE)
    require(manifest["caller_sources"] == actual_map,
            "joint27 caller map does not bind the complete actual source map")
    merged = {}
    for group in ("source_files", "support_files", "tooling_files", "caller_sources"):
        rows = _source_map(manifest[group])
        for name, pin in rows.items():
            require(name in actual_map and pin == actual_map[name]
                    and (name not in merged or merged[name] == pin),
                    "twenty-seven-member actual source groups disagree")
            merged[name] = pin
    require(merged == actual_map, "twenty-seven-member source union differs")
    elf.validate_twentyone_predecessor(manifest)

def validate_initialization_manifest(manifest, actual_map, historical, elf):
    fields = {
        "schema", "status", "profile", "target", "source_files", "support_files", "tooling_files",
        "compiler", "archive", "archive_hex", "archive_members", "member_order", "public_symbols",
        "private_step_symbols", "transport_calls", "build_records", "caller_sources",
        "minimum_caller_binding_present", "source_interval_unchanged", "native_io_executed_by_this_build",
        "whole_node_qualified", "production_activation", "actual_published_parent",
        "prior_twentyseven_manifest", "prior_twentyseven_archive_unchanged",
        "directory_names_freshly_emitted",
    }
    require(isinstance(manifest, dict) and set(manifest) == fields,
            "complete twenty-nine-member manifest fields differ")
    require(manifest["schema"] == elf.SCHEMA and manifest["status"] == "EMITTED_NOT_EXECUTED"
            and manifest["profile"] == "selfhost" and manifest["target"] == "x86_64-unknown-linux-gnu"
            and manifest["compiler"] == COMPILER and manifest["actual_published_parent"] is None,
            "twenty-nine-member manifest backend or scope differs")
    for key, expected in (
        ("minimum_caller_binding_present", True), ("source_interval_unchanged", True),
        ("prior_twentyseven_archive_unchanged", True), ("native_io_executed_by_this_build", False),
        ("whole_node_qualified", False), ("production_activation", False),
    ):
        require(manifest[key] is expected, "twenty-nine-member manifest claim differs: " + key)
    validate_directory_joint27_manifest(manifest["prior_twentyseven_manifest"], actual_map, historical, elf.TWENTYSEVEN)
    require(manifest["caller_sources"] == actual_map,
            "Names29 caller map does not bind the complete actual source map")
    merged = {}
    for group in ("source_files", "support_files", "tooling_files", "caller_sources"):
        rows = _source_map(manifest[group])
        for name, pin in rows.items():
            require(name in actual_map and pin == actual_map[name]
                    and (name not in merged or merged[name] == pin),
                    "twenty-nine-member actual source groups disagree")
            merged[name] = pin
    require(merged == actual_map, "twenty-nine-member source union differs")
    elf.validate_twentyseven_predecessor(manifest)


def validate_publications(root, init_build, directory_build, actual_map, *, bootstrap_binding=None):
    """Validate actual builder files and receipts; never substitute historical sources."""
    root, init_build, directory_build = map(root_path, (root, init_build, directory_build))
    require(init_build != directory_build and root not in init_build.parents
            and root not in directory_build.parents and init_build not in root.parents
            and directory_build not in root.parents and init_build not in directory_build.parents
            and directory_build not in init_build.parents, "separate external builder outputs required")
    _source_map(actual_map)
    projection, historical, elf, directory = _modules(root)
    binding = (projection.current_binding(root) if bootstrap_binding is None
               else _bootstrap_binding(root, bootstrap_binding))
    require(binding["sources"] == actual_map, "builder map differs from actual merged sources")
    callers = tuple(sorted(actual_map))
    inputs = {}
    def take(build, name):
        key = str(build / name)
        before = _capture(build, (name,))[name]
        require(key not in inputs or inputs[key] == before, "build input interval differs")
        inputs[key] = before
        return before[0]
    init_manifest_raw = take(init_build, INIT_NAMES[1])
    init_manifest = _json(init_manifest_raw, "initialization manifest")
    validate_initialization_manifest(init_manifest, actual_map, historical, elf)
    init_hex = take(init_build, INIT_NAMES[0])
    init_archive = take(init_build, "libtrnm_node_init_io_hia.a")
    decoded_init, init_members = elf.validate_archive(init_hex, init_manifest)
    require(decoded_init == init_archive and len(init_members) == 29,
            "full initialization archive validation differs")
    joint_manifest_raw = take(init_build, "prior-twentyseven/" + INIT_NAMES[1])
    joint_manifest = _json(joint_manifest_raw, "fresh twenty-seven-member manifest")
    require(joint_manifest == init_manifest["prior_twentyseven_manifest"],
            "actual freshly emitted twenty-seven-member manifest differs")
    joint_hex = take(init_build, "prior-twentyseven/" + INIT_NAMES[0])
    joint_archive = take(init_build, "prior-twentyseven/libtrnm_node_init_io_hia.a")
    decoded_joint, joint_members = elf.TWENTYSEVEN.validate_archive(joint_hex, joint_manifest)
    require(decoded_joint == joint_archive and len(joint_members) == 27
            and tuple(init_members)[:27] == tuple(joint_members)
            and all(init_members[name] == raw for name, raw in joint_members.items()),
            "fresh twenty-seven-member predecessor complete bytes changed")
    for name, raw in joint_members.items():
        require(take(init_build, "prior-twentyseven/" + name) == raw,
                "fresh twenty-seven-member object differs from its archive")
    exists_manifest_raw = take(init_build, "prior-twentyseven/prior-twentyone/" + INIT_NAMES[1])
    exists_manifest = _json(exists_manifest_raw, "fresh twenty-one-member manifest")
    require(exists_manifest == joint_manifest["prior_twentyone_manifest"],
            "actual freshly emitted twenty-one-member manifest differs")
    exists_hex = take(init_build, "prior-twentyseven/prior-twentyone/" + INIT_NAMES[0])
    exists_archive = take(init_build, "prior-twentyseven/prior-twentyone/libtrnm_node_init_io_hia.a")
    decoded_exists, exists_members = elf.TWENTYONE.validate_archive(exists_hex, exists_manifest)
    require(decoded_exists == exists_archive and len(exists_members) == 21
            and tuple(init_members)[:21] == tuple(exists_members)
            and all(init_members[name] == raw for name, raw in exists_members.items()),
            "fresh twenty-one-member predecessor complete bytes changed")
    for name, raw in exists_members.items():
        require(take(init_build, "prior-twentyseven/prior-twentyone/" + name) == raw,
                "fresh twenty-one-member object differs from its archive")
    create_manifest_raw = take(init_build, "prior-twentyseven/prior-twentyone/prior-nineteen/" + INIT_NAMES[1])
    create_manifest = _json(create_manifest_raw, "fresh nineteen-member manifest")
    require(create_manifest == exists_manifest["prior_nineteen_manifest"],
            "actual freshly emitted nineteen-member manifest differs")
    create_hex = take(init_build, "prior-twentyseven/prior-twentyone/prior-nineteen/" + INIT_NAMES[0])
    create_archive = take(init_build, "prior-twentyseven/prior-twentyone/prior-nineteen/libtrnm_node_init_io_hia.a")
    decoded_create, create_members = elf.NINETEEN.validate_archive(create_hex, create_manifest)
    require(decoded_create == create_archive and len(create_members) == 19
            and tuple(init_members)[:19] == tuple(create_members)
            and all(init_members[name] == raw for name, raw in create_members.items()),
            "fresh nineteen-member predecessor complete bytes changed")
    for name, raw in create_members.items():
        require(take(init_build, "prior-twentyseven/prior-twentyone/prior-nineteen/" + name) == raw,
                "fresh nineteen-member object differs from its archive")
    owner_manifest_raw = take(init_build, "prior-twentyseven/prior-twentyone/prior-nineteen/prior-seventeen/" + INIT_NAMES[1])
    owner_manifest = _json(owner_manifest_raw, "fresh seventeen-member manifest")
    require(owner_manifest == create_manifest["prior_seventeen_manifest"],
            "actual freshly emitted seventeen-member manifest differs")
    owner_hex = take(init_build, "prior-twentyseven/prior-twentyone/prior-nineteen/prior-seventeen/" + INIT_NAMES[0])
    owner_archive = take(init_build, "prior-twentyseven/prior-twentyone/prior-nineteen/prior-seventeen/libtrnm_node_init_io_hia.a")
    decoded_owner, owner_members = elf.SEVENTEEN.validate_archive(owner_hex, owner_manifest)
    require(decoded_owner == owner_archive and len(owner_members) == 17
            and tuple(init_members)[:17] == tuple(owner_members)
            and all(init_members[name] == raw for name, raw in owner_members.items()),
            "fresh seventeen-member predecessor complete bytes changed")
    for name, raw in owner_members.items():
        require(take(init_build, "prior-twentyseven/prior-twentyone/prior-nineteen/prior-seventeen/" + name) == raw,
                "fresh seventeen-member object differs from its archive")
    path_manifest_raw = take(init_build, "prior-twentyseven/prior-twentyone/prior-nineteen/prior-seventeen/prior-fifteen/" + INIT_NAMES[1])
    path_manifest = _json(path_manifest_raw, "fresh fifteen-member manifest")
    require(path_manifest == owner_manifest["prior_fifteen_manifest"],
            "actual freshly emitted fifteen-member manifest differs")
    path_hex = take(init_build, "prior-twentyseven/prior-twentyone/prior-nineteen/prior-seventeen/prior-fifteen/" + INIT_NAMES[0])
    path_archive = take(init_build, "prior-twentyseven/prior-twentyone/prior-nineteen/prior-seventeen/prior-fifteen/libtrnm_node_init_io_hia.a")
    decoded_path, path_members = elf.FIFTEEN.validate_archive(path_hex, path_manifest)
    require(decoded_path == path_archive and len(path_members) == 15
            and tuple(init_members)[:15] == tuple(path_members)
            and all(init_members[name] == raw for name, raw in path_members.items()),
            "fresh fifteen-member predecessor complete bytes changed")
    for name, raw in path_members.items():
        require(take(init_build, "prior-twentyseven/prior-twentyone/prior-nineteen/prior-seventeen/prior-fifteen/" + name) == raw,
                "fresh fifteen-member object differs from its archive")
    open_manifest_raw = take(init_build, "prior-twentyseven/prior-twentyone/prior-nineteen/prior-seventeen/prior-fifteen/prior-thirteen/" + INIT_NAMES[1])
    open_manifest = _json(open_manifest_raw, "fresh thirteen-member manifest")
    require(open_manifest == path_manifest["prior_thirteen_manifest"],
            "actual freshly emitted thirteen-member manifest differs")
    open_hex = take(init_build, "prior-twentyseven/prior-twentyone/prior-nineteen/prior-seventeen/prior-fifteen/prior-thirteen/" + INIT_NAMES[0])
    open_archive = take(init_build, "prior-twentyseven/prior-twentyone/prior-nineteen/prior-seventeen/prior-fifteen/prior-thirteen/libtrnm_node_init_io_hia.a")
    decoded_open, open_members = elf.FIFTEEN.THIRTEEN.validate_archive(open_hex, open_manifest)
    require(decoded_open == open_archive and len(open_members) == 13
            and tuple(init_members)[:13] == tuple(open_members)
            and all(init_members[name] == raw for name, raw in open_members.items()),
            "fresh thirteen-member predecessor complete bytes changed")
    for name, raw in open_members.items():
        require(take(init_build, "prior-twentyseven/prior-twentyone/prior-nineteen/prior-seventeen/prior-fifteen/prior-thirteen/" + name) == raw,
                "fresh thirteen-member object differs from its archive")
    metadata_manifest_raw = take(init_build, "prior-twentyseven/prior-twentyone/prior-nineteen/prior-seventeen/prior-fifteen/prior-thirteen/prior-eleven/" + INIT_NAMES[1])
    metadata_manifest = _json(metadata_manifest_raw, "fresh eleven-member manifest")
    require(metadata_manifest == open_manifest["prior_eleven_manifest"],
            "actual freshly emitted eleven-member manifest differs")
    metadata_hex = take(init_build, "prior-twentyseven/prior-twentyone/prior-nineteen/prior-seventeen/prior-fifteen/prior-thirteen/prior-eleven/" + INIT_NAMES[0])
    metadata_archive = take(init_build, "prior-twentyseven/prior-twentyone/prior-nineteen/prior-seventeen/prior-fifteen/prior-thirteen/prior-eleven/libtrnm_node_init_io_hia.a")
    decoded_metadata, metadata_members = elf.FIFTEEN.THIRTEEN.ELEVEN.validate_archive(metadata_hex, metadata_manifest)
    require(decoded_metadata == metadata_archive and len(metadata_members) == 11
            and tuple(init_members)[:11] == tuple(metadata_members)
            and all(init_members[name] == raw for name, raw in metadata_members.items()),
            "fresh eleven-member predecessor complete bytes changed")
    for name, raw in metadata_members.items():
        require(take(init_build, "prior-twentyseven/prior-twentyone/prior-nineteen/prior-seventeen/prior-fifteen/prior-thirteen/prior-eleven/" + name) == raw,
                "fresh eleven-member object differs from its archive")
    prior_manifest_raw = take(init_build, "prior-twentyseven/prior-twentyone/prior-nineteen/prior-seventeen/prior-fifteen/prior-thirteen/prior-eleven/prior-nine/" + INIT_NAMES[1])
    require(_json(prior_manifest_raw, "fresh nine-member manifest") == metadata_manifest["prior_nine_manifest"],
            "actual freshly emitted nine-member manifest differs")
    prior_hex = take(init_build, "prior-twentyseven/prior-twentyone/prior-nineteen/prior-seventeen/prior-fifteen/prior-thirteen/prior-eleven/prior-nine/" + INIT_NAMES[0])
    prior_archive = take(init_build, "prior-twentyseven/prior-twentyone/prior-nineteen/prior-seventeen/prior-fifteen/prior-thirteen/prior-eleven/prior-nine/libtrnm_node_init_io_hia.a")
    prior_members = historical.validate_archive(prior_archive, prior_hex)
    require(tuple(init_members)[:9] == tuple(prior_members)
            and all(init_members[name] == raw for name, raw in prior_members.items()),
            "fresh predecessor complete member bytes changed")
    emitted = {}
    for stem, expected in historical.ORIGINALS.items():
        original_name, receipt_name = stem + ".original.o", stem + ".receipt.json"
        original = take(init_build, original_name)
        receipt_raw = take(init_build, receipt_name)
        require(identity(original) == expected, "actual initialization original object differs")
        require(_json(receipt_raw, "initialization build receipt")
                == init_manifest["build_records"][stem]["receipt"],
                "actual initialization receipt differs from manifest")
        emitted[original_name] = identity(original)
        emitted[receipt_name] = identity(receipt_raw)
    metadata_original = take(init_build, "node_marker_metadata_statx_step.original.o")
    metadata_receipt = take(init_build, "node_marker_metadata_statx_step.receipt.json")
    metadata_owner = init_manifest["build_records"]["node_marker_metadata_statx_step"]
    require(identity(metadata_original) == metadata_owner["original"]
            and _json(metadata_receipt, "metadata emission receipt") == metadata_owner["receipt"],
            "actual metadata emission original or receipt differs")
    emitted["node_marker_metadata_statx_step.original.o"] = identity(metadata_original)
    emitted["node_marker_metadata_statx_step.receipt.json"] = identity(metadata_receipt)
    open_original = take(init_build, "node_marker_open_step.original.o")
    open_receipt = take(init_build, "node_marker_open_step.receipt.json")
    open_owner = init_manifest["build_records"]["node_marker_open_step"]
    require(identity(open_original) == open_owner["original"]
            and _json(open_receipt, "marker-open emission receipt") == open_owner["receipt"],
            "actual marker-open emission original or receipt differs")
    emitted["node_marker_open_step.original.o"] = identity(open_original)
    emitted["node_marker_open_step.receipt.json"] = identity(open_receipt)
    path_original = take(init_build, "node_path_metadata_statx_step.original.o")
    path_receipt = take(init_build, "node_path_metadata_statx_step.receipt.json")
    path_owner = init_manifest["build_records"]["node_path_metadata_statx_step"]
    require(identity(path_original) == path_owner["original"]
            and _json(path_receipt, "pathname-metadata emission receipt") == path_owner["receipt"],
            "actual pathname-metadata emission original or receipt differs")
    emitted["node_path_metadata_statx_step.original.o"] = identity(path_original)
    emitted["node_path_metadata_statx_step.receipt.json"] = identity(path_receipt)
    owner_original = take(init_build, "node_owner_lock_step.original.o")
    owner_receipt = take(init_build, "node_owner_lock_step.receipt.json")
    owner_record = init_manifest["build_records"]["node_owner_lock_step"]
    require(identity(owner_original) == owner_record["original"]
            and _json(owner_receipt, "owner-lock emission receipt") == owner_record["receipt"],
            "actual owner-lock emission original or receipt differs")
    emitted["node_owner_lock_step.original.o"] = identity(owner_original)
    emitted["node_owner_lock_step.receipt.json"] = identity(owner_receipt)
    create_original = take(init_build, "node_marker_create_step.original.o")
    create_receipt = take(init_build, "node_marker_create_step.receipt.json")
    create_record = init_manifest["build_records"]["node_marker_create_step"]
    require(identity(create_original) == create_record["original"]
            and _json(create_receipt, "marker-create emission receipt") == create_record["receipt"],
            "actual marker-create emission original or receipt differs")
    emitted["node_marker_create_step.original.o"] = identity(create_original)
    emitted["node_marker_create_step.receipt.json"] = identity(create_receipt)
    exists_original = take(init_build, "node_path_exists_step.original.o")
    exists_receipt = take(init_build, "node_path_exists_step.receipt.json")
    exists_record = init_manifest["build_records"]["node_path_exists_step"]
    require(identity(exists_original) == exists_record["original"]
            and _json(exists_receipt, "path-exists emission receipt") == exists_record["receipt"],
            "actual path-exists emission original or receipt differs")
    emitted["node_path_exists_step.original.o"] = identity(exists_original)
    emitted["node_path_exists_step.receipt.json"] = identity(exists_receipt)
    for leaf in (*elf.DIRECTORY_LEAVES, *elf.NAMES_LEAVES):
        original_name = leaf["stem"] + ".original.o"
        receipt_name = leaf["stem"] + ".receipt.json"
        original = take(init_build, original_name)
        receipt = take(init_build, receipt_name)
        record = init_manifest["build_records"][leaf["stem"]]
        require(identity(original) == record["original"]
                and _json(receipt, "directory leaf emission receipt") == record["receipt"],
                "actual directory leaf emission original or receipt differs")
        emitted[original_name] = identity(original)
        emitted[receipt_name] = identity(receipt)
    for name, raw in init_members.items():
        require(take(init_build, name) == raw, "actual initialization member differs from archive")
    directory_manifest_raw = take(directory_build, DIRECTORY_NAMES[1])
    directory_manifest = _json(directory_manifest_raw, "directory manifest")
    fields = {
        "schema", "status", "target", "profile", "compiler", "sources", "archive", "archive_hex",
        "member_order", "archive_members", "public_symbol", "private_step_symbol", "transport_call",
        "step_receipt", "original_step", "minimum_caller_binding_present", "source_interval_unchanged",
        "native_io_executed_by_this_build", "whole_node_qualified", "production_activation",
    }
    require(set(directory_manifest) == fields and directory_manifest["sources"] == actual_map,
            "directory manifest does not share the complete actual source map")
    directory_hex = take(directory_build, DIRECTORY_NAMES[0])
    directory_raw = take(directory_build, "libtrnm_node_directory_sync_hia.a")
    decoded_directory, directory_members = directory.validate_directory_archive(
        directory_hex, directory_manifest)
    require(decoded_directory == directory_raw and len(directory_members) == 2,
            "separate directory archive readback differs")
    for name, raw in directory_members.items():
        require(take(directory_build, name) == raw, "actual directory member differs from archive")
    directory_original = take(directory_build, "node_directory_sync_step.original.o")
    directory_receipt_raw = take(directory_build, "node_directory_sync_step.receipt.json")
    require(identity(directory_original) == directory.DIRECTORY_ORIGINAL
            and _json(directory_receipt_raw, "directory build receipt") == directory_manifest["step_receipt"],
            "actual directory emission object or receipt differs")
    init_binding = render_initialization_binding(init_manifest_raw, actual_map, elf)
    files = dict(zip(INIT_NAMES, (init_hex, init_manifest_raw, init_binding)))
    files.update(zip(DIRECTORY_NAMES, (directory_hex, directory_manifest_raw,
                 render_directory_binding(directory_manifest_raw, actual_map, directory))))
    require(set(files) == set(CORE_PUBLICATION_NAMES), "complete six-file retained publication group differs")
    for path, before in inputs.items():
        path = Path(path)
        require(_capture(path.parent, (path.name,))[path.name] == before,
                "actual builder files changed during validation")
    require((projection.current_binding(root) if bootstrap_binding is None
             else _bootstrap_binding(root, bootstrap_binding)) == binding,
            "actual source interval changed during validation")
    evidence = {
        "schema": "trnm.node-initialization-current.dual-static-validation.v9",
        "status": "VALIDATED_NOT_EXECUTED",
        "initialization": {
            "archive": identity(init_archive), "archive_hex": identity(init_hex),
            "member_order": list(init_members), "archive_members": init_manifest["archive_members"],
            "emitted_originals_and_receipts": emitted,
            "prior_nine_members_unchanged": True,
            "prior_eleven_members_unchanged": True,
            "prior_thirteen_members_unchanged": True,
            "prior_fifteen_members_unchanged": True,
            "prior_seventeen_members_unchanged": True,
            "prior_nineteen_members_unchanged": True,
            "prior_twentyone_members_unchanged": True,
            "prior_twentyseven_members_unchanged": True,
            "fresh_twentyseven_archive": identity(joint_archive),
            "fresh_twentyseven_manifest": identity(joint_manifest_raw),
            "fresh_twentyone_archive": identity(exists_archive),
            "fresh_twentyone_manifest": identity(exists_manifest_raw),
            "fresh_nineteen_archive": identity(create_archive),
            "fresh_nineteen_manifest": identity(create_manifest_raw),
            "fresh_seventeen_archive": identity(owner_archive),
            "fresh_seventeen_manifest": identity(owner_manifest_raw),
            "fresh_fifteen_archive": identity(path_archive),
            "fresh_fifteen_manifest": identity(path_manifest_raw),
            "fresh_thirteen_archive": identity(open_archive),
            "fresh_thirteen_manifest": identity(open_manifest_raw),
            "fresh_eleven_archive": identity(metadata_archive),
            "fresh_eleven_manifest": identity(metadata_manifest_raw),
            "fresh_nine_archive": identity(prior_archive),
            "fresh_nine_manifest": identity(prior_manifest_raw),
        },
        "directory": {
            "archive": identity(directory_raw), "archive_hex": identity(directory_hex),
            "member_order": list(directory_members), "archive_members": directory_manifest["archive_members"],
            "original": identity(directory_original), "receipt": identity(directory_receipt_raw),
        },
        "same_actual_source_map": True, "source_count": len(actual_map),
        "source_interval_unchanged": True, "archives_combined": False,
        "node_executed": False, "cargo_executed": False, "native_entry_executed": False,
        "build_inputs": {path: identity(row[0]) for path, row in sorted(inputs.items())},
    }
    return files, evidence

def validate_database_publication(root, build, actual_map):
    """Require the third real archive, all members, original receipt and source map."""
    root, build = root_path(root), root_path(build)
    require(root not in build.parents and build not in root.parents,
            "database builder output must be external to source")
    database = _database_module(root)
    _source_map(actual_map)
    inputs = {}
    def take(name):
        row = _capture(build, (name,))[name]
        require(name not in inputs or inputs[name] == row,
                "database builder input interval differs")
        inputs[name] = row
        return row[0]
    manifest_raw = take(DB_NAMES[1])
    manifest = _json(manifest_raw, "database metadata manifest")
    encoded = take(DB_NAMES[0])
    archive, members = database.validate_db_archive(encoded, manifest, actual_map)
    require(take("libtrnm_node_db_metadata_statx_hia.a") == archive,
            "actual database static archive differs")
    for name, raw in members.items():
        require(take(name) == raw, "actual database object differs: " + name)
    original = take("node_db_metadata_statx_step.original.o")
    receipt = take("node_db_metadata_statx_step.receipt.json")
    require(identity(original) == database.DB_ORIGINAL
            and _json(receipt, "database metadata receipt") == manifest["step_receipt"],
            "actual database original HIA emission or receipt differs")
    binding = database.render_binding(manifest_raw)
    require(take(DB_NAMES[2]) == binding, "actual database Rust binding differs")
    require({name: identity(row[0]) for name, row in _capture(root, actual_map).items()} == actual_map,
            "database builder source map differs from the actual source")
    require(_capture(build, inputs) == inputs, "database builder output interval changed")
    files = dict(zip(DB_NAMES, (encoded, manifest_raw, binding)))
    return files, {
        "schema": "trnm.node-db-metadata.static-validation.v1",
        "status": "VALIDATED_NOT_EXECUTED",
        "archive": identity(archive), "archive_hex": identity(encoded),
        "member_order": list(members), "archive_members": manifest["archive_members"],
        "original": identity(original), "receipt": identity(receipt),
        "source_count": len(actual_map), "same_actual_source_map": True,
        "source_interval_unchanged": True, "node_executed": False,
        "cargo_executed": False, "native_entry_executed": False,
        "build_inputs": {name: identity(row[0]) for name, row in inputs.items()},
    }



def validate_owner_publication(root, build, actual_map):
    """Require the fourth real archive, all members, original receipt and source map."""
    root, build = root_path(root), root_path(build)
    require(root not in build.parents and build not in root.parents,
            "owner builder output must be external to source")
    owner = _owner_module(root)
    _source_map(actual_map)
    inputs = {}
    def take(name):
        row = _capture(build, (name,))[name]
        require(name not in inputs or inputs[name] == row,
                "owner builder input interval differs")
        inputs[name] = row
        return row[0]
    manifest_raw = take(OWNER_NAMES[1])
    manifest = _json(manifest_raw, "owner metadata manifest")
    encoded = take(OWNER_NAMES[0])
    archive, members = owner.validate_owner_archive(encoded, manifest, actual_map)
    require(take("libtrnm_node_owner_metadata_statx_hia.a") == archive,
            "actual owner static archive differs")
    for name, raw in members.items():
        require(take(name) == raw, "actual owner object differs: " + name)
    original = take("node_owner_metadata_statx_step.original.o")
    receipt = take("node_owner_metadata_statx_step.receipt.json")
    require(identity(original) == owner.OWNER_ORIGINAL
            and _json(receipt, "owner metadata receipt") == manifest["step_receipt"],
            "actual owner original HIA emission or receipt differs")
    binding = owner.render_binding(manifest_raw)
    require(take(OWNER_NAMES[2]) == binding, "actual owner Rust binding differs")
    require({name: identity(row[0]) for name, row in _capture(root, actual_map).items()} == actual_map,
            "owner builder source map differs from the actual source")
    require(_capture(build, inputs) == inputs, "owner builder output interval changed")
    files = dict(zip(OWNER_NAMES, (encoded, manifest_raw, binding)))
    return files, {
        "schema": "trnm.node-owner-metadata.static-validation.v1",
        "status": "VALIDATED_NOT_EXECUTED",
        "archive": identity(archive), "archive_hex": identity(encoded),
        "member_order": list(members), "archive_members": manifest["archive_members"],
        "original": identity(original), "receipt": identity(receipt),
        "source_count": len(actual_map), "same_actual_source_map": True,
        "source_interval_unchanged": True, "node_executed": False,
        "cargo_executed": False, "native_entry_executed": False,
        "build_inputs": {name: identity(row[0]) for name, row in inputs.items()},
    }


def validate_existing_publication(root, build, actual_map):
    """Require the sixth real archive, all members, original receipt and source map."""
    root, build = root_path(root), root_path(build)
    require(root not in build.parents and build not in root.parents,
            "existing builder output must be external to source")
    existing = _existing_module(root)
    _source_map(actual_map)
    inputs = {}
    def take(name):
        row = _capture(build, (name,))[name]
        require(name not in inputs or inputs[name] == row,
                "existing builder input interval differs")
        inputs[name] = row
        return row[0]
    manifest_raw = take(EXISTING_NAMES[1])
    manifest = _json(manifest_raw, "existing metadata manifest")
    encoded = take(EXISTING_NAMES[0])
    archive, members = existing.validate_existing_owner_archive(encoded, manifest, actual_map)
    require(take("libtrnm_node_existing_owner_lock_hia.a") == archive,
            "actual existing static archive differs")
    for name, raw in members.items():
        require(take(name) == raw, "actual existing object differs: " + name)
    original = take("node_existing_owner_lock_step.original.o")
    receipt = take("node_existing_owner_lock_step.receipt.json")
    require(identity(original) == existing.EXISTING_OWNER_ORIGINAL
            and _json(receipt, "existing metadata receipt") == manifest["step_receipt"],
            "actual existing original HIA emission or receipt differs")
    binding = existing.render_binding(manifest_raw)
    require(take(EXISTING_NAMES[2]) == binding, "actual existing Rust binding differs")
    require({name: identity(row[0]) for name, row in _capture(root, actual_map).items()} == actual_map,
            "existing builder source map differs from the actual source")
    require(_capture(build, inputs) == inputs, "existing builder output interval changed")
    files = dict(zip(EXISTING_NAMES, (encoded, manifest_raw, binding)))
    return files, {
        "schema": "trnm.node-existing-owner-lock.static-validation.v1",
        "status": "VALIDATED_NOT_EXECUTED",
        "archive": identity(archive), "archive_hex": identity(encoded),
        "member_order": list(members), "archive_members": manifest["archive_members"],
        "original": identity(original), "receipt": identity(receipt),
        "source_count": len(actual_map), "same_actual_source_map": True,
        "source_interval_unchanged": True, "node_executed": False,
        "cargo_executed": False, "native_entry_executed": False,
        "build_inputs": {name: identity(row[0]) for name, row in inputs.items()},
    }


def validate_path_publication(root, build, actual_map):
    """Require all twelve real path members, seven original emissions and full source map."""
    root, build = root_path(root), root_path(build)
    require(root not in build.parents and build not in root.parents,
            "path builder output must be external to source")
    path = _path_module(root)
    _source_map(actual_map)
    inputs = {}
    def take(name):
        row = _capture(build, (name,))[name]
        require(name not in inputs or inputs[name] == row,
                "path builder input interval differs")
        inputs[name] = row
        return row[0]
    manifest_raw = take(PATH_NAMES[1])
    manifest = _json(manifest_raw, "path primitives manifest")
    encoded = take(PATH_NAMES[0])
    archive, members = path.validate_path_archive(encoded, manifest, actual_map)
    require(take("libtrnm_node_path_primitives_hia.a") == archive,
            "actual path primitives static archive differs")
    for name, raw in members.items():
        require(take(name) == raw, "actual path primitives object differs: " + name)
    emissions = {}
    for group in path.PATH_GROUPS:
        original_name = group["stem"] + ".original.o"
        receipt_name = group["stem"] + ".receipt.json"
        original = take(original_name)
        receipt_raw = take(receipt_name)
        receipt = _json(receipt_raw, "path primitive original receipt")
        require(identity(original) == group["original_pin"]
                and receipt == manifest["build_records"][group["role"]]["receipt"]
                and receipt["output"] == str(build / original_name),
                "actual path original HIA emission or receipt differs: " + group["role"])
        emissions[group["role"]] = {"original": identity(original), "receipt": identity(receipt_raw)}
    require(len(emissions) == 7, "path primitive original emission roster differs")
    binding = path.render_binding(manifest_raw)
    require(take(PATH_NAMES[2]) == binding, "actual path primitives Rust binding differs")
    require({name: identity(row[0]) for name, row in _capture(root, actual_map).items()} == actual_map,
            "path builder source map differs from the actual source")
    require(_capture(build, inputs) == inputs, "path builder output interval changed")
    files = dict(zip(PATH_NAMES, (encoded, manifest_raw, binding)))
    return files, {
        "schema": "trnm.node-path-primitives.static-validation.v1",
        "status": "VALIDATED_NOT_EXECUTED",
        "archive": identity(archive), "archive_hex": identity(encoded),
        "member_order": list(members), "archive_members": manifest["archive_members"],
        "original_emissions": emissions, "source_count": len(actual_map),
        "same_actual_source_map": True, "source_interval_unchanged": True,
        "node_executed": False, "cargo_executed": False, "native_entry_executed": False,
        "build_inputs": {name: identity(row[0]) for name, row in inputs.items()},
    }



def write_new(path, raw, mode=0o600):
    path = Path(path).absolute()
    require(path.parent.resolve() == path.parent and path.parent.is_dir()
            and not path.exists() and not path.is_symlink(), "fresh canonical output file required")
    with path.open("xb") as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    os.chmod(path, mode)
    require(read_regular(path.parent, path.name) == raw, "output readback differs")
    return {"path": str(path), **identity(raw), "mode": mode}

def _run(root, output, label, argv, timeout, environment=None):
    require(re.fullmatch(r"[a-z0-9-]+", label) is not None, "command log label differs")
    record = {"argv": [str(x) for x in argv], "cwd": str(root), "returncode": None}
    try:
        completed = subprocess.run(record["argv"], cwd=root, env=environment,
                                   capture_output=True, timeout=timeout)
        stdout, stderr = completed.stdout, completed.stderr
        record["returncode"] = completed.returncode
    except subprocess.TimeoutExpired as error:
        stdout, stderr = error.stdout or b"", error.stderr or b""
        record["timed_out"] = True
        write_new(output / (label + ".stdout.raw"), stdout)
        write_new(output / (label + ".stderr.raw"), stderr)
        record.update(stdout=identity(stdout), stderr=identity(stderr))
        write_new(output / (label + ".command.json"), canonical_json(record))
        raise
    write_new(output / (label + ".stdout.raw"), stdout)
    write_new(output / (label + ".stderr.raw"), stderr)
    record.update(stdout=identity(stdout), stderr=identity(stderr))
    write_new(output / (label + ".command.json"), canonical_json(record))
    require(completed.returncode == 0 and not stderr, "command failed; original streams retained: " + label)
    return stdout, record

def build_commands(root, output, compiler, callers, *, bootstrap_binding=None):
    projection, historical, _, _ = _modules(root)
    binding = (projection.current_binding(root) if bootstrap_binding is None
               else _bootstrap_binding(root, bootstrap_binding))
    require(binding["sources"].keys() == set(callers), "build command source roster differs")
    return {
        "initialization": [sys.executable, str(root / (DIRECTORY_NAMES29 + "static_build.py")),
                           "--source-root", str(root), "--tooling-root", str(root),
                           "--output-dir", str(output / "initialization-static"),
                           "--compiler", str(compiler), "--compiler-sha256", COMPILER["sha256"],
                           "--caller-root", str(root),
                           *[word for name in callers for word in ("--caller-source", name)]],
        "database": [sys.executable, str(root / (DATABASE + "static_build.py")),
                     "--source-root", str(root), "--output-dir", str(output / "database-static"),
                     "--compiler", str(compiler),
                     *[word for name in callers for word in ("--caller-source", name)]],
        "owner": [sys.executable, str(root / (OWNER_METADATA + "static_build.py")),
                  "--source-root", str(root), "--output-dir", str(output / "owner-static"),
                  "--compiler", str(compiler),
                  *[word for name in callers for word in ("--caller-source", name)]],
        "path": [sys.executable, str(root / (PATH_PRIMITIVES + "static_build.py")),
                 "--source-root", str(root), "--output-dir", str(output / "path-static"),
                 "--compiler", str(compiler),
                 *[word for name in callers for word in ("--caller-source", name)]],
        "existing": [sys.executable, str(root / (EXISTING_OWNER + "static_build.py")),
                     "--source-root", str(root), "--output-dir", str(output / "existing-static"),
                     "--compiler", str(compiler),
                     *[word for name in callers for word in ("--caller-source", name)]],
        "directory": [sys.executable, str(root / (DIRECTORY + "static_build.py")),
                      "--source-root", str(root), "--output-dir", str(output / "directory-static"),
                      "--compiler", str(compiler),
                      *[word for name in callers for word in ("--caller-source", name)]],
    }

def _external_original(reference):
    require(isinstance(reference, dict) and set(reference) == {"path", "identity"},
            "exact external original reference required")
    path = Path(reference["path"])
    require(path.is_absolute() and path.resolve() == path, "canonical external original required")
    raw = read_regular(path.parent, path.name, reference["identity"])
    return _json(raw, "external original")

def _admission(root, reference):
    admitted = _external_original(reference)
    require(admitted.get("schema") == "trnm.fixed4fa.combined-source-admission.v1"
            and admitted.get("status") == "SOURCE_ADMITTED_NOT_QUALIFIED"
            and admitted.get("worktree") == str(root)
            and admitted.get("actual_git_parent") == {
                "commit": BASE_COMMIT, "tree": "f7a3b2991627c06a563a83196b565ddb9feec0c3"},
            "combined actual source admission differs")
    initial = _external_original(admitted["initial_source_manifest"])
    files, modes = initial["files"], initial["physical_modes"]
    require(isinstance(files, dict) and files and set(files) == set(modes),
            "initial complete source manifest differs")
    generated = admitted["expected_generated_metadata_paths"]
    require(isinstance(generated, list) and len(generated) == len(set(generated))
            and set(GENERATED + ADDITIONAL_GENERATED) <= set(generated),
            "explicit generated metadata roster differs")
    for name in generated:
        relative_name(name)
    selected = {name: pin for name, pin in files.items() if name not in generated}
    captured = _capture(root, sorted(selected))
    require({name: identity(row[0]) for name, row in captured.items()} == selected
            and {name: stat.S_IMODE(row[1][2]) for name, row in captured.items()}
                == {name: modes[name] for name in selected},
            "actual non-generated source bytes or modes differ from admission")
    projection, _, _, _ = _modules(root)
    before = projection.pre_census_parent_binding(root)
    return admitted, initial, {
        "schema": "trnm.fixed4fa.node-bootstrap-source-binding.v1",
        "source_admission": reference, "actual_parent": before["actual_parent"],
        "parent_source_git_entries": before["parent_source_git_entries"],
        "sources": selected, "source_modes": {name: modes[name] for name in selected},
        "source_interval_unchanged": True, "full_node_census_performed": False,
        "whole_node_qualified": False, "fresh_qualification_claimed": False,
    }

def _bootstrap_binding(root, binding):
    require(isinstance(binding, dict)
            and binding.get("schema") == "trnm.fixed4fa.node-bootstrap-source-binding.v1",
            "explicit fresh bootstrap source binding required")
    actual = _admission(root, binding["source_admission"])[2]
    require(actual == binding, "bootstrap source admission interval changed")
    return actual

def _parent_entries(rows):
    require(isinstance(rows, dict) and rows, "complete actual parent source Git entries required")
    result = {}
    for name, row in rows.items():
        relative_name(name)
        require(isinstance(row, dict) and set(row) == {"mode", "type", "blob"}
                and row["type"] == "blob" and row["mode"] in ("100644", "100755")
                and re.fullmatch("[0-9a-f]{40}", row["blob"]) is not None,
                "actual parent source Git entry differs: " + name)
        result[name] = {"blob": row["blob"], "git_mode": row["mode"]}
    return result

def _parent_publications(binding):
    require(binding["actual_parent"]["commit"] == BASE_COMMIT, "actual fixed Git parent differs")
    entries = _parent_entries(binding["parent_source_git_entries"])
    rows = {name: entries[NATIVE + name] for name in PUBLICATION_NAMES if NATIVE + name in entries}
    require(set(CORE_PUBLICATION_NAMES) <= set(rows),
            "actual fixed parent lacks its retained Node publication Git entries")
    for name, row in rows.items():
        require(set(row) == {"blob", "git_mode"}
                and row["git_mode"] == "100644"
                and re.fullmatch("[0-9a-f]{40}", row["blob"]) is not None,
                "actual fixed parent Node Git entry differs: " + name)
    return rows

def _base_publication(root, binding, bootstrap_reference, admission_reference):
    _admission(root, admission_reference)
    bootstrap = _external_original(bootstrap_reference)
    require(bootstrap["schema"] == "trnm.fixed4fa.node-six-bootstrap.v1"
            and bootstrap["status"] == "BOOTSTRAPPED_NOT_QUALIFIED"
            and bootstrap["source_root"] == str(root)
            and bootstrap["source_admission"] == admission_reference
            and bootstrap["original_native_six_step_qualification_claimed"] is False
            and bootstrap["whole_node_qualified"] is False,
            "actual fresh bootstrap evidence differs")
    original_binding = _bootstrap_binding(root, bootstrap["source_binding"])
    captured = _capture(root, GENERATED)
    require(set(bootstrap["publication_paths"]) == set(GENERATED),
            "fresh bootstrap eighteen-file roster differs")
    for name, value in captured.items():
        require(identity(value[0]) == bootstrap["publication_paths"][name]
                and stat.S_IMODE(value[1][2]) == bootstrap["publication_modes"][name],
                "fresh bootstrap publication changed: " + name)
    database = _database_module(root)
    owner = _owner_module(root)
    path = _path_module(root)
    existing = _existing_module(root)
    for module, names, validator in (
        (database, DB_NAMES, database.validate_db_archive),
        (owner, OWNER_NAMES, owner.validate_owner_archive),
        (path, PATH_NAMES, path.validate_path_archive),
        (existing, EXISTING_NAMES, existing.validate_existing_owner_archive),
    ):
        raw = captured[NATIVE + names[1]][0]
        manifest = _json(raw, "fresh bootstrap manifest")
        validator(captured[NATIVE + names[0]][0], manifest, original_binding["sources"])
        require(captured[NATIVE + names[2]][0] == module.render_binding(raw)
                and module.source_bindings(manifest) == original_binding["sources"],
                "fresh bootstrap archive source or generated binding differs")
    return captured

def _git_parent(root, output, label, binding, *, before_census=False):
    require(binding["actual_parent"]["commit"] == BASE_COMMIT, "projection actual parent differs")
    environment = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0")
    head, first = _run(root, output, label + "-head",
                       ["git", "-c", "gc.auto=0", "rev-parse", "--verify", "HEAD"], 30, environment)
    require(head == (BASE_COMMIT + "\n").encode(), "actual checkout HEAD is not the admitted published parent")
    commit_raw, commit_record = _run(root, output, label + "-commit",
        ["git", "-c", "gc.auto=0", "cat-file", "commit", BASE_COMMIT], 30, environment)
    headers = commit_raw.split(b"\n\n", 1)[0].splitlines()
    require([line[5:].decode() for line in headers if line.startswith(b"tree ")]
                == [binding["actual_parent"]["tree"]]
            and [line[7:].decode() for line in headers if line.startswith(b"parent ")]
                == [binding["actual_parent"]["previous_commit"]],
            "admitted published parent tree or sole predecessor differs")
    projection, _, _, _ = _modules(root)
    if binding["schema"] == "trnm.fixed4fa.node-bootstrap-source-binding.v1":
        _bootstrap_binding(root, binding)
        expected = binding["parent_source_git_entries"]
    else:
        expected = (projection.parent_git_entries_before_census(binding) if before_census
                    else projection.parent_git_entries(binding))
    expected = _parent_entries(expected)
    require(isinstance(expected, dict) and expected
            and set(NATIVE + name for name in _parent_publications(binding)) <= set(expected),
            "fixed Git parent publication/source tree roster differs")
    raw, second = _run(root, output, label + "-tree",
                       ["git", "-c", "gc.auto=0", "ls-tree", "-z", BASE_COMMIT, "--", *sorted(expected)],
                       30, environment)
    entries = {}
    for line in raw.split(b"\0"):
        if not line:
            continue
        header, path = line.split(b"\t", 1)
        mode, kind, oid = header.decode("ascii").split()
        name = path.decode("utf-8")
        require(kind == "blob" and name not in entries, "actual parent tree entry differs")
        entries[name] = {"blob": oid, "git_mode": mode}
    require(entries == expected, "actual published Marker19 sources, reports or publication blobs differ")
    return {"commit": BASE_COMMIT, "tree": binding["actual_parent"]["tree"],
            "actual_parent_bound": True, "git_entries": entries,
            "commands": [first, commit_record, second]}

def _install_group(root, files, baseline, output):
    require(set(files) == set(PUBLICATION_NAMES) and set(baseline) == set(GENERATED),
            "complete dual installation roster required")
    native = root_path(root / NATIVE)
    require(_capture(root, GENERATED) == baseline, "incoming twelve-file interval changed before installation")
    temporary, applied, current = {}, [], dict(baseline)
    try:
        # Every target is staged and read back before the first replacement.
        for name in PUBLICATION_NAMES:
            fd, raw_path = tempfile.mkstemp(prefix=".node-current-", dir=native)
            path = Path(raw_path)
            temporary[name] = path
            with os.fdopen(fd, "wb") as out:
                out.write(files[name])
                out.flush()
                os.fsync(out.fileno())
            os.chmod(path, stat.S_IMODE(baseline[NATIVE + name][1][2]))
            require(read_regular(native, path.name) == files[name], "staged dual publication differs")
        require(_capture(root, GENERATED) == baseline, "twelve-file interval changed during staging")
        for index, name in enumerate(PUBLICATION_NAMES):
            require(_capture(root, GENERATED) == current, "publication changed during twelve-file installation")
            os.replace(temporary.pop(name), native / name)
            actual = _capture(root, (NATIVE + name,))[NATIVE + name]
            require(actual[0] == files[name], "installed dual publication readback differs")
            current[NATIVE + name] = actual
            applied.append(name)
            write_new(output / ("installation-" + str(index + 1).zfill(2) + ".json"),
                      canonical_json({"status": "FILE_INSTALLED_NOT_EXECUTED", "file": name,
                                      "identity": identity(actual[0]), "applied": list(applied),
                                      "nine_file_transaction_atomic": False}))
        directory_fd = os.open(native, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        require(_capture(root, GENERATED) == current, "installed group interval changed")
        return {"status": "INSTALLED_NOT_EXECUTED", "files": {
                    name: {"path": str(native / name), **identity(files[name]),
                           "mode": stat.S_IMODE(current[NATIVE + name][1][2])}
                    for name in PUBLICATION_NAMES},
                "all_nine_validated_before_first_replacement": True,
                "each_file_replaced_atomically": True, "nine_file_transaction_atomic": False}
    except BaseException as error:
        state = {}
        for name in PUBLICATION_NAMES:
            try:
                raw = read_regular(native, name)
                state[name] = identity(raw)
            except BaseException as observed:
                state[name] = {"read_error": type(observed).__name__ + ": " + str(observed)}
        write_new(output / "installation-failure.json", canonical_json({
            "status": "FAIL", "applied": applied, "observed_publication": state,
            "error": type(error).__name__ + ": " + str(error), "automatic_rollback": False,
            "nine_file_transaction_atomic": False}))
        raise
    finally:
        for path in temporary.values():
            if path.exists():
                path.unlink()

def prepare(root, output, compiler, additional=(), install=False, expected_parent=None, *,
            source_admission, bootstrap_result):
    root = root_path(root)
    output = Path(output).absolute()
    require(not output.exists() and not output.is_symlink()
            and root != output and root not in output.parents and output not in root.parents,
            "publication output must be new and disjoint from the source root")
    root_path(output.parent)
    require(isinstance(BASE_COMMIT, str) and re.fullmatch("[0-9a-f]{40}", BASE_COMMIT) is not None,
            "joint publication awaits its actual published parent")
    require((install and expected_parent == BASE_COMMIT)
            or (not install and expected_parent is None),
            "installation requires the explicit admitted published parent")
    compiler = Path(compiler).absolute()
    compiler_before = _capture(compiler.parent, (compiler.name,))[compiler.name]
    require(identity(compiler_before[0]) == COMPILER, "pinned native compiler differs")
    binding = current_binding(root)
    source_map = binding["sources"]
    callers = tuple(sorted(source_map))
    require(all(relative_name(name) in source_map for name in additional),
            "additional caller is outside the explicit actual census")
    source_before = _capture(root, callers)
    require({name: identity(row[0]) for name, row in source_before.items()} == source_map
            and {name: stat.S_IMODE(row[1][2]) for name, row in source_before.items()}
                == binding["source_modes"], "actual source map or mode capture differs")
    baseline = _base_publication(root, binding, bootstrap_result, source_admission)
    output.mkdir(mode=0o700)
    result = {"schema": SCHEMA, "status": "FAIL", "source_root": str(root),
              "actual_parent": binding["actual_parent"],
              "source_admission": source_admission, "fresh_node_bootstrap": bootstrap_result,
              "unpublished_historical_stage_parent_accepted": False, "source_map": source_map,
              "source_modes": binding["source_modes"], "source_count": len(source_map),
              "node_executed": False, "cargo_executed": False, "native_entry_executed": False,
              "whole_node_qualified": False, "whole_chain_native": False,
              "production_activation": False, "retirement_accepted": False}
    try:
        parent_before = (_git_parent(root, output, "parent-before", binding) if install else {
            "commit": BASE_COMMIT, "actual_parent_bound": False,
            "reason": "source-only preparation does not establish an installed Git cohort"})
        commands = build_commands(root, output, compiler, callers)
        records = []
        for label in ("initialization", "directory", "database", "owner", "path", "existing"):
            require(_capture(root, callers) == source_before
                    and current_binding(root) == binding, "actual source interval changed before builder")
            environment = dict(os.environ, PYTHONPATH=str(root), PYTHONDONTWRITEBYTECODE="1", LC_ALL="C")
            _, record = _run(root, output, label + "-static", commands[label], 900, environment)
            records.append(record)
            require(_capture(root, callers) == source_before
                    and _capture(compiler.parent, (compiler.name,))[compiler.name] == compiler_before,
                    "actual source or compiler interval changed after builder")
        files, validation = validate_publications(
            root, output / "initialization-static", output / "directory-static", source_map)
        database_files, database_validation = validate_database_publication(
            root, output / "database-static", source_map)
        require(not set(files).intersection(database_files), "native publication names collide")
        files.update(database_files)
        owner_files, owner_validation = validate_owner_publication(
            root, output / "owner-static", source_map)
        require(not set(files).intersection(owner_files), "owner publication names collide")
        files.update(owner_files)
        path_files, path_validation = validate_path_publication(
            root, output / "path-static", source_map)
        require(not set(files).intersection(path_files), "path publication names collide")
        files.update(path_files)
        existing_files, existing_validation = validate_existing_publication(
            root, output / "existing-static", source_map)
        require(not set(files).intersection(existing_files), "existing owner publication names collide")
        files.update(existing_files)
        require(set(files) == set(PUBLICATION_NAMES), "complete eighteen-file publication differs")
        validation["existing_owner_lock"] = existing_validation
        validation["path_primitives"] = path_validation
        validation["owner_metadata"] = owner_validation
        validation["database_metadata"] = database_validation
        validation["schema"] = "trnm.node-initialization-current.six-static-validation.v1"
        _, _, elf, _ = _modules(root)
        parent_manifest = _json(baseline[NATIVE + INIT_NAMES[1]][0], "fresh Node bootstrap manifest")
        _, old_twentynine = elf.validate_archive(
            baseline[NATIVE + INIT_NAMES[0]][0], parent_manifest)
        new_twentynine = elf.ar_members(bytes.fromhex(files[INIT_NAMES[0]][:-1].decode("ascii")))
        require(len(old_twentynine) == len(new_twentynine) == 29
                and tuple(old_twentynine) == tuple(new_twentynine)
                and all(new_twentynine[name] == raw for name, raw in old_twentynine.items()),
                "fresh bootstrap complete initialization members changed")
        require(files[DB_NAMES[0]] == baseline[NATIVE + DB_NAMES[0]][0],
                "fresh bootstrap separate database metadata archive changed")
        require(files[DIRECTORY_NAMES[0]] == baseline[NATIVE + DIRECTORY_NAMES[0]][0],
                "fresh bootstrap separate directory archive changed")
        require(files[OWNER_NAMES[0]] == baseline[NATIVE + OWNER_NAMES[0]][0],
                "fresh bootstrap separate owner metadata archive changed")
        require(files[PATH_NAMES[0]] == baseline[NATIVE + PATH_NAMES[0]][0],
                "fresh bootstrap complete path primitives archive changed")
        require(files[EXISTING_NAMES[0]] == baseline[NATIVE + EXISTING_NAMES[0]][0],
                "fresh bootstrap existing owner complete archive changed during full rebuild")
        prepared = output / "prepared" / NATIVE
        prepared.mkdir(parents=True, mode=0o700)
        prepared_refs = {}
        for name in PUBLICATION_NAMES:
            prepared_refs[name] = write_new(prepared / name, files[name], mode=0o644)
        require(_capture(root, callers) == source_before and current_binding(root) == binding,
                "actual source interval changed before installation")
        require(_capture(root, GENERATED) == baseline, "incoming publication interval changed before installation")
        parent_preinstall = (_git_parent(root, output, "parent-preinstall", binding) if install else parent_before)
        installation = _install_group(root, files, baseline, output) if install else None
        parent_after = (_git_parent(root, output, "parent-after", binding) if install else parent_before)
        require(_capture(root, callers) == source_before and current_binding(root) == binding,
                "actual source interval changed after publication")
        require(_capture(compiler.parent, (compiler.name,))[compiler.name] == compiler_before,
                "compiler interval changed after publication")
        if not install:
            require(_capture(root, GENERATED) == baseline, "preparation changed existing publication")
        else:
            require({name: read_regular(root, NATIVE + name) for name in PUBLICATION_NAMES} == files,
                    "complete installed publication differs")
        require({name: read_regular(prepared, name) for name in PUBLICATION_NAMES} == files,
                "prepared publication interval changed")
        result.update(
            status="INSTALLED_NOT_EXECUTED" if install else "PREPARED_NOT_EXECUTED",
            source_binding=binding, caller_sources=list(callers), commands=records,
            parent_git_intervals={"before": parent_before, "preinstall": parent_preinstall, "after": parent_after},
            parent_publication={name: dict(row) for name, row in _parent_publications(binding).items()},
            publication={name: identity(raw) for name, raw in files.items()},
            publication_paths={NATIVE + name: identity(raw) for name, raw in files.items()},
            prepared_files=prepared_refs, initialization=validation["initialization"],
            directory=validation["directory"], database_metadata=database_validation,
            owner_metadata=owner_validation, path_primitives=path_validation,
            existing_owner_lock=existing_validation,
            validation=validation, installation=installation,
            initialization_member_count=29, directory_member_count=2,
            database_metadata_member_count=2, owner_metadata_member_count=2,
            path_primitives_member_count=12, existing_owner_lock_member_count=2, total_native_members=49,
            archives_combined=False, fresh_bootstrap_twentyseven_initialization_members_unchanged=True,
            fresh_bootstrap_twentynine_initialization_members_unchanged=True,
            fresh_bootstrap_database_metadata_archive_unchanged=True,
            fresh_bootstrap_owner_metadata_archive_unchanged=True, fresh_bootstrap_path_archive_unchanged=True,
            initial_existing_owner_archive_unchanged=True, fresh_bootstrap_existing_owner_archive_unchanged=True,
            fresh_bootstrap_directory_archive_unchanged=True, same_actual_source_map=True,
            eighteen_node_generated_inputs_excluded=True,
            additional_tcp_pipe_inputs_excluded=True, source_interval_unchanged=True,
            compiler_interval_unchanged=True, actual_parent_bound=install)
    except BaseException as error:
        result["error"] = {"type": type(error).__name__, "message": str(error),
                           "traceback": traceback.format_exc()}
        write_new(output / "result.json", canonical_json(result))
        raise
    write_new(output / "result.json", canonical_json(result))
    return result

def _optional_publications(root):
    result = {}
    for name in GENERATED:
        path = root / name
        if not path.exists() and not path.is_symlink():
            result[name] = None
        else:
            result[name] = _capture(root, (name,))[name]
    return result

def _install_bootstrap(root, files, baseline, output):
    require(set(files) == set(PUBLICATION_NAMES) and set(baseline) == set(GENERATED),
            "complete fresh Node bootstrap installation required")
    native = root_path(root / NATIVE)
    require(_optional_publications(root) == baseline, "bootstrap initial file interval changed")
    originals = output / "initial-publication-originals"
    originals.mkdir(mode=0o700)
    initial_refs = {}
    for name, row in baseline.items():
        initial_refs[name] = (None if row is None else
            write_new(originals / Path(name).name, row[0], mode=stat.S_IMODE(row[1][2])))
    temporary, applied, current = {}, [], dict(baseline)
    try:
        for name in PUBLICATION_NAMES:
            fd, raw_path = tempfile.mkstemp(prefix=".node-bootstrap-", dir=native)
            path = Path(raw_path)
            temporary[name] = path
            with os.fdopen(fd, "wb") as stream:
                stream.write(files[name]);stream.flush();os.fsync(stream.fileno())
            old = baseline[NATIVE + name]
            os.chmod(path, 0o644 if old is None else stat.S_IMODE(old[1][2]))
            require(read_regular(native, path.name) == files[name], "bootstrap staged bytes differ")
        for name in PUBLICATION_NAMES:
            require(_optional_publications(root) == current, "bootstrap installation interval changed")
            old = current[NATIVE + name]
            if old is None:
                require(not (native / name).exists() and not (native / name).is_symlink(),
                        "bootstrap new target appeared")
            os.replace(temporary.pop(name), native / name)
            current[NATIVE + name] = _capture(root, (NATIVE + name,))[NATIVE + name]
            require(current[NATIVE + name][0] == files[name], "bootstrap installed bytes differ")
            applied.append(name)
            write_new(output / ("bootstrap-installation-" + str(len(applied)).zfill(2) + ".json"),
                      canonical_json({"status": "BOOTSTRAP_FILE_INSTALLED_NOT_QUALIFIED",
                                      "file": name, "applied": list(applied),
                                      "before": initial_refs[NATIVE + name],
                                      "after": identity(files[name]), "transaction_atomic": False}))
        fd = os.open(native, os.O_RDONLY | os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
        require(_optional_publications(root) == current, "bootstrap installed group interval changed")
        return {"initial_originals": initial_refs, "applied": applied,
                "each_file_replaced_atomically": True, "transaction_atomic": False,
                "automatic_rollback": False}
    except BaseException as error:
        write_new(output / "bootstrap-installation-failure.json", canonical_json({
            "status": "FAIL", "applied": applied, "initial_originals": initial_refs,
            "error": {"type": type(error).__name__, "message": str(error)},
            "automatic_rollback": False, "transaction_atomic": False}))
        raise
    finally:
        for path in temporary.values():
            if path.exists():path.unlink()

def bootstrap(root, output, compiler, source_admission, expected_parent):
    root, output = root_path(root), Path(output).absolute()
    require(expected_parent == BASE_COMMIT and not output.exists()
            and not output.is_symlink() and output != root
            and root not in output.parents and output not in root.parents,
            "new disjoint bootstrap output and fixed actual parent required")
    root_path(output.parent)
    admitted, initial, binding = _admission(root, source_admission)
    callers = tuple(sorted(binding["sources"]))
    source_before = _capture(root, callers)
    compiler = Path(compiler).absolute()
    compiler_before = _capture(compiler.parent, (compiler.name,))[compiler.name]
    require(identity(compiler_before[0]) == COMPILER, "bootstrap pinned compiler differs")
    baseline = _optional_publications(root)
    for name, value in baseline.items():
        if value is None:
            require(name not in initial["files"], "admitted initial publication disappeared")
        else:
            require(identity(value[0]) == initial["files"].get(name)
                    and stat.S_IMODE(value[1][2]) == initial["physical_modes"].get(name),
                    "initial publication differs before fresh bootstrap: " + name)
    output.mkdir(mode=0o700)
    result = {"schema": "trnm.fixed4fa.node-six-bootstrap.v1", "status": "FAIL",
              "source_root": str(root), "source_admission": source_admission,
              "source_binding": binding, "whole_node_qualified": False,
              "original_native_six_step_qualification_claimed": False,
              "node_executed": False, "cargo_executed": False, "native_entry_executed": False,
              "research_targets": []}
    try:
        before = _git_parent(root, output, "bootstrap-parent-before", binding)
        commands = build_commands(root, output, compiler, callers, bootstrap_binding=binding)
        records = []
        for label in ("initialization", "directory", "database", "owner", "path", "existing"):
            require(_capture(root, callers) == source_before
                    and _bootstrap_binding(root, binding) == binding,
                    "bootstrap actual sources changed before builder")
            environment = dict(os.environ, PYTHONPATH=str(root), PYTHONDONTWRITEBYTECODE="1", LC_ALL="C")
            _, record = _run(root, output, label + "-bootstrap-static", commands[label], 900, environment)
            records.append(record)
            require(_capture(root, callers) == source_before
                    and _capture(compiler.parent, (compiler.name,))[compiler.name] == compiler_before,
                    "bootstrap actual source/compiler interval changed after builder")
        files, validation = validate_publications(
            root, output / "initialization-static", output / "directory-static",
            binding["sources"], bootstrap_binding=binding)
        for key, dirname, validator in (
            ("database_metadata", "database-static", validate_database_publication),
            ("owner_metadata", "owner-static", validate_owner_publication),
            ("path_primitives", "path-static", validate_path_publication),
            ("existing_owner_lock", "existing-static", validate_existing_publication),
        ):
            extra, proof = validator(root, output / dirname, binding["sources"])
            require(not set(files).intersection(extra), "bootstrap publication names collide")
            files.update(extra);validation[key] = proof
        require(set(files) == set(PUBLICATION_NAMES), "bootstrap eighteen publications differ")
        prepared = output / "prepared" / NATIVE
        prepared.mkdir(parents=True, mode=0o700)
        refs = {name: write_new(prepared / name, files[name], mode=0o644)
                for name in PUBLICATION_NAMES}
        require(_capture(root, callers) == source_before
                and _optional_publications(root) == baseline, "bootstrap preinstallation interval changed")
        installation = _install_bootstrap(root, files, baseline, output)
        after = _git_parent(root, output, "bootstrap-parent-after", binding)
        installed = _capture(root, GENERATED)
        require(_capture(root, callers) == source_before
                and _bootstrap_binding(root, binding) == binding
                and all(installed[NATIVE + name][0] == files[name] for name in files)
                and _capture(compiler.parent, (compiler.name,))[compiler.name] == compiler_before,
                "bootstrap final source/publication/compiler interval changed")
        result.update(status="BOOTSTRAPPED_NOT_QUALIFIED", commands=records,
                      original_node_builder_count=6, source_count=len(callers),
                      publication_paths={NATIVE + name: identity(raw) for name, raw in files.items()},
                      publication_modes={name: stat.S_IMODE(row[1][2]) for name, row in installed.items()},
                      prepared_files=refs, validation=validation, installation=installation,
                      parent_git_intervals={"before": before, "after": after},
                      initialization_member_count=29, directory_member_count=2,
                      database_metadata_member_count=2, owner_metadata_member_count=2,
                      path_primitives_member_count=12, existing_owner_lock_member_count=2,
                      total_native_members=49, full_final_node_census_performed=False,
                      fresh_bootstrap_archive_generation_complete=True,
                      source_interval_unchanged=True, compiler_interval_unchanged=True)
    except BaseException as error:
        result["error"] = {"type": type(error).__name__, "message": str(error),
                           "traceback": traceback.format_exc()}
        write_new(output / "result.json", canonical_json(result))
        raise
    write_new(output / "result.json", canonical_json(result))
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, default=os.environ.get("HIA_NATIVE_COMPILER"))
    parser.add_argument("--compiler-sha256", default=os.environ.get("HIA_NATIVE_COMPILER_SHA256", COMPILER["sha256"]))
    parser.add_argument("--caller-source", action="append", default=[])
    parser.add_argument("--install", action="store_true")
    parser.add_argument("--expected-parent")
    parser.add_argument("--source-admission", type=Path, required=True)
    parser.add_argument("--source-admission-sha256", required=True)
    parser.add_argument("--bootstrap", action="store_true")
    parser.add_argument("--bootstrap-result", type=Path)
    parser.add_argument("--bootstrap-result-sha256")
    args = parser.parse_args()
    if args.compiler is None or args.compiler_sha256 != COMPILER["sha256"]:
        parser.error("the fixed native compiler path and complete SHA256 are required")
    if args.install and args.expected_parent != BASE_COMMIT:
        parser.error("--install requires --expected-parent " + BASE_COMMIT)
    if not args.install and args.expected_parent is not None:
        parser.error("--expected-parent is only used with --install")
    def reference(path, digest):
        require(path is not None and re.fullmatch("[0-9a-f]{64}", digest or "") is not None,
                "complete original reference path and digest required")
        raw = read_regular(path.parent, path.name)
        require(identity(raw)["sha256"] == digest, "original reference digest differs")
        return {"path": str(path), "identity": identity(raw)}
    admission = reference(args.source_admission, args.source_admission_sha256)
    if args.bootstrap:
        if not args.install or args.bootstrap_result is not None or args.bootstrap_result_sha256 is not None:
            parser.error("fresh bootstrap requires explicit --install and no prior bootstrap result")
        require(not args.caller_source, "bootstrap source set is fixed by the complete actual admission")
        result = bootstrap(args.root, args.output_dir, args.compiler, admission, args.expected_parent)
    else:
        prior = reference(args.bootstrap_result, args.bootstrap_result_sha256)
        result = prepare(args.root, args.output_dir, args.compiler, args.caller_source,
                         args.install, args.expected_parent, source_admission=admission, bootstrap_result=prior)
    print(json.dumps({"schema": result["schema"], "status": result["status"],
                     "source_count": result["source_count"], "publication": result["publication_paths"],
                     "initialization_member_count": result["initialization_member_count"],
                     "directory_member_count": result["directory_member_count"]}, sort_keys=True))

if __name__ == "__main__":
    main()
