"""Emit the optional Node initialization archive with complete HIA cleanup.

The unchanged three-member predecessor is freshly emitted and checked first.
Two reviewed cleanup members are then appended. No Node or I/O code is executed.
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
import sys

ROOT = Path(__file__).absolute().parents[3]
PREFIX = "hia/platform/node_init_cleanup_v1/"
PARENT_BUILDER = "hia/platform/node_init_io_v1/static_build.py"
PARENT_BUILDER_PIN = (12457, "aa20692246eb5b688b1b0edfd81cfd4759c23b4548a36d5f0dfe2497991554d7")
SCHEMA = "trnm.node-init-io.complete-cleanup-static-publication.v2"
STEP_SYMBOL = "trnm_node_init_cleanup_step_hia_v1"
PUBLIC_SYMBOL = "trnm_node_init_cleanup_hia_v1"
CLEANUP_SOURCES = tuple(PREFIX + name for name in
    ("step.hepta", "linux_x64.S", "node_init_cleanup.h", "CONTRACT.md", "static_build.py"))
EXECUTABLE_PINS = {
    CLEANUP_SOURCES[0]: (29273, "7e175c2b0aac449fe7a7ddd83f97bf60c4639b3be96ca2ac04e5757c1538990b"),
    CLEANUP_SOURCES[1]: (1968, "605cf12da5bd7d5208c20dbd219ef6f4cbf6c4b3b5d386bffa1887531508f07e"),
}
OBJECT_PINS = {
    "node_init_cleanup_step.original.o": (24432, "e8d9670fff1005a8ab732649a2713e8d03c4a19392a62ed6164beed5b9e2c54d"),
    "node_init_cleanup_step.o": (24464, "ca3010a3056756c16c761631719aff82b157681f474ca28b71402f7b9053dd5e"),
    "node_init_cleanup_transport.o": (1120, "01eb3f7c9a32d199d18d867cf80bc0953eb532ef480bc9f88dcbf50f1f7a8988"),
}
ARCHIVE_PIN = (47426, "ef3f0b0168dd3ec047c1a57d0f7acb2eb01bd9e454c6a173f230f0591cecd0f4")
HEX_PIN = (94853, "2c25852b9f2c6115f80a984b3e646a0b77c9766e59584fa87fee78aedb6d6237")
PRIOR_ARCHIVE_PIN = (21590, "071c52bf31dd65dbbb4bdc579f077e449e3d93718fd435fa4a35a98c536920c6")
CLEANUP_MEMBERS = ("node_init_cleanup_step.o", "node_init_cleanup_transport.o")
CLEANUP_CALL = {"offset": 81, "relocation": "R_X86_64_PLT32", "addend": -4, "target": STEP_SYMBOL}
REQUIRED_CALLERS = (
    "trillionnium/crates/trnm-pon-node/src/store.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_io.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_cleanup.rs",
)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def load_parent(root):
    path = Path(root).absolute() / PARENT_BUILDER
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("linked predecessor builder path")
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("predecessor builder must be one regular file")
    raw = path.read_bytes()
    if identity(raw) != {"bytes": PARENT_BUILDER_PIN[0], "sha256": PARENT_BUILDER_PIN[1]}:
        raise ValueError("unchanged predecessor builder identity differs")
    spec = importlib.util.spec_from_file_location("_node_init_io_static_predecessor", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    after = path.stat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
        after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns
    ) or path.read_bytes() != raw:
        raise ValueError("predecessor builder changed during import")
    return module

def build(source_root, tooling_root, output, compiler, compiler_sha256, caller_root, caller_sources):
    base = load_parent(source_root)
    source_root = base.checked_path(source_root, directory=True)
    tooling_root = base.checked_path(tooling_root, directory=True)
    caller_root = base.checked_path(caller_root, directory=True) if caller_root else source_root
    output = Path(output).absolute()
    if output.exists() or output.is_symlink() or source_root in output.parents:
        raise ValueError("output must be new and external to sources")
    source_names = base.SOURCES + CLEANUP_SOURCES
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
        raise ValueError("executing builder differs from captured source")
    for name, expected in EXECUTABLE_PINS.items():
        base.pin((source_root / name).read_bytes(), expected, name)
    output.mkdir(mode=0o700)
    prior = base.build(source_root, tooling_root, output / "prior-three", compiler,
                       compiler_sha256, caller_root, caller_names)
    prior_raw = (output / "prior-three/libtrnm_node_init_io_hia.a").read_bytes()
    base.pin(prior_raw, PRIOR_ARCHIVE_PIN, "unchanged three-member archive")
    for name in base.MEMBERS:
        raw = (output / "prior-three" / name).read_bytes()
        base.pin(raw, base.OBJECT_PINS[name], "unchanged predecessor member")
        (output / name).write_bytes(raw)
    records = dict(prior["build_records"])
    for stem in records:
        original = stem + ".original.o"
        (output / original).write_bytes((output / "prior-three" / original).read_bytes())
        (output / (stem + ".receipt.json")).write_bytes((output / "prior-three" / (stem + ".receipt.json")).read_bytes())
    # base.build loaded the fixed toolchain driver and selected this same HIA root.
    from hia.tools import toolchain
    original = output / "node_init_cleanup_step.original.o"
    receipt, _ = toolchain.build_native(
        source_root / CLEANUP_SOURCES[0], original, byte_exports=("f0",),
        kind="object", backend="selfhost", compiler=compiler, compiler_sha256=compiler_sha256,
    )
    base.pin(original.read_bytes(), OBJECT_PINS[original.name], original.name)
    base.save(output / "node_init_cleanup_step.receipt.json", receipt)
    renamed = output / CLEANUP_MEMBERS[0]
    base.command(output, "cleanup-step-rename", ["objcopy", "--redefine-sym", "f0=" + STEP_SYMBOL,
                 original, renamed], tooling_root)
    base.pin(renamed.read_bytes(), OBJECT_PINS[renamed.name], renamed.name)
    records["node_init_cleanup_step"] = {
        "original": identity(original.read_bytes()), "renamed": identity(renamed.read_bytes()),
        "export": STEP_SYMBOL, "receipt": receipt,
    }
    transport = output / CLEANUP_MEMBERS[1]
    base.command(output, "cleanup-assemble-transport", ["as", "--64", "-o", transport,
                 source_root / CLEANUP_SOURCES[1]], tooling_root)
    base.pin(transport.read_bytes(), OBJECT_PINS[transport.name], transport.name)
    undefined = base.command(output, "cleanup-undefined", ["nm", "--undefined-only", transport],
                             tooling_root).decode().split()
    if undefined != ["U", STEP_SYMBOL]:
        raise ValueError("cleanup transport imports an unexpected symbol")
    sections = base.section_inventory(transport.read_bytes())
    relocation = sections[".rela.text"][1]
    if len(relocation) != 24:
        raise ValueError("cleanup transport must have one relocation")
    offset, info, addend = struct.unpack("<QQq", relocation)
    if offset != 81 or info & 0xffffffff != 4 or addend != -4:
        raise ValueError("cleanup transport relocation differs")
    order = base.MEMBERS + CLEANUP_MEMBERS
    members = {}
    for name in order:
        raw = (output / name).read_bytes()
        sections = base.section_inventory(raw)
        relocs = {key: identity(value[1]) for key, value in sections.items()
                  if value[0][1] in (4, 9) and value[0][5]}
        if name not in (base.MEMBERS[2], CLEANUP_MEMBERS[1]) and relocs:
            raise ValueError("pure HIA object unexpectedly imports a relocation")
        defined = base.command(output, name + "-symbols",
                    ["nm", "--extern-only", "--defined-only", output / name], tooling_root)
        members[name] = {"object": identity(raw), "text": identity(sections[".text"][1]),
                         "defined_symbols": [line.split()[-1] for line in defined.decode().splitlines()],
                         "relocation_sections": relocs}
    if {name: members[name] for name in base.MEMBERS} != prior["archive_members"]:
        raise ValueError("predecessor members changed during composition")
    public = base.PUBLIC_SYMBOLS + (PUBLIC_SYMBOL,)
    private = (base.STEP_SYMBOL, STEP_SYMBOL)
    defined = [symbol for row in members.values() for symbol in row["defined_symbols"]]
    if len(defined) != len(set(defined)) or set(defined) != set(public + private):
        raise ValueError("complete five-member symbol inventory differs")
    archive = output / "libtrnm_node_init_io_hia.a"
    base.command(output, "archive", ["ar", "crsD", archive, *[output / name for name in order]], tooling_root)
    listing = base.command(output, "archive-members", ["ar", "t", archive], tooling_root).decode().splitlines()
    if tuple(listing) != order:
        raise ValueError("five-member archive order differs")
    for name in order:
        readback = base.command(output, name + "-archive-readback", ["ar", "p", archive, name], tooling_root)
        if readback != (output / name).read_bytes():
            raise ValueError("five-member archive readback differs")
    raw = archive.read_bytes()
    encoded = (raw.hex() + "\n").encode("ascii")
    base.pin(raw, ARCHIVE_PIN, "complete five-member archive")
    base.pin(encoded, HEX_PIN, "canonical archive encoding")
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
        "transport_calls": {base.MEMBERS[2]: prior["transport_call"], CLEANUP_MEMBERS[1]: CLEANUP_CALL},
        "build_records": records, "caller_sources": callers_before,
        "minimum_caller_binding_present": set(REQUIRED_CALLERS) <= set(caller_names),
        "source_interval_unchanged": True, "native_io_executed_by_this_build": False,
        "whole_node_qualified": False, "production_activation": False,
        "prior_three_manifest": prior, "prior_three_archive_unchanged": True,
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
