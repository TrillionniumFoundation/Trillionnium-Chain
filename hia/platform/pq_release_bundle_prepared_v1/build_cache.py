"""Build two actual private HIA primitives; do not execute or attach an owner."""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback

SHARED_BUILD_SHA = "6c66463e73592c7fc064fa5afd5e89643957e23f6b30a4527708163a58850282"
GENERATOR_SHA = "29c62a3be935cf07eb050f43ad213076558f02fa8cc836a1468ca62f707d5c05"
BINDING_SHA = "4d0f6898ffb9eb383670ab2547d1a4028ae5e5e58c466c162dc955b657214808"
PHASES = {
    "cache_prepare": ("ml_dsa65_prepared_key_v1",
                      "163577cacf7ad13bb21092b051fd09fef2e0faad6b524f49577191fc5fd51a48"),
    "cached_verify": ("ml_dsa65_cached_verify_v1",
                      "b874f5862f8e71f64c57fdf46d5c97b4dd172f85759437e9d0d66cc2d667a6a5"),
}
SYMBOLS = {phase: "trnm_bundle_v1_" + phase for phase in PHASES}


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def build(repository, same_call_source, locked_crate, output, backend, compiler):
    original = Path(same_call_source).resolve(strict=True)
    shared_path = original / "hia/platform/pq_release_bundle_v1/build.py"
    shared = module(shared_path, "frozen_same_call_cache_builder")
    shared.require(shared.file_identity(shared_path)["sha256"] == SHARED_BUILD_SHA,
                   "Frozen same-call build helper differs")
    builder = shared.Builder(repository, output, compiler, backend)
    builder.here = Path(__file__).resolve().parent
    builder.staged = builder.here.parents[2]
    builder.report.update(
        schema="trnm.ml-dsa65-prepared-build.v1",
        status="INCOMPLETE",
        native_lifetime_bridge_language=None,
        actual_owner_borrowed=False,
        native_compiled=False,
        signature_execution=False,
        prepared_expansion_work_equivalence_qualified=False,
        original_rust_differential=False,
        owner_sidecar_integrated=False,
        whole_owner_gate=False,
    )
    try:
        builder.capture(shared_path)
        builder.capture(Path(__file__))
        sys.path.insert(0, str(builder.repository))
        from hia.tools.toolchain import pinned_toolchain
        toolchain_root, pin = pinned_toolchain()
        builder.report["toolchain"] = pin
        builder.report["toolchain_root"] = str(toolchain_root)
        previous = Path.cwd()
        try:
            os.chdir(builder.repository)
            builder.command("project-preflight", ["bash", "scripts/project-preflight.sh", "--audit"])
        finally:
            os.chdir(previous)
        builder.tools = {
            name: Path("/usr/bin", name).resolve(strict=True)
            for name in ("ld", "objcopy", "readelf")
        }
        builder.report["platform_tools"] = {
            name: {"path": str(path), **shared.identity(builder.capture(path))}
            for name, path in builder.tools.items()
        }
        generator_path = builder.staged / "hia/tools/generate_ml_dsa65_prepared_v1.py"
        shared.require(shared.identity(builder.capture(generator_path))["sha256"] == GENERATOR_SHA,
                       "Accepted cache generator differs")
        generator = module(generator_path, "accepted_ml_dsa65_cache_generator")
        archive_path = Path(locked_crate).resolve(strict=True)
        archive = builder.capture(archive_path)
        shared.require(shared.identity(archive)["sha256"] == generator.CRATE_SHA,
                       "Original locked ML-DSA archive differs")
        sources, binding = generator.generate(builder.repository / "hia", archive_path)
        binding_path = builder.staged / generator.BINDING_PATH
        binding_raw = builder.capture(binding_path)
        shared.require(shared.identity(binding_raw)["sha256"] == BINDING_SHA
                       and json.loads(binding_raw) == binding,
                       "Accepted cache source binding differs")
        (builder.output / "cache-source-binding.json").write_bytes(binding_raw)
        for name, expected in binding["inputs"].items():
            shared.require(shared.identity(builder.capture(builder.repository / name)) == expected,
                           "Frozen cache dependency differs: " + name)
        objects = []
        for phase, (name, expected_sha) in PHASES.items():
            source = builder.capture(builder.staged / "hia/src/crypto" / (name + ".hepta"))
            shared.require(source == sources[name].encode()
                           and shared.identity(source)["sha256"] == expected_sha,
                           "Accepted cache program differs: " + name)
            objects.append(builder.unit(phase, source))
        export_map = builder.output / "cache.map"
        export_map.write_text(
            "{\n  global:\n" + "".join("    " + value + ";\n" for value in SYMBOLS.values())
            + "  local: *;\n};\n")
        image = builder.output / "ml-dsa65-prepared.so"
        builder.command(
            "link-cache",
            [builder.tools["ld"], "-m", "elf_x86_64", "-shared", "-z", "defs",
             "-z", "noexecstack", "-z", "relro", "-z", "now", "--build-id=none",
             "--hash-style=both", "-Bsymbolic-functions",
             "--version-script=" + str(export_map), *objects, "-lc", "-o", image],
        )
        observed = builder.command(
            "cache-dynamic-symbols",
            [builder.tools["readelf"], "--dyn-syms", "--wide", image],
        ).decode()
        definitions, imports = {}, set()
        for line in observed.splitlines():
            row = line.split()
            if len(row) < 8 or not row[0].rstrip(":").isdigit():
                continue
            shared.require(row[3:6] == ["FUNC", "GLOBAL", "DEFAULT"],
                           "Unexpected cache dynamic symbol kind")
            name = row[7].split("@", 1)[0]
            if row[6] == "UND":
                imports.add(name)
            else:
                definitions[name] = int(row[2])
        shared.require(set(definitions) == set(SYMBOLS.values())
                       and all(size > 0 for size in definitions.values()),
                       "Unexpected cache primitive exports")
        shared.require(imports <= {"calloc", "free", "memset", "memcpy", "abort"},
                       "Unexpected cache primitive imports")
        final_toolchain, final_pin = pinned_toolchain()
        shared.require(final_toolchain == toolchain_root and final_pin == pin,
                       "Pinned toolchain changed during compilation")
        shared.require(all(path.read_bytes() == raw for path, raw in builder.inputs.items()),
                       "Cache source changed during compilation")
        builder.report.update(
            status="PRIMITIVES_BUILT_NOT_EXECUTED",
            native_compiled=True,
            source_unchanged=True,
            image=shared.file_identity(image),
            symbols=SYMBOLS,
            source_binding=shared.identity(binding_raw),
            exports=definitions,
            imports=sorted(imports),
            fallback_used=False,
            inputs={str(path): shared.identity(raw) for path, raw in sorted(builder.inputs.items())},
            artifacts={
                path.relative_to(builder.output).as_posix(): shared.file_identity(path)
                for path in sorted(builder.output.rglob("*"))
                if path.is_file() and path.suffix in (".o", ".so", ".hepta")
            },
        )
        return builder.report
    except BaseException:
        builder.report.update(status="FAIL", traceback=traceback.format_exc())
        raise
    finally:
        builder.report["seconds"] = time.monotonic() - builder.started
        shared.save(builder.output / "build.json", builder.report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--same-call-source", type=Path, required=True)
    parser.add_argument("--ml-dsa-crate", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--backend", choices=("direct", "selfhost"), required=True)
    parser.add_argument("--compiler", type=Path)
    args = parser.parse_args()
    if args.backend == "selfhost" and args.compiler is None:
        parser.error("Selfhost requires the exact native compiler")
    if args.backend == "direct" and args.compiler is not None:
        parser.error("Direct must not substitute a compiler")
    report = build(args.repository, args.same_call_source, args.ml_dsa_crate,
                   args.output, args.backend, args.compiler)
    print(json.dumps({key: report[key] for key in ("status", "backend", "image", "seconds")},
                     sort_keys=True))


if __name__ == "__main__":
    main()
