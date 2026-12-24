"""Reproduce the one-entry static archive; emission does not establish caller parity."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "hia/src/crypto/fixed_hash32_text.hepta"
COMPILER_SHA = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
PINS = {
    "fixed_hash32_text.original.o": (4800, "f5c99fa072cd4d1e37fcb920b5d5e08278aa094b6dc6302e31aaa6e431afa779"),
    "fixed_hash32_text.o": (4824, "dc8c75d94c6e31162f1328ede5427e72d94e70d01049b938f9a61c4bd98a5a38"),
    "libtrnm_manifest_hash32_hia.a": (5070, "c5d615ed06aec35174818f37e4894facb71009f07f1ced7f1a4b03736e5a4cf5"),
}


def identity(raw):
    return len(raw), hashlib.sha256(raw).hexdigest()


def check(path):
    if path.is_symlink() or identity(path.read_bytes()) != PINS[path.name]:
        raise ValueError("static artifact identity differs: " + path.name)


def command(*args):
    return subprocess.run(args, check=True, capture_output=True, timeout=30).stdout


def build(output, compiler):
    output = Path(output).absolute()
    if output.exists() or output.is_symlink() or ROOT in output.parents:
        raise ValueError("output must be a new external directory")
    if output.parent.resolve() != output.parent:
        raise ValueError("linked output path")
    output.mkdir(mode=0o700)
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    sys.path.insert(0, str(ROOT))
    from hia.tools.toolchain import build_native
    original = output / "fixed_hash32_text.original.o"
    receipt, _ = build_native(
        SOURCE, original, byte_exports=("f0",), kind="object",
        backend="selfhost", compiler=compiler, compiler_sha256=COMPILER_SHA,
    )
    check(original)
    renamed = output / "fixed_hash32_text.o"
    command("objcopy", "--redefine-sym", "f0=trnm_manifest_hash32_hia_v1", original, renamed)
    check(renamed)
    if command("nm", "-g", renamed).decode().split() != [
        "0000000000000000", "T", "trnm_manifest_hash32_hia_v1"
    ] or command("nm", "--undefined-only", renamed):
        raise ValueError("native object symbol closure differs")
    archive = output / "libtrnm_manifest_hash32_hia.a"
    command("ar", "crsD", archive, renamed)
    check(archive)
    if command("ar", "t", archive).decode().splitlines() != [renamed.name]:
        raise ValueError("native archive member roster differs")
    if command("ar", "p", archive, renamed.name) != renamed.read_bytes():
        raise ValueError("native archive member identity differs")
    expected = ROOT / "trillionnium/crates/trnm-data-availability/native/manifest_hash32_selfhost.hex"
    if expected.is_symlink() or expected.read_bytes() != (archive.read_bytes().hex() + "\n").encode():
        raise ValueError("tracked static archive identity differs")
    public = {k: receipt[k] for k in (
        "compiler_sha256", "compiler_wire_sha256", "object_sha256", "chain_migration"
    )}
    public.update(schema="trnm.manifest.hash32.static.v1", artifacts=PINS,
                  status="emitted_not_executed", production_activation=False)
    (output / "receipt.json").write_text(json.dumps(public, sort_keys=True, indent=2) + "\n")
    print(json.dumps(public, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--compiler", required=True)
    args = parser.parse_args()
    build(args.output, args.compiler)
