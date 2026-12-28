"""Produce direct and selfhost archives from the terminal-GC HIA source."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
SYMBOL = "trnm_mempool_terminal_gc_hia_v1"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
FUNCTIONS = ("f0", "gc_validate", "gc_rows_validate", "gc_scan", "gc_terminal", "gc_word", "gc_store")
PREFIX = "hia/platform/mempool_terminal_gc_v1/"
INPUTS = tuple(PREFIX + name for name in (
    "decision.hepta", "static_build.py", "bridge.h", "bridge.rs", "original_oracle.py",
    "c_consumer.c", "rust_consumer.rs", "fault_provider.c",
    "c_fault_consumer.c", "rust_fault_consumer.rs", "README.md")) + (
    "hia/tests/test_mempool_terminal_gc.py", "hia/tools/toolchain.py",
    "hia/toolchain.lock.json", "hia/components.json", "rust-toolchain.toml",
    "trillionnium/crates/trnm-pon-node/src/store/mempool.rs")


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def snapshot():
    return {name: identity((ROOT / name).read_bytes()) for name in INPUTS}


def build(output, compiler=None):
    from hia.tools.toolchain import build_native
    out = Path(output).absolute()
    if out.resolve() != out or out.exists() or out.is_relative_to(ROOT):
        raise ValueError("fresh external output directory required")
    subprocess.run(["bash", "scripts/project-preflight.sh", "--dev"], cwd=ROOT, check=True, capture_output=True)
    compiler = Path(compiler or os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
    compiler_pin = identity(compiler.read_bytes())
    if compiler_pin != {"bytes": 673903, "sha256": COMPILER_SHA256}:
        raise ValueError("sealed native compiler identity differs")
    from hia.platform.mempool_terminal_gc_v1.original_oracle import extract, SOURCE
    extract((ROOT / SOURCE).read_bytes())
    inputs = snapshot()
    out.mkdir(parents=True)
    result = {"schema": "trnm.mempool-terminal-gc.static-build.v1", "status": "FAIL",
              "source_map": inputs, "compiler": compiler_pin, "backends": {},
              "sqlite_writer_integrated": False, "production_activation": False}
    commands = []

    def run(argv):
        proc = subprocess.run(list(map(str, argv)), capture_output=True, timeout=120)
        index = len(commands)
        row = {"argv": list(map(str, argv)), "returncode": proc.returncode}
        for stream in ("stdout", "stderr"):
            raw = getattr(proc, stream)
            name = f"command-{index:02}.{stream}.raw"
            (out / name).write_bytes(raw)
            row[stream] = {"file": name, **identity(raw)}
        commands.append(row)
        if proc.returncode:
            raise RuntimeError(proc.stderr.decode(errors="replace"))
        return proc.stdout

    try:
        for backend in ("direct", "selfhost"):
            original = out / (backend + "-original.o")
            obj = out / (backend + ".o")
            options = {} if backend == "direct" else {
                "compiler": compiler, "compiler_sha256": COMPILER_SHA256}
            emission, core = build_native(HERE / "decision.hepta", original, kind="object",
                                          byte_exports=("f0",), backend=backend, **options)
            if tuple(fn["name"] for fn in core["functions"]) != FUNCTIONS:
                raise ValueError("unexpected HIA function roster")
            claims = emission["claims"]
            if claims.get("fallback_used") or not claims["direct_machine_code"]:
                raise ValueError("native emission required")
            if backend == "selfhost" and (not claims["self_hosted"] or claims["python_emitter_used"]):
                raise ValueError("selfhost emission required")
            run(["objcopy", "--redefine-sym", "f0=" + SYMBOL, "--keep-global-symbol=" + SYMBOL, original, obj])
            undefined = [line.split()[-1] for line in run(["nm", "--undefined-only", obj]).decode().splitlines()]
            if undefined != ([] if backend == "selfhost" else ["abort"]):
                raise ValueError("native GC import roster differs")
            public = [line.split()[-1] for line in run(["nm", "--defined-only", "--extern-only", obj]).decode().splitlines()]
            if public != [SYMBOL]:
                raise ValueError("unexpected public archive symbols")
            relocations = run(["readelf", "-rW", obj]).decode()
            if backend == "selfhost":
                if "There are no relocations" not in relocations:
                    raise ValueError("Selfhost GC object contains relocations")
            else:
                rows = [line.split() for line in relocations.splitlines()
                        if re.match(r"^[0-9a-f]{16} ", line)]
                allowed = {"abort", *("__hia_native_fn_" + str(k) for k in range(len(FUNCTIONS)))}
                if not rows or any(row[2] != "R_X86_64_PLT32" or row[4] not in allowed for row in rows):
                    raise ValueError("Direct comparison object relocation roster differs")
            archive = out / ("libtrnm_mempool_terminal_gc_" + backend + ".a")
            run(["ar", "crsD", archive, obj])
            if run(["ar", "t", archive]).decode().splitlines() != [obj.name]:
                raise ValueError("archive member differs")
            result["backends"][backend] = {
                "object": {"path": str(obj), **identity(obj.read_bytes())},
                "archive": {"path": str(archive), **identity(archive.read_bytes())},
                "public_symbols": public, "undefined_symbols": undefined,
                "production_archive": backend == "selfhost", "emission": emission,
            }
        if snapshot() != inputs or identity(compiler.read_bytes()) != compiler_pin:
            raise ValueError("captured source/compiler changed during build")
        result["status"] = "PASS_NATIVE_TERMINAL_GC_ARCHIVES"
        return result
    finally:
        result["commands"] = commands
        (out / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--compiler")
    args = parser.parse_args()
    receipt = build(args.output, args.compiler)
    print(json.dumps({"status": receipt["status"], "output": str(args.output)}))
