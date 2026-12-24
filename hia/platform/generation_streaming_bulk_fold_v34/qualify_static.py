"""Qualify a fresh V34 static fold against the retained V32 native fold."""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
from pathlib import Path
import struct
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

from hia.platform.generation_streaming_bulk_fold_v34 import build_static
from hia.platform.generation_streaming_prepare_v32.qualify_fold import Fold
from hia.platform.generation_streaming_prepare_v32 import qualify_state
from hia.platform.generation_optimized_native_mutation_v31.elf_exports import public_exports
from hia.platform.generation_witness_constructor_v17 import link_readback
from hia.tools import toolchain

CAPACITIES = (0, 1, 180, 181, 512, 4096)
ORIGINAL_PROFILE = ROOT / "hia/platform/generation_streaming_prepare_v32"
ORIGINAL_PROGRAMS = {
    "fold": {"composed_source_sha256": "b964fa40169040d65083bde5a8b489bf5dcedd475e95c54865da23729157ba64",
             "core_sha256": "39af6bb29a968ab36638499694238464a335346488ef5aa26ec1495eb77f921f"},
    "prepare": {"composed_source_sha256": "10e8ea46c4f8abbe4f4bfc7caada005bd59a8ad2e36013830cd5d27641ba2a76",
                "core_sha256": "cd2de9dfbd41ce948c6d819210bdc722875cbeb9acdafd420dc217c227f18a9c"},
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(yes, message):
    if not yes:
        raise ValueError(message)


def identity(path):
    raw = build_static.ordinary(path)
    return {"bytes": len(raw), "sha256": sha(raw)}


def normalization_matches(replayed, observed, claimed):
    need(sha(replayed) == claimed and replayed == observed,
         "The normalized object differs from independent replay of the actual raw object")


def object_readback(directory, role, anchor, compiler_receipt, archive=None):
    raw_path, object_path = directory / (role + "-raw.o"), directory / (role + ".o")
    raw, normalized = build_static.ordinary(raw_path), build_static.ordinary(object_path)
    raw_identity = identity(raw_path)
    need(raw_identity == {"bytes": compiler_receipt["artifact_bytes"],
                          "sha256": compiler_receipt["artifact_sha256"]},
         "The actual raw object differs from its compiler output")
    replay = directory / (role + "-normalization-readback.o")
    need(not replay.exists(), "An independent normalization output already exists")
    argv = ["objcopy"]
    if anchor != "f0":
        argv.append("--redefine-sym=f0=" + anchor)
    argv += ["--localize-symbol=" + name for name in build_static.public_symbols(raw_path) if name != "f0"]
    argv += [str(raw_path), str(replay)]
    build_static.run(argv)
    replayed = build_static.ordinary(replay)
    normalization_matches(replayed, normalized, sha(normalized))
    need(build_static.public_symbols(object_path) == [anchor], "Normalized object public entry differs")
    parsed = link_readback.Image(normalized, 1)
    section, offset, _, _ = parsed.function(anchor)
    changed = bytearray(normalized)
    changed[parsed.sections[section][4] + offset] ^= 1
    try:
        normalization_matches(replayed, bytes(changed), sha(bytes(changed)))
    except ValueError as error:
        control = {"name": role + "_changed_normalized_text_with_updated_hash",
                   "rejected": True, "reason": str(error)}
    else:
        raise ValueError("A changed normalized native object was accepted")
    result = {"raw": raw_identity, "object": identity(object_path), "replay": identity(replay),
              "normalization_argv": argv, "rejected_data_controls": [control],
              "altered_objects_executed": False}
    if archive is not None:
        names = build_static.run(["ar", "t", str(archive)]).decode().splitlines()
        need(names == [role + ".o"], "The actual archive member roster differs")
        member = build_static.run(["ar", "p", str(archive), role + ".o"])
        need(member == normalized, "The actual archive member differs from the normalized object")
        result["archive"] = {**identity(archive), "members": names, "member_sha256": sha(member)}
    need(build_static.ordinary(raw_path) == raw and build_static.ordinary(object_path) == normalized,
         "Independent normalization changed an actual producer object")
    return result


def dynamic_readback(raw, expected):
    exports = public_exports(raw, expected)
    parsed = link_readback.Image(raw, 3)
    controls = []
    for entry in sorted(expected):
        changed, count = bytearray(raw), 0
        for index, symbols in parsed.tables.items():
            table = parsed.sections[index]
            if table[1] != 11:
                continue
            for position, symbol in enumerate(symbols):
                name, info, target_section, value, _ = symbol
                if name == entry and target_section:
                    at = table[4] + 24 * position
                    changed[at + 4] = info & 0xf0
                    struct.pack_into("<Q", changed, at + 8, value + 1)
                    count += 1
        need(count == 1, "Dynamic entry control must select exactly one real public definition")
        try:
            public_exports(bytes(changed), expected)
        except ValueError as error:
            controls.append({"name": entry + "_dynamic_notype_entry_retargeted",
                             "rejected": True, "reason": str(error)})
        else:
            raise ValueError("A retargeted dynamic public entry was accepted")
    return {"exports": exports, "rejected_data_controls": controls, "altered_images_executed": False}


def bridge(directory, anchor, archive):
    source = directory / "bridge.c"
    source.write_text("#include <stdint.h>\n"
        "extern uint64_t " + anchor + "(const void *,uint64_t,void *,uint64_t,void *,uint64_t);\n"
        "uint64_t f0(const void *p,uint64_t n,void *s,uint64_t z,void *b,uint64_t q){\n"
        "return " + anchor + "(p,n,s,z,b,q);}\n")
    obj, image = directory / "bridge.o", directory / "fold.so"
    compile_argv = ["cc", "-c", "-fPIC", "-O0", "-fno-stack-protector",
                    "-fno-asynchronous-unwind-tables", "-fno-unwind-tables",
                    "-o", str(obj), str(source)]
    link_argv = ["cc", "-shared", "-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack",
                 "-Wl,--build-id=none,--no-relax,-Bsymbolic-functions",
                 "-o", str(image), str(obj), str(archive)]
    build_static.run(compile_argv)
    build_static.run(link_argv)
    raw, native = image.read_bytes(), (directory / "fold.o").read_bytes()
    permitted = {"f0", anchor}
    linked = link_readback.Image(raw, 3)
    objects = {anchor: native, "f0": obj.read_bytes()}
    dynamic = dynamic_readback(raw, permitted)
    result = {"image": str(image), "identity": identity(image),
              "compile_argv": compile_argv, "link_argv": link_argv,
              "bridge_source_sha256": sha(source.read_bytes()), "objects": {},
              "public_exports": dynamic["exports"],
              "rejected_data_controls": list(dynamic["rejected_data_controls"]),
              "altered_images_executed": False}

    def reject(changed, object_bytes, entry, label):
        try:
            link_readback.check_object(changed, object_bytes, entry, permitted)
        except (ValueError, AssertionError) as error:
            return {"name": label, "rejected": True, "reason": str(error)}
        raise ValueError("A changed linked image was accepted: " + label)

    for entry, object_bytes in objects.items():
        result["objects"][entry] = link_readback.check_object(raw, object_bytes, entry, permitted)
        original = link_readback.Image(object_bytes, 1)
        object_section, offset, _, _ = original.function(entry)
        image_section, address, _, _ = linked.function(entry)
        section = linked.sections[image_section]
        changed = bytearray(raw)
        changed[section[4] + address - section[3]] ^= 1
        result["rejected_data_controls"].append(reject(bytes(changed), object_bytes, entry, entry + "_body"))
        changed = bytearray(raw)
        count = 0
        for index, symbols in linked.tables.items():
            table = linked.sections[index]
            for position, symbol in enumerate(symbols):
                name, info, target_section, value, _ = symbol
                if name == entry and target_section and info & 15 == 2:
                    struct.pack_into("<Q", changed, table[4] + 24 * position + 8, value + 1)
                    count += 1
        need(count > 0, "Entry-retargeting control has no actual symbol")
        result["rejected_data_controls"].append(reject(bytes(changed), object_bytes, entry, entry + "_entry"))
        relocations = [row for row in original.sections if row[1] == 4 and row[7] == object_section and row[5]]
        need(relocations, "Call-retargeting control has no actual relocation")
        location, info, addend = struct.unpack_from("<QQq", object_bytes, relocations[0][4])
        need(info & 0xffffffff == 4 and addend == -4, "Unexpected native relocation shape")
        changed = bytearray(raw)
        changed[section[4] + address - offset - section[3] + location] ^= 1
        result["rejected_data_controls"].append(reject(bytes(changed), object_bytes, entry, entry + "_call"))
    need(image.read_bytes() == raw, "Data controls changed the actual executable image")
    return result


def capture_inputs():
    names = (
        "hia/platform/generation_streaming_bulk_fold_v34/qualify_static.py",
        "hia/platform/generation_streaming_prepare_v32/qualify_fold.py",
        "hia/platform/generation_streaming_prepare_v32/fold_fixtures.py",
        "hia/platform/generation_streaming_prepare_v32/qualify_state.py",
        "hia/platform/generation_streaming_prepare_v32/qualify_prepare.py",
        "hia/platform/generation_witness_constructor_v17/link_readback.py",
        "hia/platform/generation_optimized_native_mutation_v31/elf_exports.py",
        "hia/platform/generation_sqlite_owner_v2/link_readback.py",
        "hia/platform/task_kernel/readback_provider.py", "hia/tools/toolchain.py",
    )
    sources = build_static.admit(ROOT)
    for name in names:
        sources[ROOT / name] = build_static.ordinary(ROOT / name)
    for name in (
        "hia.platform.generation_streaming_bulk_fold_v34.build_static",
        "hia.platform.generation_streaming_prepare_v32.qualify_fold",
        "hia.platform.generation_streaming_prepare_v32.fold_fixtures",
        "hia.platform.generation_streaming_prepare_v32.qualify_state",
        "hia.platform.generation_streaming_prepare_v32.qualify_prepare",
        "hia.platform.generation_witness_constructor_v17.link_readback",
        "hia.platform.generation_optimized_native_mutation_v31.elf_exports",
        "hia.platform.generation_sqlite_owner_v2.link_readback",
        "hia.platform.task_kernel.readback_provider", "hia.tools.toolchain",
    ):
        module = importlib.import_module(name)
        need(Path(module.__file__).resolve(strict=True) == ROOT / (name.replace(".", "/") + ".py"),
             "A qualification module was imported from another root")
    toolchain.pinned_toolchain()
    for role in ("fold", "prepare"):
        composed, captured = toolchain.compose_source(ORIGINAL_PROFILE / (role + ".hepta"))
        need(sha(composed) == ORIGINAL_PROGRAMS[role]["composed_source_sha256"],
             "The complete original program composition changed: " + role)
        for path, raw in captured:
            need(path not in sources or sources[path] == raw, "Original source changed during composition")
            sources[path] = raw
    return sources


def qualify(output, backend, compiler=None, compiler_sha256=None):
    need(not output.exists(), "A fresh qualification directory is required")
    need(not output.is_relative_to(HERE), "Qualification output cannot be inside the V34 source profile")
    output.mkdir(parents=True)
    report = {
        "schema": "trnm.hia.generation-streaming-bulk-fold-qualification.v34",
        "status": "RUNNING", "backend": backend, "cases": [],
        "native_calls": 0, "original_rust_compared": False,
        "public_node_qualified": False, "service_performance_qualified": False,
        "whole_chain_qualified": False, "production_activation": False,
    }
    native_images, sources = {}, {}
    try:
        sources = capture_inputs()
        report["source_admission_completed"] = True
        original, checked = output / "original", output / "checked"
        original.mkdir()
        checked.mkdir()
        candidate = build_static.build(ROOT, checked, backend, compiler, compiler_sha256)
        kwargs = {} if backend == "direct" else {
            "compiler": str(compiler.resolve(strict=True)), "compiler_sha256": compiler_sha256}
        original_receipts = {}
        for role in ("fold", "prepare"):
            raw = original / (role + "-raw.o")
            receipt, _ = toolchain.build_native(ORIGINAL_PROFILE / (role + ".hepta"), raw,
                kind="object", byte_exports=("f0",), backend=backend, **kwargs)
            need({key: receipt["chain_migration"][key] for key in ORIGINAL_PROGRAMS[role]} ==
                 ORIGINAL_PROGRAMS[role], "The actual original native build changed its complete program: " + role)
            original_receipts[role] = receipt
        raw = original / "fold-raw.o"
        normalize = ["objcopy", "--redefine-sym=f0=trnm_g32_fold_step"]
        normalize += ["--localize-symbol=" + name for name in build_static.public_symbols(raw) if name != "f0"]
        normalize += [str(raw), str(original / "fold.o")]
        build_static.run(normalize)
        original_archive = original / "liboriginal.a"
        build_static.run(["ar", "rcsD", str(original_archive), str(original / "fold.o")])
        report["object_readback"] = {
            "original": object_readback(original, "fold", "trnm_g32_fold_step",
                original_receipts["fold"], original_archive),
            "checked": object_readback(checked, "fold", "trnm_g34_fold_step",
                candidate["compiler_receipt"], checked / "libtrnm_generation_bulk_fold_v34.a"),
        }
        report["static_readback"] = {
            "original": bridge(original, "trnm_g32_fold_step", original_archive),
            "checked": bridge(checked, "trnm_g34_fold_step", checked / "libtrnm_generation_bulk_fold_v34.a"),
        }
        prepare = original / "prepare.so"
        prepare_raw, prepare_object = original / "prepare-raw.o", original / "prepare.o"
        build_static.run(["objcopy",
            *("--localize-symbol=" + name for name in build_static.public_symbols(prepare_raw) if name != "f0"),
            str(prepare_raw), str(prepare_object)])
        report["object_readback"]["prepare"] = object_readback(original, "prepare", "f0", original_receipts["prepare"])
        build_static.run(["cc", "-shared", "-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack",
            "-Wl,--build-id=none,--no-relax,-Bsymbolic-functions", "-o", str(prepare),
            str(prepare_object)])
        report["original_prepare_readback"] = link_readback.check_object(
            prepare.read_bytes(), prepare_object.read_bytes(), "f0", {"f0"})
        report["original_prepare_dynamic_readback"] = dynamic_readback(prepare.read_bytes(), {"f0"})
        before, after = original / "fold.so", checked / "fold.so"
        native_images = {path: identity(path) for directory in (original, checked)
                         for path in directory.iterdir() if path.is_file()}
        for count in CAPACITIES:
            left, right = Fold(before), Fold(after)
            begin = time.perf_counter_ns()
            expected = left.run(count, True)
            original_ns = time.perf_counter_ns() - begin
            begin = time.perf_counter_ns()
            actual = right.run(count, True)
            checked_ns = time.perf_counter_ns() - begin
            need({key: value for key, value in expected.items() if key != "image_sha256"} ==
                 {key: value for key, value in actual.items() if key != "image_sha256"},
                 "Native fold observations differ")
            need(bytes(left.state) == bytes(right.state), "Complete fold state differs")
            banks = []
            for first, second in zip(left.banks, right.banks, strict=True):
                need(bytes(first) == bytes(second), "A complete native bank differs")
                banks.append(sha(bytes(first)))
            row = {"records": count, "original": expected, "checked": actual,
                "compared_bytes": 47 * 1048576, "complete_state_sha256": sha(bytes(left.state)),
                "complete_bank_sha256": banks, "original_driver_ns": original_ns,
                "checked_driver_ns": checked_ns, "observed_driver_ratio": original_ns / checked_ns}
            report["native_calls"] += left.calls + right.calls
            report["cases"].append(row)
            (output / ("records-" + str(count) + ".json")).write_text(json.dumps(row, indent=2) + "\n")
            print(json.dumps({"records": count, "compared_bytes": row["compared_bytes"],
                              "native_calls": left.calls + right.calls}), flush=True)
            del left, right
        controls = {name: qualify_state.qualify(prepare, image)
                    for name, image in (("original", before), ("checked", after))}
        excluded = {"elapsed_ns", "prepare_sha256", "fold_sha256"}
        need({key: value for key, value in controls["original"].items() if key not in excluded} ==
             {key: value for key, value in controls["checked"].items() if key not in excluded},
             "Original complete-state controls differ with the checked-copy fold")
        need(controls["checked"]["unchanged_count_root_controls"] == 31,
             "An original complete-state control was omitted")
        report["native_calls"] += sum(row["native_calls"] for row in controls.values())
        report.update(status="PASS_NATIVE_STATIC_FOLD_DIFFERENTIAL", state_controls=controls,
            candidate_build=candidate, original_builds=original_receipts,
            complete_original_capacities_retained=True,
            source_sha256={path.relative_to(ROOT).as_posix(): sha(raw) for path, raw in sources.items()})
        return report
    except BaseException as error:
        report.update(status="FAIL", failure=repr(error))
        raise
    finally:
        changed_sources, changed_images = [], []
        for path, raw in sources.items():
            try:
                need(build_static.ordinary(path) == raw, "Source bytes changed")
            except (OSError, ValueError) as error:
                changed_sources.append({"path": str(path), "error": repr(error)})
        for path, expected in native_images.items():
            try:
                need(identity(path) == expected, "Native artifact bytes changed")
            except (OSError, ValueError) as error:
                changed_images.append({"path": str(path), "error": repr(error)})
        report["source_interval_unchanged"] = bool(sources) and not changed_sources
        report["native_images_unchanged"] = not changed_images
        if changed_sources or changed_images:
            report.update(status="FAIL", interval_failure={"sources": changed_sources, "images": changed_images})
        (output / "result.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        need(not changed_sources and not changed_images, "Qualification inputs changed during execution")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--backend", choices=("direct", "selfhost"), required=True)
    parser.add_argument("--compiler", type=Path)
    parser.add_argument("--compiler-sha256")
    args = parser.parse_args()
    report = qualify(args.output.absolute(), args.backend, args.compiler, args.compiler_sha256)
    print(json.dumps({key: report[key] for key in ("status", "backend", "native_calls",
        "source_interval_unchanged", "native_images_unchanged", "public_node_qualified")}, sort_keys=True))


if __name__ == "__main__":
    main()
