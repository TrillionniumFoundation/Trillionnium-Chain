"""Build a separate native owner with genuine map-owned prepared ML-DSA caches."""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ANCHOR = "d7624f818394c5d365f5d610dbd125396aa3cf7d"
SHARED_SHA = "6c66463e73592c7fc064fa5afd5e89643957e23f6b30a4527708163a58850282"


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def build(output, backend, compiler):
    sys.path.insert(0, str(ROOT))
    shared_path = ROOT / "hia/platform/pq_release_bundle_v1/build.py"
    shared = module(shared_path, "prepared_shared_builder")
    shared.require(shared.file_identity(shared_path)["sha256"] == SHARED_SHA,
                   "Accepted compiler driver differs")
    builder = shared.Builder(ROOT, output, compiler, backend)
    builder.here, builder.staged = HERE, ROOT
    builder.report.update(schema="trnm.pq-prepared-owner-build.v1",
        owner_sidecar_integrated=True, signature_execution=False,
        same_call_quorum_executed=False, prepared_cache_lifecycle_qualified=False,
        native_lifetime_bridge_language="C17-and-platform-ISA",
        ordinary_normal_domain_qualified=False, original_rust_differential=False,
        all_error_equivalence_qualified=False, constant_time_qualified=False,
        native_compiled=False, whole_owner_gate=False, anchor=ANCHOR)
    inputs = {}

    def frozen(path):
        target = ROOT / path
        raw = builder.capture(target)
        old = subprocess.run(["git", "-C", str(ROOT), "cat-file", "blob", ANCHOR + ":" + path],
                             capture_output=True, check=True, timeout=30).stdout
        shared.require(raw == old, "Frozen dependency differs: " + path)
        inputs[path] = shared.identity(raw)
        return raw

    def composed(path):
        from hia.tools.toolchain import compose_source
        raw, dependencies = compose_source(ROOT / path)
        for source, data in dependencies:
            name = source.relative_to(ROOT).as_posix()
            if name == "hia/components.json":
                # Unrelated new components can be registered concurrently.
                # The exact declarations used here are separately fixed below.
                continue
            shared.require(frozen(name) == data, "Composed frozen source changed")
            relative = source.relative_to(ROOT / "hia").as_posix()
            current = json.loads((ROOT / "hia/components.json").read_bytes())["includes"].get(relative, [])
            shared.require(current == graph["includes"].get(relative, []),
                           "Used dependency declaration differs: " + relative)
            declarations[relative] = current
        return raw

    def unit(name, source, symbol=None):
        path = builder.unit(name, source)
        if symbol:
            original = "trnm_bundle_v1_" + name
            bound = path.with_name("bound.o")
            builder.command(name + "-symbol", [builder.tools["objcopy"],
                "--redefine-sym", original + "=" + symbol, path, bound])
            from hepta.object_symbols import inspect_object_symbols
            symbols = inspect_object_symbols(bound.read_bytes(), "ELF64", 62)
            shared.require(symbols["defined"] == {symbol}, "Dependency symbol binding differs")
            text = path.with_name("bound.text")
            builder.command(name + "-bound-text", [builder.tools["objcopy"], "-O", "binary",
                "--only-section=.text", bound, text])
            shared.require(text.read_bytes() == path.with_name("original.text").read_bytes(),
                           "Dependency binding changed instruction bytes")
            builder.report["phases"][name]["linked_symbol"] = symbol
            builder.report["phases"][name]["bound_object"] = shared.file_identity(bound)
            path = bound
        return path

    try:
        from hia.tools.toolchain import pinned_toolchain
        toolchain, pin = pinned_toolchain()
        builder.report.update(toolchain=pin, toolchain_root=str(toolchain))
        previous = Path.cwd()
        try:
            os.chdir(ROOT)
            builder.command("preflight", ["bash", "scripts/project-preflight.sh", "--dev"])
        finally:
            os.chdir(previous)
        builder.tools = {name: Path("/usr/bin", name).resolve(strict=True)
                         for name in ("cc", "as", "ld", "objcopy", "readelf")}
        builder.report["platform_tools"] = {
            name: {"path": str(path), **shared.identity(builder.capture(path))}
            for name, path in builder.tools.items()}
        frozen("hia/platform/pq_release_bundle_v1/build.py")
        graph = json.loads(subprocess.run(
            ["git", "-C", str(ROOT), "cat-file", "blob", ANCHOR + ":hia/components.json"],
            capture_output=True, check=True, timeout=30).stdout)
        declarations = {}
        generator = module(HERE / "derive.py", "prepared_owner_derivation")
        sources, binding = generator.generate()
        shared.require(json.loads(builder.capture(HERE / "source-binding.json")) == binding,
                       "Prepared owner binding differs")
        for name, raw in sources.items():
            shared.require(builder.capture(HERE / name) == raw, "Derived source differs: " + name)
        for name in ("derive.py", "build.py", "emit.py", "lifetime.c", "prepared_owner.h"):
            builder.capture(HERE / name)
        for name in binding["inputs"]:
            shared.require(shared.identity(frozen(name)) == binding["inputs"][name],
                           "Derivation input identity differs")
        for name in ("pq_auth/pq_auth.h", "pq_release_owner/pq_release_owner.h",
                     "pq_release_transition/pq_release_transition.h",
                     "pq_release_rotation/pq_release_rotation.h",
                     "pq_release_bundle_v1/pq_release_bundle_v1.h"):
            frozen("hia/platform/" + name)

        objects = []
        for phase, path, symbol in (
            ("auth", "crypto/pq_auth_owner.hepta", "trnm_pq_auth_private"),
            ("verify", "crypto/pq_auth_verify.hepta", "trnm_pq_verify_private"),
            ("profile", "crypto/pq_profile_auth.hepta", "trnm_pq_profile_private"),
            ("sha256", "crypto/sha256.hepta", "trnm_pq_release_sha256_private"),
            ("sha512", "crypto/sha512_stream.hepta", "trnm_pq_release_sha512_private"),
            ("unsigned", "release_bundle/release_unsigned_full_v1.hepta", None),
            ("identity", "release_bundle/pq_role_identity.hepta", None),
            ("locator", "release_bundle/pq_signature_set.hepta", None),
            ("message", "release_bundle/pq_signing_message.hepta", None),
            ("state", "release_bundle/pq_bundle_owned_state_v1.hepta", None),
            ("guard", "release_bundle/pq_bundle_guard_v1.hepta", None),
            ("cache_prepare", "crypto/ml_dsa65_prepared_key_v1.hepta", None),
            ("cached_verify", "crypto/ml_dsa65_cached_verify_v1.hepta", None),
        ):
            objects.append(unit(phase, composed("hia/src/" + path), symbol))
        objects.append(unit("selection", sources["bundle_selection.hepta"]))
        emitted = {}
        for kind, source, tag in (
            ("pq", frozen("hia/platform/pq_auth/owned_emitter.hepta"), "PQOWN001"),
            ("initial", sources["initial_emitter.hepta"], "P65INI01"),
            ("transition", sources["transition_emitter.hepta"], "P65TRN01"),
            ("rotation", sources["rotation_emitter.hepta"], "P65ROT01"),
        ):
            phase = kind + "_emitter"
            emitter_object = unit(phase, source)
            image = builder.output / (phase + ".so")
            builder.command(phase + "-link", [builder.tools["ld"], "-m", "elf_x86_64",
                "-shared", "-z", "defs", "-z", "noexecstack", "--build-id=none",
                emitter_object, "-lc", "-o", image])
            output_object = builder.output / (kind + "-owner.o")
            request = {"image": str(image), "sha256": shared.file_identity(image)["sha256"],
                "symbol": "trnm_bundle_v1_" + phase, "tag": tag, "output": str(output_object)}
            observation = json.loads(builder.command(phase + "-execute", [sys.executable, HERE / "emit.py"],
                                                      stdin=json.dumps(request).encode()))
            shared.require(observation["status"] == "EMITTED"
                           and observation["host_compiler_modules_loaded"] == []
                           and shared.file_identity(output_object) == {
                               k: observation[k] for k in ("bytes", "sha256")},
                           "Actual HIA object emission differs")
            if kind != "pq":
                reference = builder.output / (kind + "-reference.o")
                builder.command(kind + "-reference", [builder.tools["as"], "--64",
                    HERE / (kind + "_owner.S"), "-o", reference])
                shared.require(output_object.read_bytes() == reference.read_bytes()
                               and shared.file_identity(reference) == binding["objects"][kind],
                               "Actual HIA emitter differs from independent assembler")
            emitted[kind] = observation
            objects.append(output_object)

        for kind in ("lifetime", "bundle_bridge"):
            target = builder.output / (kind + ".o")
            builder.command(kind + "-compile", [builder.tools["cc"], "-std=c17", "-O2",
                "-Wall", "-Wextra", "-Werror", "-fPIC", "-fvisibility=hidden",
                "-fno-strict-aliasing", "-fno-ident", "-I", ROOT,
                "-c", HERE / (kind + ".c"), "-o", target])
            objects.append(target)
        exports = json.loads(frozen("hia/platform/pq_release_rotation/owned_exports.json"))["exports"]
        exports = sorted([*exports, "trnm_pq_bundle_accept_v1", "trnm_pq_prepared_map_snapshot_v1"])
        shared.require(len(exports) == len(set(exports)), "Duplicate public export")
        export_map = builder.output / "owner.map"
        export_map.write_text("{\n  global:\n" + "".join("    " + name + ";\n" for name in exports)
                              + "  local: *;\n};\n")
        image = builder.output / "pq-prepared-owner-v1.so"
        builder.command("owner-link", [builder.tools["ld"], "-m", "elf_x86_64", "-shared",
            "-z", "defs", "-z", "noexecstack", "-z", "relro", "-z", "now", "--build-id=none",
            "--hash-style=both", "-Bsymbolic-functions", "--version-script=" + str(export_map),
            *objects, "-lc", "-o", image])
        raw = builder.command("owner-exports", [builder.tools["readelf"], "--dyn-syms", "--wide", image])
        defined, imports = {}, set()
        for line in raw.decode().splitlines():
            row = line.split()
            if len(row) < 8 or not row[0].rstrip(":").isdigit():
                continue
            shared.require(row[3:6] == ["FUNC", "GLOBAL", "DEFAULT"], "Unexpected dynamic symbol kind")
            name = row[7].split("@", 1)[0]
            if row[6] == "UND":
                imports.add(name)
            else:
                defined[name] = int(row[2])
        shared.require(set(defined) == set(exports), "Prepared owner public surface differs")
        shared.require(imports <= {"malloc", "calloc", "free", "memcpy", "memset", "memcmp", "abort"},
                       "Unexpected host runtime dependency")
        shared.require(pinned_toolchain() == (toolchain, pin), "Pinned toolchain changed")
        shared.require(all(path.read_bytes() == raw for path, raw in builder.inputs.items()),
                       "Source bytes changed during actual compilation")
        builder.report.update(status="LINKED_NOT_EXECUTED", native_compiled=True,
            source_unchanged=True, image=shared.file_identity(image), exports=defined,
            imports=sorted(imports), emitted_owners=emitted,
            source_binding=shared.identity(builder.capture(HERE / "source-binding.json")),
            frozen_inputs=inputs, component_declarations=declarations,
            inputs={str(path): shared.identity(raw) for path, raw in sorted(builder.inputs.items())},
            artifacts={path.relative_to(builder.output).as_posix(): shared.file_identity(path)
                       for path in sorted(builder.output.rglob("*"))
                       if path.is_file() and path.suffix in (".o", ".so", ".hepta")},
            fallback_used=False, runtime_image_mutation=False)
        return builder.report
    except BaseException:
        builder.report.update(status="FAIL", traceback=traceback.format_exc())
        raise
    finally:
        builder.report["seconds"] = time.monotonic() - builder.started
        shared.save(builder.output / "build.json", builder.report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--backend", choices=("direct", "selfhost"), required=True)
    parser.add_argument("--compiler", type=Path)
    args = parser.parse_args()
    if (args.backend == "selfhost") != (args.compiler is not None):
        parser.error("Only selfhost requires the exact native compiler")
    report = build(args.output, args.backend, args.compiler)
    print(json.dumps({key: report[key] for key in ("status", "backend", "image", "seconds")}, sort_keys=True))


if __name__ == "__main__":
    main()
