"""Emit the source-bound static archive for Node path-resolution primitives.

This archive supplies readlink, raw getcwd, effective access, the suffix
decision, the canonicalize state machine and its fixed-buffer generic cwd
backend with a private directory iterator.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct
import sys

ROOT = Path(__file__).absolute().parents[3]
PREFIX = "hia/platform/node_path_primitives_v1/"
UTILS = "hia/platform/node_init_io_v1/static_build.py"
UTILS_PIN = (12457, "aa20692246eb5b688b1b0edfd81cfd4759c23b4548a36d5f0dfe2497991554d7")
COMPILER_SHA = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
GROUPS = json.loads(r'''[
  {
    "role": "readlink",
    "platform": "hia/platform/node_readlink_v1",
    "stem": "node_readlink_step",
    "transport": "node_readlink_transport",
    "step_symbol": "trnm_node_readlink_step_hia_v1",
    "public_symbol": "trnm_node_readlink_hia_v1",
    "original_pin": {
      "bytes": 11000,
      "sha256": "1f5db7f05ab2f6fb5826d39211981721656ce3f28401816bd5bdbe7e7f20a8e5"
    },
    "step_pin": {
      "bytes": 11032,
      "sha256": "fd9553b1dea6d507f7816586b81e173dafa95bc307d84e7d53b2b05cde4baecf"
    },
    "transport_pin": {
      "bytes": 1328,
      "sha256": "707e66d5e6b3d9c67845fbe3746c1a8a3cdfb3dd0fd782ccd877dae692491e43"
    }
  },
  {
    "role": "getcwd",
    "platform": "hia/platform/node_getcwd_v1",
    "stem": "node_getcwd_step",
    "transport": "node_getcwd_transport",
    "step_symbol": "trnm_node_getcwd_step_hia_v1",
    "public_symbol": "trnm_node_getcwd_hia_v1",
    "original_pin": {
      "bytes": 7856,
      "sha256": "74ffee90065f564a5d5df849bb47fc1f2122d4615444adf7a1a134156f51386a"
    },
    "step_pin": {
      "bytes": 7880,
      "sha256": "20ae473bdf19d4a74f6c91421bb3172b219a2b75c53f180b0d199d322e9d8c03"
    },
    "transport_pin": {
      "bytes": 1272,
      "sha256": "4f4884f703d362d7aa0cf6d27605eb2e34cbfb59504e4ec3fe446d212db27b85"
    }
  },
  {
    "role": "effective_access",
    "platform": "hia/platform/node_effective_access_v1",
    "stem": "node_effective_access_step",
    "transport": "node_effective_access_transport",
    "step_symbol": "trnm_node_effective_access_step_hia_v1",
    "public_symbol": "trnm_node_effective_access_hia_v1",
    "original_pin": {
      "bytes": 13096,
      "sha256": "d01373e6640badc64a218a6f6df80e1881fcff298b4a09b63c0d708fe097efc5"
    },
    "step_pin": {
      "bytes": 13136,
      "sha256": "4fad526c9b220dae43a9315a2dd973c4b15d4458484bf5f6d73f524aae33eab0"
    },
    "transport_pin": {
      "bytes": 1424,
      "sha256": "94c0855838709f1dfe3dc40c1d5aeaae7adc97200db57c8dfbdcc3f0c7c46a04"
    }
  },
  {
    "role": "canonicalize_suffix",
    "platform": "hia/platform/node_canonicalize_suffix_v1",
    "stem": "node_canonicalize_suffix",
    "transport": null,
    "step_symbol": "trnm_node_canonicalize_suffix_hia_v1",
    "public_symbol": "trnm_node_canonicalize_suffix_hia_v1",
    "original_pin": {
      "bytes": 5144,
      "sha256": "4811c46928fe5190c727477a7ff43f63ee964e4b4227cfeb59502a18c21161d2"
    },
    "step_pin": {
      "bytes": 5176,
      "sha256": "2bf0baf67511aca3065efb8aac7c6cb15fe5da55c5eded9182c9751c23127838"
    },
    "transport_pin": null
  },
  {
    "role": "canonicalize",
    "platform": "hia/platform/node_canonicalize_v1",
    "stem": "node_canonicalize_step",
    "transport": null,
    "step_symbol": "trnm_node_canonicalize_step_hia_v1",
    "public_symbol": "trnm_node_canonicalize_step_hia_v1",
    "original_pin": {
      "bytes": 72584,
      "sha256": "80ce9231887c299324b11f1a2b5b9744302ed70ccdfc6c6f29010b4088111393"
    },
    "step_pin": {
      "bytes": 72616,
      "sha256": "d688bb5e41d146d7ddd547c91f29351596fe7ca9ba48de674b1724d97ca7abc4"
    },
    "transport_pin": null
  },
  {
    "role": "getcwd_fallback",
    "platform": "hia/platform/node_getcwd_fallback_v1",
    "stem": "node_getcwd_fallback_step",
    "transport": "node_getcwd_fallback_transport",
    "step_symbol": "trnm_node_getcwd_fallback_step_hia_v1",
    "public_symbol": "trnm_node_getcwd_fallback_lstat_dot_v1",
    "public_symbols": [
      "trnm_node_getcwd_fallback_lstat_dot_v1",
      "trnm_node_getcwd_fallback_lstat_root_v1",
      "trnm_node_getcwd_fallback_open_parent_v1",
      "trnm_node_getcwd_fallback_fstat_v1",
      "trnm_node_getcwd_fallback_getfl_v1",
      "trnm_node_getcwd_fallback_setfd_v1",
      "trnm_node_getcwd_fallback_entry_stat_v1",
      "trnm_node_getcwd_fallback_rewind_v1",
      "trnm_node_getcwd_fallback_close_v1"
    ],
    "transport_kind": "syscall_rodata",
    "original_pin": {
      "bytes": 95368,
      "sha256": "88dd1fd7628d42e5ab2f3b56e59964ec0b0c4122ea111e6cb8ceb830a7427c96"
    },
    "step_pin": {
      "bytes": 95400,
      "sha256": "bf611f96c630f7dadcd079267392434b4e2cc36b03825bb770e30f02d8e88d8a"
    },
    "transport_pin": {
      "bytes": 1688,
      "sha256": "6308316b0b3cee5560263b7e1513602817d9909019366a7f1a1486cc5978f7c3"
    }
  },
  {
    "role": "getcwd_entries",
    "bridge_role": "getcwd_fallback",
    "platform": "hia/platform/node_getcwd_entries_v1",
    "stem": "node_getcwd_entries_step",
    "transport": "node_getcwd_entries_transport",
    "step_symbol": "trnm_node_getcwd_entries_step_hia_v1",
    "public_symbol": "trnm_node_getcwd_entries_hia_v1",
    "original_pin": {
      "bytes": 37936,
      "sha256": "3f56ffeb552f0a60ac164b683c43322bf178db68ff37a6d2828c7142a3082ed4"
    },
    "step_pin": {
      "bytes": 37968,
      "sha256": "551ab6d93e747c1f5567cf2453298655b13723a2bef5e6f8bc4c5bada116e8e4"
    },
    "transport_pin": {
      "bytes": 3144,
      "sha256": "ade795b30c15ab09ea8484527354871821cbdb4f279de62595e4004cacd0cdd0"
    }
  }
]''')
LEAF_SOURCES = tuple(json.loads(r'''[
  "hia/platform/node_canonicalize_suffix_v1/CONTRACT.md",
  "hia/platform/node_canonicalize_suffix_v1/step.hepta",
  "hia/platform/node_effective_access_v1/CONTRACT.md",
  "hia/platform/node_effective_access_v1/linux_x64.S",
  "hia/platform/node_effective_access_v1/step.hepta",
  "hia/platform/node_getcwd_v1/CONTRACT.md",
  "hia/platform/node_getcwd_v1/linux_x64.S",
  "hia/platform/node_getcwd_v1/step.hepta",
  "hia/platform/node_readlink_v1/CONTRACT.md",
  "hia/platform/node_readlink_v1/linux_x64.S",
  "hia/platform/node_readlink_v1/step.hepta",
  "hia/tests/c_node_canonicalize_suffix_oracle.c",
  "hia/tests/rust_node_canonicalize_suffix.rs",
  "hia/tests/rust_node_effective_access_filesystem.rs",
  "hia/tests/rust_node_effective_access_step.rs",
  "hia/tests/rust_node_getcwd_filesystem.rs",
  "hia/tests/rust_node_getcwd_step.rs",
  "hia/tests/rust_node_readlink_filesystem.rs",
  "hia/tests/rust_node_readlink_step.rs",
  "trillionnium/crates/trnm-sqlite-io-boundary/src/node_canonicalize_suffix.rs",
  "trillionnium/crates/trnm-sqlite-io-boundary/src/node_effective_access.rs",
  "trillionnium/crates/trnm-sqlite-io-boundary/src/node_getcwd.rs",
  "trillionnium/crates/trnm-sqlite-io-boundary/src/node_readlink.rs",
  "hia/platform/node_canonicalize_v1/CONTRACT.md",
  "hia/platform/node_canonicalize_v1/step.hepta",
  "hia/tests/rust_node_canonicalize_filesystem.rs",
  "hia/tests/rust_node_canonicalize_step.rs",
  "trillionnium/crates/trnm-sqlite-io-boundary/src/node_canonicalize.rs",
  "hia/platform/node_getcwd_entries_v1/linux_x64.S",
  "hia/platform/node_getcwd_entries_v1/step.hepta",
  "hia/platform/node_getcwd_fallback_v1/CONTRACT.md",
  "hia/platform/node_getcwd_fallback_v1/linux_x64.S",
  "hia/platform/node_getcwd_fallback_v1/step.hepta",
  "hia/tests/getcwd_reference/config.h",
  "hia/tests/getcwd_reference/glibc_generic_getcwd.c",
  "hia/tests/getcwd_reference/pathmax.h",
  "hia/tests/rust_node_getcwd_fallback_filesystem.rs",
  "hia/tests/rust_node_getcwd_fallback_step.rs",
  "trillionnium/crates/trnm-sqlite-io-boundary/src/node_getcwd_fallback.rs"
]'''))
SOURCES = LEAF_SOURCES + (PREFIX+"static_build.py", PREFIX+"CONTRACT.md", UTILS)
REQUIRED_CALLERS = (
    "trillionnium/crates/trnm-pon-node/src/store.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build_node_init_io.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build_node_path_primitives.rs",
    "hia/platform/node_initialization_current_v1/source_census.py",
) + tuple(dict.fromkeys("trillionnium/crates/trnm-sqlite-io-boundary/src/node_"+g.get("bridge_role",g["role"])+".rs" for g in GROUPS))
MEMBERS = tuple(name for g in GROUPS for name in
                ([g["stem"]+".o",g["transport"]+".o"] if g["transport"] else [g["stem"]+".o"]))
PUBLIC_SYMBOLS = tuple(symbol for g in GROUPS for symbol in g.get("public_symbols",[g["public_symbol"]]))
PRIVATE_SYMBOLS = tuple(g["step_symbol"] for g in GROUPS if g["transport"])
TRANSPORT_CALL_OFFSETS = {"readlink":[70,267],"getcwd":[70,251],"effective_access":[51,389],"getcwd_entries":[192]}

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def utilities(root):
    path = Path(root).absolute() / UTILS
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("linked utility path")
    raw = path.read_bytes()
    if identity(raw) != {"bytes": UTILS_PIN[0], "sha256": UTILS_PIN[1]}:
        raise ValueError("original static build utility identity differs")
    spec = importlib.util.spec_from_file_location("_node_path_primitives_build_utils", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if path.read_bytes() != raw:
        raise ValueError("utility changed during import")
    return module


def fallback_rodata_relocations(raw, sections):
    """Bind the nine-entry syscall transport's three local pathname references."""
    rodata_row, rodata = sections[".rodata"]
    if rodata != b".\0/\0..\0":
        raise ValueError("generic cwd transport pathname constants differ")
    reloc = sections[".rela.text"][1]
    expected = ((13, -4, 0, b".\0"), (44, -2, 2, b"/\0"), (65, 0, 4, b"..\0"))
    if len(reloc) != 24 * len(expected):
        raise ValueError("generic cwd transport relocation count differs")
    symrow, symbols = sections[".symtab"]
    if symrow[9] != 24:
        raise ValueError("generic cwd transport symbol width differs")
    shoff = struct.unpack_from("<Q", raw, 40)[0]
    shwidth, shcount = struct.unpack_from("<HH", raw, 58)
    bound = []
    for index, (wanted_offset, wanted_addend, target_offset, target_bytes) in enumerate(expected):
        offset, info, addend = struct.unpack_from("<QQq", reloc, 24 * index)
        symbol_index = info >> 32
        if (offset != wanted_offset or info & 0xffffffff != 2 or addend != wanted_addend
                or offset + 4 > len(sections[".text"][1])
                or (symbol_index + 1) * 24 > len(symbols)):
            raise ValueError("generic cwd transport PC32 relocation differs")
        name, sym_info, other, section, value, size = struct.unpack_from("<IBBHQQ", symbols, 24 * symbol_index)
        if (name != 0 or sym_info != 3 or other != 0 or value != 0 or size != 0
                or section >= shcount
                or struct.unpack_from("<IIQQQQIIQQ", raw, shoff + section * shwidth) != tuple(rodata_row)
                or rodata[target_offset:target_offset+len(target_bytes)] != target_bytes):
            raise ValueError("generic cwd transport relocation target differs")
        bound.append({"offset":offset, "relocation":"R_X86_64_PC32", "addend":addend,
                      "target_section":".rodata", "target_offset":target_offset,
                      "target_bytes_hex":target_bytes.hex()})
    return bound

