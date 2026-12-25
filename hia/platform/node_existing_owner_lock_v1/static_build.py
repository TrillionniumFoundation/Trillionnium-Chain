"""Emit and inspect the source-bound existing-owner-lock static archive.

The predecessor Node initialization archives are not rebuilt or replaced here.
Existing-only open/flock decisions remain in HIA; this build tool emits only.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).absolute().parents[3]
PREFIX = "hia/platform/node_existing_owner_lock_v1/"
UTILS = "hia/platform/node_init_io_v1/static_build.py"
UTILS_PIN = (12457, "aa20692246eb5b688b1b0edfd81cfd4759c23b4548a36d5f0dfe2497991554d7")
COMPILER_SHA = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
STEP_SYMBOL = "trnm_node_existing_owner_lock_step_hia_v1"
PUBLIC_SYMBOL = "trnm_node_existing_owner_lock_hia_v1"
MEMBERS = ("node_existing_owner_lock_step.o", "node_existing_owner_lock_transport.o")
SOURCES = tuple(PREFIX + name for name in (
    "step.hepta", "linux_x64.S", "CONTRACT.md", "static_build.py",
)) + (UTILS,
       "hia/tests/rust_node_existing_owner_lock_step.rs",
       "hia/tests/rust_node_existing_owner_lock_filesystem.rs",
       "hia/tests/rust_node_existing_owner_lock_mock.rs",
       "hia/tests/rust_node_existing_owner_lock_transport_faults.rs",
       "hia/tests/node_existing_owner_lock_layout.c")
REQUIRED_CALLERS = (
    "trillionnium/crates/trnm-pon-node/src/store.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_existing_owner_lock.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build_node_init_io.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build_node_existing_owner_lock.rs",
    "hia/platform/node_initialization_current_v1/source_census.py",
)
OBJECT_PINS = {
    "node_existing_owner_lock_step.original.o": (14392, "6d60f5ffd3837aabe34ece8a97b63eb799c13a7089d4a4555a925c72d846e7d6"),
    MEMBERS[0]: (14432, "b48850a3717bc2dc8df468b79114777c2f22fc5201f2402b621612c50e2ca57f"),
    MEMBERS[1]: (2000, "6be216501112833163657861ac59218e5658e4a3f5680aacdd06c9f317254710"),
}

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def utilities(root):
    path = Path(root).absolute() / UTILS
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("linked utility path")
    raw = path.read_bytes()
    if identity(raw) != {"bytes": UTILS_PIN[0], "sha256": UTILS_PIN[1]}:
        raise ValueError("original static build utility identity differs")
    spec = importlib.util.spec_from_file_location("_node_existing_owner_lock_build_utils", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if path.read_bytes() != raw:
        raise ValueError("utility changed during import")
    return module

def build(root, output, compiler, caller_sources=()):
    root = Path(root).absolute()
    base = utilities(root)
    root = base.checked_path(root, directory=True)
    compiler = base.checked_path(compiler)
    output = Path(output).absolute()
    if output.exists() or output.is_symlink() or root in output.parents:
        raise ValueError("output must be a fresh external directory")
    if not set(REQUIRED_CALLERS) <= set(caller_sources):
        raise ValueError("existing owner lock requires the complete caller/build source set")
    output.mkdir(mode=0o700)
    source_names = tuple(sorted(set(SOURCES) | {"hia/components.json", "hia/toolchain.lock.json",
                                              "hia/tools/toolchain.py"} | set(caller_sources)))
    sources = base.capture(root, source_names)
    if identity(Path(__file__).read_bytes()) != sources[PREFIX + "static_build.py"]:
        raise ValueError("executed builder differs from captured builder")
    compiler_identity = identity(compiler.read_bytes())
    if compiler_identity["sha256"] != COMPILER_SHA:
        raise ValueError("pinned native compiler differs")
    sys.path.insert(0, str(root))
    from hia.tools import toolchain
    toolchain.HIA_ROOT = root / "hia"
    toolchain.LOCK = root / "hia/toolchain.lock.json"
    original = output / "node_existing_owner_lock_step.original.o"
    receipt, _ = toolchain.build_native(
        root / SOURCES[0], original, byte_exports=("f0",), kind="object",
        backend="selfhost", compiler=compiler, compiler_sha256=COMPILER_SHA,
    )
    base.pin(original.read_bytes(), OBJECT_PINS[original.name], original.name)
    base.save(output / "node_existing_owner_lock_step.receipt.json", receipt)
    step = output / MEMBERS[0]
    base.command(output, "rename-step",
                 ["objcopy", "--redefine-sym", "f0="+STEP_SYMBOL, original, step], root)
    transport = output / MEMBERS[1]
    base.command(output, "assemble-transport",
                 ["as", "--64", "-o", transport, root / SOURCES[1]], root)
    base.pin(step.read_bytes(), OBJECT_PINS[step.name], step.name)
    base.pin(transport.read_bytes(), OBJECT_PINS[transport.name], transport.name)
    if base.command(output, "step-undefined", ["nm", "--undefined-only", step], root):
        raise ValueError("pure existing owner lock step imports an unexpected symbol")
    undefined = base.command(output, "transport-undefined",
                             ["nm", "--undefined-only", transport], root).decode().split()
    if undefined != ["U", STEP_SYMBOL]:
        raise ValueError("transport imports differ")
    relocation = base.section_inventory(transport.read_bytes())[".rela.text"][1]
    if len(relocation) != 24:
        raise ValueError("transport must have exactly one relocation")
    offset, info, addend = struct.unpack("<QQq", relocation)
    if offset != 131 or info & 0xffffffff != 4 or addend != -4:
        raise ValueError("transport call relocation differs")
    members = {}
    for name in MEMBERS:
        raw = (output / name).read_bytes()
        sections = base.section_inventory(raw)
        relocs = {key: identity(value[1]) for key, value in sections.items()
                  if value[0][1] in (4, 9) and value[0][5]}
        if name == MEMBERS[0] and relocs:
            raise ValueError("pure HIA object contains an external relocation")
        symbols = base.command(output, name+"-symbols",
                               ["nm", "--extern-only", "--defined-only", output / name], root)
        members[name] = {
            "object": identity(raw), "text": identity(sections[".text"][1]),
            "defined_symbols": [line.split()[-1] for line in symbols.decode().splitlines()],
            "relocation_sections": relocs,
        }
    defined = [s for row in members.values() for s in row["defined_symbols"]]
    if sorted(defined) != sorted((STEP_SYMBOL, PUBLIC_SYMBOL)):
        raise ValueError("archive symbol closure differs")
    archive = output / "libtrnm_node_existing_owner_lock_hia.a"
    base.command(output, "archive", ["ar", "crsD", archive, *[output / n for n in MEMBERS]], root)
    listing = base.command(output, "archive-members", ["ar", "t", archive], root).decode().splitlines()
    if tuple(listing) != MEMBERS:
        raise ValueError("archive member order differs")
    for name in MEMBERS:
        if base.command(output, name+"-readback", ["ar", "p", archive, name], root) != (output/name).read_bytes():
            raise ValueError("archive member readback differs")
    raw = archive.read_bytes()
    encoded = (raw.hex()+"\n").encode("ascii")
    (output / "node_existing_owner_lock_selfhost.hex").write_bytes(encoded)
    if sources != base.capture(root, source_names) or compiler_identity != identity(compiler.read_bytes()):
        raise ValueError("source or compiler changed during emission")
    manifest = {
        "schema": "trnm.node-existing-owner-lock.static-publication.v1",
        "status": "EMITTED_NOT_EXECUTED",
        "target": "x86_64-linux-gnu", "profile": "selfhost",
        "compiler": compiler_identity, "sources": sources,
        "archive": identity(raw), "archive_hex": identity(encoded),
        "member_order": list(MEMBERS), "archive_members": members,
        "public_symbol": PUBLIC_SYMBOL, "private_step_symbol": STEP_SYMBOL,
        "transport_call": {"offset":131, "relocation":"R_X86_64_PLT32", "addend":-4, "target":STEP_SYMBOL},
        "step_receipt": receipt, "original_step": identity(original.read_bytes()),
        "minimum_caller_binding_present": set(REQUIRED_CALLERS) <= set(caller_sources),
        "source_interval_unchanged": True, "native_io_executed_by_this_build": False,
        "whole_node_qualified": False, "production_activation": False,
    }
    base.save(output / "node_existing_owner_lock_selfhost.manifest.json", manifest)
    write_binding(output, manifest)
    return manifest

def write_binding(output, manifest):
    """Emit the Rust constants consumed by the retained source-checking build shim."""
    manifest_raw = (output / "node_existing_owner_lock_selfhost.manifest.json").read_bytes()
    manifest_identity = identity(manifest_raw)
    values = {
        "COMPILER_SHA256": manifest["compiler"]["sha256"],
        "MANIFEST_BYTES": manifest_identity["bytes"],
        "MANIFEST_SHA256": manifest_identity["sha256"],
        "ARCHIVE_BYTES": manifest["archive"]["bytes"],
        "ARCHIVE_SHA256": manifest["archive"]["sha256"],
        "ARCHIVE_HEX_BYTES": manifest["archive_hex"]["bytes"],
        "ARCHIVE_HEX_SHA256": manifest["archive_hex"]["sha256"],
    }
    lines = ["// Generated from the actual existing owner lock static build.\n"]
    for name, value in values.items():
        typ = "usize" if isinstance(value, int) else "&str"
        literal = str(value) if isinstance(value, int) else json.dumps(value)
        line = "pub const %s: %s = %s;" % (name, typ, literal)
        if len(line) > 100:
            line = "pub const %s: %s =\n    %s;" % (name, typ, literal)
        lines.append(line + "\n")
    lines.append("pub const SOURCES: &[(&str, usize, &str)] = &[\n")
    for name, pin in sorted(manifest["sources"].items()):
        lines.append("    (\n        %s,\n        %d,\n        %s,\n    ),\n" %
                     (json.dumps(name), pin["bytes"], json.dumps(pin["sha256"])))
    lines.append("];\n")
    with (output / "node_existing_owner_lock_binding.rs").open("x") as stream:
        stream.write("".join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=ROOT)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--compiler", default=os.environ.get("HIA_NATIVE_COMPILER"), required=False)
    parser.add_argument("--caller-source", action="append", default=[])
    args = parser.parse_args()
    if not args.compiler:
        parser.error("explicit pinned native compiler required")
    result = build(args.source_root, args.output_dir, args.compiler, args.caller_source)
    print(json.dumps({k: result[k] for k in
                      ("status","archive","member_order","minimum_caller_binding_present")}, sort_keys=True))
if __name__ == "__main__":
    main()
