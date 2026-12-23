"""Source-bound five-member Node initialization publication.

The fourteenth publisher remains unchanged and is used for its exact prior
registration, read, archive and installation contracts. This version binds the
complete cleanup composition; it never executes Cargo, a Node or native I/O.
"""
from __future__ import annotations
import argparse
import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

ROOT = Path(__file__).absolute().parents[3]
PREFIX = "hia/platform/node_init_cleanup_v1/"
PARENT_PATH = "hia/platform/node_init_io_v1/install_publication.py"
PARENT_PIN = (34898, "baa22c37e7ebf2ebb37217e032fded8a7998eefc70c2623ea3d5acb37a1626a7")

def _parent():
    path = ROOT / PARENT_PATH
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("linked predecessor publisher")
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("predecessor publisher is not one regular file")
    import hashlib
    raw = path.read_bytes()
    if (len(raw), hashlib.sha256(raw).hexdigest()) != PARENT_PIN:
        raise ValueError("unchanged predecessor publisher differs")
    spec = importlib.util.spec_from_file_location("_node_init_io_publication_parent", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    after = path.stat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
        after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns
    ) or path.read_bytes() != raw:
        raise ValueError("predecessor publisher changed during import")
    return module

BASE = _parent()
PublicationError = BASE.PublicationError
require = BASE.require
identity = BASE.identity
canonical_json = BASE.canonical_json
parse_json = BASE.parse_json
relative_name = BASE.relative_name
root_path = BASE.root_path
read_regular = BASE.read_regular
validate_source_map = BASE.validate_source_map
archive_members = BASE.archive_members
write_new = BASE.write_new
install_files = BASE.install_files
NATIVE = BASE.NATIVE
BOUNDARY = BASE.BOUNDARY
NODE = BASE.NODE
PUBLICATION_NAMES = BASE.PUBLICATION_NAMES
COMPILER_SHA256 = BASE.COMPILER_SHA256
COMPILER = BASE.COMPILER
TOOLCHAIN_COMMIT = BASE.TOOLCHAIN_COMMIT
SCHEMA = "trnm.node-init-io.complete-cleanup-source-bound-installation.v2"
STATIC_SCHEMA = "trnm.node-init-io.complete-cleanup-static-publication.v2"
FOUNDATION_ID = "platform/node-init-cleanup-v1"
STEP = PREFIX + "step.hepta"
STEP_SYMBOL = "trnm_node_init_cleanup_step_hia_v1"
PUBLIC_SYMBOL = "trnm_node_init_cleanup_hia_v1"
COMPONENT_DELTA = b',\n    "platform/node_init_cleanup_v1/step.hepta": []'
PARENT_COMPONENTS = {"bytes": 1099864, "sha256": "306068261cf5c1a4c79e8e9671310058da18f4c8165a0c67874ff64e9f87b4f5"}
PARENT_MIGRATION = {"bytes": 193782, "sha256": "d1bd5bc202537be08391f030f0310df37bb1047feeb84afbb01edb7b16fbce35"}
IMMUTABLE = BASE.IMMUTABLE
CLEANUP_SOURCES = tuple(PREFIX + name for name in
    ("step.hepta", "linux_x64.S", "node_init_cleanup.h", "CONTRACT.md", "static_build.py"))
