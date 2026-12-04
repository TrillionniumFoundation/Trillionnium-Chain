"""Link the unchanged HIA local guard into a standalone Linux x86-64 CLI."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys

from hia.platform.build import Build as PinnedBuild, sha256
from hia.tools.toolchain import HIA_ROOT, build_native, checked_source

HERE = Path(__file__).resolve().parent
GUARD = HIA_ROOT / "src/control_plane/guard.hepta"
ADAPTER = HERE / "linux_x86_64.S"
BSS = 0x510018
BUILD_SECONDS = 30


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": sha256(raw)}


def inspect_static(raw):
    """Admit only the exact static RX text, RW anonymous BSS and NX stack shape."""
    require(len(raw) >= 64, "Truncated ELF header")
    hdr = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    _, kind, machine, version, entry, phoff, shoff, flags, hsize, phsize, phnum, shsize, shnum, shstr = hdr
    require(hdr[0][:7] == b"\x7fELF\x02\x01\x01" and (kind, machine, version, flags) == (2, 62, 1, 0),
            "Expected ET_EXEC Linux x86-64 little-endian ELF")
    require((hsize, phoff, phsize, phnum, shsize, shnum) == (64, 64, 56, 4, 64, 6)
            and 0 < shstr < shnum and shoff + shnum * shsize == len(raw), "Unexpected ELF header roster")
    hdrs = [struct.unpack_from("<IIQQQQQQ", raw, phoff + n * phsize) for n in range(phnum)]
    head, text, bss, stack = hdrs
    require(head == (1, 4, 0, 0x400000, 0x400000, 288, 288, 4096)
            and stack == (0x6474E551, 6, 0, 0, 0, 0, 0, 16), "Unexpected headers or GNU stack")
    require(text[:5] == (1, 5, 4096, entry, entry) and entry == 0x401000
            and 0 < text[5] == text[6] and text[7] == 4096 and text[2] + text[5] < shoff, "Unexpected RX text")
    require(bss[:3] == (1, 6, 0) and bss[3] == bss[4] == ((entry + text[6] + 4095) & ~4095)
            and bss[5:] == (0, BSS, 4096), "Unexpected RW zero-backed BSS")
    shapes = [struct.unpack_from("<IIQQQQIIQQ", raw, shoff + n * shsize) for n in range(shnum)]
    names_at, names_n = shapes[shstr][4:6]
    require(names_at + names_n <= shoff, "Invalid section names extent")
    names = raw[names_at:names_at + names_n]
    sections = {}
    for row in shapes:
        at = row[0]
        require(at < len(names) and b"\0" in names[at:], "Invalid section name")
        name = names[at:names.index(b"\0", at)]
        require(name not in sections and (row[1] == 8 or row[4] + row[5] <= shoff), "Invalid section")
        sections[name] = row
    require(set(sections) == {b"", b".text", b".bss", b".symtab", b".strtab", b".shstrtab"},
            "Unexpected section; dynamic and relocation sections are not admitted")
    require(sections[b".text"][1:6] == (1, 6, entry, 4096, text[5])
            and sections[b".bss"][1:4] == (8, 3, bss[3]) and sections[b".bss"][5] == BSS,
            "Executable or zeroed section does not bind its segment")
    return {"format": "ELF64LE", "machine": "x86_64", "entry": entry, "code_bytes": text[5],
            "anonymous_bss_bytes": BSS, "dynamic_linker": False, "relocation_sections": False,
            "runtime_host_guard_proxy": False, "stack_executable": False}


def build(output):
    output = output.absolute()
    require(output.resolve() == output and HIA_ROOT.parent not in (output, *output.parents),
            "Use a fresh physical output directory outside the repository")
    output.mkdir(mode=0o700)
    pin = PinnedBuild(output / "pin")
    sys.path.insert(0, str(pin.toolchain))
    from hepta.object_symbols import inspect_object_symbols

    _, _, _, _, includes = checked_source(GUARD)
    paths = {p: {"bytes": len(raw), "sha256": sha256(raw)} for p, raw in includes}
    for p in (Path(__file__).resolve(), ADAPTER, HIA_ROOT / "platform/build.py",
              HIA_ROOT / "tools/toolchain.py", HIA_ROOT / "toolchain.lock.json", HERE / "README.md"):
        paths[p] = identity(p)
    tools = {}
    for name in ("as", "ld"):
        path = shutil.which(name)
        require(path is not None, "GNU " + name + " is required")
        path = Path(path).resolve(strict=True)
        tools[name] = {"path": str(path), **identity(path)}

    objects = output / "objects"
    objects.mkdir(mode=0o700)
    guard = objects / "guard.o"
    receipt, _ = build_native(GUARD, guard, backend="selfhost", byte_exports=("f0",), kind="object",
                              compiler=str(pin.compiler_path), compiler_sha256=pin.binding["compiler_sha256"])
    imports = inspect_object_symbols(guard.read_bytes(), "ELF64", 62)
    require(imports["defined"] == {"f0"} and imports["undefined"] == {"calloc", "free"},
            "Guard must import only the two mechanical allocator functions")
    adapter = objects / "linux.o"
    image = output / "control-guard"
    commands = [
        [tools["as"]["path"], "--64", "-o", str(adapter), str(ADAPTER)],
        [tools["ld"]["path"], "-m", "elf_x86_64", "-static", "--no-undefined", "--build-id=none",
         "-z", "noexecstack", "-z", "separate-code", "-o", str(image), str(adapter), str(guard)],
    ]
    stages = []
    for index, command in enumerate(commands):
        result = subprocess.run(command, cwd=objects, env={}, stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=BUILD_SECONDS, check=False)
        (output / f"stage-{index}.stdout.raw").write_bytes(result.stdout)
        (output / f"stage-{index}.stderr.raw").write_bytes(result.stderr)
        stages.append({"argv": command, "exit_code": result.returncode})
        require((result.returncode, result.stdout, result.stderr) == (0, b"", b""), "Assembler or linker refused")
        if index == 0:
            symbols = inspect_object_symbols(adapter.read_bytes(), "ELF64", 62)
            require(symbols["defined"] == {"_start", "calloc", "free"} and symbols["undefined"] == {"f0"},
                    "Mechanical adapter symbol roster differs")
    elf = inspect_static(image.read_bytes())
    pin.check_pin()
    require(all(identity(path) == expected for path, expected in paths.items()), "Build source changed")
    require(all(identity(Path(p["path"])) == {n: p[n] for n in ("sha256", "bytes")} for p in tools.values()),
            "Host build tool changed")
    require(sha256(guard.read_bytes()) == receipt["object_sha256"], "HIA object changed")
    report = {"schema": "trnm.hia.control-guard-offline-cli.build.v1", "backend": "selfhost_elf-object",
              "executable": {**identity(image), **elf}, "native_guard": receipt,
              "mechanical_linux_isa_adapter": identity(adapter), "host_build_tools": tools, "stages": stages,
              "sources": {str(p.relative_to(HIA_ROOT)): expected for p, expected in paths.items()},
              "pure_hia_executable": False, "stock_flat_guard_supported": False,
              "production_authority": False}
    (output / "build.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.output)["executable"], sort_keys=True))


if __name__ == "__main__":
    main()
