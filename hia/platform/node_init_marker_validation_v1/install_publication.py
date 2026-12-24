"""Source-bound six-member ordinary Node initialization publication.

The exact five-member predecessor remains intact. This layer binds the marker
intake state owner, unchanged cleanup/read operations and complete caller graph.
Static emission and installation never execute Cargo, a Node or native I/O.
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
PREFIX = "hia/platform/node_init_marker_validation_v1/"
PARENT_PATH = "hia/platform/node_init_cleanup_v1/install_publication.py"
PARENT_PIN = (28225, "2ac4d77a4c6fb1c13478ac932ef9590063d5d6a8716307b9af1c43cd523c26c8")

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
    spec = importlib.util.spec_from_file_location("_node_init_cleanup_publication_parent", path)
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
SCHEMA = "trnm.node-init-io.complete-marker-source-bound-installation.v3"
STATIC_SCHEMA = "trnm.node-init-io.complete-marker-static-publication.v3"
FOUNDATION_ID = "platform/node-init-marker-validation-v1"
STEP = PREFIX + "validate.hepta"
PUBLIC_SYMBOL = "trnm_node_init_marker_validate_hia_v1"
COMPONENT_DELTA = b',\n    "platform/node_init_marker_validation_v1/validate.hepta": []'
PARENT_COMPONENTS = {"bytes": 1099916, "sha256": "0612d72c25bbb5f02a53083c3628e5cbc53a66cd3b6365be12096174fa5ea98b"}
PARENT_MIGRATION = {"bytes": 197727, "sha256": "f3486c992d96ad9956caa89a523a5af85c4b3979df071983892554a78569285e"}
IMMUTABLE = BASE.IMMUTABLE
MARKER_SOURCES = tuple(PREFIX + name for name in ("validate.hepta", "CONTRACT.md", "static_build.py"))
NATIVE_SOURCES = BASE.NATIVE_SOURCES + MARKER_SOURCES
SUPPORT_SOURCES = BASE.SUPPORT_SOURCES
TOOLING_SOURCES = BASE.TOOLING_SOURCES
QUALIFICATION_SOURCES = tuple(PREFIX + name for name in (
    "qualify.py", "qualification_common.py", "node_init_elf.py",
    "qualification_controller.py", "store_inverse.json", "store_chain.py", "QUALIFICATION.md",
)) + ("hia/tests/test_node_init_marker_validation_qualification.py",)
REUSED_CALLERS = tuple(PREFIX + name for name in
    ("static_build.py", "install_publication.py", "PUBLICATION.md", "store_original.py")) + (
    BOUNDARY + "src/node_init_marker_validation.rs",
    "hia/tests/rust_node_init_marker_validation_boundary.rs",
    "hia/tests/test_node_init_marker_validation_original.py",
    "hia/tests/test_node_init_marker_validation_publication.py",
    *QUALIFICATION_SOURCES,
)
REUSED_CALLERS += (
    "hia/tests/node_init_cleanup_original_v15.py",
    "hia/tests/test_node_init_cleanup_original.py",
    BOUNDARY + "unix_layout_witness.c",
    "hia/tests/node_init_cleanup_qualify_original_v15.py",
)
FOUNDATION_TESTS = (PREFIX + "CONTRACT.md", *REUSED_CALLERS)
FOUNDATION_SCOPE = (
    "Optional ordinary Node initialization marker intake under the existing "
    "hia-node-init-io-native feature and TRNM_NODE_INIT_IO_PROFILE=selfhost selection. "
    "The NMV1 HIA state owner decides regular-file/single-link Namespace refusal "
    "before reading, requests exactly expected length plus one from the unchanged "
    "initialization read_prefix transport, and compares every complete canonical "
    "expected and retained byte after Node drops its original File. Open flags, "
    "fd metadata observation, read errors before context, exact Namespace/context "
    "mapping and the original default/test oracle remain unchanged. The private "
    "retained-state bridge does not parse JSON, reopen, seek or recompute policy. "
    "All five predecessor object members and cleanup/read semantics are retained "
    "byte-for-byte in a six-member source-bound archive. The original intent "
    "condition, SQLite ownership, commit, four initialization cuts and cleanup "
    "order remain in place. Standalone comparison, static publication and limited "
    "ordinary Node qualification are separate scopes. No full Node test roster, "
    "physical power-loss guarantee, whole-chain completion, cross-target activation, "
    "retirement or production activation is asserted."
)
REQUIRED_CALLERS = tuple(sorted(set((*BASE.REQUIRED_CALLERS, *FOUNDATION_TESTS))))
REVIEWED = {name: pin for name, pin in BASE.REVIEWED.items()
            if name not in (NODE + "src/store.rs", BOUNDARY + "src/lib.rs")}
REVIEWED.update({
    "hia/platform/node_init_cleanup_v1/qualify.py": (26126, "929723cc5c7d0a20ae24b166ad118d210212c988a982e788237adf46452e17b3"),
    "hia/tests/node_init_cleanup_qualify_original_v15.py": (26036, "2a67df0d19c7c2ae396a85b9dd26bbd783b390c0971115f2db83478f896acb3c"),
    "hia/tests/node_init_cleanup_original_v15.py": (4231, "6999838e01cd47cdcb1ed066989204a5b94f4220f05a2f8ad767f28120665060"),
    "hia/tests/test_node_init_cleanup_original.py": (207, "d085154de03d581bb91d4eff86a901ebf2ab205747b6baaf81ac7597594e7efe"),
    BOUNDARY + "unix_layout_witness.c": (3256, "c2951d602d504cb319be5367a8245b6e44a91f0a4f2ebf57f86599b289d1a2e1"),
    STEP: (8576, "0be835e1bb09fe38a017813238634c29284ec95f34991fbee2a3449ebff2c8ed"),
    PREFIX + "CONTRACT.md": (8982, "f756770267280414adfe1bbf1671bc9b0f33cfe945740432558112862f57c948"),
    PREFIX + "store_original.py": (3358, "c428e743e85deba67c37b004f58ed0bd40079372c6541b9d27734d7febcb927b"),
    PREFIX + "store_inverse.json": (17256, "18ffa1fdaccaeff3aad50debee4d0daa9450b6727debe914aa790b3302ee14aa"),
    BOUNDARY + "src/node_init_marker_validation.rs": (10401, "e0efce8bdd9eb9bb33a3c26762e0f9c5e14a10f01545f052c9f5249bb57b04ba"),
    "hia/tests/rust_node_init_marker_validation_boundary.rs": (18602, "a0a30dfdd9c8ba4c216f496ed3f408d2f31e7e529fc0b01ad5329e500bc6864b"),
    "hia/tests/test_node_init_marker_validation_original.py": (7976, "88a770f8f71943713fca7bf97f439633c6537807b4979554deb0841d784fe557"),
})
REVIEWED_CURRENT_CALLERS = {
    NODE + "src/store.rs": (398188, "dcbd53adc84317b256136d0781efce4985363a01b9af2d947d0b9b122527f50b"),
    BOUNDARY + "src/lib.rs": (3043, "ce741a3ec4865390b0a8aad7221c3fb019f133b4eb421de09588fe59a25bca0a"),
}
CURRENT_CALLER_PATHS = (NODE + "src/store.rs", BOUNDARY + "src/lib.rs")
MARKER_MEMBER = "node_init_marker_validation.o"
MEMBER_ORDER = BASE.MEMBER_ORDER + (MARKER_MEMBER,)
PUBLIC_SYMBOLS = BASE.PUBLIC_SYMBOLS + (PUBLIC_SYMBOL,)
PRIVATE_STEP_SYMBOLS = BASE.PRIVATE_STEP_SYMBOLS
TRANSPORT_CALLS = BASE.TRANSPORT_CALLS
ORIGINALS = {**BASE.ORIGINALS, "node_init_marker_validation":
    {"bytes": 10936, "sha256": "7cd84219efbff32ce9bf64d94670002d90fcfc43c6ef1231a827e0c815030354"}}
ARCHIVE = {"bytes": 58526, "sha256": "602cc2a8bf58764cb1bcff57a0e9ab4c7645d2c9d72c787f36e8cc827979cb9e"}
ARCHIVE_HEX = {"bytes": 117053, "sha256": "063bb4ab7f8d24cf03c83e1277f73fef9b8cbf1f6df92e87ae6f87b9ad7c4639"}
MEMBERS = {**BASE.MEMBERS, MARKER_MEMBER: {
    "object": {"bytes": 10968, "sha256": "f2372be2e7eea96ee8511b86889537dd881008a567243ee21fe46af536c1265b"},
    "text": {"bytes": 10354, "sha256": "90228260c404fb5ad2a8bc13543bd5bb71549937099fded7d0a59f8011ceee4d"},
    "defined_symbols": [PUBLIC_SYMBOL], "relocation_sections": {},
}}

def foundation_record():
    return {"id": FOUNDATION_ID, "node_integration_complete": False,
            "retirement_accepted": False, "scope": FOUNDATION_SCOPE,
            "sources": [STEP], "tests": list(FOUNDATION_TESTS)}

def predecessor_extensions():
    return {
        BASE.BASE.FOUNDATION_ID: list(BASE.REUSED_CALLERS),
        BASE.BASE.ENCODER_ID: list(BASE.BASE.ENCODER_CALLERS + BASE.REUSED_CALLERS),
    }

def registration_parent(raw_files):
    """Return only the exact frozen fifteenth registration, after strict inverse."""
    for name, (size, sha) in IMMUTABLE.items():
        require(identity(raw_files[name]) == {"bytes": size, "sha256": sha},
                "immutable registration identity differs: " + name)
    raw_components = raw_files["hia/components.json"]
    components = parse_json(raw_components, "complete components")
    require(set(components) == {"schema", "includes"}
            and components["schema"] == "trnm.hia.component-includes.v1"
            and isinstance(components["includes"], dict), "component shape differs")
    require(components["includes"].pop("platform/node_init_marker_validation_v1/validate.hepta", None) == []
            and len(components["includes"]) == 762, "complete marker include registration differs")
    require(raw_components.count(COMPONENT_DELTA) == 1, "missing exact marker include fragment")
    prior_components = raw_components.replace(COMPONENT_DELTA, b"", 1)
    require(identity(prior_components) == PARENT_COMPONENTS, "complete fifteenth component graph differs")
    migration = parse_json(raw_files["config/hia-migration-additions-v2.json"], "additive migration")
    require(migration.get("schema") == "trnm.hia.migration.additions.v2"
            and migration.get("whole_chain_native") is False
            and migration.get("production_activation") is False, "migration execution scope differs")
    foundations = migration.get("native_foundations")
    extensions = migration.get("caller_extensions")
    require(isinstance(foundations, list) and len(foundations) == 69
            and isinstance(extensions, dict), "complete marker migration shape differs")
    require(foundations[-1] == foundation_record(), "marker foundation differs")
    foundations.pop()
    require(extensions.pop(BASE.FOUNDATION_ID, None) == list(REUSED_CALLERS),
            "existing cleanup caller extension differs")
    for owner, previous in predecessor_extensions().items():
        require(extensions.get(owner) == previous + list(REUSED_CALLERS),
                "existing initialization caller extension differs: " + owner)
        extensions[owner] = previous
    prior_migration = canonical_json(migration)
    require(identity(prior_migration) == PARENT_MIGRATION, "complete fifteenth migration graph differs")
    restored = dict(raw_files)
    restored["hia/components.json"] = prior_components
    restored["config/hia-migration-additions-v2.json"] = prior_migration
    return restored

def validate_registration(raw_files):
    restored = registration_parent(raw_files)
    prior = BASE.validate_registration(restored)
    return {
        "prior_include_entries": 762, "current_include_entries": 763,
        "prior_additional_foundations": 68, "current_additional_foundations": 69,
        "prior_registration_exact": prior,
        "prior_component_bytes": identity(restored["hia/components.json"]),
        "prior_migration_bytes": identity(restored["config/hia-migration-additions-v2.json"]),
        "encoder_source_owner_unchanged": True, "initialization_io_source_owner_unchanged": True,
        "cleanup_source_owner_unchanged": True, "source_ownership_file_unchanged": True,
        "global_gates_unchanged": True, "open_gates": prior["open_gates"],
        "whole_chain_native": False, "retirement_accepted": False,
    }

def caller_sources(root, additional=()):
    return BASE.caller_sources(root, tuple(REQUIRED_CALLERS) + tuple(additional))

def marker_source_binding(root):
    name = PREFIX + "store_original.py"
    raw = read_regular(root, name)
    expected = REVIEWED[name]
    require(identity(raw) == {"bytes": expected[0], "sha256": expected[1]},
            "marker source inverse reader differs")
    spec = importlib.util.spec_from_file_location("_node_marker_source_original", root / name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = module.current_binding(root)
    require(read_regular(root, name) == raw, "marker source inverse reader changed during import")
    require(result["parent_store"] == {
        "bytes": BASE.REVIEWED_CURRENT_CALLERS[NODE + "src/store.rs"][0],
        "sha256": BASE.REVIEWED_CURRENT_CALLERS[NODE + "src/store.rs"][1]},
        "marker inverse does not restore exact frozen fifteenth store")
    require(result["parent_library"] == {
        "bytes": BASE.REVIEWED_CURRENT_CALLERS[BOUNDARY + "src/lib.rs"][0],
        "sha256": BASE.REVIEWED_CURRENT_CALLERS[BOUNDARY + "src/lib.rs"][1]},
        "marker inverse does not restore exact frozen fifteenth library")
    return result

def capture_sources(root, callers):
    require(set(REVIEWED_CURRENT_CALLERS) == set(CURRENT_CALLER_PATHS),
            "final marker consumer has not been bound")
    names = sorted(set(NATIVE_SOURCES + SUPPORT_SOURCES + TOOLING_SOURCES + tuple(callers)))
    raw = {name: read_regular(root, name) for name in names}
    for name, (size, sha) in {**REVIEWED, **REVIEWED_CURRENT_CALLERS,
                             PARENT_PATH: PARENT_PIN}.items():
        require(identity(raw[name]) == {"bytes": size, "sha256": sha},
                "reviewed source identity differs: " + name)
    registration = validate_registration(raw)
    registration["selected_marker_source_binding"] = marker_source_binding(root)
    return {name: identity(value) for name, value in raw.items()}, registration

def _marker_receipt(record, source_map):
    stem = "node_init_marker_validation"
    require(set(record) == {"original", "renamed", "export", "receipt"}
            and record["original"] == ORIGINALS[stem]
            and record["renamed"] == MEMBERS[MARKER_MEMBER]["object"]
            and record["export"] == PUBLIC_SYMBOL, "marker original/renamed object record differs")
    receipt = record["receipt"]
    require(receipt.get("schema") == "trnm.hia.selfhost-build.v1"
            and receipt.get("ok") is True and receipt.get("kind") == "object"
            and receipt.get("status") == "native_emitted_not_executed"
            and receipt.get("exports") == ["f0"] and receipt.get("compiler_sha256") == COMPILER_SHA256
            and receipt.get("artifact_bytes") == ORIGINALS[stem]["bytes"]
            and receipt.get("artifact_sha256") == ORIGINALS[stem]["sha256"]
            and receipt.get("object_sha256") == ORIGINALS[stem]["sha256"],
            "marker Selfhost receipt differs")
    require(receipt.get("claims") == {
        "direct_machine_code": True, "external_linker_used": False, "fallback_used": False,
        "python_emitter_used": False, "self_hosted": True, "whole_native_delivery_qualified": False,
    }, "marker emission scope differs")
    chain = receipt.get("chain_migration", {})
    require(chain.get("backend") == "selfhost" and chain.get("toolchain_revision") == TOOLCHAIN_COMMIT
            and chain.get("toolchain_repository") == "TrillionniumFoundation/Hepta"
            and chain.get("whole_chain_native") is False and chain.get("hosted_build_driver") is True
            and chain.get("source_sha256") == source_map[STEP]["sha256"]
            and chain.get("composed_source_sha256") == source_map[STEP]["sha256"]
            and chain.get("inputs") == [
                {"path": STEP.removeprefix("hia/"), "sha256": source_map[STEP]["sha256"]},
                {"path": "components.json", "sha256": source_map["hia/components.json"]["sha256"]},
            ], "marker receipt does not bind complete current registry")

def validate_static_manifest(manifest, source_map, callers):
    validate_source_map(source_map)
    fields = {
        "schema", "status", "profile", "target", "source_files", "support_files", "tooling_files",
        "compiler", "archive", "archive_hex", "archive_members", "member_order", "public_symbols",
        "private_step_symbols", "transport_calls", "build_records", "caller_sources",
        "minimum_caller_binding_present", "source_interval_unchanged", "native_io_executed_by_this_build",
        "whole_node_qualified", "production_activation", "prior_five_manifest", "prior_five_archive_unchanged",
    }
    require(isinstance(manifest, dict) and set(manifest) == fields, "six-member manifest fields differ")
    require(manifest["schema"] == STATIC_SCHEMA and manifest["status"] == "EMITTED_NOT_EXECUTED"
            and manifest["profile"] == "selfhost" and manifest["target"] == "x86_64-unknown-linux-gnu",
            "six-member manifest profile or scope differs")
    for key, value in (
        ("minimum_caller_binding_present", True), ("source_interval_unchanged", True),
        ("prior_five_archive_unchanged", True), ("native_io_executed_by_this_build", False),
        ("whole_node_qualified", False), ("production_activation", False),
    ):
        require(manifest[key] is value, "six-member manifest claim differs: " + key)
    require(set(REQUIRED_CALLERS) <= set(callers), "complete mandatory caller roster missing")
    groups = (("source_files", NATIVE_SOURCES), ("support_files", SUPPORT_SOURCES),
              ("tooling_files", TOOLING_SOURCES), ("caller_sources", tuple(callers)))
    expected_names = set(NATIVE_SOURCES + SUPPORT_SOURCES + TOOLING_SOURCES + tuple(callers))
    require(set(source_map) == expected_names, "complete source roster differs")
    merged = {}
    for key, names in groups:
        require(manifest[key] == {name: source_map[name] for name in names},
                "six-member source group differs: " + key)
        for name, value in manifest[key].items():
            require(name not in merged or merged[name] == value, "conflicting source identity")
            merged[name] = value
    require(merged == source_map, "source binding union omits inputs")
    require(manifest["compiler"] == COMPILER and manifest["archive"] == ARCHIVE
            and manifest["archive_hex"] == ARCHIVE_HEX, "compiler or six-member archive differs")
    require(manifest["member_order"] == list(MEMBER_ORDER)
            and manifest["archive_members"] == MEMBERS
            and manifest["public_symbols"] == list(PUBLIC_SYMBOLS)
            and manifest["private_step_symbols"] == list(PRIVATE_STEP_SYMBOLS)
            and manifest["transport_calls"] == TRANSPORT_CALLS,
            "six-member symbol/relocation roster differs")
    prior_names = set(BASE.NATIVE_SOURCES + BASE.SUPPORT_SOURCES + BASE.TOOLING_SOURCES + tuple(callers))
    prior_sources = {name: source_map[name] for name in prior_names}
    prior = manifest["prior_five_manifest"]
    BASE.validate_static_manifest(prior, prior_sources, callers)
    require(prior["archive"] == BASE.ARCHIVE
            and {name: manifest["archive_members"][name] for name in BASE.MEMBER_ORDER} == BASE.MEMBERS,
            "original five-member composition changed")
    records = manifest["build_records"]
    require(isinstance(records, dict) and set(records) == set(ORIGINALS), "HIA build roster differs")
    require({name: records[name] for name in BASE.ORIGINALS} == prior["build_records"],
            "five-member predecessor build record not retained")
    _marker_receipt(records["node_init_marker_validation"], source_map)
    return merged

def validate_archive(raw, encoded):
    require(identity(raw) == ARCHIVE and identity(encoded) == ARCHIVE_HEX,
            "complete six-member archive or encoded bytes differ")
    require(encoded == (raw.hex() + "\n").encode("ascii"), "archive encoding is not canonical lowercase hex")
    members = archive_members(raw)
    require(tuple(members) == MEMBER_ORDER, "complete six-member archive member order differs")
    for name, data in members.items():
        require(identity(data) == MEMBERS[name]["object"], "complete member identity differs: " + name)
    require({name: identity(members[name]) for name in BASE.MEMBER_ORDER}
            == {name: BASE.MEMBERS[name]["object"] for name in BASE.MEMBER_ORDER},
            "retained five-member predecessor changed")
    return members

def render_binding(manifest_raw, source_map):
    validate_source_map(source_map)
    mid = identity(manifest_raw)
    lines = [
        "// Generated by hia/platform/node_init_marker_validation_v1/install_publication.py.",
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
        "prior_five_archive": BASE.ARCHIVE, "prior_five_members_unchanged": True,
        "source_interval_unchanged": True, "native_io_executed": False,
        "cargo_executed": False, "whole_node_qualified": False, "production_activation": False,
    }
    write_new(output / "result.json", canonical_json(result))
    return result

def previous_installation(previous):
    require(previous.get("schema") in (BASE.SCHEMA, SCHEMA), "prior installer receipt schema differs")
    is_parent = previous["schema"] == BASE.SCHEMA
    prior_archive = BASE.ARCHIVE if is_parent else ARCHIVE
    prior_members = BASE.MEMBERS if is_parent else MEMBERS
    require(previous.get("status") == "INSTALLED_NOT_EXECUTED"
            and previous.get("archive") == prior_archive
            and previous.get("archive_members") == prior_members
            and previous.get("source_interval_unchanged") is True,
            "prior accepted complete installation receipt differs")
    expected = previous.get("publication")
    require(isinstance(expected, dict) and set(expected) == set(PUBLICATION_NAMES),
            "prior installation file group differs")
    for row in expected.values():
        require(isinstance(row, dict) and set(row) == {"bytes", "sha256"}
                and type(row["bytes"]) is int and row["bytes"] > 0
                and isinstance(row["sha256"], str)
                and len(row["sha256"]) == 64
                and all(c in "0123456789abcdef" for c in row["sha256"]),
                "prior installation file identity differs")
    return expected

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, default=os.environ.get("HIA_NATIVE_COMPILER"))
    parser.add_argument("--compiler-sha256", default=os.environ.get("HIA_NATIVE_COMPILER_SHA256", COMPILER_SHA256))
    parser.add_argument("--caller-source", action="append", default=[])
    parser.add_argument("--install", action="store_true")
    parser.add_argument("--expected-existing", type=Path,
                        help="exact accepted five-member or current six-member installer result")
    args = parser.parse_args()
    if args.compiler is None or args.compiler_sha256 != COMPILER_SHA256:
        parser.error("exact pinned Selfhost compiler path and SHA256 are required")
    if args.expected_existing and not args.install:
        parser.error("--expected-existing requires --install")
    expected = None
    if args.expected_existing:
        previous = parse_json(read_regular(args.expected_existing.absolute().parent,
                                          args.expected_existing.name), "previous installation")
        expected = previous_installation(previous)
    result = prepare(args.root, args.output_dir, args.compiler, args.caller_source, args.install, expected)
    print(json.dumps({"status": result["status"], "source_count": result["source_count"],
                      "archive": result["archive"], "publication": result["publication"]}, sort_keys=True))

if __name__ == "__main__":
    main()