NATIVE_SOURCES = BASE.NATIVE_SOURCES + CLEANUP_SOURCES
SUPPORT_SOURCES = BASE.SUPPORT_SOURCES
TOOLING_SOURCES = BASE.TOOLING_SOURCES
# Only real, reviewed qualifier paths are added when that separately owned draft freezes.
QUALIFICATION_SOURCES = tuple(PREFIX + name for name in (
    "qualify.py", "qualification_common.py", "node_init_elf.py",
    "qualification_controller.py", "store_inverse.json", "QUALIFICATION.md",
)) + ("hia/tests/test_node_init_cleanup_qualification.py",)
REUSED_CALLERS = tuple(PREFIX + name for name in
    ("static_build.py", "install_publication.py", "PUBLICATION.md")) + (
    "hia/tests/test_node_init_cleanup_publication.py", *QUALIFICATION_SOURCES,
)
FOUNDATION_TESTS = tuple(PREFIX + name for name in (
    "linux_x64.S", "node_init_cleanup.h", "CONTRACT.md",
    "store_original.py", "static_build.py", "install_publication.py", "PUBLICATION.md",
)) + ("hia/tests/node_init_cleanup_vectors.py", "hia/tests/test_node_init_cleanup_step.py",
      "hia/tests/test_node_init_cleanup_original.py", "hia/tests/rust_node_init_cleanup_boundary.rs",
      "hia/tests/test_node_init_cleanup_publication.py", *QUALIFICATION_SOURCES)
FOUNDATION_SCOPE = (
    "Optional ordinary Node post-commit initialization marker cleanup under the existing "
    "hia-node-init-io-native feature and TRNM_NODE_INIT_IO_PROFILE=selfhost selection. "
    "The NCL1 HIA step owns complete raw Unix path validation order, one unlink attempt, "
    "unlimited EINTR retry for open and fsync, saved primary errno and one ignored-result close. "
    "A minimal transport returns every raw syscall result to HIA and contains no retry, phase "
    "or error policy. Marker NUL precedes unlink; directory NUL follows successful unlink. "
    "The existing three initialization I/O objects are retained byte-for-byte in a five-member "
    "source-bound archive. The original intent condition, commit and four initialization cuts, "
    "SQLite ownership and original default bodies remain in their existing owners. Combined "
    "frame allocation failure timing is not claimed identical to separate std path allocation. "
    "Standalone I/O comparison, emission/publication and limited ordinary Node qualification "
    "are separate evidence scopes. No full Node test roster, physical power-loss guarantee, "
    "whole-chain completion, cross-target activation, retirement or production activation is asserted."
)
REQUIRED_CALLERS = tuple(sorted(set((
    *BASE.REQUIRED_CALLERS, *FOUNDATION_TESTS,
    BOUNDARY + "src/node_init_cleanup.rs",
    'hia/tests/node_init_test_fixtures.py',
    'hia/tests/node_init_io_publication_original.py',
    'hia/tests/node_init_io_qualification_original.py',
    'hia/tests/node_init_cleanup_publication_original.py',
    'hia/tests/node_init_cleanup_qualification_original.py',
    'hia/tests/test_node_init_test_fixtures.py',
    'hia/platform/node_init_io_v1/TEST_FIXTURES.md',
    'hia/tests/test_node_init_source_includes.py',
))))
REVIEWED = {
    name: pin for name, pin in BASE.REVIEWED.items()
    if name not in (NODE + "src/store.rs", BOUNDARY + "src/lib.rs")
}
REVIEWED.update({
    STEP: (29273, "7e175c2b0aac449fe7a7ddd83f97bf60c4639b3be96ca2ac04e5757c1538990b"),
    PREFIX + "linux_x64.S": (1968, "605cf12da5bd7d5208c20dbd219ef6f4cbf6c4b3b5d386bffa1887531508f07e"),
    PREFIX + "node_init_cleanup.h": (428, "9f90c5808a9119f02ed9278fc4d9b19b21117151378514d5f8979a6bad5ae3af"),
    PREFIX + "CONTRACT.md": (6686, "f5a5377a518e6e2e53e23ff87eda6f444c6fb53982f5d6369e5eec00846c38c8"),
    BOUNDARY + "src/node_init_cleanup.rs": (7775, "edca47f7156716703a56202ef3fa44b09fd09e3c4bb34ee20eb7238338c72bb2"),
    "hia/tests/rust_node_init_cleanup_boundary.rs": (8451, "f3fccefe8a28ea14e5cd0d755b521dba718eb965f6d28caadba517be761b1518"),
})
# Exact current shared-feature consumer and library routing; no historical substitute.
REVIEWED_CURRENT_CALLERS = {
    'trillionnium/crates/trnm-pon-node/src/store.rs': (397038, 'e329bb588b7b95c162fa58b501d2321ec96afa56647fcc6997ed6b61ca9d86a0'),
    'trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs': (2939, '4cb5fd527fe309202a3800fbd69b4b009ecc1ad888a92920b069d7f5fa269da6'),
}
CURRENT_CALLER_PATHS = (NODE + "src/store.rs", BOUNDARY + "src/lib.rs")
MEMBER_ORDER = BASE.MEMBER_ORDER + ("node_init_cleanup_step.o", "node_init_cleanup_transport.o")
PUBLIC_SYMBOLS = BASE.PUBLIC_SYMBOLS + (PUBLIC_SYMBOL,)
PRIVATE_STEP_SYMBOLS = (BASE.STEP_SYMBOL, STEP_SYMBOL)
TRANSPORT_CALLS = {
    BASE.MEMBER_ORDER[2]: BASE.TRANSPORT_CALL,
    MEMBER_ORDER[4]: {"offset": 81, "relocation": "R_X86_64_PLT32", "addend": -4, "target": STEP_SYMBOL},
}
ORIGINALS = {**BASE.ORIGINALS, "node_init_cleanup_step":
    {"bytes": 24432, "sha256": "e8d9670fff1005a8ab732649a2713e8d03c4a19392a62ed6164beed5b9e2c54d"}}

