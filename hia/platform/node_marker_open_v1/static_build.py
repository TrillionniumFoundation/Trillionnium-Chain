"""Emit the thirteen-member ordinary Node initialization marker-open archive.

Freshly emit the unchanged eleven-member metadata predecessor, then emit the
marker-open HIA step and assemble its unique-fd transport. This static build
neither executes native entries nor establishes a published parent.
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
PREFIX = "hia/platform/node_marker_open_v1/"
PARENT_BUILDER = "hia/platform/node_marker_metadata_statx_v1/static_build.py"
PARENT_BUILDER_PIN = (15126, "cc7f9a54c881ebc960e7505eff4d85527a872af6af54d7e5d1190f50f7c0cb7e")
SCHEMA = "trnm.node-init-io.complete-marker-open-static-publication.v8"
STEP_SYMBOL = "trnm_node_marker_open_step_hia_v1"
PUBLIC_SYMBOL = "trnm_node_marker_open_hia_v1"
OPEN_SOURCES = tuple(PREFIX + name for name in
    ("step.hepta", "linux_x64.S", "CONTRACT.md", "static_build.py"))
EXECUTABLE_PINS = {
    OPEN_SOURCES[0]: (10771, "67196ef47abbe9ac6b3934bd44ae82a37d99a957c4a480cc91f4eb0a52741352"),
    OPEN_SOURCES[1]: (3712, "cd67c3b6c5155087093f5ae689aba09b23455d813955e5e6ddc48c39837ad1bf"),
}
OPEN_MEMBERS = ("node_marker_open_step.o", "node_marker_open_transport.o")
OBJECT_PINS = {
    "node_marker_open_step.original.o": (10880, "3e2e7dda3f11439783f720edd46f60d35722b50c99d9c82402013b2eeb68dc9e"),
    OPEN_MEMBERS[0]: (10912, "c59554e0b23633b2b319796d9aa225cdf9db20e6e5fe989745553a54fafd0b0d"),
    OPEN_MEMBERS[1]: (1440, "9841a69795c7750a8b4a369b865dcd600c934b96181f2b1f55c9c02e11dd01a0"),
}
TEXT_PINS = {
    OPEN_MEMBERS[0]: (10302, "d3b46c6ad6b8fc0ee57bd8c540c9c96327c70a2291276e449738382133e5eed3"),
    OPEN_MEMBERS[1]: (568, "da57f78f6275030236fbad29bf2cdf5751ce44886dbef745ac20526e79e2dbff"),
}
ARCHIVE_PIN = (126996, "349079be1375b10798d964ee61f928233fee7fe8943b2d6b0e92a60d29a460fe")
HEX_PIN = (253993, "f23a6b5fa9d3d7474de6fe6f8b83e8a4b2b59fb2904f6b3fd59d66d7c9aaadb9")
PRIOR_ARCHIVE_PIN = (114398, "636a5d40b8d4b4f49770043e50e920ae4e98576a46f65256956caa0ee6e80397")
OPEN_CALL = {"offset": 122, "relocation": "R_X86_64_PLT32", "addend": -4, "target": STEP_SYMBOL}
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
    "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs",
)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def load_parent(root):
    path = Path(root).absolute() / PARENT_BUILDER
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("linked eleven-member predecessor builder")
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("eleven-member predecessor builder must be one regular file")
    raw = path.read_bytes()
    if identity(raw) != {"bytes": PARENT_BUILDER_PIN[0], "sha256": PARENT_BUILDER_PIN[1]}:
        raise ValueError("unchanged eleven-member predecessor builder identity differs")
    spec = importlib.util.spec_from_file_location("_node_marker_metadata_static_predecessor", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    after = path.stat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
        after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns
    ) or path.read_bytes() != raw:
        raise ValueError("eleven-member predecessor builder changed during import")
    return module

def build(source_root, tooling_root, output, compiler, compiler_sha256, caller_root, caller_sources):
    parent = load_parent(source_root)
    schema = parent.load_parent(source_root)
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
                    + parent.METADATA_SOURCES + OPEN_SOURCES)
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
        raise ValueError("executing marker-open builder differs from captured source")
    for name, expected in EXECUTABLE_PINS.items():
        base.pin((source_root / name).read_bytes(), expected, name)
    output.mkdir(mode=0o700)
    # The production path always freshly emits all eleven predecessor objects.
    # The reference composition used to fix ARCHIVE_PIN is not a build input.
    prior = parent.build(source_root, tooling_root, output / "prior-eleven", compiler,
                         compiler_sha256, caller_root, caller_names)
    prior_raw = (output / "prior-eleven/libtrnm_node_init_io_hia.a").read_bytes()
    base.pin(prior_raw, PRIOR_ARCHIVE_PIN, "unchanged eleven-member archive")
    prior_order = (base.MEMBERS + cleanup.CLEANUP_MEMBERS
                   + (marker.MARKER_MEMBER, path.PATH_MEMBER, guard.GUARD_MEMBER, schema.SCHEMA_MEMBER)
                   + parent.METADATA_MEMBERS)
    if list(prior_order) != prior["member_order"]:
        raise ValueError("eleven-member predecessor order differs")
    for name in prior_order:
        raw = (output / "prior-eleven" / name).read_bytes()
        expected = prior["archive_members"][name]["object"]
        if identity(raw) != expected:
            raise ValueError("unchanged eleven-member predecessor member differs")
        (output / name).write_bytes(raw)
    records = dict(prior["build_records"])
    for stem in records:
        for suffix in (".original.o", ".receipt.json"):
            (output / (stem + suffix)).write_bytes((output / "prior-eleven" / (stem + suffix)).read_bytes())
    # The predecessor selected this same HIA source root and fixed toolchain.
    from hia.tools import toolchain
    original = output / "node_marker_open_step.original.o"
    receipt, _ = toolchain.build_native(
        source_root / OPEN_SOURCES[0], original, byte_exports=("f0",),
        kind="object", backend="selfhost", compiler=compiler, compiler_sha256=compiler_sha256,
    )
    base.pin(original.read_bytes(), OBJECT_PINS[original.name], original.name)
    base.save(output / "node_marker_open_step.receipt.json", receipt)
    renamed = output / OPEN_MEMBERS[0]
    base.command(output, "marker-open-step-rename", ["objcopy", "--redefine-sym", "f0=" + STEP_SYMBOL,
                 original, renamed], tooling_root)
    base.pin(renamed.read_bytes(), OBJECT_PINS[renamed.name], renamed.name)
    undefined = base.command(output, "marker-open-step-undefined", ["nm", "--undefined-only", renamed],
                             tooling_root)
    if undefined:
        raise ValueError("pure marker-open HIA step imports an unexpected symbol")
    records["node_marker_open_step"] = {
        "original": identity(original.read_bytes()), "renamed": identity(renamed.read_bytes()),
        "export": STEP_SYMBOL, "receipt": receipt,
    }
    transport = output / OPEN_MEMBERS[1]
    base.command(output, "marker-open-assemble-transport", ["as", "--64", "-o", transport,
                 source_root / OPEN_SOURCES[1]], tooling_root)
    base.pin(transport.read_bytes(), OBJECT_PINS[transport.name], transport.name)
    undefined = base.command(output, "marker-open-transport-undefined", ["nm", "--undefined-only", transport],
                             tooling_root).decode().split()
    if undefined != ["U", STEP_SYMBOL]:
        raise ValueError("marker-open transport imports an unexpected symbol")
    sections = base.section_inventory(transport.read_bytes())
    relocs = [value[1] for value in sections.values() if value[0][1] in (4, 9) and value[0][5]]
    if len(relocs) != 1 or len(relocs[0]) != 24 or relocs[0] != sections[".rela.text"][1]:
        raise ValueError("marker-open transport must have one complete text relocation")
    offset, info, addend = struct.unpack("<QQq", relocs[0])
    if offset != OPEN_CALL["offset"] or info & 0xffffffff != 4 or addend != OPEN_CALL["addend"]:
        raise ValueError("marker-open transport relocation differs")
    order = prior_order + OPEN_MEMBERS
    members = {}
    for name in order:
        raw = (output / name).read_bytes()
        sections = base.section_inventory(raw)
        relocs = {key: identity(value[1]) for key, value in sections.items()
                  if value[0][1] in (4, 9) and value[0][5]}
        if name not in (base.MEMBERS[2], cleanup.CLEANUP_MEMBERS[1], parent.METADATA_MEMBERS[1], OPEN_MEMBERS[1]) and relocs:
            raise ValueError("pure HIA object unexpectedly imports a relocation")
        if name in TEXT_PINS:
            base.pin(sections[".text"][1], TEXT_PINS[name], "complete marker-open text: " + name)
        defined = base.command(output, name + "-symbols",
                    ["nm", "--extern-only", "--defined-only", output / name], tooling_root)
        members[name] = {"object": identity(raw), "text": identity(sections[".text"][1]),
                         "defined_symbols": [line.split()[-1] for line in defined.decode().splitlines()],
                         "relocation_sections": relocs}
    if {name: members[name] for name in prior_order} != prior["archive_members"]:
        raise ValueError("eleven-member predecessor changed during marker-open composition")
    public = tuple(prior["public_symbols"]) + (PUBLIC_SYMBOL,)
    private = tuple(prior["private_step_symbols"]) + (STEP_SYMBOL,)
    defined = [symbol for row in members.values() for symbol in row["defined_symbols"]]
    if len(defined) != len(set(defined)) or set(defined) != set(public + private):
        raise ValueError("complete thirteen-member symbol inventory differs")
    archive = output / "libtrnm_node_init_io_hia.a"
    base.command(output, "archive", ["ar", "crsD", archive, *[output / name for name in order]], tooling_root)
    listing = base.command(output, "archive-members", ["ar", "t", archive], tooling_root).decode().splitlines()
    if tuple(listing) != order:
        raise ValueError("thirteen-member archive order differs")
    for name in order:
        readback = base.command(output, name + "-archive-readback", ["ar", "p", archive, name], tooling_root)
        if readback != (output / name).read_bytes():
            raise ValueError("thirteen-member archive readback differs")
    raw = archive.read_bytes()
    encoded = (raw.hex() + "\n").encode("ascii")
    base.pin(raw, ARCHIVE_PIN, "complete thirteen-member archive")
    base.pin(encoded, HEX_PIN, "canonical thirteen-member archive encoding")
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
        "transport_calls": {**prior["transport_calls"], OPEN_MEMBERS[1]: OPEN_CALL},
        "build_records": records, "caller_sources": callers_before,
        "minimum_caller_binding_present": set(REQUIRED_CALLERS) <= set(caller_names),
        "source_interval_unchanged": True, "native_io_executed_by_this_build": False,
        "whole_node_qualified": False, "production_activation": False,
        "actual_published_parent": None,
        "prior_eleven_manifest": prior, "prior_eleven_archive_unchanged": True,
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
