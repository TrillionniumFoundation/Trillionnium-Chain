"""Publish one source-bound, selfhost HIA proc-children callable archive."""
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
PREFIX = "hia/platform/worker_proc_children_callable_v1/"
SOURCE = "hia/src/worker_agent/proc_children.hepta"
ORIGINAL = "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs"
ORIGINAL_DECLARATIONS = "eb521d4b7660a52c3b9fb7c7476780f0b620e6e0bb92b437c151d7d2af946297"
SYMBOL = "trnm_worker_proc_children_hia_v1"
ARCHIVE = "libtrnm_worker_proc_children_hia.a"
MEMBER = "worker_proc_children.o"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
PINS = {
    SOURCE: "012f78d32ffb208fde406f470386164661a1b12682a304185dc24148c35424e3",
    "hia/src/codec/json_primitives.hepta": "63d136da127f7b2dd619535712c2eeb43bf0dbfb4e69be245a626d5bdecf915f",
    "hia/src/worker_agent/audit_metadata_normalize.hepta": "9d8068628c27a6f4f1a57558b78d2b396ad50a175f226332ac937a5986b234c9",
    "hia/src/worker_agent/proc_identity.hepta": "557c603923fb97a31816a800d08c4bf001e4f7f6000ea4e62f63ed1ddccbfd37",
    "hia/tools/toolchain.py": "c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63",
    "hia/toolchain.lock.json": "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71",
}
INCLUDES = [
    {"functions": ["value_utf8"], "source": "src/codec/json_primitives.hepta"},
    {"functions": ["am_space"], "source": "src/worker_agent/audit_metadata_normalize.hepta"},
    {"functions": ["wpi_next", "wpi_unsigned"], "source": "src/worker_agent/proc_identity.hepta"},
]
FUNCTIONS = ("f0", "wpc_validate", "wpc_collect", "wpc_sort", "wpc_sift", "wpc_swap",
             "wpc_publish", "wpc_put", "wpc_get", "wpc_token", "wpc_number",
             "value_utf8", "am_space", "wpi_next", "wpi_unsigned")
