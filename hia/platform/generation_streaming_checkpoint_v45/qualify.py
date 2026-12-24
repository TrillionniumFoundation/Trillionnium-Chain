"""Fresh Direct/Selfhost checkpoint execution and source/object/archive/ELF readback."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

from hia.platform.generation_streaming_checkpoint_v45 import build_static, observe
from hia.platform.generation_streaming_bulk_fold_v34 import build_static as fold_build
from hia.platform.generation_streaming_bulk_fold_v34.qualify_static import object_readback
from hia.platform.generation_optimized_native_mutation_v31.elf_exports import public_exports
from hia.platform.generation_witness_constructor_v17 import link_readback


OBSERVATION_DATA = (
    "trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2.rs",
    "hia/platform/generation_streaming_prepare_v32/error-abi.json",
    "hia/platform/generation_streaming_prepare_v32/dispatch-errors.json",
    "hia/toolchain.lock.json",
)


def identity(path):
    raw = build_static.ordinary(path)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def imported_sources():
    """Bind the actually loaded repository observer/readback import closure."""
    captured = {}
    for name, module in tuple(sys.modules.items()):
        if name != "hia" and not name.startswith("hia."):
            continue
        location = ROOT.joinpath(*name.split("."))
        package_paths = getattr(module, "__path__", None)
        if package_paths is not None:
            paths = list(package_paths)
            if not paths or any(Path(path) != location for path in paths):
                raise ValueError("An imported HIA package has a foreign namespace: " + name)
            if location.resolve(strict=True) != location or not location.is_dir():
                raise ValueError("An imported HIA package is noncanonical: " + name)
        source = getattr(module, "__file__", None)
        if source is None:
            if package_paths is None:
                raise ValueError("An imported HIA module has no source: " + name)
            continue
        expected = location / "__init__.py" if package_paths is not None else location.with_suffix(".py")
        if Path(source) != expected:
            raise ValueError("An imported HIA source belongs to another producer: " + name)
        captured[expected] = identity(expected)
    return captured


def observation_inputs():
    captured = imported_sources()
    for relative in OBSERVATION_DATA:
        path = ROOT / relative
        captured[path] = identity(path)
    return captured


def verify_inputs(captured):
    observed = observation_inputs()
    for path, current in observed.items():
        if path not in captured:
            raise ValueError("An executed HIA observer/readback input was not captured: " + str(path))
        if captured[path] != current:
            raise ValueError("An executed HIA observer/readback input changed: " + str(path))
    if any(identity(path) != value for path, value in captured.items()):
        raise ValueError("A qualified source changed during execution")
    return observed


def bridge(directory, role, entry, archive):
    source, obj, image = directory / "bridge.c", directory / "bridge.o", directory / (role + ".so")
    source.write_text("#include <stdint.h>\nextern uint64_t " + entry
        + "(const void*,uint64_t,void*,uint64_t,void*,uint64_t);\n"
        + "uint64_t f0(const void*p,uint64_t n,void*s,uint64_t z,void*b,uint64_t q){return "
        + entry + "(p,n,s,z,b,q);}\n")
    compile_argv = ["cc", "-c", "-fPIC", "-O0", "-fno-stack-protector",
                    "-fno-asynchronous-unwind-tables", "-fno-unwind-tables",
                    "-o", str(obj), str(source)]
    link_argv = ["cc", "-shared", "-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack",
                 "-Wl,--build-id=none,--no-relax,-Bsymbolic-functions",
                 "-o", str(image), str(obj), str(archive)]
    fold_build.run(compile_argv)
    fold_build.run(link_argv)
    raw, permitted = image.read_bytes(), {"f0", entry}
    exports = public_exports(raw, permitted)
    objects = {name: link_readback.check_object(raw, path.read_bytes(), name, permitted)
               for name, path in ((entry, directory / (role + ".o")), ("f0", obj))}
    return {"path": str(image), **identity(image), "exports": exports, "objects": objects,
            "compile_argv": compile_argv, "link_argv": link_argv,
            "bridge_source": identity(source)}


def qualify(output, compiler, compiler_sha256):
    output = Path(output).resolve()
    if output.exists() or output.is_relative_to(ROOT):
        raise ValueError("Use a fresh output outside the source tree")
    output.mkdir(parents=True)
    result = {"schema": "trnm.generation-streaming-checkpoint-qualification.v45",
              "status": "RUNNING", "producer_native_execution_qualified": False,
              "observer_and_readback_inputs_captured": False, "source_interval_unchanged": False,
              "original_rust_compared": False, "node_consumer_qualified": False,
              "whole_chain_native": False, "production_activation": False, "backends": {}}
    captured = {HERE / name: identity(HERE / name) for name in (
        "qualify.py", "observe.py", "build_static.py", "checkpoint.hepta",
        "native-abi.json", "frozen-inputs.json", "component-fragment.json",
        "authoring/generate.py", "authoring/checkpoint.dsl.py", "wire.py")}
    for relative in (
        "hia/platform/generation_streaming_bulk_fold_v34/qualify_static.py",
        "hia/platform/generation_optimized_native_mutation_v31/elf_exports.py",
        "hia/platform/generation_witness_constructor_v17/link_readback.py",
    ):
        path = ROOT / relative
        captured[path] = identity(path)
    captured.update(observation_inputs())
    actual = {}
    try:
        for backend in ("direct", "selfhost"):
            context = output / backend
            context.mkdir()
            checkpoint, fold = context / "checkpoint", context / "fold"
            checkpoint.mkdir()
            fold.mkdir()
            kwargs = {} if backend == "direct" else {
                "compiler": compiler, "compiler_sha256": compiler_sha256}
            emitted = build_static.emit(ROOT, checkpoint, backend, **kwargs)
            folded = fold_build.build(ROOT, fold, backend, **kwargs)
            for report in (emitted, folded):
                for relative in report["source_sha256"]:
                    path = ROOT / relative
                    current = identity(path)
                    if path in captured and captured[path] != current:
                        raise ValueError("A source changed between native emissions")
                    captured[path] = current
            verify_inputs(captured)
            inspected = {
                "checkpoint": object_readback(checkpoint, "checkpoint", build_static.PUBLIC,
                    emitted["compiler_receipt"], checkpoint / "libtrnm_generation_checkpoint_v45.a"),
                "fold": object_readback(fold, "fold", fold_build.PUBLIC,
                    folded["compiler_receipt"], fold / "libtrnm_generation_bulk_fold_v34.a")}
            linked = {
                "checkpoint": bridge(checkpoint, "checkpoint", build_static.PUBLIC,
                    checkpoint / "libtrnm_generation_checkpoint_v45.a"),
                "fold": bridge(fold, "fold", fold_build.PUBLIC,
                    fold / "libtrnm_generation_bulk_fold_v34.a")}
            with (context / "cases.jsonl").open("x") as stream:
                def progress(row):
                    stream.write(json.dumps(row, sort_keys=True) + "\n")
                    stream.flush()
                observation = observe.observe(linked["checkpoint"]["path"], linked["fold"]["path"], progress)
            for entry in linked.values():
                if identity(Path(entry["path"])) != {k: entry[k] for k in ("bytes", "sha256")}:
                    raise ValueError("Executed ELF changed during observation")
            actual[backend] = observation
            result["backends"][backend] = {
                "build": emitted, "fold_build": folded, "object_readback": inspected,
                "linked_readback": linked, "case_stream": identity(context / "cases.jsonl"),
                "cases": len(observation["cases"]), "native_calls": observation["native_calls"]}
        if actual["direct"] != actual["selfhost"] or len(actual["direct"]["cases"]) != observe.CASE_COUNT:
            raise ValueError("Complete declared Direct/Selfhost observations differ")
        observed = verify_inputs(captured)
        result.update(status="ACTUAL_NATIVE_CHECKPOINT_AND_MACHINE_READBACK_PASS",
                      producer_native_execution_qualified=True,
                      observer_and_readback_inputs_captured=True,
                      source_interval_unchanged=True,
                      observation_input_sha256={p.relative_to(ROOT).as_posix(): value
                                                for p, value in observed.items()},
                      source_sha256={p.relative_to(ROOT).as_posix(): value for p, value in captured.items()})
    except BaseException as error:
        result.update(status="FAIL", failure=repr(error))
        raise
    finally:
        (output / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--compiler-sha256", required=True)
    args = parser.parse_args()
    report = qualify(args.output, args.compiler, args.compiler_sha256)
    print(json.dumps({key: report[key] for key in ("schema", "status", "producer_native_execution_qualified")}))
