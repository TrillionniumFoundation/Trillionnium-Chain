"""Standalone Linux x86-64 TCP frame qualification; never activates Node."""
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
SOURCE = ROOT / "trillionnium/crates/trnm-pon-node/src/ingress.rs"
BASE = "4e6de45cde63be5df266388683c2470d046eb5bd"
INGRESS_SHA = "e8a0c96ac18c53f04143559f8ce93a44e6a1b55b5642a76060b6788ff9e5b964"
ORACLE_SHA = "f8086a181a335b4c1b76ae9738d88b396367601a165150ed1378cfa3d6cc1275"
SLOW_SHA = "23a6ed3b2fcd7f1f8e96f4db6fdb9b435cbe60f7c07e2f878f92648108ae1f5d"
COMPILER_SHA = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
FILES = ("step.hepta", "frame_io.rs", "linux_x64.S", "ingress-original-exact.rs",
         "ingress-slow-original-exact.rs", "qualify.py", "CONTRACT.md")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def capture(argv, timeout=120):
    result = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, check=True)
    return {"argv": [str(a) for a in argv], "stdout": result.stdout, "stderr": result.stderr,
            "returncode": result.returncode}


def verify_original():
    if digest(SOURCE) != INGRESS_SHA:
        raise ValueError("Published ingress source changed; rebind and review before qualification")
    original = SOURCE.read_text()
    i = original.index("fn read_exact_deadline(")
    j = original.index("\nfn ", original.index("fn write_frame_deadline(") + 3)
    block = original[i:j].rstrip() + "\n"
    i = original.index("fn test_slow_partial_frame_cannot_extend_the_absolute_deadline()")
    j = original.index("\n    fn pending_packet", i)
    fixture = original[i:j].rstrip() + "\n"
    for name, expected, data in (
        ("ingress-original-exact.rs", ORACLE_SHA, block),
        ("ingress-slow-original-exact.rs", SLOW_SHA, fixture),
    ):
        p = HERE / name
        if not p.read_bytes() == data.encode() or digest(p) != expected:
            raise ValueError(f"Retained original differs: {name}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--rustc", type=Path, required=True)
    args = parser.parse_args()
    if not args.out.is_absolute() or not args.rustc.is_absolute() or not args.compiler.is_absolute():
        parser.error("Use absolute explicit output and executable paths")
    if digest(args.compiler) != COMPILER_SHA:
        raise ValueError("Compiler differs from locked selfhost")
    output = args.out.resolve()
    if output.is_relative_to(ROOT):
        raise ValueError("Use a fresh output directory outside the source checkout")
    output.mkdir()
    verify_original()
    prior = {f: digest(HERE / f) for f in FILES}
    rust = capture([str(args.rustc), "-V"])
    if not rust["stdout"].startswith("rustc 1.95.0 "):
        raise ValueError("Pinned Rust 1.95.0 required")
    sys.path.insert(0, str(ROOT))
    from hia.tools.toolchain import build_native
    commands = [rust]
    transport = output / "linux_x64.o"
    commands.append(capture(["cc", "-c", str(HERE / "linux_x64.S"), "-o", str(transport)]))
    backends = {}
    for backend in ("direct", "selfhost"):
        obj = output / (backend + ".o")
        kw = ({} if backend == "direct" else
              {"compiler": args.compiler, "compiler_sha256": COMPILER_SHA})
        receipt, provenance = build_native(HERE / "step.hepta", obj, byte_exports=("f0",),
                                           kind="object", backend=backend, **kw)
        (output / (backend + "-receipt.json")).write_text(json.dumps(receipt, indent=2) + "\n")
        (output / (backend + "-provenance.json")).write_text(json.dumps(provenance, indent=2) + "\n")
        symbols = capture(["nm", "-g", str(obj)])
        inv = [(row.split()[-2], row.split()[-1]) for row in symbols["stdout"].splitlines()]
        want = [("T", "f0")] if backend == "selfhost" else [("T", "f0"), ("U", "abort")]
        if sorted(inv) != sorted(want):
            raise ValueError(f"Unexpected {backend} globals: {inv}")
        test_bin = output / (backend + "-tests")
        commands.append(capture([str(args.rustc), "--edition=2024", "--test",
            str(HERE / "frame_io.rs"), "-C", "link-arg=" + str(obj),
            "-C", "link-arg=" + str(transport), "-o", str(test_bin)]))
        test = capture([str(test_bin), "--test-threads=1", "--nocapture"])
        if "10 passed; 0 failed; 0 ignored" not in test["stdout"]:
            raise ValueError("Unexpected standalone test roster")
        backends[backend] = {"object_sha256": digest(obj), "executable_sha256": digest(test_bin),
                             "symbols": symbols, "tests": test}
    verify_original()
    if prior != {f: digest(HERE / f) for f in FILES}:
        raise ValueError("Source changed in qualification interval")
    report = {"source_reference": BASE, "ingress_sha256": INGRESS_SHA,
              "source_sha256": prior, "compiler_sha256": digest(args.compiler),
              "commands": commands, "backends": backends, "production_activation": False,
              "whole_chain_native": False, "node_integration_complete": False,
              "retirement_accepted": False, "transport_sha256": digest(transport)}
    (output / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    print("PASS: exact source, direct and selfhost 10/10 tests; standalone only")


if __name__ == "__main__":
    main()
