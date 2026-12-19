"""Build the standalone unsigned HIA entry with unchanged pinned compilers."""
from __future__ import annotations
import argparse
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time

COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"


def ident(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def build(repository, output, backend, compiler):
    repository = Path(repository).resolve(strict=True)
    staged = Path(__file__).resolve().parents[3]
    source = staged / "hia/src/release_bundle/release_unsigned_full_v1.hepta"
    generator = staged / "hia/tools/generate_release_unsigned_full_v1.py"
    spec = importlib.util.spec_from_file_location("full_release_generator", generator)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    expected, provenance = module.generate(repository / "hia")
    raw = source.read_bytes()
    if raw != expected.encode():
        raise ValueError("Generated HIA source changed")
    sys.path.insert(0, str(repository))
    from hia.tools.toolchain import pinned_toolchain
    root, pin = pinned_toolchain()
    from hepta.hia_agent_assembly import assemble_program, render_assembly
    from hepta.object_symbols import inspect_object_symbols
    from hepta.elf_shared_abi import inspect_owned_shared_elf
    program = assemble_program(raw.decode())
    output = Path(output).absolute()
    output.mkdir(parents=True, exist_ok=False)
    proof = {"schema": "trnm.release-unsigned-full-build.v1", "backend": backend,
             "status": "INCOMPLETE", "source": ident(raw), "source_binding": provenance,
             "builder": ident(Path(__file__).read_bytes()), "generator": ident(generator.read_bytes()),
             "core_sha256": program.sha256, "function_count": len(program.as_dict()["functions"]),
             "toolchain": pin, "whole_repository_source_gate": False,
             "ordinary_execution_qualified": False, "unsigned_only": True,
             "callback_quorum_integrated": False, "accept_bundle_integrated": False,
             "whole_crate_qualified": False, "production_activation": False}
    report = output / "build.json"
    report.write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n")
    (output / source.name).write_bytes(raw)
    started = time.monotonic()
    obj = output / "unsigned.o"
    if backend == "direct":
        from hepta.hia_program_native import build_program_machine
        proof["native_build"] = build_program_machine(program, obj, kind="object", linker="ld",
            foreign_buffer_exports=(("f0", 1 << 20),))
        proof["borrowed_buffer_extent_limit"] = 1 << 20
    else:
        executable = Path(compiler).resolve(strict=True)
        compiler_bytes = executable.read_bytes()
        if ident(compiler_bytes)["sha256"] != COMPILER_SHA256:
            raise ValueError("Exact Selfhost compiler differs")
        value = program.as_dict()
        value["module"] = "selfhost_elf"
        wire = render_assembly(value).encode()
        (output / "compiler-input.hia").write_bytes(wire)
        held = os.memfd_create("release-unsigned-full-compiler", os.MFD_ALLOW_SEALING)
        try:
            with os.fdopen(os.dup(held), "wb") as stream:
                stream.write(compiler_bytes)
            os.fchmod(held, 0o500)
            fcntl.fcntl(held, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
            result = subprocess.run(["/proc/self/fd/" + str(held)], input=wire,
                capture_output=True, env={"PATH": ""}, timeout=30, pass_fds=(held,))
        finally:
            os.close(held)
        (output / "compiler.stderr.raw").write_bytes(result.stderr)
        proof["compiler"] = {"identity": ident(compiler_bytes), "input": ident(wire),
                             "returncode": result.returncode}
        if result.returncode or result.stderr:
            report.write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n")
            raise RuntimeError("Selfhost compiler refused source")
        if executable.read_bytes() != compiler_bytes:
            raise RuntimeError("Compiler changed while building")
        obj.write_bytes(result.stdout)
        proof["borrowed_buffer_extent_limit"] = None
    symbols = inspect_object_symbols(obj.read_bytes(), "ELF64", 62)
    expected_definitions = frozenset({"f0", *program.scalar_entrypoints}) if backend == "direct" else frozenset({"f0"})
    expected_imports = {"abort", "memset", "calloc", "free"} if backend == "direct" else {"calloc", "free"}
    if symbols["defined"] != expected_definitions or not symbols["undefined"] <= expected_imports:
        raise ValueError("Unexpected native symbols")
    proof["object_symbols"] = {key: sorted(value) for key, value in symbols.items()}
    exports = output / "owned.map"
    exports.write_text("{\n  global: f0;\n  local: *;\n};\n")
    library = output / "unsigned.so"
    argv = ["ld", "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
            "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both",
            "--version-script=" + str(exports), str(obj), "-lc", "-o", str(library)]
    link = subprocess.run(argv, capture_output=True, timeout=30)
    (output / "link.stdout.raw").write_bytes(link.stdout)
    (output / "link.stderr.raw").write_bytes(link.stderr)
    if link.returncode or link.stdout or link.stderr:
        raise RuntimeError("Ordinary link failed")
    inspect_owned_shared_elf(library.read_bytes(), ("f0",))
    if source.read_bytes() != raw or module.generate(repository / "hia")[0].encode() != raw:
        raise ValueError("Source changed through build")
    proof.update(status="PASS", object=ident(obj.read_bytes()), library=ident(library.read_bytes()),
                 path=str(library), source_unchanged=True, elapsed_seconds=time.monotonic()-started,
                 link={"argv": argv, "returncode": link.returncode},
                 runtime_business_logic="genuine HIA", fallback_used=False)
    report.write_text(json.dumps(proof, indent=2, sort_keys=True) + "\n")
    return {"backend": backend, "path": str(library), "identity": proof["library"],
            "report": str(report), "native_execution_qualified": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--backend", choices=("direct", "selfhost"), required=True)
    parser.add_argument("--compiler", type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.repository, args.output, args.backend, args.compiler), sort_keys=True))


if __name__ == "__main__":
    main()
