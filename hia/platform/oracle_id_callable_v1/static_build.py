"""Publish a source-bound, selfhost HIA Oracle ID callable archive."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[3]
PREFIX = "hia/platform/oracle_id_callable_v1/"
SOURCE = PREFIX + "entry.hepta"
ORIGINAL = "trillionnium/crates/trnm-oracle/src/lib.rs"
ORIGINAL_DECLARATIONS = "97d1f9895e88fb619182fb6640907432f0ccb75402098d8a59fe8ebca36bd101"
SYMBOL = "trnm_oracle_id_hia_v1"
ARCHIVE = "libtrnm_oracle_id_hia.a"
MEMBER = "oracle_id.o"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
PINS = {
    SOURCE: "1c9b97152b457b7dd7f16b7f800f41b508be72f26db7cd28431adc2723cbbd87",
    "hia/components.json": "817317cbc295f58f31d38ddd43e2f35bdc4c292b982a7958d30e094d47c11d68",
    "hia/src/oracle/values.hepta": "4b7ccdbf345a94c1e2599406ba4717107c130d5a091797afbe5b7a3835b891ed",
    "hia/src/control_plane/core.hepta": "4a40a35d8720da13763b3285dc42eea292b99ebe23e680b6ec411ff1ad6cd6d8",
    "hia/src/crypto/sha256_stream.hepta": "a9963eb3bf233d699b8739999a8b3740e4fef755ef7e3a679ae31788987f13fe",
    "hia/src/codec/json_primitives.hepta": "63d136da127f7b2dd619535712c2eeb43bf0dbfb4e69be245a626d5bdecf915f",
    "hia/tools/toolchain.py": "c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63",
    "hia/toolchain.lock.json": "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71",
}
INCLUDES = [
    {"functions": ["or_char_size", "or_character", "or_error_str", "or_id",
                   "or_normalize", "or_space", "or_trim_end", "or_trim_start"],
     "source": "src/oracle/values.hepta"},
    {"functions": ["cp_copy", "cp_equal", "cp_get", "cp_put", "cp_wout"],
     "source": "src/control_plane/core.hepta"},
    {"functions": ["value_utf8"], "source": "src/codec/json_primitives.hepta"},
]
FUNCTIONS = ("f0", "or_char_size", "or_character", "or_error_str", "or_id",
             "or_normalize", "or_space", "or_trim_end", "or_trim_start",
             "cp_copy", "cp_equal", "cp_get", "cp_put", "cp_wout", "value_utf8")
ROSTER = tuple(sorted({
    *PINS, ORIGINAL, "rust-toolchain.toml", "trillionnium/Cargo.toml",
    "trillionnium/Cargo.lock", "trillionnium/crates/trnm-oracle/Cargo.toml",
    PREFIX + "static_build.py", PREFIX + "CONTRACT.md", PREFIX + "binding.rs",
    PREFIX + "oracle_id.h", "hia/tests/native_support.py",
    "hia/tests/test_oracle.py", "hia/tests/oracle_native.py",
    "hia/tests/oracle_cases.py", "hia/tests/oracle_original.rs",
    "hia/tests/test_oracle_id_callable.py",
    "hia/tests/c_oracle_id_callable.c",
    "hia/tests/rust_oracle_id_callable.rs",
}))

def require(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path, *, unique=True):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path, "noncanonical source path")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and (not unique or before.st_nlink == 1),
            "source must be a single regular file")
    raw = path.read_bytes()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    require(all(getattr(before, field) == getattr(after, field) for field in fields),
            "source changed while reading")
    return raw


def original_declarations(root=ROOT):
    raw = read(Path(root) / ORIGINAL)
    parts = []
    for name in ("validate_canonical_source_id", "validate_canonical_feed_id",
                 "contains_non_canonical_id_chars"):
        matches = re.findall(rb"(?ms)^fn " + name.encode() + rb"\(.*?^}\n", raw)
        require(len(matches) == 1, "original Oracle ID declaration is ambiguous: " + name)
        parts.append(matches[0])
    require(identity(b"".join(parts))["sha256"] == ORIGINAL_DECLARATIONS,
            "retained original Oracle ID declarations changed")
    return tuple(parts)


def source_map(root=ROOT):
    root = Path(root)
    sources = {name: identity(read(root / name)) for name in ROSTER}
    for name, digest in PINS.items():
        require(sources[name]["sha256"] == digest, "retained Oracle ID input changed: " + name)
    components = json.loads(read(root / "hia/components.json"))
    require(set(components) == {"schema", "includes"} and
            components["schema"] == "trnm.hia.component-includes.v1",
            "Oracle ID component schema changed")
    require(components["includes"].get(SOURCE.removeprefix("hia/")) == INCLUDES,
            "Oracle ID include roster changed")
    original_declarations(root)
    return sources


def elf_object(raw, symbol):
    """Inspect bytes independently of compiler receipts and binutils output."""
    require(len(raw) >= 64, "short Oracle ID ELF")
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    require(header[:4] == (b"\x7fELF\x02\x01\x01" + bytes(9), 1, 62, 1), "Oracle ID ELF target differs")
    require(header[4:6] == (0, 0) and header[8] == 64 and header[10] == 0 and header[11] == 64,
            "Oracle ID ELF executable envelope differs")
    offset, count, names_index = header[6], header[12], header[13]
    require(count > 0 and names_index < count and offset + count * 64 <= len(raw), "invalid Oracle ID section table")
    rows = [struct.unpack_from("<IIQQQQIIQQ", raw, offset + i * 64) for i in range(count)]
    def payload(row):
        require(row[1] != 8 and row[4] + row[5] <= len(raw), "invalid Oracle ID section extent")
        return raw[row[4]:row[4] + row[5]]
    def string(table, start):
        require(0 <= start < len(table), "invalid Oracle ID string offset")
        end = table.find(b"\0", start)
        require(end >= 0, "unterminated Oracle ID string")
        return table[start:end].decode("ascii")
    names = payload(rows[names_index])
    sections = {}
    for row in rows:
        name = string(names, row[0])
        require(name not in sections, "duplicate Oracle ID section")
        require(not (row[1] in (4, 9) and row[5]), "Oracle ID object contains relocations")
        require(not (row[2] & 2) or name == ".text" or row[5] == 0,
                "Oracle ID object has unexpected allocated storage")
        sections[name] = row
    require(".text" in sections and ".symtab" in sections, "Oracle ID object lacks code or symbols")
    code = payload(sections[".text"])
    require(code and sections[".text"][2] == 6, "Oracle ID code permissions differ")
    symbols = sections[".symtab"]
    require(symbols[9] == 24 and symbols[5] % 24 == 0 and symbols[6] < count,
            "Oracle ID symbol table differs")
    strings = payload(rows[symbols[6]])
    table = payload(symbols)
    public = []
    for start in range(0, len(table), 24):
        name_at, info, other, section, address, size = struct.unpack_from("<IBBHQQ", table, start)
        name = string(strings, name_at)
        require(not (name and section == 0), "Oracle ID object contains an import")
        if section and info >> 4 in (1, 2):
            require(info >> 4 == 1 and other == 0, "Oracle ID object has weak or hidden entry")
            public.append(name)
            require(section < count and rows[section] == sections[".text"] and address < len(code),
                    "Oracle ID public symbol is outside code")
    require(public == [symbol], "Oracle ID public symbol roster differs")
    return code


def archive_object(raw):
    """Read the actual GNU archive independently of ar's member listings."""
    require(raw.startswith(b"!<arch>\n"), "Oracle ID archive magic differs")
    offset, members, strings, index = 8, [], None, None
    while offset < len(raw):
        start = offset
        require(offset + 60 <= len(raw), "truncated Oracle ID archive header")
        header = raw[offset:offset + 60]
        require(header[58:] == b"`\n", "Oracle ID archive header differs")
        size_text = header[48:58].strip()
        require(size_text.isdigit(), "invalid Oracle ID archive member size")
        size = int(size_text)
        offset += 60
        require(offset + size <= len(raw), "truncated Oracle ID archive member")
        payload = raw[offset:offset + size]
        offset += size
        if size & 1:
            require(raw[offset:offset + 1] == b"\n", "invalid Oracle ID archive padding")
            offset += 1
        name = header[:16].rstrip()
        if name == b"/":
            require(index is None and not members, "ambiguous Oracle ID archive symbol index")
            index = payload
        elif name == b"//":
            require(strings is None and not members, "ambiguous Oracle ID archive names")
            strings = payload
        else:
            if name.startswith(b"/"):
                require(name[1:].isdigit() and strings is not None,
                        "invalid Oracle ID archive name reference")
                at = int(name[1:])
                require(at < len(strings), "invalid Oracle ID archive name offset")
                end = strings.find(b"/\n", at)
                require(end >= at, "unterminated Oracle ID archive name")
                name = strings[at:end]
            else:
                require(name.endswith(b"/"), "invalid Oracle ID archive short name")
                name = name[:-1]
            members.append((name, start, payload))
    require(offset == len(raw) and len(members) == 1 and members[0][0] == MEMBER.encode(),
            "Oracle ID archive member roster differs")
    require(index is not None and len(index) >= 8, "Oracle ID archive has no symbol index")
    count, member_offset = struct.unpack_from(">II", index)
    expected_index = struct.pack(">II", 1, members[0][1]) + SYMBOL.encode() + b"\0"
    if len(expected_index) & 1:
        expected_index += b"\0"  # GNU ar includes the symbol-table alignment byte.
    require(count == 1 and member_offset == members[0][1] and index == expected_index,
            "Oracle ID archive symbol index differs")
    elf_object(members[0][2], SYMBOL)
    return members[0][2]