ARCHIVE = json.loads("{\"bytes\":47426,\"sha256\":\"ef3f0b0168dd3ec047c1a57d0f7acb2eb01bd9e454c6a173f230f0591cecd0f4\"}")
ARCHIVE_HEX = json.loads("{\"bytes\":94853,\"sha256\":\"2c25852b9f2c6115f80a984b3e646a0b77c9766e59584fa87fee78aedb6d6237\"}")
MEMBERS = json.loads("{\"node_init_cleanup_step.o\":{\"defined_symbols\":[\"trnm_node_init_cleanup_step_hia_v1\"],\"object\":{\"bytes\":24464,\"sha256\":\"ca3010a3056756c16c761631719aff82b157681f474ca28b71402f7b9053dd5e\"},\"relocation_sections\":{},\"text\":{\"bytes\":23854,\"sha256\":\"3d4ed54a5ebf5b0b1494e718846ad7b6b1ceaf5ea5c8a22487615aacb263ce14\"}},\"node_init_cleanup_transport.o\":{\"defined_symbols\":[\"trnm_node_init_cleanup_hia_v1\"],\"object\":{\"bytes\":1120,\"sha256\":\"01eb3f7c9a32d199d18d867cf80bc0953eb532ef480bc9f88dcbf50f1f7a8988\"},\"relocation_sections\":{\".rela.text\":{\"bytes\":24,\"sha256\":\"1cecd2e222ad6bc31e7b7623f0d0657b61becd17870def6cfb046e5115e84570\"}},\"text\":{\"bytes\":237,\"sha256\":\"2b96cf892f112013726150d68492cf9596b9679c6aad18ec151dac57cad8f3b5\"}},\"node_init_io_step.o\":{\"defined_symbols\":[\"trnm_node_init_io_step_hia_v1\"],\"object\":{\"bytes\":13488,\"sha256\":\"0167a1e922dbe1c4b5df6af51e55e4fad86925d1b6e7a90d780350f3c68d3730\"},\"relocation_sections\":{},\"text\":{\"bytes\":12886,\"sha256\":\"9d0556fcf5e52d3fcda0cfba24b841dfa94a5a846faaee8b5f7355612c936635\"}},\"node_init_io_transport.o\":{\"defined_symbols\":[\"trnm_node_init_read_prefix_hia_v1\",\"trnm_node_init_sync_hia_v1\",\"trnm_node_init_write_sync_hia_v1\"],\"object\":{\"bytes\":1296,\"sha256\":\"80546e42e700425c608340bf8e0f6e6730c23e9402dc8f9fbd07c23c58ad582d\"},\"relocation_sections\":{\".rela.text\":{\"bytes\":24,\"sha256\":\"0d7e3da07eca44390f7ddf88d3deffbdb5309e2b6e21e2ae3936ba5f3c832bb1\"}},\"text\":{\"bytes\":249,\"sha256\":\"8088a2d9a385811eaff3da759a8951dcd076f5d9bc5acc77eb30b490c677c097\"}},\"node_init_marker_encode.o\":{\"defined_symbols\":[\"trnm_node_init_marker_encode_hia_v1\"],\"object\":{\"bytes\":6240,\"sha256\":\"9ff65d0e250710e9d7043dd640a3ac608ab62abdae27fa9e5e898df09d7a854f\"},\"relocation_sections\":{},\"text\":{\"bytes\":5631,\"sha256\":\"777482717d696a8be1e7052b6461407655fecc9c26a2b825a20b0fb3e82eabdb\"}}}")

