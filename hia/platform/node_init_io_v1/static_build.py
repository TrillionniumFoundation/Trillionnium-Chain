"""Build only the pinned Node initialization I/O archive; never execute a Node.

Emission and caller capture are not functional qualification. The consumer build
must validate this manifest and its required caller set before linking.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import struct
import subprocess
import sys

SCHEMA = "trnm.node-init-io.static-publication.v1"
PLATFORM = "x86_64-unknown-linux-gnu"
ROOT = Path(__file__).absolute().parents[3]
SOURCES = (
    "hia/platform/node_init_io_v1/step.hepta",
    "hia/platform/node_init_io_v1/borrowed_linux_x64.S",
    "hia/platform/node_init_io_v1/node_init_io.h",
    "hia/platform/node_init_io_v1/CONTRACT.md",
    "hia/platform/node_init_io_v1/static_build.py",
    "hia/platform/sqlite_node_init_marker_encode/encode.hepta",
)
EXECUTABLE_PINS = {
    SOURCES[0]: (10857, "b46dd51282dc2074309e23cde41fce1d3e795b07870a8a26f106097f62b5b349"),
    SOURCES[1]: (2397, "e7e9090f44d5d192f98b8801601f499c77b94d743fc17b5462b15811bf9307ad"),
    SOURCES[5]: (6971, "e7117be0e175f1de4bb3b6a57b42adf31bf8e32e0e3a8b5cb9ed4970446ee00d"),
}
OBJECT_PINS = {
    "node_init_io_step.original.o": (13464, "81084c39ae0e00613df6551bf8e735744400944db49bee99e9a8de03b351a25c"),
    "node_init_marker_encode.original.o": (6208, "8f55c19e8264c08da2b059756266c436537757a582c999825fc3ad083f9c871f"),
    "node_init_io_step.o": (13488, "0167a1e922dbe1c4b5df6af51e55e4fad86925d1b6e7a90d780350f3c68d3730"),
    "node_init_marker_encode.o": (6240, "9ff65d0e250710e9d7043dd640a3ac608ab62abdae27fa9e5e898df09d7a854f"),
    "node_init_io_transport.o": (1296, "80546e42e700425c608340bf8e0f6e6730c23e9402dc8f9fbd07c23c58ad582d"),
}
MEMBERS = ("node_init_io_step.o", "node_init_marker_encode.o", "node_init_io_transport.o")
PUBLIC_SYMBOLS = (
    "trnm_node_init_write_sync_hia_v1",
    "trnm_node_init_read_prefix_hia_v1",
    "trnm_node_init_sync_hia_v1",
    "trnm_node_init_marker_encode_hia_v1",
)
STEP_SYMBOL = "trnm_node_init_io_step_hia_v1"
REQUIRED_CALLERS = (
    "trillionnium/crates/trnm-pon-node/src/store.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/node_init_io.rs",
)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def checked_path(path, directory=False):
    path = Path(path).absolute()
    if ".." in path.parts or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("noncanonical or linked source path")
    if not (path.is_dir() if directory else path.is_file()):
        raise ValueError("missing source path: " + str(path))
    return path

def capture(root, names):
    result = {}
    for name in names:
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts or relative.as_posix() != name:
            raise ValueError("noncanonical source relative path")
        raw = checked_path(root / relative).read_bytes()
        result[name] = identity(raw)
    return result

def pin(raw, expected, description):
    if identity(raw) != {"bytes": expected[0], "sha256": expected[1]}:
        raise ValueError("reviewed identity differs: " + description)

def save(path, value):
    with path.open("x") as output:
        json.dump(value, output, indent=2, sort_keys=True)
        output.write("\n")

def command(output, name, argv, cwd):
    args = [str(x) for x in argv]
    observed = subprocess.run(args, cwd=cwd, capture_output=True, timeout=90)
    (output / (name + ".stdout")).write_bytes(observed.stdout)
    (output / (name + ".stderr")).write_bytes(observed.stderr)
    save(output / (name + ".json"), {
        "argv": args, "returncode": observed.returncode,
        "stdout": identity(observed.stdout), "stderr": identity(observed.stderr),
    })
    if observed.returncode or observed.stderr:
        raise ValueError("command failed: " + name)
    return observed.stdout

def section_inventory(raw):
    if raw[:6] != b"\x7fELF\x02\x01" or struct.unpack_from("<H", raw, 18)[0] != 62:
        raise ValueError("requires ELF64 little-endian x86-64")
    start = struct.unpack_from("<Q", raw, 40)[0]
    width, count, strings = struct.unpack_from("<HHH", raw, 58)
    rows = [struct.unpack_from("<IIQQQQIIQQ", raw, start + index * width) for index in range(count)]
    names = rows[strings][4]
    result = {}
    for row in rows:
        name_at = names + row[0]
        name = raw[name_at:raw.index(b"\0", name_at)].decode("ascii")
        body = raw[row[4]:row[4] + row[5]]
        result[name] = (row, body)
    return result

def build(source_root, tooling_root, output, compiler, compiler_sha256, caller_root, caller_sources):
    if sys.platform != "linux" or platform.machine() != "x86_64" or struct.calcsize("P") != 8:
        raise ValueError("Node init I/O native publication requires Linux x86-64")
    source_root = checked_path(source_root, directory=True)
    tooling_root = checked_path(tooling_root, directory=True)
    compiler = checked_path(compiler)
    output = Path(output).absolute()
    if output.exists() or output.is_symlink() or source_root in output.parents:
        raise ValueError("output must be new and external to sources")
    output.mkdir(mode=0o700)
    command(output, "preflight", ["bash", "scripts/project-preflight.sh", "--dev"], tooling_root)
    sources_before = capture(source_root, SOURCES)
    support_before = capture(source_root, ("hia/components.json", "hia/toolchain.lock.json"))
    tooling_before = capture(tooling_root, ("hia/tools/toolchain.py",))
    compiler_before = identity(compiler.read_bytes())
    if compiler_before["sha256"] != compiler_sha256:
        raise ValueError("compiler pin differs")
    caller_root = checked_path(caller_root, directory=True) if caller_root else source_root
    caller_names = tuple(sorted(set(caller_sources)))
    callers_before = capture(caller_root, caller_names)
    for name, expected in EXECUTABLE_PINS.items():
        pin((source_root / name).read_bytes(), expected, name)
    sys.path.insert(0, str(tooling_root))
    from hia.tools import toolchain
    toolchain.HIA_ROOT = source_root / "hia"
    toolchain.LOCK = source_root / "hia/toolchain.lock.json"
    records = {}
    for stem, name, symbol in (
        ("node_init_io_step", SOURCES[0], STEP_SYMBOL),
        ("node_init_marker_encode", SOURCES[5], PUBLIC_SYMBOLS[3]),
    ):
        original = output / (stem + ".original.o")
        receipt, _ = toolchain.build_native(
            source_root / name, original, byte_exports=("f0",), kind="object",
            backend="selfhost", compiler=compiler, compiler_sha256=compiler_sha256,
        )
        pin(original.read_bytes(), OBJECT_PINS[original.name], original.name)
        save(output / (stem + ".receipt.json"), receipt)
        renamed = output / (stem + ".o")
        command(output, stem + "-rename", ["objcopy", "--redefine-sym", "f0=" + symbol, original, renamed], tooling_root)
        pin(renamed.read_bytes(), OBJECT_PINS[renamed.name], renamed.name)
        records[stem] = {"original": identity(original.read_bytes()), "renamed": identity(renamed.read_bytes()),
                         "export": symbol, "receipt": receipt}
    transport = output / MEMBERS[2]
    command(output, "assemble-transport", ["as", "--64", "-o", transport, source_root / SOURCES[1]], tooling_root)
    pin(transport.read_bytes(), OBJECT_PINS[transport.name], transport.name)
    unknown = command(output, "transport-undefined", ["nm", "--undefined-only", transport], tooling_root).decode().split()
    if unknown != ["U", STEP_SYMBOL]:
        raise ValueError("transport undefined-symbol closure differs")
    sections = section_inventory(transport.read_bytes())
    relocation = sections[".rela.text"][1]
    if len(relocation) != 24:
        raise ValueError("transport must have exactly one relocation")
    offset, info, addend = struct.unpack("<QQq", relocation)
    if offset != 0x7a or info & 0xffffffff != 4 or addend != -4:
        raise ValueError("transport relocation shape differs")
    members = {}
    for name in MEMBERS:
        raw = (output / name).read_bytes()
        sections = section_inventory(raw)
        relocs = {key: identity(value[1]) for key, value in sections.items() if value[0][1] in (4, 9) and value[0][5]}
        if name != MEMBERS[2] and relocs:
            raise ValueError("pure HIA object unexpectedly imports a relocation")
        symbols = command(output, name + "-symbols", ["nm", "--extern-only", "--defined-only", output / name], tooling_root)
        members[name] = {"object": identity(raw), "text": identity(sections[".text"][1]),
                         "defined_symbols": [line.split()[-1] for line in symbols.decode().splitlines()],
                         "relocation_sections": relocs}
    defined = {symbol for row in members.values() for symbol in row["defined_symbols"]}
    if defined != set(PUBLIC_SYMBOLS) | {STEP_SYMBOL}:
        raise ValueError("static native symbol inventory differs")
    archive = output / "libtrnm_node_init_io_hia.a"
    command(output, "archive", ["ar", "crsD", archive, *[output / name for name in MEMBERS]], tooling_root)
    listing = command(output, "archive-members", ["ar", "t", archive], tooling_root).decode().splitlines()
    if tuple(listing) != MEMBERS:
        raise ValueError("archive member order differs")
    for name in MEMBERS:
        found = command(output, name + "-archive-readback", ["ar", "p", archive, name], tooling_root)
        if found != (output / name).read_bytes():
            raise ValueError("archive member bytes differ")
    raw = archive.read_bytes()
    encoded = (raw.hex() + "\n").encode("ascii")
    (output / "node_init_io_selfhost.hex").write_bytes(encoded)
    if sources_before != capture(source_root, SOURCES) or support_before != capture(source_root, support_before):
        raise ValueError("native source interval changed")
    if tooling_before != capture(tooling_root, tooling_before) or compiler_before != identity(compiler.read_bytes()):
        raise ValueError("tool interval changed")
    if callers_before != capture(caller_root, caller_names):
        raise ValueError("caller source interval changed")
    manifest = {
        "schema": SCHEMA, "status": "EMITTED_NOT_EXECUTED", "profile": "selfhost", "target": PLATFORM,
        "source_files": sources_before, "support_files": support_before, "tooling_files": tooling_before,
        "compiler": compiler_before, "archive": identity(raw), "archive_hex": identity(encoded),
        "archive_members": members, "member_order": list(MEMBERS),
        "public_symbols": list(PUBLIC_SYMBOLS), "private_step_symbol": STEP_SYMBOL,
        "transport_call": {"offset": offset, "relocation": "R_X86_64_PLT32", "addend": addend, "target": STEP_SYMBOL},
        "build_records": records, "caller_sources": callers_before,
        "minimum_caller_binding_present": set(REQUIRED_CALLERS) <= set(caller_names),
        "source_interval_unchanged": True, "native_io_executed_by_this_build": False,
        "whole_node_qualified": False, "production_activation": False,
    }
    save(output / "node_init_io_selfhost.manifest.json", manifest)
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
        parser.error("explicit pinned HIA compiler path and SHA256 are required")
    result = build(args.source_root, args.tooling_root, args.output_dir,
                   args.compiler, args.compiler_sha256, args.caller_root, args.caller_source)
    print(json.dumps({"status": result["status"], "archive": result["archive"],
                      "archive_hex": result["archive_hex"], "member_order": result["member_order"],
                      "minimum_caller_binding_present": result["minimum_caller_binding_present"]}))

if __name__ == "__main__":
    main()
