"""Execute the V39 archive through its real public entry and read back every byte.

This is a component qualification. It does not manufacture an original Rust
observation or qualify the Cargo/Node consumer graph.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

from hia.platform.generation_streaming_verify_v39 import build_static, qualify_verify
from hia.platform.generation_streaming_prepare_v32.build_static import public_symbols, run
from hia.platform.generation_optimized_native_mutation_v31.elf_exports import public_exports
from hia.platform.generation_witness_constructor_v17 import link_readback
from hia.tools import toolchain


def rejected(operation, name):
    try:
        operation()
    except ValueError as error:
        return {"case": name, "rejected": True, "observed_reason": str(error)}
    raise ValueError("A mutated native artifact was admitted: " + name)


def need(value, message):
    if not value:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(path):
    raw = build_static.ordinary(path)
    return {"bytes": len(raw), "sha256": sha(raw)}


def snapshot():
    return {p.relative_to(ROOT).as_posix(): identity(p)
            for base in (ROOT / "hia", ROOT / "scripts") if base.is_dir()
            for p in sorted(base.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts}


def archive_readback(directory, built):
    raw = directory / "verify-raw.o"
    normalized = directory / "verify.o"
    archive = directory / "libtrnm_generation_verify_v39.a"
    compiler = built["compiler_receipt"]
    need(identity(raw) == {"bytes": compiler["artifact_bytes"],
                           "sha256": compiler["artifact_sha256"]},
         "Raw verify object differs from the actual compiler artifact")
    replay = directory / "verify-normalization-readback.o"
    argv = ["objcopy", "--redefine-sym=f0=" + build_static.PUBLIC]
    argv += ["--localize-symbol=" + name for name in public_symbols(raw) if name != "f0"]
    argv += [str(raw), str(replay)]
    run(argv)
    observed, expected = normalized.read_bytes(), replay.read_bytes()
    need(observed == expected and sha(observed) == built["object_sha256"],
         "Normalized verify object differs from independent objcopy replay")
    need(public_symbols(normalized) == [build_static.PUBLIC],
         "Settlement archive defines an unexpected public symbol")
    members = run(["ar", "t", str(archive)]).decode().splitlines()
    need(members == ["verify.o"], "Settlement archive must contain exactly its one native member")
    need(run(["ar", "p", str(archive), "verify.o"]) == observed,
         "Actual verify archive member differs from the normalized object")
    need(sha(archive.read_bytes()) == built["archive_sha256"], "Settlement archive bytes changed")
    parsed = link_readback.Image(observed, 1)
    section, offset, _, _ = parsed.function(build_static.PUBLIC)
    changed = bytearray(observed)
    changed[parsed.sections[section][4] + offset] ^= 1
    control = rejected(
        lambda: need(bytes(changed) == expected and sha(bytes(changed)) == sha(expected),
                     "Changed normalized body cannot be admitted by a new claimed hash"),
        "verify_normalized_body_even_with_updated_hash")
    return {"raw": identity(raw), "object": identity(normalized),
            "archive": identity(archive), "members": members,
            "normalization_replay": identity(replay), "normalization_argv": argv,
            "rejected_data_controls": [control], "altered_objects_executed": False}


def linked_archive(directory):
    entry = build_static.PUBLIC
    archive = directory / "libtrnm_generation_verify_v39.a"
    source, obj, image = directory / "bridge.c", directory / "bridge.o", directory / "verify-archive.so"
    source.write_text("#include <stdint.h>\nextern uint64_t " + entry +
        "(const void*,uint64_t,void*,uint64_t,void*,uint64_t);\n"
        "uint64_t f0(const void*p,uint64_t n,void*s,uint64_t z,void*b,uint64_t q){return " +
        entry + "(p,n,s,z,b,q);}\n")
    compile_argv = ["cc", "-c", "-fPIC", "-O0", "-fno-stack-protector",
                    "-fno-asynchronous-unwind-tables", "-fno-unwind-tables",
                    "-o", str(obj), str(source)]
    link_argv = ["cc", "-shared", "-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack",
                 "-Wl,--build-id=none,--no-relax,-Bsymbolic-functions",
                 "-o", str(image), str(obj), str(archive)]
    run(compile_argv)
    run(link_argv)
    raw, permitted = image.read_bytes(), {"f0", entry}
    exports = public_exports(raw, permitted)
    parsed = link_readback.Image(raw, 3)
    checked, controls = {}, []
    for name, path in ((entry, directory / "verify.o"), ("f0", obj)):
        object_bytes = path.read_bytes()
        checked[name] = link_readback.check_object(raw, object_bytes, name, permitted)
        section_index, address, _, _ = parsed.function(name)
        section = parsed.sections[section_index]
        changed = bytearray(raw)
        changed[section[4] + address - section[3]] ^= 1
        controls.append(rejected(
            lambda: link_readback.check_object(bytes(changed), object_bytes, name, permitted),
            name + "_linked_body"))
        changed, definitions = bytearray(raw), 0
        for index, symbols in parsed.tables.items():
            table = parsed.sections[index]
            for position, symbol in enumerate(symbols):
                symbol_name, info, defined, value, _ = symbol
                if symbol_name == name and defined and info & 15 == 2:
                    struct.pack_into("<Q", changed, table[4] + 24 * position + 8, value + 1)
                    definitions += 1
        need(definitions > 0, "Archive entry control has no actual defined function")
        controls.append(rejected(
            lambda: link_readback.check_object(bytes(changed), object_bytes, name, permitted),
            name + "_static_entry_retargeted"))
        original = link_readback.Image(object_bytes, 1)
        object_section, object_offset, _, _ = original.function(name)
        relocation = next((row for row in original.sections
                           if row[1] == 4 and row[7] == object_section and row[5]), None)
        need(relocation is not None, "Archive control has no actual call relocation")
        location, info, addend = struct.unpack_from("<QQq", object_bytes, relocation[4])
        need(info & 0xffffffff == 4 and addend == -4, "Archive control relocation shape differs")
        changed = bytearray(raw)
        changed[section[4] + address - object_offset - section[3] + location] ^= 1
        controls.append(rejected(
            lambda: link_readback.check_object(bytes(changed), object_bytes, name, permitted),
            name + "_linked_call_retargeted"))
        changed, count = bytearray(raw), 0
        for index, symbols in parsed.tables.items():
            table = parsed.sections[index]
            if table[1] != 11:
                continue
            for position, symbol in enumerate(symbols):
                symbol_name, info, defined, value, _ = symbol
                if symbol_name == name and defined:
                    at = table[4] + 24 * position
                    changed[at + 4] = info & 0xf0
                    struct.pack_into("<Q", changed, at + 8, value + 1)
                    count += 1
        need(count == 1, "Archive dynamic control must select exactly one actual public entry")
        controls.append(rejected(lambda: public_exports(bytes(changed), permitted),
                                        name + "_dynamic_notype_entry_retargeted"))
    need(image.read_bytes() == raw, "Data-only mutations changed the executed archive image")
    return {"path": str(image), **identity(image), "compile_argv": compile_argv,
            "link_argv": link_argv, "bridge_source_sha256": sha(source.read_bytes()),
            "objects": checked, "public_exports": exports,
            "rejected_data_controls": controls, "altered_images_executed": False}


def qualify(output, backend, fold_image, prior_observation, compiler=None, compiler_sha256=None):
    output = Path(output).resolve(strict=True)
    need(output.is_dir() and not any(output.iterdir()), "V39 qualification output must be fresh and empty")
    before = snapshot()
    fold_image = Path(fold_image).resolve(strict=True)
    prior_observation = Path(prior_observation).resolve(strict=True)
    prior_raw = build_static.ordinary(prior_observation)
    prior = json.loads(prior_raw)
    need(len(prior["cases"]) == 81 and prior["native_calls"] == 17202,
         "Exact complete prior native81 observation required")
    fold_before = identity(fold_image)
    need(fold_before == {key: prior["images"]["fold"][key] for key in ("bytes", "sha256")},
         "Actual retained fold identity differs")
    result = {"schema": "trnm.generation-streaming-verify-static-qualification.v39",
              "status": "RUNNING", "backend": backend, "original_rust_compared": False,
              "producer_closure_qualified": False, "public_node_qualified": False,
              "full_capacity_qualified": False, "production_activation": False,
              "native_executed": False, "observation_phase_started": False}
    try:
        directory = output / "archive"
        directory.mkdir()
        built = build_static.emit(ROOT, directory, backend, compiler, compiler_sha256)
        result["build"] = built
        result["archive_readback"] = archive_readback(directory, built)
        result["retained_fold_image"] = fold_before
        result["fold_reemitted_in_this_phase"] = False
        result["compared_prior_observation"] = identity(prior_observation)
        image = linked_archive(directory)
        result["archive_linked_readback"] = image
        result.update(native_executed=None, observation_phase_started=True)
        with (output / "cases.jsonl").open("x") as log:
            def progress(row):
                log.write(json.dumps({"status": "PASSED", "case": row}, sort_keys=True) + "\n")
                log.flush()
            def started(name):
                log.write(json.dumps({"status": "STARTED", "name": name}, sort_keys=True) + "\n")
                log.flush()
            observed = qualify_verify.observe(image["path"], fold_image, progress=progress, started_case=started)
        need(len(observed["cases"]) == 81 and observed["native_calls"] == 17202,
             "Complete declared V39 native81 matrix accounting differs")
        need(observed["cases"] == prior["cases"], "Actual archive public-entry case observations differ")
        need(identity(fold_image) == fold_before and build_static.ordinary(prior_observation) == prior_raw,
             "Retained fold or native81 comparison input changed")
        result["cases"] = len(observed["cases"])
        result["native_calls"] = observed["native_calls"]
        result["case_stream"] = identity(output / "cases.jsonl")
        need(identity(Path(image["path"])) == {key: image[key] for key in ("bytes", "sha256")},
             "Actual archive-linked image changed during execution")
        result["observations"] = observed
        result["native_executed"] = True
        result["status"] = "ACTUAL_STATIC_ARCHIVE_NATIVE81_AND_MACHINE_READBACK_PASS"
    except BaseException as error:
        result.update(status="FAIL", failure=str(error))
        raise
    finally:
        after = snapshot()
        result["sources_unchanged"] = before == after
        result["source_before"], result["source_after"] = before, after
        if before != after:
            result["status"] = "FAIL"
        (output / "result.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    need(result["status"] != "FAIL", "V39 source interval changed")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--fold-image", type=Path, required=True)
    parser.add_argument("--prior-observation", type=Path, required=True)
    parser.add_argument("--backend", choices=("direct", "selfhost"), required=True)
    parser.add_argument("--compiler", type=Path)
    parser.add_argument("--compiler-sha256")
    args = parser.parse_args()
    result = qualify(args.output, args.backend, args.fold_image, args.prior_observation, args.compiler, args.compiler_sha256)
    print(json.dumps({key: result[key] for key in ("schema", "status", "backend", "cases", "native_calls", "sources_unchanged",
                      "original_rust_compared", "producer_closure_qualified", "public_node_qualified")}))


if __name__ == "__main__":
    main()