def foundation_record():
    return {"id": FOUNDATION_ID, "node_integration_complete": False,
            "retirement_accepted": False, "scope": FOUNDATION_SCOPE,
            "sources": [STEP], "tests": list(FOUNDATION_TESTS)}

def validate_registration(raw_files):
    for name, (size, sha) in IMMUTABLE.items():
        require(identity(raw_files[name]) == {"bytes": size, "sha256": sha},
                "immutable registration identity differs: " + name)
    raw_components = raw_files["hia/components.json"]
    components = parse_json(raw_components, "complete components")
    require(set(components) == {"schema", "includes"}
            and components["schema"] == "trnm.hia.component-includes.v1"
            and isinstance(components["includes"], dict), "component shape differs")
    require(components["includes"].pop("platform/node_init_cleanup_v1/step.hepta", None) == []
            and len(components["includes"]) == 761, "complete cleanup include registration differs")
    require(raw_components.count(COMPONENT_DELTA) == 1, "missing exact cleanup include fragment")
    prior_components = raw_components.replace(COMPONENT_DELTA, b"", 1)
    require(identity(prior_components) == PARENT_COMPONENTS, "complete fourteenth component graph differs")
    migration = parse_json(raw_files["config/hia-migration-additions-v2.json"], "additive migration")
    require(migration.get("schema") == "trnm.hia.migration.additions.v2"
            and migration.get("whole_chain_native") is False
            and migration.get("production_activation") is False, "migration execution scope differs")
    foundations = migration.get("native_foundations")
    extensions = migration.get("caller_extensions")
    require(isinstance(foundations, list) and len(foundations) == 68
            and isinstance(extensions, dict), "complete migration shape differs")
    require(foundations[-1] == foundation_record(), "cleanup foundation differs")
    foundations.pop()
    require(extensions.pop(BASE.FOUNDATION_ID, None) == list(REUSED_CALLERS),
            "existing initialization I/O caller extension differs")
    require(extensions.get(BASE.ENCODER_ID) == list(BASE.ENCODER_CALLERS + REUSED_CALLERS),
            "existing marker encoder caller extension changed")
    extensions[BASE.ENCODER_ID] = list(BASE.ENCODER_CALLERS)
    prior_migration = canonical_json(migration)
    require(identity(prior_migration) == PARENT_MIGRATION, "complete fourteenth migration graph differs")
    restored = dict(raw_files)
    restored["hia/components.json"] = prior_components
    restored["config/hia-migration-additions-v2.json"] = prior_migration
    prior = BASE.validate_registration(restored)
    return {
        "prior_include_entries": 761, "current_include_entries": 762,
        "prior_additional_foundations": 67, "current_additional_foundations": 68,
        "prior_registration_exact": prior, "prior_component_bytes": identity(prior_components),
        "prior_migration_bytes": identity(prior_migration),
        "encoder_source_owner_unchanged": True, "initialization_io_source_owner_unchanged": True,
        "source_ownership_file_unchanged": True, "global_gates_unchanged": True,
        "open_gates": prior["open_gates"], "whole_chain_native": False, "retirement_accepted": False,
    }