def build(root, output, compiler, caller_sources=()):
    if sys.platform != "linux" or os.uname().machine != "x86_64" or struct.calcsize("P") != 8:
        raise ValueError("path primitives require native Linux x86-64")
    root = Path(root).absolute()
    base = utilities(root)
    root = base.checked_path(root, directory=True)
    compiler = base.checked_path(compiler)
    output = Path(output).absolute()
    if output.exists() or output.is_symlink() or root in output.parents:
        raise ValueError("output must be a fresh external directory")
    if not set(REQUIRED_CALLERS) <= set(caller_sources):
        raise ValueError("path primitives require the complete caller/build source set")
    output.mkdir(mode=0o700)
    source_names = tuple(sorted(set(SOURCES) | {"hia/components.json","hia/toolchain.lock.json",
                                              "hia/tools/toolchain.py"} | set(caller_sources)))
    sources = base.capture(root,source_names)
    if identity(Path(__file__).read_bytes()) != sources[PREFIX+"static_build.py"]:
        raise ValueError("executed builder differs from captured builder")
    compiler_identity = identity(compiler.read_bytes())
    if compiler_identity["sha256"] != COMPILER_SHA:
        raise ValueError("pinned native compiler differs")
    tool_paths = {name:Path(shutil.which(name)).resolve(strict=True)
                  for name in ("objcopy","as","nm","ar")}
    tool_before = {name:{"path":str(path),**identity(path.read_bytes())}
                   for name,path in tool_paths.items()}
    sys.path.insert(0,str(root))
    from hia.tools import toolchain
    toolchain.HIA_ROOT = root/"hia"
    toolchain.LOCK = root/"hia/toolchain.lock.json"
    records = {}
    transport_calls = {}
    transport_rodata = {}
    for group in GROUPS:
        stem = group["stem"]
        original = output/(stem+".original.o")
        receipt,core = toolchain.build_native(
            root/group["platform"]/"step.hepta", original, byte_exports=("f0",),kind="object",
            backend="selfhost",compiler=compiler,compiler_sha256=COMPILER_SHA)
        claims = receipt["claims"]
        if (not claims["self_hosted"] or claims["python_emitter_used"]
                or claims["fallback_used"] or claims["external_linker_used"]):
            raise ValueError("path primitive did not use the fixed selfhost backend")
        if receipt["chain_migration"]["toolchain_revision"] != "f33d8da316de8fdf27b504371f1a5310997ff548":
            raise ValueError("path primitive toolchain revision differs")
        if identity(original.read_bytes()) != group["original_pin"]:
            raise ValueError("original primitive object differs: "+stem)
        base.save(output/(stem+".receipt.json"),receipt)
        renamed = output/(stem+".o")
        base.command(output,stem+"-rename",
                     [tool_paths["objcopy"],"--redefine-sym","f0="+group["step_symbol"],original,renamed],root)
        if identity(renamed.read_bytes()) != group["step_pin"]:
            raise ValueError("renamed primitive object differs: "+stem)
        if base.command(output,stem+"-undefined",[tool_paths["nm"],"--undefined-only",renamed],root).strip():
            raise ValueError("pure HIA primitive imports a symbol")
        record = {"original":identity(original.read_bytes()),"renamed":identity(renamed.read_bytes()),
                  "export":group["step_symbol"],"receipt":receipt,"functions":len(core["functions"])}
        if group["transport"]:
            transport = output/(group["transport"]+".o")
            base.command(output,stem+"-assemble",
                         [tool_paths["as"],"--64","-o",transport,root/group["platform"]/"linux_x64.S"],root)
            if identity(transport.read_bytes()) != group["transport_pin"]:
                raise ValueError("primitive transport differs: "+stem)
            undefined = base.command(output,stem+"-transport-undefined",
                                     [tool_paths["nm"],"--undefined-only",transport],root).decode().split()
            if undefined != ["U",group["step_symbol"]]:
                raise ValueError("transport imports differ: "+stem)
            sections = base.section_inventory(transport.read_bytes())
            if group.get("transport_kind") == "syscall_rodata":
                transport_rodata[group["role"]] = fallback_rodata_relocations(transport.read_bytes(), sections)
            else:
                relocation = sections[".rela.text"][1]
                offsets = TRANSPORT_CALL_OFFSETS[group["role"]]
                if len(relocation) != 24*len(offsets):
                    raise ValueError("transport call relocation count differs")
                calls = []
                for index,expected_offset in enumerate(offsets):
                    offset,info,addend = struct.unpack_from("<QQq",relocation,24*index)
                    if (offset != expected_offset or info & 0xffffffff != 4 or addend != -4
                            or offset+4 > len(sections[".text"][1])):
                        raise ValueError("transport call relocation differs")
                    calls.append({"offset":offset,"relocation":"R_X86_64_PLT32",
                                  "addend":addend,"target":group["step_symbol"]})
                transport_calls[group["role"]] = calls
            record["transport"] = identity(transport.read_bytes())
        records[group["role"]] = record
    members = {}
    pure = {g["stem"]+".o" for g in GROUPS}
    for name in MEMBERS:
        raw = (output/name).read_bytes()
        sections = base.section_inventory(raw)
        relocs = {k:identity(v[1]) for k,v in sections.items() if v[0][1] in (4,9) and v[0][5]}
        if name in pure and relocs:
            raise ValueError("pure HIA object contains an external relocation")
        symbols = base.command(output,name+"-symbols",
                               [tool_paths["nm"],"--extern-only","--defined-only",output/name],root)
        members[name] = {"object":identity(raw),"text":identity(sections[".text"][1]),
                         "defined_symbols":[line.split()[-1] for line in symbols.decode().splitlines()],
                         "relocation_sections":relocs}
    defined = [s for row in members.values() for s in row["defined_symbols"]]
    if sorted(defined) != sorted(PUBLIC_SYMBOLS+PRIVATE_SYMBOLS):
        raise ValueError("path primitive symbol closure differs")
    archive = output/"libtrnm_node_path_primitives_hia.a"
    base.command(output,"archive",[tool_paths["ar"],"crsD",archive,*[output/n for n in MEMBERS]],root)
    listing = base.command(output,"archive-members",[tool_paths["ar"],"t",archive],root).decode().splitlines()
    if tuple(listing) != MEMBERS:
        raise ValueError("archive member order differs")
    for name in MEMBERS:
        if base.command(output,name+"-readback",[tool_paths["ar"],"p",archive,name],root) != (output/name).read_bytes():
            raise ValueError("archive member readback differs")
    raw = archive.read_bytes()
    encoded = (raw.hex()+"\n").encode("ascii")
    (output/"node_path_primitives_selfhost.hex").write_bytes(encoded)
    if sources != base.capture(root,source_names) or compiler_identity != identity(compiler.read_bytes()):
        raise ValueError("source or compiler changed during emission")
    tool_after = {name:{"path":str(path),**identity(path.read_bytes())}
                  for name,path in tool_paths.items()}
    if tool_before != tool_after:
        raise ValueError("native build tools changed during emission")
    manifest = {
        "schema":"trnm.node-path-primitives.static-publication.v1",
        "status":"EMITTED_NOT_EXECUTED","target":"x86_64-linux-gnu","profile":"selfhost",
        "compiler":compiler_identity,"sources":sources,"tools":tool_before,
        "archive":identity(raw),"archive_hex":identity(encoded),
        "member_order":list(MEMBERS),"archive_members":members,
        "public_symbols":list(PUBLIC_SYMBOLS),"private_step_symbols":list(PRIVATE_SYMBOLS),
        "transport_calls":transport_calls,"transport_rodata":transport_rodata,"build_records":records,
        "minimum_caller_binding_present":set(REQUIRED_CALLERS) <= set(caller_sources),
        "source_interval_unchanged":True,"native_io_executed_by_this_build":False,
        "whole_node_qualified":False,"production_activation":False,
    }
    base.save(output/"node_path_primitives_selfhost.manifest.json",manifest)
    write_binding(output,manifest)
    return manifest

def write_binding(output, manifest):
    """Emit the Rust constants consumed by the retained source-checking build shim."""
    manifest_raw = (output / "node_path_primitives_selfhost.manifest.json").read_bytes()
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
    lines = ["// Generated from the actual path primitives static build.\n"]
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
    with (output / "node_path_primitives_binding.rs").open("x") as stream:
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
