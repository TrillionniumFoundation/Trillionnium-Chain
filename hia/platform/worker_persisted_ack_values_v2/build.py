"""Build standalone genuine HIA persisted-Ack kernels without a runtime fallback."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from hia.tools.generate_worker_persisted_ack_values_v2 import generate
from hia.tools.toolchain import HIA_ROOT, build_native


def identity(path):
    data = Path(path).read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def build(directory, backend="selfhost"):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    export_map = directory / "owned.map"
    export_map.write_bytes(b"{\n  global: f0;\n  local: *;\n};\n")
    products = {}
    generated = generate(HIA_ROOT)
    for role in ("normalize", "select", "measure"):
        stem = "persisted_ack_" + role + "_v2"
        source = HIA_ROOT / "src/worker_agent" / (stem + ".hepta")
        if source.read_bytes() != generated[source.name].encode():
            raise ValueError("Generated dynamic HIA source changed: " + role)
        options = {}
        if backend == "selfhost":
            options = {"compiler": os.environ.get("HIA_NATIVE_COMPILER"),
                       "compiler_sha256": os.environ.get("HIA_NATIVE_COMPILER_SHA256")}
        obj = directory / (role + ".o")
        receipt, document = build_native(source, obj, byte_exports=("f0",),
                                         kind="object", backend=backend, **options)
        shared = directory / (role + ".so")
        argv = ["ld", "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
                "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both",
                "--version-script=" + str(export_map), str(obj), "-lc", "-o", str(shared)]
        result = subprocess.run(argv, capture_output=True, timeout=30)
        (directory / (role + "-link.stdout.raw")).write_bytes(result.stdout)
        (directory / (role + "-link.stderr.raw")).write_bytes(result.stderr)
        if result.returncode or result.stdout or result.stderr:
            raise RuntimeError("Ordinary native link failed: " + role)
        from hepta.elf_shared_abi import inspect_owned_shared_elf
        inspect_owned_shared_elf(shared.read_bytes(), ("f0",))
        if backend == "selfhost":
            from hia.platform.worker_journal_write.contract import elf
            _, object_sections, _, _ = elf(obj.read_bytes())
            _, linked_sections, _, _ = elf(shared.read_bytes())
            if object_sections[".text"]["data"] != linked_sections[".text"]["data"]:
                raise AssertionError("Ordinary link changed genuine HIA instructions")
        proof = {
            "schema": "trnm.worker-persisted-ack-values-build.v2", "role": role,
            "backend": backend, "native_build": receipt, "object": identity(obj),
            "shared": identity(shared), "function_count": len(document["functions"]),
            "export_map": identity(export_map),
            "link": {"argv": argv, "returncode": result.returncode},
            "runtime_business_logic": "genuine HIA",
            "native_execution_qualified": False, "original_panic_equivalence": False,
            "worker_integrated": False, "production_activation": False,
        }
        (directory / (role + "-build.json")).write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n")
        products[role] = {"path": str(shared), "identity": identity(shared)}
    return products


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--backend", choices=("direct", "selfhost"), default="selfhost")
    args = parser.parse_args()
    print(json.dumps(build(args.output, args.backend), sort_keys=True))


if __name__ == "__main__":
    main()