def caller_sources(root, additional=()):
    return BASE.caller_sources(root, tuple(REQUIRED_CALLERS) + tuple(additional))

def capture_sources(root, callers):
    require(set(REVIEWED_CURRENT_CALLERS) == set(CURRENT_CALLER_PATHS),
            "final shared-feature consumer has not been bound")
    names = sorted(set(NATIVE_SOURCES + SUPPORT_SOURCES + TOOLING_SOURCES + tuple(callers)))
    raw = {name: read_regular(root, name) for name in names}
    for name, (size, sha) in {**REVIEWED, **REVIEWED_CURRENT_CALLERS,
                             PARENT_PATH: PARENT_PIN}.items():
        require(identity(raw[name]) == {"bytes": size, "sha256": sha},
                "reviewed source identity differs: " + name)
    registration = validate_registration(raw)
    return {name: identity(value) for name, value in raw.items()}, registration

def _cleanup_receipt(record, source_map):
    stem = "node_init_cleanup_step"
    require(set(record) == {"original", "renamed", "export", "receipt"}
            and record["original"] == ORIGINALS[stem]
            and record["renamed"] == MEMBERS[stem + ".o"]["object"]
            and record["export"] == STEP_SYMBOL, "cleanup original/renamed object record differs")
    receipt = record["receipt"]
    require(receipt.get("schema") == "trnm.hia.selfhost-build.v1"
            and receipt.get("ok") is True and receipt.get("kind") == "object"
            and receipt.get("status") == "native_emitted_not_executed"
            and receipt.get("exports") == ["f0"] and receipt.get("compiler_sha256") == COMPILER_SHA256
            and receipt.get("artifact_bytes") == ORIGINALS[stem]["bytes"]
            and receipt.get("artifact_sha256") == ORIGINALS[stem]["sha256"]
            and receipt.get("object_sha256") == ORIGINALS[stem]["sha256"],
            "cleanup Selfhost receipt differs")
    require(receipt.get("claims") == {
        "direct_machine_code": True, "external_linker_used": False, "fallback_used": False,
        "python_emitter_used": False, "self_hosted": True, "whole_native_delivery_qualified": False,
    }, "cleanup emission scope differs")
    chain = receipt.get("chain_migration", {})
    require(chain.get("backend") == "selfhost" and chain.get("toolchain_revision") == TOOLCHAIN_COMMIT
            and chain.get("toolchain_repository") == "TrillionniumFoundation/Hepta"
            and chain.get("whole_chain_native") is False and chain.get("hosted_build_driver") is True
            and chain.get("source_sha256") == source_map[STEP]["sha256"]
            and chain.get("composed_source_sha256") == source_map[STEP]["sha256"]
            and chain.get("inputs") == [
                {"path": STEP.removeprefix("hia/"), "sha256": source_map[STEP]["sha256"]},
                {"path": "components.json", "sha256": source_map["hia/components.json"]["sha256"]},
            ], "cleanup receipt does not bind complete current registry")

