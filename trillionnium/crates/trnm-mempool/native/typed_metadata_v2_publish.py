"""Publish the ordinary M05 phased candidate using the pinned existing HIA builder.

Creates a new archive and source manifest; it never edits a retained publication.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[4]
CRATE = ROOT / "trillionnium/crates/trnm-mempool"
SOURCE = ROOT / "hia/src/mempool/typed_phases_v2.hepta"
COMPILER_SHA = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
SYMBOL = "trnm_mempool_typed_phase_hia_v2"


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path):
    path = Path(path)
    if not path.is_absolute() or path.resolve(strict=True) != path:
        raise ValueError("Noncanonical typed metadata publication source")
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("Typed metadata source must be a single regular file")
    raw = path.read_bytes()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    if any(getattr(before, field) != getattr(after, field) for field in fields):
        raise ValueError("Typed metadata source changed while reading")
    return raw


def roster():
    source = read(CRATE / "typed_metadata_build.rs").decode()
    blocks = re.findall(r"const SOURCES: &\[&str\] = &\[(.*?)\n    \];", source, re.S)
    if len(blocks) != 1:
        raise ValueError("Ambiguous typed metadata build roster")
    names = re.findall(r'"([a-zA-Z0-9_./-]+)"', blocks[0])
    if names != sorted(set(names)) or len(names) < 15:
        raise ValueError("Invalid typed metadata build roster")
    for name in names:
        if Path(name).is_absolute() or ".." in Path(name).parts or Path(name).as_posix() != name:
            raise ValueError("Noncanonical typed metadata roster path")
    return names


def source_map():
    manifest = json.loads(read(ROOT / "hia/components.json"))
    relative = SOURCE.relative_to(ROOT / "hia").as_posix()
    if manifest["includes"].get(relative, []) != []:
        raise ValueError("Typed phases must remain a standalone owned source")
    return {name: identity(read(ROOT / name)) for name in roster()}


def put(path, raw):
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if read(Path(path)) != raw:
        raise ValueError("Typed metadata publication readback differs")


def build(output, compiler):
    output = Path(output).absolute()
    compiler = Path(compiler).absolute()
    if output.resolve() != output or output.is_relative_to(ROOT) or output.exists():
        raise ValueError("A fresh external publication directory is required")
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    before = source_map()
    if identity(read(compiler))["sha256"] != COMPILER_SHA:
        raise ValueError("Typed metadata native compiler pin differs")
    output.mkdir(mode=0o700)
    sys.path.insert(0, str(ROOT))
    from hia.tools.toolchain import build_native
    obj = output / "phase.o"
    receipt, document = build_native(SOURCE, obj, byte_exports=("f0",), kind="object",
                                    backend="selfhost", compiler=compiler,
                                    compiler_sha256=COMPILER_SHA)
    commands = []

    def run(argv):
        result = subprocess.run([str(x) for x in argv], cwd=ROOT, capture_output=True,
                                timeout=60, env=dict(os.environ, LC_ALL="C"))
        index = len(commands)
        put(output / f"command-{index}.stdout", result.stdout)
        put(output / f"command-{index}.stderr", result.stderr)
        commands.append({"argv": [str(x) for x in argv], "returncode": result.returncode,
                         "stdout": identity(result.stdout), "stderr": identity(result.stderr)})
        if result.returncode:
            raise ValueError("Typed metadata archive tool failed")
        return result.stdout.decode("latin-1")

    def symbols(path):
        return sorted(tuple(line.split()[-2:]) for line in run(["nm", "-g", path]).splitlines())

    if symbols(obj) != [("T", "f0")]:
        raise ValueError("Typed metadata object has unexpected exports or imports")
    if "There are no relocations in this file." not in run(["readelf", "-rW", obj]):
        raise ValueError("Typed metadata object has relocations")
    renamed = output / "typed_phase_v2.o"
    run(["objcopy", "--redefine-sym", "f0=" + SYMBOL, obj, renamed])
    if symbols(renamed) != [("T", SYMBOL)]:
        raise ValueError("Typed metadata entry symbol differs")
    archive = output / "libtrnm_mempool_typed_phases_v2.a"
    run(["ar", "rcsD", archive, renamed])
    if run(["ar", "t", archive]).splitlines() != [renamed.name]:
        raise ValueError("Typed metadata archive member differs")
    if run(["ar", "p", archive, renamed.name]).encode("latin-1") != read(renamed):
        raise ValueError("Typed metadata archive member bytes differ")
    if before != source_map():
        raise ValueError("Typed metadata source interval changed")
    raw = read(archive)
    artifact = identity(raw)
    manifest = ("trnm-mempool-typed-phases-selfhost-v2\ncompiler " + COMPILER_SHA +
                f"\narchive {artifact['bytes']} {artifact['sha256']}\n" +
                "".join(f"source {value['bytes']} {value['sha256']} {name}\n"
                        for name, value in before.items()))
    put(CRATE / "native/typed_metadata_v2_selfhost.hex", raw.hex().encode())
    put(CRATE / "native/typed_metadata_v2_selfhost.manifest", manifest.encode())
    put(output / "receipt.json", (json.dumps({"status": "INSTALLED_NOT_EXECUTED",
        "build_receipt": receipt, "functions": [fn["name"] for fn in document["functions"]],
        "sources": before, "object": identity(read(obj)), "archive": artifact,
        "commands": commands, "production_activation": False}, indent=2) + "\n").encode())
    print(json.dumps({"status": "INSTALLED_NOT_EXECUTED", "archive": artifact}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--compiler", required=True, type=Path)
    args = parser.parse_args()
    build(args.out, args.compiler)
