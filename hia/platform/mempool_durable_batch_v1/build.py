"""Build a source-bound, callable native HIA static archive; never execute Rust."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SYMBOL = "trnm_mempool_durable_batch_hia_v1"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
SOURCES = ("batch.hepta", "abi.h", "build.py", "consumer.rs")


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def build(output, *, compiler=None):
    output = Path(output).absolute()
    if (output.resolve() != output or output.is_relative_to(ROOT.resolve())
            or output.exists() or output.is_symlink()):
        raise ValueError("Fresh output directory outside the repository required")
    output.mkdir(parents=True)
    before = {name: identity(HERE / name) for name in SOURCES}
    sys.path.insert(0, str(ROOT))
    from hia.tools.toolchain import build_native
    original, renamed = output / "batch.o", output / "mempool_batch.o"
    compiler = compiler or os.environ.get("HIA_NATIVE_COMPILER")
    if not compiler:
        raise ValueError("Pinned native compiler required")
    receipt, _ = build_native(HERE / "batch.hepta", original, kind="object", backend="selfhost",
                             compiler=compiler, compiler_sha256=COMPILER_SHA256, byte_exports=("f0",))
    subprocess.run(["objcopy", "--redefine-sym", "f0=" + SYMBOL, str(original), str(renamed)],
                   check=True, capture_output=True, timeout=30)
    symbols = subprocess.check_output(["nm", "-g", str(renamed)], text=True, timeout=15)
    if [row.split()[-2:] for row in symbols.splitlines()] != [["T", SYMBOL]]:
        raise ValueError("Static object import/export inventory differs")
    archive = output / "libtrnm_mempool_durable_batch_v1.a"
    subprocess.run(["ar", "rcsD", str(archive), str(renamed)], check=True, capture_output=True, timeout=15)
    members = subprocess.check_output(["ar", "t", str(archive)], text=True, timeout=15).splitlines()
    if members != [renamed.name] or before != {name: identity(HERE / name) for name in SOURCES}:
        raise ValueError("Static source/member interval differs")
    result = {"schema": "trnm-mempool-durable-batch-static-v1", "status": "BUILT_NOT_EXECUTED",
              "source": before, "compiler_sha256": COMPILER_SHA256, "build": receipt,
              "object": identity(renamed), "archive": identity(archive), "symbol": SYMBOL,
              "undefined_symbols": [], "whole_chain_native": False, "production_activation": False}
    (output / "manifest.json").write_text(json.dumps(result, indent=2) + "\n")
    return archive, result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--compiler")
    args = parser.parse_args()
    archive, receipt = build(args.out, compiler=args.compiler)
    print(json.dumps({"archive": str(archive), "sha256": receipt["archive"]["sha256"],
                      "status": receipt["status"]}))


if __name__ == "__main__":
    main()