def validate_static_manifest(manifest, source_map, callers):
    validate_source_map(source_map)
    fields = {
        "schema", "status", "profile", "target", "source_files", "support_files", "tooling_files",
        "compiler", "archive", "archive_hex", "archive_members", "member_order", "public_symbols",
        "private_step_symbols", "transport_calls", "build_records", "caller_sources",
        "minimum_caller_binding_present", "source_interval_unchanged", "native_io_executed_by_this_build",
        "whole_node_qualified", "production_activation", "prior_three_manifest", "prior_three_archive_unchanged",
    }
    require(isinstance(manifest, dict) and set(manifest) == fields, "five-member manifest fields differ")
    require(manifest["schema"] == STATIC_SCHEMA and manifest["status"] == "EMITTED_NOT_EXECUTED"
            and manifest["profile"] == "selfhost" and manifest["target"] == "x86_64-unknown-linux-gnu",
            "five-member manifest profile or scope differs")
    for key, value in (
        ("minimum_caller_binding_present", True), ("source_interval_unchanged", True),
        ("prior_three_archive_unchanged", True), ("native_io_executed_by_this_build", False),
        ("whole_node_qualified", False), ("production_activation", False),
    ):
        require(manifest[key] is value, "five-member manifest claim differs: " + key)
    require(set(REQUIRED_CALLERS) <= set(callers), "complete mandatory caller roster missing")
    groups = (("source_files", NATIVE_SOURCES), ("support_files", SUPPORT_SOURCES),
              ("tooling_files", TOOLING_SOURCES), ("caller_sources", tuple(callers)))
    expected_names = set(NATIVE_SOURCES + SUPPORT_SOURCES + TOOLING_SOURCES + tuple(callers))
    require(set(source_map) == expected_names, "complete source roster differs")
    merged = {}
    for key, names in groups:
        require(manifest[key] == {name: source_map[name] for name in names},
                "five-member source group differs: " + key)
        for name, value in manifest[key].items():
            require(name not in merged or merged[name] == value, "conflicting source identity")
            merged[name] = value
    require(merged == source_map, "source binding union omits inputs")
    require(manifest["compiler"] == COMPILER and manifest["archive"] == ARCHIVE
            and manifest["archive_hex"] == ARCHIVE_HEX, "compiler or five-member archive differs")
    require(manifest["member_order"] == list(MEMBER_ORDER)
            and manifest["archive_members"] == MEMBERS
            and manifest["public_symbols"] == list(PUBLIC_SYMBOLS)
            and manifest["private_step_symbols"] == list(PRIVATE_STEP_SYMBOLS)
            and manifest["transport_calls"] == TRANSPORT_CALLS, "five-member symbol/relocation roster differs")
    prior_names = set(BASE.NATIVE_SOURCES + BASE.SUPPORT_SOURCES + BASE.TOOLING_SOURCES + tuple(callers))
    prior_sources = {name: source_map[name] for name in prior_names}
    prior = manifest["prior_three_manifest"]
    BASE.validate_static_manifest(prior, prior_sources, callers)
    require(prior["archive"] == BASE.ARCHIVE
            and {name: manifest["archive_members"][name] for name in BASE.MEMBER_ORDER} == BASE.MEMBERS,
            "original three-member composition changed")
    records = manifest["build_records"]
    require(isinstance(records, dict) and set(records) == set(ORIGINALS), "HIA build roster differs")
    require({name: records[name] for name in BASE.ORIGINALS} == prior["build_records"],
            "predecessor build record not retained")
    _cleanup_receipt(records["node_init_cleanup_step"], source_map)
    return merged

def validate_archive(raw, encoded):
    require(identity(raw) == ARCHIVE and identity(encoded) == ARCHIVE_HEX,
            "complete archive or encoded bytes differ")
    require(encoded == (raw.hex() + "\n").encode("ascii"), "archive encoding is not canonical lowercase hex")
    members = archive_members(raw)
    require(tuple(members) == MEMBER_ORDER, "complete archive member order differs")
    for name, data in members.items():
        require(identity(data) == MEMBERS[name]["object"], "complete member identity differs: " + name)
    require({name: identity(members[name]) for name in BASE.MEMBER_ORDER}
            == {name: BASE.MEMBERS[name]["object"] for name in BASE.MEMBER_ORDER},
            "retained predecessor member differs")
    return members