ROSTER = tuple(sorted({
    *PINS, ORIGINAL, "hia/components.json", "rust-toolchain.toml",
    PREFIX + "static_build.py", PREFIX + "CONTRACT.md", PREFIX + "binding.rs",
    PREFIX + "worker_proc_children.h", "hia/tests/native_support.py",
    "hia/tests/test_worker_proc_children.py", "hia/tests/rust_worker_proc_children.rs",
    "hia/tests/test_worker_proc_children_callable.py",
    "hia/tests/c_worker_proc_children_callable.c",
    "hia/tests/rust_worker_proc_children_callable.rs",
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
    owners = re.findall(rb"(?ms)^        fn child_ids\(deadline: Instant\) -> Result<\(BTreeSet<u32>, bool\)> \{\n.*?^        \}\n", raw)
    require(len(owners) == 1, "original child_ids declaration is ambiguous")
    loops = re.findall(rb"(?ms)^                for value in std::str::from_utf8\(&bytes\)\?\.split_whitespace\(\) \{\n.*?^                \}\n", owners[0])
    require(len(loops) == 1, "original child_ids token loop is ambiguous")
    declaration = owners[0].splitlines(keepends=True)[0]
    require(identity(declaration + loops[0])["sha256"] == ORIGINAL_DECLARATIONS,
            "retained original child_ids declaration or token loop changed")
    return declaration, loops[0]


def source_map(root=ROOT):
    root = Path(root)
    sources = {name: identity(read(root / name)) for name in ROSTER}
    for name, digest in PINS.items():
        require(sources[name]["sha256"] == digest, "retained proc input changed: " + name)
    components = json.loads(read(root / "hia/components.json"))
    require(components["schema"] == "trnm.hia.component-includes.v1", "component schema changed")
    includes = components["includes"]
    require(includes.get(SOURCE.removeprefix("hia/")) == INCLUDES, "proc include roster changed")
    for row in INCLUDES[:2]:
        require(includes.get(row["source"], []) == [], "proc dependency gained an include")
    require(includes.get("src/worker_agent/proc_identity.hepta") == INCLUDES[:2],
            "proc identity dependency include roster changed")
    original_declarations(root)
    return sources


def elf_object(raw, symbol):
    """Inspect bytes independently of compiler receipts and binutils output."""
    require(len(raw) >= 64, "short proc ELF")
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    require(header[:4] == (b"\x7fELF\x02\x01\x01" + bytes(9), 1, 62, 1), "proc ELF target differs")
    require(header[4:6] == (0, 0) and header[8] == 64 and header[10] == 0 and header[11] == 64,
            "proc ELF executable envelope differs")
    offset, count, names_index = header[6], header[12], header[13]
    require(count > 0 and names_index < count and offset + count * 64 <= len(raw), "invalid proc section table")
    rows = [struct.unpack_from("<IIQQQQIIQQ", raw, offset + i * 64) for i in range(count)]
    def payload(row):
        require(row[1] != 8 and row[4] + row[5] <= len(raw), "invalid proc section extent")
        return raw[row[4]:row[4] + row[5]]
    def string(table, start):
        require(0 <= start < len(table), "invalid proc string offset")
        end = table.find(b"\0", start)
        require(end >= 0, "unterminated proc string")
        return table[start:end].decode("ascii")
    names = payload(rows[names_index])
    sections = {}
    for row in rows:
        name = string(names, row[0])
        require(name not in sections, "duplicate proc section")
        require(not (row[1] in (4, 9) and row[5]), "proc object contains relocations")
        require(not (row[2] & 2) or name == ".text" or row[5] == 0,
                "proc object has unexpected allocated storage")
        sections[name] = row
    require(".text" in sections and ".symtab" in sections, "proc object lacks code or symbols")
    code = payload(sections[".text"])
    require(code and sections[".text"][2] == 6, "proc code permissions differ")
    symbols = sections[".symtab"]
    require(symbols[9] == 24 and symbols[5] % 24 == 0 and symbols[6] < count,
            "proc symbol table differs")
    strings = payload(rows[symbols[6]])
    table = payload(symbols)
    public = []
    for start in range(0, len(table), 24):
        name_at, info, other, section, address, size = struct.unpack_from("<IBBHQQ", table, start)
        name = string(strings, name_at)
        require(not (name and section == 0), "proc object contains an import")
        if section and info >> 4 in (1, 2):
            require(info >> 4 == 1 and other == 0, "proc object has weak or hidden entry")
            public.append(name)
            require(section < count and rows[section] == sections[".text"] and address < len(code),
                    "proc public symbol is outside code")
    require(public == [symbol], "proc public symbol roster differs")
    return code


def archive_object(raw):
    """Read the actual GNU archive independently of ar's member listings."""
    require(raw.startswith(b"!<arch>\n"), "proc archive magic differs")
    offset, members, strings, index = 8, [], None, None
    while offset < len(raw):
        start = offset
        require(offset + 60 <= len(raw), "truncated proc archive header")
        header = raw[offset:offset + 60]
        require(header[58:] == b"`\n", "proc archive header differs")
        size_text = header[48:58].strip()
        require(size_text.isdigit(), "invalid proc archive member size")
        size = int(size_text)
        offset += 60
        require(offset + size <= len(raw), "truncated proc archive member")
        payload = raw[offset:offset + size]
        offset += size
        if size & 1:
            require(raw[offset:offset + 1] == b"\n", "invalid proc archive padding")
            offset += 1
        name = header[:16].rstrip()
        if name == b"/":
            require(index is None and not members, "ambiguous proc archive symbol index")
            index = payload
        elif name == b"//":
            require(strings is None and not members, "ambiguous proc archive names")
            strings = payload
        else:
            if name.startswith(b"/"):
                require(name[1:].isdigit() and strings is not None,
                        "invalid proc archive name reference")
                at = int(name[1:])
                require(at < len(strings), "invalid proc archive name offset")
                end = strings.find(b"/\n", at)
                require(end >= at, "unterminated proc archive name")
                name = strings[at:end]
            else:
                require(name.endswith(b"/"), "invalid proc archive short name")
                name = name[:-1]
            members.append((name, start, payload))
    require(offset == len(raw) and len(members) == 1 and members[0][0] == MEMBER.encode(),
            "proc archive member roster differs")
    require(index is not None and len(index) >= 8, "proc archive has no symbol index")
    count, member_offset = struct.unpack_from(">II", index)
    expected_index = struct.pack(">II", 1, members[0][1]) + SYMBOL.encode() + b"\0"
    if len(expected_index) & 1:
        expected_index += b"\0"  # GNU ar includes the symbol-table alignment byte.
    require(count == 1 and member_offset == members[0][1] and index == expected_index,
            "proc archive symbol index differs")
    elf_object(members[0][2], SYMBOL)
    return members[0][2]


def put(path, raw):
    with Path(path).open("xb") as stream:
        stream.write(raw)
    require(read(Path(path)) == raw, "proc publication readback differs")


def build(output, *, compiler=None, root=ROOT):
    root = Path(root)
    output = Path(output).absolute()
    require(output.resolve() == output and not output.is_relative_to(root), "fresh external output required")
    require(not output.exists() and not output.is_symlink(), "proc output already exists")
    subprocess.run(["bash", "scripts/project-preflight.sh", "--dev"], cwd=root, check=True)
    before = source_map(root)
    compiler = Path(compiler or os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
    compiler_raw = read(compiler)
    require(identity(compiler_raw) == {"bytes": 673903, "sha256": COMPILER_SHA256}, "proc compiler pin differs")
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
        require(result.returncode == 0, "proc archive tool failed")
        return result.stdout
    spec = importlib.util.spec_from_file_location("proc_callable_toolchain", root / "hia/tools/toolchain.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    original, renamed = output / "original.o", output / MEMBER
    emission, core = module.build_native(root / SOURCE, original, kind="object", byte_exports=("f0",),
                                         backend="selfhost", compiler=compiler, compiler_sha256=COMPILER_SHA256)
    claims = emission["claims"]
    require(claims["self_hosted"] and not claims["fallback_used"] and not claims["python_emitter_used"]
            and not claims["external_linker_used"], "proc object requires actual selfhost emission")
    require(tuple(function["name"] for function in core["functions"]) == FUNCTIONS, "proc HIA function roster differs")
    expected_inputs = {"components.json", *(name.removeprefix("hia/") for name in PINS if name.endswith(".hepta"))}
    actual_inputs = emission["chain_migration"]["inputs"]
    require({row["path"] for row in actual_inputs} == expected_inputs and len(actual_inputs) == len(expected_inputs),
            "proc emission source closure differs")
    for row in actual_inputs:
        require(before["hia/" + row["path"]]["sha256"] == row["sha256"], "proc emission source digest differs")
    original_code = elf_object(read(original), "f0")
    run([tools["objcopy"], "--redefine-sym", "f0=" + SYMBOL, original, renamed])
    code = elf_object(read(renamed), SYMBOL)
    require(code == original_code, "proc symbol rename changed machine instructions")
    archive = output / ARCHIVE
    run([tools["ar"], "crsD", archive, renamed])
    require(run([tools["ar"], "t", archive]) == (MEMBER + "\n").encode(), "proc archive member roster differs")
    require(run([tools["ar"], "p", archive, MEMBER]) == read(renamed), "proc archive member bytes differ")
    require(archive_object(read(archive)) == read(renamed), "independent proc archive bytes differ")
    require(before == source_map(root) and compiler_raw == read(compiler), "proc source or compiler changed during build")
    require(tool_pins == {name: identity(read(path, unique=False)) for name, path in tools.items()},
            "proc archive tool changed during build")
    result = {"schema": "trnm.worker-proc-children-callable.v1", "status": "PASS_STATIC_BUILD",
              "target": "x86_64-unknown-linux-gnu", "compiler": identity(compiler_raw),
              "source_map": before, "original_declarations_sha256": ORIGINAL_DECLARATIONS,
              "archive": {"name": ARCHIVE, **identity(read(archive))},
              "object": {"name": MEMBER, **identity(read(renamed))}, "code": identity(code),
              "public_symbols": [SYMBOL], "members": [MEMBER], "tools": tool_pins,
              "emission": emission, "commands": commands, "ordinary_worker_selected": False,
              "whole_worker_qualified": False, "production_activation": False}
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
