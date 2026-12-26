"""Emit the twenty-one-member ordinary Node initialization path-exists archive.

Freshly emit the unchanged nineteen-member marker-create predecessor, then emit
the path-exists HIA step and assemble its follow-symlink existence transport. This
build never executes native entries or establishes an actual published parent.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import struct

ROOT = Path(__file__).absolute().parents[3]
PREFIX = "hia/platform/node_path_exists_v1/"
PARENT_BUILDER = "hia/platform/node_marker_create_v1/static_build.py"
PARENT_BUILDER_PIN = (16237, "125d8e033202bc0d01305213d969214c6932101b74dbb1e9384ccb5d3efe2aea")
SCHEMA = "trnm.node-init-io.complete-path-exists-static-publication.v12"
STEP_SYMBOL = "trnm_node_path_exists_step_hia_v1"
PUBLIC_SYMBOL = "trnm_node_path_exists_hia_v1"
EXISTS_SOURCES = tuple(PREFIX + name for name in
    ("step.hepta", "linux_x64.S", "CONTRACT.md", "static_build.py"))
EXECUTABLE_PINS = {
    EXISTS_SOURCES[0]: (18008, "8b6a1d3b5111d2d8b140b9da9912602797b78816debade4b1f9a384359daf669"),
    EXISTS_SOURCES[1]: (3459, "2cde0a655be65a1a3584db854b15ec07fc7e8b3c434809ad97d6385128a0fe5c"),
}
EXISTS_MEMBERS = ("node_path_exists_step.o", "node_path_exists_transport.o")
OBJECT_PINS = {
    "node_path_exists_step.original.o": (18368, "2e8fa3abd36a67bb23afaa774e53e4a08e75d81936ee60cb403314727224aff2"),
    EXISTS_MEMBERS[0]: (18400, "82351819a6926db84d611c06e637937e9195335b6029b57926241922555d0b11"),
    EXISTS_MEMBERS[1]: (1496, "0f0477553cebc83eaca5c766b3ea96a9a2b206d38d863625823f163683ad67ab"),
}
TEXT_PINS = {
    EXISTS_MEMBERS[0]: (17786, "a418b2dbe6c42db35c4013050e995a2d992fac95f9cb64c98d41284d8684407b"),
    EXISTS_MEMBERS[1]: (623, "47c33c87c7047ecf7f094d3f88f178c5d732c83f7b30a15bcf01abfb16fab6ba"),
}
ARCHIVE_PIN = (197568, "617f95d32cacd171f2875439490ddf7e4eafd518917a719da83a79041c0a0e91")
HEX_PIN = (395137, "7db573a9b3d418f56b8369027b529b463c3509bc8416b2f53e2bad6ea3002933")
PRIOR_ARCHIVE_PIN = (177426, "23b4c58e88221fdfbba65e1fd49ceb3ddc7011d4ad83f2d084f8d28a4bab124f")
EXISTS_CALL = {"offset": 119, "relocation": "R_X86_64_PLT32", "addend": -4, "target": STEP_SYMBOL}
REQUIRED_CALLERS = (
    "trillionnium/crates/trnm-pon-node/src/store.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_io.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_cleanup.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_marker_validation.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_path_validation.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/unix_layout_witness.c",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_guard_validation.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_schema_validation.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_marker_metadata_statx.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_marker_open.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_path_metadata_statx.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_owner_lock.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_marker_create.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_path_exists.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs",
)

def _measured_constants():
    if ARCHIVE_PIN is None or HEX_PIN is None:
        raise ValueError("path-exists archive calibration remains pending")

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def load_parent(root):
    path = Path(root).absolute() / PARENT_BUILDER
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("linked nineteen-member predecessor builder")
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("nineteen-member predecessor builder must be one regular file")
    raw = path.read_bytes()
    if identity(raw) != {"bytes": PARENT_BUILDER_PIN[0], "sha256": PARENT_BUILDER_PIN[1]}:
        raise ValueError("unchanged nineteen-member predecessor builder identity differs")
    spec = importlib.util.spec_from_file_location("_node_marker_create_static_predecessor", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    after = path.stat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
        after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns
    ) or path.read_bytes() != raw:
        raise ValueError("nineteen-member predecessor builder changed during import")
    return module

def build(source_root, tooling_root, output, compiler, compiler_sha256, caller_root, caller_sources):
    _measured_constants()
    parent = load_parent(source_root)
    owner = parent.load_parent(source_root)
    pathname = owner.load_parent(source_root)
    opening = pathname.load_parent(source_root)
    metadata = opening.load_parent(source_root)
    schema = metadata.load_parent(source_root)
    guard = schema.load_parent(source_root)
    path = guard.load_parent(source_root)
    marker = path.load_parent(source_root)
    cleanup = marker.load_parent(source_root)
    base = cleanup.load_parent(source_root)
    source_root = base.checked_path(source_root, directory=True)
    tooling_root = base.checked_path(tooling_root, directory=True)
    caller_root = base.checked_path(caller_root, directory=True) if caller_root else source_root
    output = Path(output).absolute()
    if output.exists() or output.is_symlink() or source_root in output.parents:
        raise ValueError("output must be new and external to sources")
    source_names = (base.SOURCES + cleanup.CLEANUP_SOURCES + marker.MARKER_SOURCES
                    + path.PATH_SOURCES + guard.GUARD_SOURCES + schema.SCHEMA_SOURCES
                    + metadata.METADATA_SOURCES + opening.OPEN_SOURCES
                    + pathname.PATH_METADATA_SOURCES + owner.OWNER_LOCK_SOURCES
                    + parent.CREATE_SOURCES + EXISTS_SOURCES)
    sources_before = base.capture(source_root, source_names)
    support_before = base.capture(source_root, ("hia/components.json", "hia/toolchain.lock.json"))
    tooling_before = base.capture(tooling_root, ("hia/tools/toolchain.py",))
    caller_names = tuple(sorted(set(caller_sources)))
    callers_before = base.capture(caller_root, caller_names)
    compiler = base.checked_path(compiler)
    compiler_before = identity(compiler.read_bytes())
    if compiler_before["sha256"] != compiler_sha256:
        raise ValueError("compiler identity differs")
    if identity(Path(__file__).read_bytes()) != sources_before[PREFIX + "static_build.py"]:
        raise ValueError("executing path-exists builder differs from captured source")
    for name, expected in EXECUTABLE_PINS.items():
        base.pin((source_root / name).read_bytes(), expected, name)
    output.mkdir(mode=0o700)
    # The production path always freshly emits all nineteen predecessor objects.
    # The reference composition used to fix ARCHIVE_PIN is not a build input.
    prior = parent.build(source_root, tooling_root, output / "prior-nineteen", compiler,
                         compiler_sha256, caller_root, caller_names)
    prior_raw = (output / "prior-nineteen/libtrnm_node_init_io_hia.a").read_bytes()
    base.pin(prior_raw, PRIOR_ARCHIVE_PIN, "unchanged nineteen-member archive")
    prior_order = (base.MEMBERS + cleanup.CLEANUP_MEMBERS
                   + (marker.MARKER_MEMBER, path.PATH_MEMBER, guard.GUARD_MEMBER, schema.SCHEMA_MEMBER)
                   + metadata.METADATA_MEMBERS + opening.OPEN_MEMBERS + pathname.PATH_METADATA_MEMBERS
                   + owner.OWNER_LOCK_MEMBERS + parent.CREATE_MEMBERS)
    if list(prior_order) != prior["member_order"]:
        raise ValueError("nineteen-member predecessor order differs")
    for name in prior_order:
        raw = (output / "prior-nineteen" / name).read_bytes()
        expected = prior["archive_members"][name]["object"]
        if identity(raw) != expected:
            raise ValueError("unchanged nineteen-member predecessor member differs")
        (output / name).write_bytes(raw)
    records = dict(prior["build_records"])
    for stem in records:
        for suffix in (".original.o", ".receipt.json"):
            (output / (stem + suffix)).write_bytes((output / "prior-nineteen" / (stem + suffix)).read_bytes())
    # The predecessor selected this same HIA source root and fixed toolchain.
    from hia.tools import toolchain
    original = output / "node_path_exists_step.original.o"
    receipt, _ = toolchain.build_native(
        source_root / EXISTS_SOURCES[0], original, byte_exports=("f0",),
        kind="object", backend="selfhost", compiler=compiler, compiler_sha256=compiler_sha256,
    )
    base.pin(original.read_bytes(), OBJECT_PINS[original.name], original.name)
    base.save(output / "node_path_exists_step.receipt.json", receipt)
    renamed = output / EXISTS_MEMBERS[0]
    base.command(output, "path-exists-step-rename", ["objcopy", "--redefine-sym", "f0=" + STEP_SYMBOL,
                 original, renamed], tooling_root)
    base.pin(renamed.read_bytes(), OBJECT_PINS[renamed.name], renamed.name)
    undefined = base.command(output, "path-exists-step-undefined", ["nm", "--undefined-only", renamed],
                             tooling_root)
    if undefined:
        raise ValueError("pure path-exists HIA step imports an unexpected symbol")
    records["node_path_exists_step"] = {
        "original": identity(original.read_bytes()), "renamed": identity(renamed.read_bytes()),
        "export": STEP_SYMBOL, "receipt": receipt,
    }
    transport = output / EXISTS_MEMBERS[1]
    base.command(output, "path-exists-assemble-transport", ["as", "--64", "-o", transport,
                 source_root / EXISTS_SOURCES[1]], tooling_root)
    base.pin(transport.read_bytes(), OBJECT_PINS[transport.name], transport.name)
    undefined = base.command(output, "path-exists-transport-undefined", ["nm", "--undefined-only", transport],
                             tooling_root).decode().split()
    if undefined != ["U", STEP_SYMBOL]:
        raise ValueError("path-exists transport imports an unexpected symbol")
    sections = base.section_inventory(transport.read_bytes())
    relocs = [value[1] for value in sections.values() if value[0][1] in (4, 9) and value[0][5]]
    if len(relocs) != 1 or len(relocs[0]) != 24 or relocs[0] != sections[".rela.text"][1]:
        raise ValueError("path-exists transport must have one complete text relocation")
    offset, info, addend = struct.unpack("<QQq", relocs[0])
    if offset != EXISTS_CALL["offset"] or info & 0xffffffff != 4 or addend != EXISTS_CALL["addend"]:
        raise ValueError("path-exists transport relocation differs")
    order = prior_order + EXISTS_MEMBERS
    members = {}
    for name in order:
        raw = (output / name).read_bytes()
        sections = base.section_inventory(raw)
        relocs = {key: identity(value[1]) for key, value in sections.items()
                  if value[0][1] in (4, 9) and value[0][5]}
        if name not in (base.MEMBERS[2], cleanup.CLEANUP_MEMBERS[1], metadata.METADATA_MEMBERS[1], opening.OPEN_MEMBERS[1], pathname.PATH_METADATA_MEMBERS[1], owner.OWNER_LOCK_MEMBERS[1], parent.CREATE_MEMBERS[1], EXISTS_MEMBERS[1]) and relocs:
            raise ValueError("pure HIA object unexpectedly imports a relocation")
        if name in TEXT_PINS:
            base.pin(sections[".text"][1], TEXT_PINS[name], "complete path-exists text: " + name)
        defined = base.command(output, name + "-symbols",
                    ["nm", "--extern-only", "--defined-only", output / name], tooling_root)
        members[name] = {"object": identity(raw), "text": identity(sections[".text"][1]),
                         "defined_symbols": [line.split()[-1] for line in defined.decode().splitlines()],
                         "relocation_sections": relocs}
    if {name: members[name] for name in prior_order} != prior["archive_members"]:
        raise ValueError("nineteen-member predecessor changed during path-exists composition")
    public = tuple(prior["public_symbols"]) + (PUBLIC_SYMBOL,)
    private = tuple(prior["private_step_symbols"]) + (STEP_SYMBOL,)
    defined = [symbol for row in members.values() for symbol in row["defined_symbols"]]
    if len(defined) != len(set(defined)) or set(defined) != set(public + private):
        raise ValueError("complete twenty-one-member symbol inventory differs")
    archive = output / "libtrnm_node_init_io_hia.a"
    base.command(output, "archive", ["ar", "crsD", archive, *[output / name for name in order]], tooling_root)
    listing = base.command(output, "archive-members", ["ar", "t", archive], tooling_root).decode().splitlines()
    if tuple(listing) != order:
        raise ValueError("twenty-one-member archive order differs")
    for name in order:
        readback = base.command(output, name + "-archive-readback", ["ar", "p", archive, name], tooling_root)
        if readback != (output / name).read_bytes():
            raise ValueError("twenty-one-member archive readback differs")
    raw = archive.read_bytes()
    encoded = (raw.hex() + "\n").encode("ascii")
    base.pin(raw, ARCHIVE_PIN, "complete twenty-one-member archive")
    base.pin(encoded, HEX_PIN, "canonical twenty-one-member archive encoding")
    (output / "node_init_io_selfhost.hex").write_bytes(encoded)
    if sources_before != base.capture(source_root, source_names) or support_before != base.capture(source_root, support_before):
        raise ValueError("source interval changed")
    if tooling_before != base.capture(tooling_root, tooling_before) or compiler_before != identity(compiler.read_bytes()):
        raise ValueError("tool interval changed")
    if callers_before != base.capture(caller_root, caller_names):
        raise ValueError("caller interval changed")
    manifest = {
        "schema": SCHEMA, "status": "EMITTED_NOT_EXECUTED", "profile": "selfhost", "target": base.PLATFORM,
        "source_files": sources_before, "support_files": support_before, "tooling_files": tooling_before,
        "compiler": compiler_before, "archive": identity(raw), "archive_hex": identity(encoded),
        "archive_members": members, "member_order": list(order), "public_symbols": list(public),
        "private_step_symbols": list(private),
        "transport_calls": {**prior["transport_calls"], EXISTS_MEMBERS[1]: EXISTS_CALL},
        "build_records": records, "caller_sources": callers_before,
        "minimum_caller_binding_present": set(REQUIRED_CALLERS) <= set(caller_names),
        "source_interval_unchanged": True, "native_io_executed_by_this_build": False,
        "whole_node_qualified": False, "production_activation": False,
        "actual_published_parent": None,
        "prior_nineteen_manifest": prior, "prior_nineteen_archive_unchanged": True,
    }
    base.save(output / "node_init_io_selfhost.manifest.json", manifest)
    return manifest

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=ROOT)
    parser.add_argument("--tooling-root", type=Path, default=ROOT)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--compiler", default=os.environ.get("HIA_NATIVE_COMPILER"))
    parser.add_argument("--compiler-sha256", default=os.environ.get("HIA_NATIVE_COMPILER_SHA256"))
    parser.add_argument("--caller-root", type=Path)
    parser.add_argument("--caller-source", action="append", default=[])
    args = parser.parse_args()
    if not args.compiler or not args.compiler_sha256:
        parser.error("explicit pinned compiler path and SHA256 are required")
    result = build(args.source_root, args.tooling_root, args.output_dir, args.compiler,
                   args.compiler_sha256, args.caller_root, args.caller_source)
    print(json.dumps({"status": result["status"], "archive": result["archive"],
          "archive_hex": result["archive_hex"], "member_order": result["member_order"],
          "minimum_caller_binding_present": result["minimum_caller_binding_present"]}, sort_keys=True))

if __name__ == "__main__":
    main()