def render_binding(manifest_raw, source_map):
    validate_source_map(source_map)
    mid = identity(manifest_raw)
    lines = [
        "// Generated by hia/platform/node_init_cleanup_v1/install_publication.py.",
        "// Source/archive binding only; emission is not Node qualification.",
        "pub const MANIFEST_BYTES: usize = " + str(mid["bytes"]) + ";",
        'pub const MANIFEST_SHA256: &str = "' + mid["sha256"] + '";',
        "pub const ARCHIVE_BYTES: usize = " + str(ARCHIVE["bytes"]) + ";",
        'pub const ARCHIVE_SHA256: &str = "' + ARCHIVE["sha256"] + '";',
        "pub const ARCHIVE_HEX_BYTES: usize = " + str(ARCHIVE_HEX["bytes"]) + ";",
        'pub const ARCHIVE_HEX_SHA256: &str = "' + ARCHIVE_HEX["sha256"] + '";',
        'pub const COMPILER_SHA256: &str = "' + COMPILER_SHA256 + '";',
        'pub const TOOLCHAIN_COMMIT: &str = "' + TOOLCHAIN_COMMIT + '";',
        "pub const SOURCES: &[(&str, usize, &str)] = &[",
    ]
    for name, value in sorted(source_map.items()):
        lines.extend(("    (", "        " + json.dumps(name, ensure_ascii=False) + ",",
                      "        " + str(value["bytes"]) + ",",
                      '        "' + value["sha256"] + '",', "    ),"))
    lines.extend(("];", ""))
    import re
    return re.sub(
        r'(?m)^(pub const [A-Z0-9_]+: &str =) ("[0-9a-f]{64}";)$',
        lambda match: match[1] + "\n    " + match[2] if len(match[0]) > 100 else match[0],
        "\n".join(lines)).encode("utf-8")

def prepared_publication(root, build_directory, source_map, callers):
    root, build_directory = root_path(root), root_path(build_directory)
    require(caller_sources(root, callers) == tuple(callers), "caller closure changed after capture")
    manifest_raw = read_regular(build_directory, PUBLICATION_NAMES[1])
    manifest = parse_json(manifest_raw, "complete static publication")
    validate_static_manifest(manifest, source_map, callers)
    raw = read_regular(build_directory, "libtrnm_node_init_io_hia.a")
    encoded = read_regular(build_directory, PUBLICATION_NAMES[0])
    validate_archive(raw, encoded)
    for stem, expected in ORIGINALS.items():
        require(identity(read_regular(build_directory, stem + ".original.o")) == expected,
                "original emitted object differs")
    for name, expected in MEMBERS.items():
        require(identity(read_regular(build_directory, name)) == expected["object"],
                "emitted member differs")
    require(capture_sources(root, callers)[0] == source_map, "source interval changed before publication")
    return {PUBLICATION_NAMES[0]: encoded, PUBLICATION_NAMES[1]: manifest_raw,
            PUBLICATION_NAMES[2]: render_binding(manifest_raw, source_map)}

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
        "prior_three_archive": BASE.ARCHIVE, "prior_three_members_unchanged": True,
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
                        help="exact complete prior v1/v2 installer result, never a partial file set")
    args = parser.parse_args()
    if args.compiler is None or args.compiler_sha256 != COMPILER_SHA256:
        parser.error("exact pinned Selfhost compiler path and SHA256 are required")
    if args.expected_existing and not args.install:
        parser.error("--expected-existing requires --install")
    expected = None
    if args.expected_existing:
        previous = parse_json(read_regular(args.expected_existing.absolute().parent,
                                          args.expected_existing.name), "previous installation")
        require(previous.get("schema") in (BASE.SCHEMA, SCHEMA), "prior installer receipt schema differs")
        expected = previous["publication"]
    result = prepare(args.root, args.output_dir, args.compiler, args.caller_source, args.install, expected)
    print(json.dumps({"status": result["status"], "source_count": result["source_count"],
                      "archive": result["archive"], "publication": result["publication"]}, sort_keys=True))

if __name__ == "__main__":
    main()
