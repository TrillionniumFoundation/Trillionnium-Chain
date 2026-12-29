"""Emit the pinned Selfhost executor GroupingProfile as one callable static archive."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[3]
PREFIX = "hia/platform/executor_profile_native_v1/"
SOURCE = "hia/src/executor/profile.hepta"
SYMBOL = "trnm_executor_profile_hia_v1"
ARCHIVE_NAME = "libtrnm_executor_profile_v1.a"
COMPILER = {"bytes": 673903, "sha256": "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"}
ARCHIVE = {'bytes': 145886, 'sha256': '43ce02af846bd70f14be5a8d7b1999a9210b02e61ed193d92c3bb2444f88c863'}
OBJECT = {'bytes': 145720, 'sha256': '8507df6c5f73dab16ea2a9d7341814a5a67c78195c8ab5144739725fb0bb47c4'}
SOURCE_PINS = {'hia/platform/executor_profile_native_v1/log-compat-origin.json': '3e947d7135e9e388ba4414d5d10bd0038f73a2a9748a15f67176d620926a3523', 'hia/platform/executor_profile_native_v1/upstream-log-MIT.txt': 'decaa9a8c5474b7234118bf8cc83968d6fcfff049c3e498f9674fda09be417dc', 'hia/src/bench/logarithm.hepta': '91c1a032912e2ab39defdfd0c35b7c5a2ace3d8f2e667a4cddbaca231f77a73c', 'hia/src/bench/profile.hepta': '62cda29ed7fa450f19098f6ec07a0c6b9013a676b6c18df5e08d67163b01060f', 'hia/src/bench/workload.hepta': '8f5a2b5c819521a4e4a53336e547f6648f278d95a561cef68470b387083f76a3', 'hia/src/executor/profile.hepta': '289750460d79397cb92fbb0b74c50fdd527df58eef22bc8d54fcfd3bfc54ccf8', 'hia/src/math/binary64.hepta': 'c88559a356bf721ed4a124d9c88f232ef11a12d1a9669f0eb77b6f83022dd8e0'}
INPUTS = ('hia/components.json', 'hia/platform/executor_profile_native_v1/abi.h', 'hia/platform/executor_profile_native_v1/build.py', 'hia/platform/executor_profile_native_v1/log-compat-origin.json', 'hia/platform/executor_profile_native_v1/upstream-log-MIT.txt', 'hia/src/bench/logarithm.hepta', 'hia/src/bench/profile.hepta', 'hia/src/bench/workload.hepta', 'hia/src/executor/profile.hepta', 'hia/src/math/binary64.hepta', 'hia/toolchain.lock.json', 'hia/tools/toolchain.py', 'rust-toolchain.toml')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def relative(name):
    require(isinstance(name, str) and name and not PurePosixPath(name).is_absolute()
            and PurePosixPath(name).as_posix() == name and ".." not in name.split("/")
            and re.fullmatch(r"[a-zA-Z0-9_.\-/]+", name), "noncanonical relative path")
    return name


def file_state(info):
    return tuple(getattr(info, key) for key in (
        "st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns"))


def read_file(path):
    path = Path(path)
    require(path.is_absolute() and path.resolve() == path, "noncanonical or linked source path")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and before.st_size <= 256 << 20, "source must be one bounded regular file")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as stream:
        require(file_state(os.fstat(stream.fileno())) == file_state(before), "source changed before read")
        raw = stream.read()
        require(file_state(os.fstat(stream.fileno())) == file_state(before), "source changed during read")
    require(file_state(path.lstat()) == file_state(before), "source changed after read")
    return raw


def capture(root, names):
    root = Path(root)
    return {relative(name): identity(read_file(root / name)) for name in names}


def source_modes(root, names):
    result = {}
    for name in names:
        path = Path(root) / relative(name)
        read_file(path)
        mode = stat.S_IMODE(path.lstat().st_mode)
        require(mode in (0o644, 0o755), "noncanonical source mode: " + name)
        result[name] = format(mode, "04o")
    return result


def archive_member(raw):
    require(raw[:8] == b"!<arch>\n", "native artifact is not an archive")
    position, members = 8, {}
    while position < len(raw):
        header = raw[position:position + 60]
        require(len(header) == 60 and header[58:] == b"`\n", "malformed archive header")
        size = header[48:58].strip()
        require(size.isdigit(), "malformed archive member size")
        size = int(size); name = header[:16].decode("ascii").rstrip()
        position += 60
        require(position + size <= len(raw), "truncated archive member")
        body = raw[position:position + size]; position += size
        if size & 1:
            require(raw[position:position + 1] == b"\n", "archive padding differs")
            position += 1
        if name == "/":
            continue
        require(name == "profile.o/" and not members, "archive member roster differs")
        members[name] = body
    require(position == len(raw) and len(members) == 1, "archive extent differs")
    return members["profile.o/"]


def native_text(raw):
    require(len(raw) >= 64, "short profile ELF")
    head = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    require(head[0] == b"\x7fELF\x02\x01\x01" + bytes(9)
            and head[1:4] == (1, 62, 1), "profile ELF target differs")
    offset, count, names = head[6], head[12], head[13]
    require(head[8] == 64 and head[11] == 64 and 0 < count <= 1024 and names < count
            and offset + count * 64 <= len(raw), "profile ELF sections differ")
    sections = [struct.unpack_from("<IIQQQQIIQQ", raw, offset + 64 * i) for i in range(count)]
    def payload(row):
        require(row[1] != 8 and row[4] + row[5] <= len(raw), "profile section outside file")
        return raw[row[4]:row[4] + row[5]]
    def string(table, start):
        require(start < len(table) and b"\0" in table[start:], "profile string table differs")
        return table[start:table.index(0, start)].decode("ascii")
    strings = payload(sections[names]); table = {}
    for i, row in enumerate(sections):
        name = string(strings, row[0])
        require(name not in table, "duplicate profile section")
        table[name] = (i, row)
        require(row[1] not in (4, 9) or row[5] == 0, "profile relocations are forbidden")
    require(".text" in table and ".symtab" in table, "profile text or symbols absent")
    text_index, text_row = table[".text"]
    require(text_row[1:3] == (1, 6), "profile text flags differ")
    symbols = table[".symtab"][1]
    require(symbols[9] == 24 and symbols[5] % 24 == 0 and symbols[6] < count,
            "profile symbol geometry differs")
    names = payload(sections[symbols[6]]); public = []; values = payload(symbols)
    for at in range(0, len(values), 24):
        name, info, _, section, value, size = struct.unpack_from("<IBBHQQ", values, at)
        name = string(names, name)
        require(not name or section != 0, "profile has an undefined import")
        if info >> 4 == 1 and section:
            require(section == text_index and value + size <= text_row[5], "profile export outside text")
            public.append(name)
    require(public == [SYMBOL], "profile public symbol roster differs")
    return payload(text_row)


def inspect_archive(raw):
    require(identity(raw) == ARCHIVE, "fixed qualified profile archive identity differs")
    obj = archive_member(raw)
    require(identity(obj) == OBJECT, "fixed profile object identity differs")
    text = native_text(obj)
    return {"archive": identity(raw), "object": identity(obj), "text": identity(text),
            "member": "profile.o", "symbol": SYMBOL, "undefined_imports": [], "relocations": 0}


def fresh_output(output, root=ROOT):
    path = Path(output).absolute()
    require(path.resolve() == path and not path.exists() and not path.is_symlink()
            and not path.is_relative_to(root), "fresh canonical external output directory required")
    return path


LOADED = Path(__file__).read_bytes()


def build(output, compiler=None):
    from hia.tools.toolchain import build_native
    out = fresh_output(output)
    require(read_file(ROOT / PREFIX / "build.py") == LOADED, "loaded builder changed")
    compiler = Path(compiler or os.environ["HIA_NATIVE_COMPILER"]).absolute()
    compiler_raw = read_file(compiler)
    require(identity(compiler_raw) == COMPILER, "sealed profile compiler identity differs")
    sources = capture(ROOT, INPUTS); modes = source_modes(ROOT, INPUTS)
    for name, expected in SOURCE_PINS.items():
        require(sources[name]["sha256"] == expected, "retained profile source pin differs: " + name)
    out.mkdir(parents=True)
    report = {"schema": "trnm.executor-profile.static-build.v1", "status": "FAIL",
              "source_map": sources, "source_modes": modes, "compiler": COMPILER,
              "commands": [], "native_execution_claimed": False, "whole_chain_native": False}
    def command(name, argv):
        argv = list(map(str, argv))
        value = subprocess.run(argv, cwd=ROOT, capture_output=True, timeout=120)
        row = {"name": name, "argv": argv, "returncode": value.returncode}
        for stream in ("stdout", "stderr"):
            raw = getattr(value, stream); filename = name + "." + stream + ".raw"
            (out / filename).write_bytes(raw); row[stream] = {"path": filename, **identity(raw)}
        report["commands"].append(row)
        require(value.returncode == 0, name + " failed; see retained streams")
        return value.stdout
    try:
        command("preflight", ["bash", "scripts/project-preflight.sh", "--dev"])
        receipt, core = build_native(ROOT / SOURCE, out / "original.o", kind="object",
                                     byte_exports=("f0",), backend="selfhost", compiler=compiler,
                                     compiler_sha256=COMPILER["sha256"])
        (out / "build-receipt.json").write_bytes(encoded(receipt))
        (out / "core.json").write_bytes(encoded(core))
        claims = receipt["claims"]
        require(receipt.get("ok") is True and len(core["functions"]) == 48
                and claims.get("direct_machine_code") is True and claims.get("self_hosted") is True
                and claims.get("python_emitter_used") is False and claims.get("fallback_used") is False,
                "genuine 48-function Selfhost emission required")
        obj = out / "profile.o"; archive = out / ARCHIVE_NAME
        command("export", ["objcopy", "--redefine-sym", "f0=" + SYMBOL,
                           "--keep-global-symbol=" + SYMBOL, out / "original.o", obj])
        require(command("undefined", ["nm", "--undefined-only", obj]) == b"", "unexpected native import")
        public = command("symbols", ["nm", "--defined-only", "--extern-only", obj]).decode().splitlines()
        require([line.split()[-1] for line in public] == [SYMBOL], "unexpected native symbol")
        require(b"There are no relocations" in command("relocations", ["readelf", "-rW", obj]),
                "unexpected native relocations")
        command("archive", ["ar", "crsD", archive, obj])
        require(command("members", ["ar", "t", archive]) == b"profile.o\n", "unexpected native member")
        report["native"] = inspect_archive(read_file(archive))
        require(capture(ROOT, INPUTS) == sources and source_modes(ROOT, INPUTS) == modes
                and read_file(compiler) == compiler_raw, "profile source or compiler changed during emission")
        report["archive_path"] = str(archive)
        report["status"] = "EMITTED_AND_VALIDATED_SELFHOST_EXECUTOR_ARCHIVE"
        return report
    finally:
        (out / "result.json").write_bytes(encoded(report))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--compiler", type=Path)
    args = parser.parse_args()
    result = build(args.output, args.compiler)
    print(json.dumps({"status": result["status"], "archive": result["archive_path"]}))