def put(path, raw):
    with Path(path).open("xb") as stream:
        stream.write(raw)
    require(read(Path(path)) == raw, "Oracle ID publication readback differs")


def build(output, *, compiler=None, root=ROOT):
    root = Path(root)
    output = Path(output).absolute()
    require(output.resolve() == output and not output.is_relative_to(root), "fresh external output required")
    require(not output.exists() and not output.is_symlink(), "Oracle ID output already exists")
    subprocess.run(["bash", "scripts/project-preflight.sh", "--dev"], cwd=root, check=True)
    before = source_map(root)
    compiler = Path(compiler or os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
    compiler_raw = read(compiler)
    require(identity(compiler_raw) == {"bytes": 673903, "sha256": COMPILER_SHA256}, "Oracle ID compiler pin differs")
    tools = {name: Path(subprocess.check_output(["which", name], text=True).strip()).resolve(strict=True)
             for name in ("objcopy", "ar")}
    tool_pins = {name: identity(read(path, unique=False)) for name, path in tools.items()}
    output.mkdir(parents=True, mode=0o700)
    commands = []
    def run(argv):
        argv = [str(item) for item in argv]
        result = subprocess.run(argv, cwd=root, capture_output=True, timeout=60,
                                env=dict(os.environ, LC_ALL="C"))
        index = len(commands)
        put(output / f"command-{index}.stdout", result.stdout)
        put(output / f"command-{index}.stderr", result.stderr)
        commands.append({"argv": argv, "returncode": result.returncode,
                         "stdout": identity(result.stdout), "stderr": identity(result.stderr)})
        require(result.returncode == 0, "Oracle ID archive tool failed")
        return result.stdout
    spec = importlib.util.spec_from_file_location("oracle_id_callable_toolchain", root / "hia/tools/toolchain.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    original, renamed = output / "original.o", output / MEMBER
    emission, core = module.build_native(root / SOURCE, original, kind="object", byte_exports=("f0",),
                                         backend="selfhost", compiler=compiler, compiler_sha256=COMPILER_SHA256)
    claims = emission["claims"]
    require(claims["self_hosted"] and not claims["fallback_used"] and not claims["python_emitter_used"]
            and not claims["external_linker_used"], "Oracle ID object requires actual selfhost emission")
    require(tuple(function["name"] for function in core["functions"]) == FUNCTIONS, "Oracle ID HIA function roster differs")
    expected_inputs = {"components.json", *(name.removeprefix("hia/") for name in PINS if name.endswith(".hepta"))}
    actual_inputs = emission["chain_migration"]["inputs"]
    require({row["path"] for row in actual_inputs} == expected_inputs and len(actual_inputs) == len(expected_inputs),
            "Oracle ID emission source closure differs")
    for row in actual_inputs:
        require(before["hia/" + row["path"]]["sha256"] == row["sha256"], "Oracle ID emission source digest differs")
    original_code = elf_object(read(original), "f0")
    run([tools["objcopy"], "--redefine-sym", "f0=" + SYMBOL, original, renamed])
    code = elf_object(read(renamed), SYMBOL)
    require(code == original_code, "Oracle ID symbol rename changed machine instructions")
    archive = output / ARCHIVE
    run([tools["ar"], "crsD", archive, renamed])
    require(run([tools["ar"], "t", archive]) == (MEMBER + "\n").encode(), "Oracle ID archive member roster differs")
    require(run([tools["ar"], "p", archive, MEMBER]) == read(renamed), "Oracle ID archive member bytes differ")
    require(archive_object(read(archive)) == read(renamed), "independent Oracle ID archive bytes differ")
    require(before == source_map(root) and compiler_raw == read(compiler), "Oracle ID source or compiler changed during build")
    require(tool_pins == {name: identity(read(path, unique=False)) for name, path in tools.items()},
            "Oracle ID archive tool changed during build")
    result = {"schema": "trnm.oracle-id-callable.v1", "status": "PASS_STATIC_BUILD",
              "target": "x86_64-unknown-linux-gnu", "compiler": identity(compiler_raw),
              "source_map": before, "original_declarations_sha256": ORIGINAL_DECLARATIONS,
              "archive": {"name": ARCHIVE, **identity(read(archive))},
              "object": {"name": MEMBER, **identity(read(renamed))}, "code": identity(code),
              "public_symbols": [SYMBOL], "members": [MEMBER], "tools": tool_pins,
              "emission": emission, "commands": commands, "ordinary_oracle_selected": False,
              "whole_oracle_qualified": False, "production_activation": False}
    put(output / "result.json", (json.dumps(result, sort_keys=True, indent=2) + "\n").encode())
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--compiler", type=Path)
    args = parser.parse_args()
    result = build(args.output, compiler=args.compiler)
    print(json.dumps({"status": result["status"], "archive": result["archive"], "output": str(args.output)}))


if __name__ == "__main__":
    main()
