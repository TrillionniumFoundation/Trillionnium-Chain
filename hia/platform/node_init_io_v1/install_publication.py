"""Prepare and optionally install the three source-bound Node init I/O files.

This invokes the reviewed Selfhost static builder. It never runs Cargo, a Node,
or an I/O qualification. The full thirteenth registry is retained by an exact
inverse; the isolated compiler fixture registry is not an accepted publication.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

SCHEMA = "trnm.node-init-io.source-bound-installation.v1"
STATIC_SCHEMA = "trnm.node-init-io.static-publication.v1"
ROOT = Path(__file__).absolute().parents[3]
PREFIX = "hia/platform/node_init_io_v1/"
BOUNDARY = "trillionnium/crates/trnm-sqlite-io-boundary/"
NODE = "trillionnium/crates/trnm-pon-node/"
NATIVE = BOUNDARY + "native/"
STEP = PREFIX + "step.hepta"
ENCODER = "hia/platform/sqlite_node_init_marker_encode/encode.hepta"
FOUNDATION_ID = "platform/node-init-io-v1"
ENCODER_ID = "platform/sqlite-node-init-marker-encode"
COMPONENT_DELTA = b',\n    "platform/node_init_io_v1/step.hepta": []'
TOOLCHAIN_COMMIT = "f33d8da316de8fdf27b504371f1a5310997ff548"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
COMPILER = {"bytes": 673903, "sha256": COMPILER_SHA256}
ARCHIVE = {"bytes": 21590, "sha256": "071c52bf31dd65dbbb4bdc579f077e449e3d93718fd435fa4a35a98c536920c6"}
ARCHIVE_HEX = {"bytes": 43181, "sha256": "2f037ef209c3ba4a2091fade5450fd2078375e7e33e80fce9ed4fcc14d951879"}
PARENT_COMPONENTS = {"bytes": 1099817, "sha256": "ef22cc2f093b2d94ed29c3105d60d47236cf16c211b5a8db324dfbec8006fc84"}
PARENT_MIGRATION = {"bytes": 190432, "sha256": "a7abd2f8b82ac5c3ebfe2ec33d9799c0ee51fc27cdf3dcad069bfef0268c7245"}
IMMUTABLE = {
    "config/hia-migration-v1.json": (613313, "143c65f248708c024288872e8cfe7e99094eaf59a294f3357cefea0fd1557b34"),
    "config/portability-inventory-v1.json": (31818, "1240fec3f3f04c71e53f49b867bc9d091ff57ea30dfbb6c3411126a7746f73a9"),
    "hia/toolchain.lock.json": (221, "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71"),
}
REVIEWED = {
    STEP: (10857, "b46dd51282dc2074309e23cde41fce1d3e795b07870a8a26f106097f62b5b349"),
    PREFIX + "borrowed_linux_x64.S": (2397, "e7e9090f44d5d192f98b8801601f499c77b94d743fc17b5462b15811bf9307ad"),
    PREFIX + "node_init_io.h": (1470, "501be95710eb243a3e0dcb220225673c4468c7340aacef925ef3c7a8a12f42ef"),
    PREFIX + "CONTRACT.md": (7805, "ab17540be6d169b9016c11e7d6696e53244301f6846132276884e44e8744f6e5"),
    PREFIX + "static_build.py": (12457, "aa20692246eb5b688b1b0edfd81cfd4759c23b4548a36d5f0dfe2497991554d7"),
    ENCODER: (6971, "e7117be0e175f1de4bb3b6a57b42adf31bf8e32e0e3a8b5cb9ed4970446ee00d"),
    NODE + "Cargo.toml": (3924, "1ca2fdc7b4fa0f0655bef61c062ecdb62ecd6543f09abc4b160ef6069fcfb2d4"),
    NODE + "src/store.rs": (396773, "1b267993f47cb86496d3d222d0f486c67208f760784a347913821ba1b8b7cd9d"),
    BOUNDARY + "Cargo.toml": (648, "ff1bdb718b40269fc13eff69dba98087c64166fb736f62bf9cae7baed7c2ddbd"),
    BOUNDARY + "build.rs": (21239, "66b43780a04ec90c28dbc12ba280dabff5c923d90f444ba0b8cc7ac6e649912d"),
    BOUNDARY + "build_node_init_io.rs": (9068, "ffd81047e1a67e854e1685bf2c92f631495ee7c4ddbc16e962130c24fbcec599"),
    BOUNDARY + "src/lib.rs": (2845, "411ee8ce672f2fb6b8139be89339a6d76d0c06c7bb654a42a2391157fbe326df"),
    BOUNDARY + "src/node_init_io.rs": (9630, "1fbfa6eb3aa8d0f65b554b2f575a07ed237cd5bee099671c83404c65a378c0fa"),
    "hia/tests/rust_node_init_io_boundary.rs": (14256, "2b08dbcbbf12a5c60a03e047bdbdd23b32ca98e7f57ba0b0271d29cf8116cafd"),
}
NATIVE_SOURCES = (STEP, PREFIX + "borrowed_linux_x64.S", PREFIX + "node_init_io.h",
                  PREFIX + "CONTRACT.md", PREFIX + "static_build.py", ENCODER)
SUPPORT_SOURCES = ("hia/components.json", "hia/toolchain.lock.json")
TOOLING_SOURCES = ("hia/tools/toolchain.py",)
QUALIFICATION_SOURCES = tuple(PREFIX + name for name in (
    "qualify.py", "qualification_common.py", "node_init_elf.py",
    "qualification_controller.py", "store_inverse.json", "QUALIFICATION.md",
))
ENCODER_CALLERS = (
    PREFIX + "static_build.py", PREFIX + "install_publication.py",
    PREFIX + "PUBLICATION.md", *QUALIFICATION_SOURCES,
    "hia/tests/rust_node_init_io_boundary.rs",
    "hia/tests/test_node_init_io_qualification.py",
    "hia/tests/test_node_init_io_publication.py",
)
FOUNDATION_TESTS = (
    PREFIX + "borrowed_linux_x64.S", PREFIX + "node_init_io.h",
    PREFIX + "CONTRACT.md", *ENCODER_CALLERS,
    "hia/tests/node_init_io_step_vectors.py", "hia/tests/test_node_init_io_step.py",
)
FOUNDATION_SCOPE = (
    "Optional ordinary Node initialization and cold-recovery File I/O on native Linux x86-64. "
    "The HIA NIS1 step owns write-all progress, unlimited EINTR retry, EOF, WriteZero, exact "
    "errno completion, read-prefix progress and the completed-write-to-fsync transition. "
    "A minimal syscall trampoline only transports the selected action and complete raw result "
    "back to HIA; it does not decide progress, retries or completion. The existing separately "
    "owned 234-byte marker encoder is reused unchanged. A typed borrowed-File bridge in the "
    "existing M15 SQLite boundary retains shared file offsets and never closes or reopens a "
    "borrowed descriptor. Ordinary Node routing requires both hia-node-init-io-native and "
    "TRNM_NODE_INIT_IO_PROFILE=selfhost, with no fallback. Original path opening, owner.lock, "
    "metadata and regular-file/link checks, marker-context checks, SQLite ownership, all four "
    "initialization cuts, commit/removal/directory-sync order and original default bodies "
    "remain in their existing owner. The publication binds all native, caller, build, source "
    "registration and limited-qualification inputs to one exact three-member archive. "
    "Native ABI execution, limited ordinary Node qualification and publication are distinct "
    "evidence scopes. No entire Node test roster, whole-node completion, physical power-loss "
    "proof, service-budget acceptance, cross-target activation, package retirement or "
    "production activation is asserted."
)
REQUIRED_CALLERS = tuple(sorted(set((
    "AGENTS.md", "scripts/project-preflight.sh", "scripts/ci/project_boundary.py",
    "config/hia-migration-v1.json", "config/hia-migration-additions-v2.json",
    "config/portability-inventory-v1.json", "hia/tools/check_migration.py",
    "trillionnium/Cargo.toml", "trillionnium/Cargo.lock",
    NODE + "Cargo.toml", NODE + "src/lib.rs", NODE + "src/main.rs", NODE + "src/store.rs",
    NODE + "tests/native_node.rs", NODE + "tests/support/current_elf_host.rs",
    BOUNDARY + "Cargo.toml", BOUNDARY + "build.rs", BOUNDARY + "build_node_init_io.rs",
    BOUNDARY + "src/lib.rs", BOUNDARY + "src/node_init_io.rs",
    *FOUNDATION_TESTS,
))))
MEMBER_ORDER = ("node_init_io_step.o", "node_init_marker_encode.o", "node_init_io_transport.o")
STEP_SYMBOL = "trnm_node_init_io_step_hia_v1"
PUBLIC_SYMBOLS = (
    "trnm_node_init_write_sync_hia_v1", "trnm_node_init_read_prefix_hia_v1",
    "trnm_node_init_sync_hia_v1", "trnm_node_init_marker_encode_hia_v1",
)
MEMBERS = {
    MEMBER_ORDER[0]: {
        "object": {"bytes": 13488, "sha256": "0167a1e922dbe1c4b5df6af51e55e4fad86925d1b6e7a90d780350f3c68d3730"},
        "text": {"bytes": 12886, "sha256": "9d0556fcf5e52d3fcda0cfba24b841dfa94a5a846faaee8b5f7355612c936635"},
        "defined_symbols": [STEP_SYMBOL], "relocation_sections": {},
    },
    MEMBER_ORDER[1]: {
        "object": {"bytes": 6240, "sha256": "9ff65d0e250710e9d7043dd640a3ac608ab62abdae27fa9e5e898df09d7a854f"},
        "text": {"bytes": 5631, "sha256": "777482717d696a8be1e7052b6461407655fecc9c26a2b825a20b0fb3e82eabdb"},
        "defined_symbols": [PUBLIC_SYMBOLS[3]], "relocation_sections": {},
    },
    MEMBER_ORDER[2]: {
        "object": {"bytes": 1296, "sha256": "80546e42e700425c608340bf8e0f6e6730c23e9402dc8f9fbd07c23c58ad582d"},
        "text": {"bytes": 249, "sha256": "8088a2d9a385811eaff3da759a8951dcd076f5d9bc5acc77eb30b490c677c097"},
        "defined_symbols": [PUBLIC_SYMBOLS[1], PUBLIC_SYMBOLS[2], PUBLIC_SYMBOLS[0]],
        "relocation_sections": {".rela.text": {"bytes": 24, "sha256": "0d7e3da07eca44390f7ddf88d3deffbdb5309e2b6e21e2ae3936ba5f3c832bb1"}},
    },
}
ORIGINALS = {
    "node_init_io_step": {"bytes": 13464, "sha256": "81084c39ae0e00613df6551bf8e735744400944db49bee99e9a8de03b351a25c"},
    "node_init_marker_encode": {"bytes": 6208, "sha256": "8f55c19e8264c08da2b059756266c436537757a582c999825fc3ad083f9c871f"},
}
TRANSPORT_CALL = {"offset": 122, "relocation": "R_X86_64_PLT32", "addend": -4, "target": STEP_SYMBOL}
PUBLICATION_NAMES = ("node_init_io_selfhost.hex", "node_init_io_selfhost.manifest.json",
                     "node_init_io_binding.rs")


class PublicationError(ValueError):
    """A source, artifact or installation contract was not satisfied."""


def require(condition, message):
    if not condition:
        raise PublicationError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def canonical_json(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")


def parse_json(raw, label):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), label + ": duplicate JSON key")
        return result
    try:
        return json.loads(raw, object_pairs_hook=unique)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise PublicationError(label + ": invalid JSON") from error


def relative_name(name):
    require(isinstance(name, str) and name and not name.startswith("/")
            and not any(c in name for c in "\\\r\n\0")
            and all(ord(c) >= 32 and ord(c) != 127 for c in name)
            and all(part not in ("", ".", "..") for part in name.split("/")),
            "noncanonical source path")
    return name


def root_path(root):
    root = Path(root)
    require(root.is_absolute() and ".." not in root.parts, "absolute canonical source root required")
    for part in (root, *root.parents):
        require(stat.S_ISDIR(part.lstat().st_mode), "source root contains a link or nondirectory")
    return root


def closed_path(root, name):
    path = root_path(root)
    parts = relative_name(name).split("/")
    for index, part in enumerate(parts):
        path /= part
        observed = path.lstat()
        require(not stat.S_ISLNK(observed.st_mode), "source path contains a symlink: " + name)
        if index + 1 < len(parts):
            require(stat.S_ISDIR(observed.st_mode), "source parent is not a directory: " + name)
    return path


def read_regular(root, name):
    path = closed_path(root, name)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            "input is not one regular single-link file: " + name)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as source:
        opened = os.fstat(source.fileno())
        require((opened.st_dev, opened.st_ino, opened.st_size, opened.st_nlink)
                == (before.st_dev, before.st_ino, before.st_size, 1),
                "input changed while opening: " + name)
        raw = source.read(before.st_size + 1)
        after_fd = os.fstat(source.fileno())
    after = path.lstat()
    fields = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
                        s.st_mtime_ns, s.st_ctime_ns)
    require(fields(before) == fields(opened) == fields(after_fd) == fields(after)
            and len(raw) == before.st_size, "input changed while reading: " + name)
    return raw


def foundation_record():
    return {"id": FOUNDATION_ID, "node_integration_complete": False,
            "retirement_accepted": False, "scope": FOUNDATION_SCOPE,
            "sources": [STEP], "tests": list(FOUNDATION_TESTS)}


def validate_registration(raw_files):
    """Verify the complete prior graph by exact original-byte inverse."""
    for name, (size, sha) in IMMUTABLE.items():
        require(identity(raw_files[name]) == {"bytes": size, "sha256": sha},
                "immutable registration identity differs: " + name)
    components = parse_json(raw_files["hia/components.json"], "components")
    require(set(components) == {"schema", "includes"}
            and components["schema"] == "trnm.hia.component-includes.v1"
            and isinstance(components["includes"], dict),
            "component registration shape differs")
    require(components["includes"].pop("platform/node_init_io_v1/step.hepta", None) == [],
            "missing or changed explicit Node step include closure")
    current_components = raw_files["hia/components.json"]
    require(current_components.count(COMPONENT_DELTA) == 1
            and len(components["includes"]) == 760
            and identity(current_components.replace(COMPONENT_DELTA, b"", 1)) == PARENT_COMPONENTS,
            "complete thirteenth component graph differs")
    migration = parse_json(raw_files["config/hia-migration-additions-v2.json"], "migration")
    require(isinstance(migration, dict) and migration.get("schema") == "trnm.hia.migration.additions.v2"
            and migration.get("whole_chain_native") is False
            and migration.get("production_activation") is False,
            "migration scope differs")
    additions = migration.get("native_foundations")
    callers = migration.get("caller_extensions")
    require(isinstance(additions, list) and len(additions) == 67 and isinstance(callers, dict),
            "complete additive migration shape differs")
    require(additions[-1] == foundation_record(), "Node foundation ownership differs")
    additions.pop()
    require(callers.pop(ENCODER_ID, None) == list(ENCODER_CALLERS),
            "existing marker encoder caller extension differs")
    require(identity(canonical_json(migration)) == PARENT_MIGRATION,
            "complete thirteenth migration graph differs")
    base = parse_json(raw_files["config/hia-migration-v1.json"], "base migration")
    require([row for row in base["native_foundations"] if row["id"] == ENCODER_ID][0]["sources"] == [ENCODER],
            "existing encoder source owner differs")
    portable = parse_json(raw_files["config/portability-inventory-v1.json"], "source ownership")
    owners = {row["package"]: row for row in portable["packages"]}
    for package, path in (("trnm-pon-node", NODE[:-1]), ("trnm-sqlite-io-boundary", BOUNDARY[:-1])):
        require(owners[package]["module"] == "M15" and owners[package]["path"] == path,
                "existing M15 package owner differs")
    lock = parse_json(raw_files["hia/toolchain.lock.json"], "toolchain lock")
    require(lock["revision"] == TOOLCHAIN_COMMIT, "toolchain revision differs")
    return {"prior_include_entries": 760, "current_include_entries": 761,
            "prior_additional_foundations": 66, "current_additional_foundations": 67,
            "encoder_source_owner_unchanged": True, "source_ownership_file_unchanged": True,
            "global_gates_unchanged": True,
            "open_gates": [row["id"] for row in base["blocking_gates"] if row["state"] != "CLOSED"],
            "whole_chain_native": False, "retirement_accepted": False}


def caller_sources(root, additional=()):
    """All ordinary Node/boundary Rust source, build inputs and limited callers."""
    root = root_path(root)
    names = set(REQUIRED_CALLERS)
    for directory in (NODE + "src", BOUNDARY + "src"):
        base = closed_path(root, directory)
        require(base.is_dir(), "missing caller source directory")
        for current, directories, files in os.walk(base, followlinks=False):
            for leaf in directories:
                require(not Path(current, leaf).is_symlink(), "linked caller source directory")
            for leaf in files:
                if leaf.endswith(".rs"):
                    names.add(Path(current, leaf).relative_to(root).as_posix())
    for name in additional:
        names.add(relative_name(name))
    require(not any(name.startswith(NATIVE) for name in names),
            "generated publication cannot enter its own source roster")
    return tuple(sorted(names))


def capture_sources(root, callers):
    names = sorted(set(NATIVE_SOURCES + SUPPORT_SOURCES + TOOLING_SOURCES + tuple(callers)))
    raw = {name: read_regular(root, name) for name in names}
    for name, (size, sha) in REVIEWED.items():
        require(identity(raw[name]) == {"bytes": size, "sha256": sha},
                "reviewed source identity differs: " + name)
    registration = validate_registration(raw)
    return {name: identity(value) for name, value in raw.items()}, registration


def validate_source_map(source_map):
    require(isinstance(source_map, dict) and source_map, "empty source binding")
    for name, row in source_map.items():
        relative_name(name)
        require(not name.startswith(NATIVE), "generated publication source cycle")
        require(isinstance(row, dict) and set(row) == {"bytes", "sha256"}
                and type(row["bytes"]) is int and row["bytes"] >= 0
                and isinstance(row["sha256"], str)
                and re.fullmatch("[0-9a-f]{64}", row["sha256"]) is not None,
                "malformed source identity: " + name)


def validate_static_manifest(manifest, source_map, callers):
    """Pure validation; it does not execute or certify any artifact."""
    validate_source_map(source_map)
    required_keys = {
        "archive", "archive_hex", "archive_members", "build_records", "caller_sources",
        "compiler", "member_order", "minimum_caller_binding_present",
        "native_io_executed_by_this_build", "private_step_symbol", "production_activation",
        "profile", "public_symbols", "schema", "source_files", "source_interval_unchanged",
        "status", "support_files", "target", "tooling_files", "transport_call", "whole_node_qualified",
    }
    require(isinstance(manifest, dict) and set(manifest) == required_keys,
            "static manifest fields differ")
    require(manifest["schema"] == STATIC_SCHEMA and manifest["status"] == "EMITTED_NOT_EXECUTED"
            and manifest["profile"] == "selfhost" and manifest["target"] == "x86_64-unknown-linux-gnu",
            "static manifest profile or execution scope differs")
    for key, expected in (("minimum_caller_binding_present", True), ("source_interval_unchanged", True),
                          ("native_io_executed_by_this_build", False), ("whole_node_qualified", False),
                          ("production_activation", False)):
        require(manifest[key] is expected, "static manifest scope differs: " + key)
    require(set(REQUIRED_CALLERS) <= set(callers), "complete mandatory caller roster missing")
    groups = (("source_files", NATIVE_SOURCES), ("support_files", SUPPORT_SOURCES),
              ("tooling_files", TOOLING_SOURCES), ("caller_sources", tuple(callers)))
    require(set(source_map) == set(NATIVE_SOURCES + SUPPORT_SOURCES + TOOLING_SOURCES + tuple(callers)),
            "complete source roster differs")
    merged = {}
    for key, names in groups:
        expected = {name: source_map[name] for name in names}
        require(manifest[key] == expected, "static source binding differs: " + key)
        for name, value in manifest[key].items():
            require(name not in merged or merged[name] == value, "conflicting source identity")
            merged[name] = value
    require(merged == source_map, "source binding union omits inputs")
    require(manifest["compiler"] == COMPILER and manifest["archive"] == ARCHIVE
            and manifest["archive_hex"] == ARCHIVE_HEX, "compiler or archive identity differs")
    require(manifest["member_order"] == list(MEMBER_ORDER) and manifest["archive_members"] == MEMBERS
            and manifest["public_symbols"] == list(PUBLIC_SYMBOLS)
            and manifest["private_step_symbol"] == STEP_SYMBOL
            and manifest["transport_call"] == TRANSPORT_CALL, "native symbol or member binding differs")
    records = manifest["build_records"]
    require(isinstance(records, dict) and set(records) == set(ORIGINALS), "HIA build record roster differs")
    for stem, source, symbol in (("node_init_io_step", STEP, STEP_SYMBOL),
                                ("node_init_marker_encode", ENCODER, PUBLIC_SYMBOLS[3])):
        record = records[stem]
        require(set(record) == {"original", "renamed", "export", "receipt"}
                and record["original"] == ORIGINALS[stem]
                and record["renamed"] == MEMBERS[stem + ".o"]["object"]
                and record["export"] == symbol, "original/renamed object record differs")
        receipt = record["receipt"]
        require(receipt.get("schema") == "trnm.hia.selfhost-build.v1"
                and receipt.get("ok") is True and receipt.get("kind") == "object"
                and receipt.get("status") == "native_emitted_not_executed"
                and receipt.get("exports") == ["f0"]
                and receipt.get("compiler_sha256") == COMPILER_SHA256
                and receipt.get("artifact_bytes") == ORIGINALS[stem]["bytes"]
                and receipt.get("artifact_sha256") == ORIGINALS[stem]["sha256"]
                and receipt.get("object_sha256") == ORIGINALS[stem]["sha256"],
                "Selfhost object receipt differs")
        require(receipt.get("claims") == {
            "direct_machine_code": True, "external_linker_used": False, "fallback_used": False,
            "python_emitter_used": False, "self_hosted": True, "whole_native_delivery_qualified": False,
        }, "Selfhost receipt scope differs")
        chain = receipt.get("chain_migration", {})
        require(chain.get("backend") == "selfhost" and chain.get("toolchain_revision") == TOOLCHAIN_COMMIT
                and chain.get("toolchain_repository") == "TrillionniumFoundation/Hepta"
                and chain.get("whole_chain_native") is False and chain.get("hosted_build_driver") is True
                and chain.get("source_sha256") == source_map[source]["sha256"]
                and chain.get("composed_source_sha256") == source_map[source]["sha256"]
                and chain.get("inputs") == [
                    {"path": source.removeprefix("hia/"), "sha256": source_map[source]["sha256"]},
                    {"path": "components.json", "sha256": source_map["hia/components.json"]["sha256"]},
                ], "Selfhost receipt does not bind the complete current registry")
    return merged


def archive_members(raw):
    require(raw.startswith(b"!<arch>\n"), "invalid ar archive")
    position, strings, result = 8, None, {}
    while position < len(raw):
        require(position + 60 <= len(raw), "truncated ar header")
        header = raw[position:position + 60]
        size_field = header[48:58].strip()
        require(header[58:60] == b"\x60\n" and re.fullmatch(rb"[0-9]+", size_field),
                "invalid ar header fields")
        size = int(size_field)
        start = position + 60
        require(start + size <= len(raw), "truncated ar member")
        body = raw[start:start + size]
        token = header[:16].rstrip(b" ")
        position = start + size
        if position & 1:
            require(raw[position:position + 1] == b"\n", "invalid ar alignment")
            position += 1
        if token == b"/":
            continue
        if token == b"//":
            require(strings is None, "duplicate ar name table")
            strings = body
            continue
        if token.startswith(b"/"):
            require(strings is not None and token[1:].isdigit(), "invalid ar long name")
            offset = int(token[1:])
            require(offset < len(strings), "ar long name outside table")
            end = strings.find(b"/\n", offset)
            require(end >= offset, "unterminated ar long name")
            encoded_name = strings[offset:end]
        else:
            require(token.endswith(b"/"), "invalid ar short name")
            encoded_name = token[:-1]
        try:
            name = encoded_name.decode("ascii")
        except UnicodeError as error:
            raise PublicationError("non-ASCII ar member") from error
        require(name and "/" not in name and name not in result, "duplicate or unsafe ar member")
        result[name] = body
    require(position == len(raw), "trailing ar bytes")
    return result


def validate_archive(raw, encoded):
    require(identity(raw) == ARCHIVE and identity(encoded) == ARCHIVE_HEX,
            "archive or encoded archive bytes differ")
    require(encoded == (raw.hex() + "\n").encode("ascii"), "archive encoding is not canonical lowercase hex")
    members = archive_members(raw)
    require(tuple(members) == MEMBER_ORDER, "archive member order differs")
    for name, value in members.items():
        require(identity(value) == MEMBERS[name]["object"], "archive member bytes differ: " + name)
    return members


def render_binding(manifest_raw, source_map):
    validate_source_map(source_map)
    manifest_id = identity(manifest_raw)
    rows = [
        "// Generated by hia/platform/node_init_io_v1/install_publication.py.",
        "// Source/archive binding only; emission is not Node qualification.",
        "pub const MANIFEST_BYTES: usize = " + str(manifest_id["bytes"]) + ";",
        'pub const MANIFEST_SHA256: &str = "' + manifest_id["sha256"] + '";',
        "pub const ARCHIVE_BYTES: usize = " + str(ARCHIVE["bytes"]) + ";",
        'pub const ARCHIVE_SHA256: &str = "' + ARCHIVE["sha256"] + '";',
        "pub const ARCHIVE_HEX_BYTES: usize = " + str(ARCHIVE_HEX["bytes"]) + ";",
        'pub const ARCHIVE_HEX_SHA256: &str = "' + ARCHIVE_HEX["sha256"] + '";',
        'pub const COMPILER_SHA256: &str = "' + COMPILER_SHA256 + '";',
        'pub const TOOLCHAIN_COMMIT: &str = "' + TOOLCHAIN_COMMIT + '";',
        "pub const SOURCES: &[(&str, usize, &str)] = &[",
    ]
    for name, value in sorted(source_map.items()):
        rows.extend(("    (", "        " + json.dumps(name, ensure_ascii=False) + ",",
                     "        " + str(value["bytes"]) + ",",
                     '        "' + value["sha256"] + '",', "    ),"))
    rows.extend(("];", ""))
    text = "\n".join(rows)
    text = re.sub(
        r'(?m)^(pub const [A-Z0-9_]+: &str =) ("[0-9a-f]{64}";)$',
        lambda match: (match[1] + "\n    " + match[2]) if len(match[0]) > 100 else match[0],
        text)
    return text.encode("utf-8")


def prepared_publication(root, build_directory, source_map, callers):
    """Validate a real build and materialize a complete reviewable three-file set."""
    root, build_directory = root_path(root), root_path(build_directory)
    require(caller_sources(root, callers) == tuple(callers), "caller closure changed after capture")
    manifest_raw = read_regular(build_directory, PUBLICATION_NAMES[1])
    manifest = parse_json(manifest_raw, "static publication")
    validate_static_manifest(manifest, source_map, callers)
    raw = read_regular(build_directory, "libtrnm_node_init_io_hia.a")
    encoded = read_regular(build_directory, PUBLICATION_NAMES[0])
    validate_archive(raw, encoded)
    for stem, expected in ORIGINALS.items():
        require(identity(read_regular(build_directory, stem + ".original.o")) == expected,
                "original emitted object bytes differ")
    for name, expected in MEMBERS.items():
        require(identity(read_regular(build_directory, name)) == expected["object"],
                "renamed emitted object bytes differ")
    after, _ = capture_sources(root, callers)
    require(after == source_map, "source interval changed before publication")
    return {PUBLICATION_NAMES[0]: encoded, PUBLICATION_NAMES[1]: manifest_raw,
            PUBLICATION_NAMES[2]: render_binding(manifest_raw, source_map)}


def write_new(path, raw):
    with path.open("xb") as target:
        target.write(raw)
        target.flush()
        os.fsync(target.fileno())


def current_publication(root):
    result = {}
    for name in PUBLICATION_NAMES:
        path = root / NATIVE / name
        if path.exists() or path.is_symlink():
            result[name] = identity(read_regular(root, NATIVE + name))
    return result


def install_files(root, files, expected_existing=None):
    """Publish binding last. Interrupted groups fail closed; no atomic-group claim."""
    require(set(files) == set(PUBLICATION_NAMES), "publication file roster differs")
    root = root_path(root)
    before = current_publication(root)
    desired = {name: identity(raw) for name, raw in files.items()}
    if before == desired:
        return {"changed": False, "before": before, "after": before}
    if expected_existing is None:
        require(not before, "existing publication requires its exact prior receipt")
    else:
        require(set(expected_existing) == set(PUBLICATION_NAMES) and before == expected_existing,
                "existing publication differs from the explicit prior receipt")
    parent = closed_path(root, BOUNDARY[:-1])
    directory = parent / "native"
    if not directory.exists():
        directory.mkdir()
    root_path(directory)
    temporary = []
    try:
        for name in PUBLICATION_NAMES:
            fd, temporary_name = tempfile.mkstemp(prefix=".node-init-io-", dir=directory)
            temporary.append(Path(temporary_name))
            with os.fdopen(fd, "wb") as target:
                os.fchmod(target.fileno(), 0o644)
                target.write(files[name])
                target.flush()
                os.fsync(target.fileno())
        require(current_publication(root) == before, "publication changed before installation")
        for name, path in zip(PUBLICATION_NAMES, temporary):
            os.replace(path, directory / name)
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        after = current_publication(root)
        require(after == desired, "installed publication bytes differ")
        return {"changed": True, "before": before, "after": after}
    finally:
        for path in temporary:
            if path.exists():
                path.unlink()


def build_command(root, output, compiler, callers):
    return [sys.executable, str(root / (PREFIX + "static_build.py")),
            "--source-root", str(root), "--tooling-root", str(root),
            "--output-dir", str(output), "--compiler", str(compiler),
            "--compiler-sha256", COMPILER_SHA256, "--caller-root", str(root),
            *[item for name in callers for item in ("--caller-source", name)]]


def prepare(root, output, compiler, additional=(), install=False, expected_existing=None):
    root = root_path(root)
    output = Path(output).absolute()
    require(not output.exists() and not output.is_symlink() and root not in output.parents,
            "publication output must be new and external to sources")
    root_path(output.parent)
    callers = caller_sources(root, additional)
    source_map, registration = capture_sources(root, callers)
    compiler = Path(compiler).absolute()
    require(identity(read_regular(compiler.parent, compiler.name)) == COMPILER, "pinned compiler differs")
    output.mkdir(mode=0o700)
    args = build_command(root, output / "static", compiler, callers)
    completed = subprocess.run(args, cwd=root, capture_output=True, timeout=600)
    write_new(output / "static.stdout.raw", completed.stdout)
    write_new(output / "static.stderr.raw", completed.stderr)
    write_new(output / "static.command.json", canonical_json({
        "argv": args, "cwd": str(root), "returncode": completed.returncode,
        "stdout": identity(completed.stdout), "stderr": identity(completed.stderr),
    }))
    require(completed.returncode == 0 and not completed.stderr, "static build failed; original streams retained")
    files = prepared_publication(root, output / "static", source_map, callers)
    prepared = output / "prepared" / NATIVE
    prepared.mkdir(parents=True)
    for name, raw in files.items():
        write_new(prepared / name, raw)
    require(capture_sources(root, callers)[0] == source_map, "source interval changed before installation")
    installed = install_files(root, files, expected_existing) if install else None
    require(capture_sources(root, callers)[0] == source_map, "source interval changed after installation")
    result = {
        "schema": SCHEMA, "status": "INSTALLED_NOT_EXECUTED" if install else "PREPARED_NOT_EXECUTED",
        "source_root": str(root), "source_map": source_map, "source_count": len(source_map),
        "caller_sources": list(callers), "registration": registration,
        "publication": {name: identity(raw) for name, raw in files.items()},
        "archive": ARCHIVE, "archive_members": MEMBERS, "installation": installed,
        "source_interval_unchanged": True, "native_io_executed": False,
        "cargo_executed": False, "whole_node_qualified": False, "production_activation": False,
    }
    write_new(output / "result.json", canonical_json(result))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, default=os.environ.get("HIA_NATIVE_COMPILER"))
    parser.add_argument("--compiler-sha256", default=os.environ.get("HIA_NATIVE_COMPILER_SHA256", COMPILER_SHA256))
    parser.add_argument("--caller-source", action="append", default=[])
    parser.add_argument("--install", action="store_true")
    parser.add_argument("--expected-existing", type=Path,
                        help="prior installer result.json; all three identities must still match")
    args = parser.parse_args()
    if args.compiler is None or args.compiler_sha256 != COMPILER_SHA256:
        parser.error("the exact pinned Selfhost compiler path and SHA256 are required")
    if args.expected_existing and not args.install:
        parser.error("--expected-existing requires --install")
    expected = None
    if args.expected_existing:
        previous = parse_json(read_regular(args.expected_existing.absolute().parent,
                                          args.expected_existing.name), "previous installation")
        require(previous.get("schema") == SCHEMA, "prior installer receipt schema differs")
        expected = previous["publication"]
    result = prepare(args.root, args.output_dir, args.compiler, args.caller_source, args.install, expected)
    print(json.dumps({"status": result["status"], "source_count": result["source_count"],
                      "archive": result["archive"], "publication": result["publication"]}, sort_keys=True))


if __name__ == "__main__":
    main()
