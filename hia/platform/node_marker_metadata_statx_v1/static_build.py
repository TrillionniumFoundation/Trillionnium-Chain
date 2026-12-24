"""Emit the eleven-member ordinary Node initialization metadata archive.

Freshly emit the unchanged nine-member schema predecessor, then emit the
statx/probe/fstat HIA step and assemble its borrowed-fd transport. This static
build neither executes native entries nor establishes a published parent.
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
PREFIX = "hia/platform/node_marker_metadata_statx_v1/"
PARENT_BUILDER = "hia/platform/node_init_schema_validation_v1/static_build.py"
PARENT_BUILDER_PIN = (12266, "517dd61e20a30189b4f980b90697ed06bc597ab3e053ed38afca6477bcbe3d37")
SCHEMA = "trnm.node-init-io.complete-marker-metadata-static-publication.v7"
STEP_SYMBOL = "trnm_node_marker_metadata_statx_step_hia_v1"
PUBLIC_SYMBOL = "trnm_node_marker_metadata_statx_hia_v1"
METADATA_SOURCES = tuple(PREFIX + name for name in
    ("step.hepta", "linux_x64.S", "CONTRACT.md", "static_build.py"))
EXECUTABLE_PINS = {
    METADATA_SOURCES[0]: (15519, "980ede1b1410317fb7dfb040b5950d0b55db29cb42447786a8eff1c06a9a9efb"),
    METADATA_SOURCES[1]: (2931, "e8642b275e06ab55bb91276e94cc47a25021b47e651c73eaff6ea89dc162cca6"),
}
METADATA_MEMBERS = ("node_marker_metadata_statx_step.o", "node_marker_metadata_statx_transport.o")
OBJECT_PINS = {
    "node_marker_metadata_statx_step.original.o": (15784, "30b5c7651e0468622d8cd4915c6f72212743ddeb59d2ea8174a7ae8fb763864c"),
    METADATA_MEMBERS[0]: (15824, "49d1f60a6fe57a733ed2e95dec4aaab0be61212457e1d85283c6ab34ff5965ab"),
    METADATA_MEMBERS[1]: (1384, "1c7430623c7444c16da8a73556e42c2aefbc3697dda44981b4a0dfe8c4dece09"),
}
TEXT_PINS = {
    METADATA_MEMBERS[0]: (15202, "1aacb62b743875cea19728c200b595d4ef47f69afc6219076fd5dcd3c2d0f69c"),
    METADATA_MEMBERS[1]: (488, "155683e6720962b932f12aeaa1c6cd09c65f69b239c90f7a5194f4d3af2727e0"),
}
ARCHIVE_PIN = (114398, "636a5d40b8d4b4f49770043e50e920ae4e98576a46f65256956caa0ee6e80397")
HEX_PIN = (228797, "866e917a7f7922d77d36fde067a30a73c63a4fb70f8679ff2e86c0418c921e46")
PRIOR_ARCHIVE_PIN = (96904, "05d416499f77babc1d9c8e753cdd470f3ccf15b635a1da9eb0c572fd5db605a3")
METADATA_CALL = {"offset": 87, "relocation": "R_X86_64_PLT32", "addend": -4, "target": STEP_SYMBOL}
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
    "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs",
)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def load_parent(root):
    path = Path(root).absolute() / PARENT_BUILDER
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("linked nine-member predecessor builder")
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("nine-member predecessor builder must be one regular file")
    raw = path.read_bytes()
    if identity(raw) != {"bytes": PARENT_BUILDER_PIN[0], "sha256": PARENT_BUILDER_PIN[1]}:
        raise ValueError("unchanged nine-member predecessor builder identity differs")
    spec = importlib.util.spec_from_file_location("_node_init_schema_static_predecessor", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    after = path.stat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
        after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns
    ) or path.read_bytes() != raw:
        raise ValueError("nine-member predecessor builder changed during import")
    return module

def build(source_root, tooling_root, output, compiler, compiler_sha256, caller_root, caller_sources):
    parent = load_parent(source_root)
    guard = parent.load_parent(source_root)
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
                    + path.PATH_SOURCES + guard.GUARD_SOURCES + parent.SCHEMA_SOURCES
                    + METADATA_SOURCES)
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
        raise ValueError("executing metadata builder differs from captured source")
    for name, expected in EXECUTABLE_PINS.items():
        base.pin((source_root / name).read_bytes(), expected, name)
    output.mkdir(mode=0o700)
    # The production path always freshly emits all nine predecessor objects.
    # The reference composition used to fix ARCHIVE_PIN is not a build input.
    prior = parent.build(source_root, tooling_root, output / "prior-nine", compiler,
                         compiler_sha256, caller_root, caller_names)
    prior_raw = (output / "prior-nine/libtrnm_node_init_io_hia.a").read_bytes()
    base.pin(prior_raw, PRIOR_ARCHIVE_PIN, "unchanged nine-member archive")
    prior_order = (base.MEMBERS + cleanup.CLEANUP_MEMBERS
                   + (marker.MARKER_MEMBER, path.PATH_MEMBER, guard.GUARD_MEMBER, parent.SCHEMA_MEMBER))
    if list(prior_order) != prior["member_order"]:
        raise ValueError("nine-member predecessor order differs")
    for name in prior_order:
        raw = (output / "prior-nine" / name).read_bytes()
        expected = prior["archive_members"][name]["object"]
        if identity(raw) != expected:
            raise ValueError("unchanged nine-member predecessor member differs")
        (output / name).write_bytes(raw)
    records = dict(prior["build_records"])
    for stem in records:
        for suffix in (".original.o", ".receipt.json"):
            (output / (stem + suffix)).write_bytes((output / "prior-nine" / (stem + suffix)).read_bytes())
    # The predecessor selected this same HIA source root and fixed toolchain.
    from hia.tools import toolchain
    original = output / "node_marker_metadata_statx_step.original.o"
    receipt, _ = toolchain.build_native(
        source_root / METADATA_SOURCES[0], original, byte_exports=("f0",),
        kind="object", backend="selfhost", compiler=compiler, compiler_sha256=compiler_sha256,
    )
    base.pin(original.read_bytes(), OBJECT_PINS[original.name], original.name)
    base.save(output / "node_marker_metadata_statx_step.receipt.json", receipt)
    renamed = output / METADATA_MEMBERS[0]
    base.command(output, "metadata-step-rename", ["objcopy", "--redefine-sym", "f0=" + STEP_SYMBOL,
                 original, renamed], tooling_root)
    base.pin(renamed.read_bytes(), OBJECT_PINS[renamed.name], renamed.name)
    undefined = base.command(output, "metadata-step-undefined", ["nm", "--undefined-only", renamed],
                             tooling_root)
    if undefined:
        raise ValueError("pure metadata HIA step imports an unexpected symbol")
    records["node_marker_metadata_statx_step"] = {
        "original": identity(original.read_bytes()), "renamed": identity(renamed.read_bytes()),
        "export": STEP_SYMBOL, "receipt": receipt,
    }
    transport = output / METADATA_MEMBERS[1]
    base.command(output, "metadata-assemble-transport", ["as", "--64", "-o", transport,
                 source_root / METADATA_SOURCES[1]], tooling_root)
    base.pin(transport.read_bytes(), OBJECT_PINS[transport.name], transport.name)
    undefined = base.command(output, "metadata-transport-undefined", ["nm", "--undefined-only", transport],
                             tooling_root).decode().split()
    if undefined != ["U", STEP_SYMBOL]:
        raise ValueError("metadata transport imports an unexpected symbol")
    sections = base.section_inventory(transport.read_bytes())
    relocs = [value[1] for value in sections.values() if value[0][1] in (4, 9) and value[0][5]]
    if len(relocs) != 1 or len(relocs[0]) != 24 or relocs[0] != sections[".rela.text"][1]:
        raise ValueError("metadata transport must have one complete text relocation")
    offset, info, addend = struct.unpack("<QQq", relocs[0])
    if offset != METADATA_CALL["offset"] or info & 0xffffffff != 4 or addend != METADATA_CALL["addend"]:
        raise ValueError("metadata transport relocation differs")
    order = prior_order + METADATA_MEMBERS
    members = {}
    for name in order:
        raw = (output / name).read_bytes()
        sections = base.section_inventory(raw)
        relocs = {key: identity(value[1]) for key, value in sections.items()
                  if value[0][1] in (4, 9) and value[0][5]}
        if name not in (base.MEMBERS[2], cleanup.CLEANUP_MEMBERS[1], METADATA_MEMBERS[1]) and relocs:
            raise ValueError("pure HIA object unexpectedly imports a relocation")
        if name in TEXT_PINS:
            base.pin(sections[".text"][1], TEXT_PINS[name], "complete metadata text: " + name)
        defined = base.command(output, name + "-symbols",
                    ["nm", "--extern-only", "--defined-only", output / name], tooling_root)
        members[name] = {"object": identity(raw), "text": identity(sections[".text"][1]),
                         "defined_symbols": [line.split()[-1] for line in defined.decode().splitlines()],
                         "relocation_sections": relocs}
    if {name: members[name] for name in prior_order} != prior["archive_members"]:
        raise ValueError("nine-member predecessor changed during metadata composition")
    public = tuple(prior["public_symbols"]) + (PUBLIC_SYMBOL,)
    private = tuple(prior["private_step_symbols"]) + (STEP_SYMBOL,)
    defined = [symbol for row in members.values() for symbol in row["defined_symbols"]]
    if len(defined) != len(set(defined)) or set(defined) != set(public + private):
        raise ValueError("complete eleven-member symbol inventory differs")
    archive = output / "libtrnm_node_init_io_hia.a"
    base.command(output, "archive", ["ar", "crsD", archive, *[output / name for name in order]], tooling_root)
    listing = base.command(output, "archive-members", ["ar", "t", archive], tooling_root).decode().splitlines()
    if tuple(listing) != order:
        raise ValueError("eleven-member archive order differs")
    for name in order:
        readback = base.command(output, name + "-archive-readback", ["ar", "p", archive, name], tooling_root)
        if readback != (output / name).read_bytes():
            raise ValueError("eleven-member archive readback differs")
    raw = archive.read_bytes()
    encoded = (raw.hex() + "\n").encode("ascii")
    base.pin(raw, ARCHIVE_PIN, "complete eleven-member archive")
    base.pin(encoded, HEX_PIN, "canonical eleven-member archive encoding")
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
        "transport_calls": {**prior["transport_calls"], METADATA_MEMBERS[1]: METADATA_CALL},
        "build_records": records, "caller_sources": callers_before,
        "minimum_caller_binding_present": set(REQUIRED_CALLERS) <= set(caller_names),
        "source_interval_unchanged": True, "native_io_executed_by_this_build": False,
        "whole_node_qualified": False, "production_activation": False,
        "actual_published_parent": None,
        "prior_nine_manifest": prior, "prior_nine_archive_unchanged": True,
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
