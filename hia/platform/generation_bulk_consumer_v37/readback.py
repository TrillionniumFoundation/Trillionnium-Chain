"""Independently rebuild and inspect the V37 archive and its complete linked code."""
from __future__ import annotations

import copy
import importlib
import json
from pathlib import Path
import struct

from . import build_static as build
from hia.platform.generation_witness_constructor_v17 import link_readback
from hia.platform.generation_streaming_bulk_fold_v34 import qualify_static as original_reader

REFERENCE_PROFILE = "hia/platform/generation_streaming_prepare_v32"
REFERENCE_ARCHIVE = "libtrnm_generation_prepare_v32.a"
REFERENCE_PROGRAMS = {
    "fold": {"source": REFERENCE_PROFILE + "/fold.hepta", "public": "trnm_g32_fold_step",
             "raw_file": "fold-raw.o", "object_file": "fold.o",
             "composed_source_sha256": "b964fa40169040d65083bde5a8b489bf5dcedd475e95c54865da23729157ba64",
             "core_sha256": "39af6bb29a968ab36638499694238464a335346488ef5aa26ec1495eb77f921f"},
    "prepare": {**build.PROGRAMS["prepare"], "raw_file": "prepare-raw.o", "object_file": "prepare.o"},
}
V34_READER_SHA256 = "bd8e3c3855582253a6c277157bf7e9368c8fd670c24b675698f65c7a03e60ac0"


def reject(call, name):
    try:
        call()
    except (ValueError, AssertionError) as error:
        return {"name": name, "rejected": True, "reason": str(error)}
    raise ValueError("An altered native observation was accepted: " + name)


def exact(observed, expected, message):
    build.need(observed == expected, message)


def unique(pairs):
    result = {}
    for name, value in pairs:
        build.need(name not in result, "Duplicate native receipt field")
        result[name] = value
    return result


def checked_members(raw, programs, objects):
    members = build.archive_members(raw, [(row["object_file"], row["public"]) for row in programs.values()])
    exact({name: value for name, value in members}, objects, "Actual archive member bytes differ from independent native normalization")
    return [{"name": name, "bytes": len(value), "sha256": build.sha(value)} for name, value in members]


def native_matches(raw, receipt, replay_raw, replay_receipt, original_path):
    expected = json.loads(json.dumps(replay_receipt))
    expected["output"] = str(original_path)
    exact(receipt, expected, "Actual compiler receipt differs from independent source/Core/native emission")
    exact(raw, replay_raw, "Actual raw object differs from independent source/Core/native emission")


def archive(root, directory, output, backend, compiler=None, compiler_sha256=None, *, reference=False):
    """Admit an actual archive; native emission is replayed, Rust is never rebuilt."""
    output = output.resolve()
    build.need(not output.exists() and not output.is_relative_to(root.resolve(strict=True) / "hia"),
               "Independent native readback output must be fresh")
    output.mkdir(parents=True)
    try:
        return _archive(root, directory, output, backend, compiler, compiler_sha256, reference=reference)
    except BaseException as error:
        (output / "failure.json").write_text(json.dumps({
            "schema": "trnm.hia.generation-bulk-prepare-archive-readback.v37", "status": "FAIL",
            "backend": backend, "reference": reference, "failure": repr(error),
        }, indent=2, sort_keys=True) + "\n")
        raise


def _archive(root, directory, output, backend, compiler=None, compiler_sha256=None, *, reference=False):
    root, directory = root.resolve(strict=True), directory.resolve(strict=True)
    programs = REFERENCE_PROGRAMS if reference else build.PROGRAMS
    archive_name = REFERENCE_ARCHIVE if reference else build.ARCHIVE
    receipt_name = "v32-native-build.json" if reference else "v37-native-build.json"
    schema = "trnm.hia.generation-streaming-prepare-static.v32" if reference else build.SCHEMA
    receipt_path = directory / receipt_name
    report = json.loads(build.ordinary(receipt_path), object_pairs_hook=unique)
    for key, value in {"schema": schema, "status": "NATIVE_STATIC_ARCHIVE_EMITTED_NOT_EXECUTED",
                       "backend": backend, "sqlite_objects_in_archive": 0, "production_activation": False}.items():
        exact(report[key], value, "Native producer scope differs: " + key)
    exact(list(sorted(report["objects"])), ["fold", "prepare"], "Native object role roster differs")
    kwargs, compiler_identity = build.select_compiler(backend, compiler, compiler_sha256)
    selected_tools, selected_environment = build.tools(), build.environment()
    captured, toolchain = build.admit(root)
    if reference:
        captured = {root / REFERENCE_PROFILE / "build_static.py": build.ordinary(root / REFERENCE_PROFILE / "build_static.py")}
        for program in programs.values():
            _, _, _, _, rows = toolchain.checked_source(root / program["source"])
            for path, raw in rows:
                build.need(path not in captured or captured[path] == raw, "Reference source changed during admission")
                captured[path] = raw
    source_map = {path.relative_to(root).as_posix(): build.sha(raw) for path, raw in captured.items()}
    exact(report["source_sha256"], source_map, "Native receipt source roster is not the complete actual composition union")
    if not reference:
        exact(report["tools"], selected_tools, "Actual native build tools differ")
        exact(report["environment"], selected_environment, "Actual native selector environment differs")
        exact(report["compiler"], compiler_identity, "Actual selected native compiler differs")
        build.need(report["source_interval_unchanged"] is True, "The producer did not close its source interval")
    before = {receipt_path: build.identity(receipt_path), directory / archive_name: build.identity(directory / archive_name)}
    controls, objects, rows = [], {}, {}
    omitted = dict(report["source_sha256"])
    omitted.pop(next(iter(omitted)))
    controls.append(reject(lambda: exact(omitted, source_map, "Omitted native source input"), "omitted_native_source_input"))
    for role, program in programs.items():
        row = report["objects"][role]
        raw_path, normalized_path = directory / program["raw_file"], directory / program["object_file"]
        raw, normalized = build.ordinary(raw_path), build.ordinary(normalized_path)
        before[raw_path], before[normalized_path] = build.identity(raw_path), build.identity(normalized_path)
        checked, composed, _, _, _ = toolchain.checked_source(root / program["source"])
        exact(build.sha(composed), program["composed_source_sha256"], "The complete source composition differs")
        exact(checked.sha256, program["core_sha256"], "The actual admitted Core differs")
        replay_path = output / (role + "-independent-raw.o")
        replay_receipt, emitted = toolchain.build_native(root / program["source"], replay_path,
            kind="object", byte_exports=("f0",), backend=backend, **kwargs)
        (output / (role + "-independent-compiler.json")).write_text(json.dumps(replay_receipt, indent=2, sort_keys=True) + "\n")
        replay_raw = build.ordinary(replay_path)
        native_matches(raw, row["compiler_receipt"], replay_raw, replay_receipt, raw_path)
        exact(row["raw_sha256"], build.sha(raw), "Native raw hash differs")
        exact(row["object_sha256"], build.sha(normalized), "Native normalized hash differs")
        exact(row["public"], program["public"], "Native public entry differs")
        if not reference:
            for key, value in program.items():
                exact(row[key], value, "Native program declaration differs: " + key)
            exact(row["raw"], before[raw_path], "Repeated native raw identity differs")
            exact(row["object"], before[normalized_path], "Repeated normalized object identity differs")
            core_path = directory / (role + "-core.json")
            before[core_path] = build.identity(core_path)
            exact(row["emitted_core_file"], core_path.name, "Retained Core filename differs")
            exact(json.loads(build.ordinary(core_path), object_pairs_hook=unique), emitted,
                  "Retained emitted Core differs from independent admission")
            exact(row["emitted_core"], before[core_path], "Retained Core identity differs")
        exports = build.public_symbols(raw_path, selected_tools["nm"]["path"])
        expected_argv = ["objcopy" if reference else selected_tools["objcopy"]["path"], "--redefine-sym=f0=" + program["public"]]
        expected_argv += ["--localize-symbol=" + name for name in exports if name != "f0"]
        expected_argv += [str(raw_path), str(normalized_path)]
        exact(row["normalization_argv"], expected_argv, "Actual native normalization command differs")
        replay_normalized = output / (role + "-independent-normalized.o")
        normalization = [selected_tools["objcopy"]["path"], *expected_argv[1:-1], str(replay_normalized)]
        build.run(normalization, output, role + "-normalization")
        exact(build.ordinary(replay_normalized), normalized, "Independent native normalization differs")
        exact(build.public_symbols(normalized_path, selected_tools["nm"]["path"]), [program["public"]], "Normalized native public entry differs")
        raw_image = link_readback.Image(raw, 1)
        section, offset, _, _ = raw_image.function("f0")
        changed = bytearray(raw)
        changed[raw_image.sections[section][4] + offset] ^= 1
        changed_receipt = copy.deepcopy(row["compiler_receipt"])
        for key in ("artifact_sha256", "object_sha256"):
            changed_receipt[key] = build.sha(bytes(changed))
        controls.append(reject(lambda: native_matches(bytes(changed), changed_receipt, replay_raw, replay_receipt, raw_path),
                               role + "_raw_text_and_receipt_hash_rewritten"))
        changed_core = copy.deepcopy(row["compiler_receipt"])
        changed_core["chain_migration"]["core_sha256"] = "0" * 64
        controls.append(reject(lambda: native_matches(raw, changed_core, replay_raw, replay_receipt, raw_path), role + "_core_receipt_changed"))
        image = link_readback.Image(normalized, 1)
        section, offset, _, _ = image.function(program["public"])
        changed = bytearray(normalized)
        changed[image.sections[section][4] + offset] ^= 1
        controls.append(reject(lambda: original_reader.normalization_matches(build.ordinary(replay_normalized), bytes(changed), build.sha(bytes(changed))),
                               role + "_normalized_text_and_hash_rewritten"))
        objects[program["object_file"]] = normalized
        rows[role] = {"source": program["source"], "public": program["public"],
            "composed_source_sha256": program["composed_source_sha256"], "core_sha256": program["core_sha256"],
            "raw": before[raw_path], "normalized": before[normalized_path], "independent_raw": build.identity(replay_path),
            "independent_normalized": build.identity(replay_normalized), "normalization_argv": normalization}
    archive_path = directory / archive_name
    raw_archive = build.ordinary(archive_path)
    members = checked_members(raw_archive, programs, objects)
    exact(report["archive_sha256"], build.sha(raw_archive), "Native archive hash differs")
    if not reference:
        exact(report["archive_members"], members, "Native archive member receipt differs")
        exact(report["archive"], build.identity(archive_path), "Native archive identity differs")
        exact(report["archive_file"], archive_name, "Native archive file differs")
    expected_ar = ["ar" if reference else selected_tools["ar"]["path"], "rcsD", str(archive_path)]
    expected_ar += [str(directory / program["object_file"]) for program in programs.values()]
    exact(report["archive_argv"], expected_ar, "Native archive construction command differs")
    for index, name in enumerate(objects):
        changed = bytearray(raw_archive)
        offset = raw_archive.find(objects[name])
        build.need(offset >= 0, "Actual archive member payload cannot be located")
        changed[offset] ^= 1
        controls.append(reject(lambda: checked_members(bytes(changed), programs, objects), "archive_member_" + str(index) + "_changed_with_fresh_outer_hash"))
    controls.append(reject(lambda: checked_members(raw_archive + raw_archive[8:], programs, objects), "archive_extra_members"))
    controls.append(reject(lambda: checked_members(raw_archive[:-1], programs, objects), "archive_truncated"))
    for path, expected in before.items():
        exact(build.identity(path), expected, "Native producer input changed during independent readback")
    for path, raw in captured.items():
        exact(build.ordinary(path), raw, "Actual source changed during independent readback")
    exact(build.tools(), selected_tools, "Native tool inputs changed during independent readback")
    exact(build.environment(), selected_environment, "Native selector environment changed during independent readback")
    if compiler_identity is not None:
        exact(build.identity(Path(compiler_identity["path"])),
              {key: compiler_identity[key] for key in ("bytes", "sha256")}, "Selfhost compiler changed during readback")
    toolchain.pinned_toolchain()
    result = {"schema": "trnm.hia.generation-bulk-prepare-archive-readback.v37", "status": "PASS",
        "backend": backend, "reference": reference, "objects": rows, "archive": build.identity(archive_path),
        "archive_members": members, "rejected_data_controls": controls,
        "source_core_and_fresh_raw_objects_replayed": True, "normalization_independently_replayed": True,
        "source_tool_and_artifact_intervals_unchanged": True, "altered_objects_executed": False}
    (output / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


def linked_image(root, image_bytes, directory, *, permitted_native=None):
    """Read an actual Cargo ELF and both admitted V37 objects without compiling Rust.

    The caller binds image_bytes to the executable it actually ran. A V33 mutation
    object, when present, is checked separately by its unchanged native reader.
    """
    root, directory = root.resolve(strict=True), directory.resolve(strict=True)
    exact(Path(link_readback.__file__).resolve(strict=True),
          root / "hia/platform/generation_witness_constructor_v17/link_readback.py", "Foreign complete-text reader")
    need_root = root / "hia/platform/generation_streaming_bulk_fold_v34/qualify_static.py"
    exact(Path(original_reader.__file__).resolve(strict=True), need_root, "Foreign linked-image reader")
    exact(build.sha(build.ordinary(need_root)), V34_READER_SHA256, "Original linked-image reader differs")
    pair = {program["public"] for program in build.PROGRAMS.values()}
    permitted = pair if permitted_native is None else set(permitted_native)
    build.need(permitted in (pair, pair | {"trnm_g33_mutate_step"}), "Unexpected V37 consumer native-entry contract")
    linked = link_readback.Image(image_bytes, 3)
    entries = {name for table in linked.tables.values() for name, _, section, _, _ in table
               if section and name.startswith("trnm_g") and name.endswith("_step")}
    exact(entries, permitted, "Actual consumer native entry set differs or retains the original g32 fold")
    before = {directory / build.ARCHIVE: build.identity(directory / build.ARCHIVE)}
    objects = {}
    for role, program in build.PROGRAMS.items():
        path = directory / program["object_file"]
        before[path] = build.identity(path)
        objects[program["object_file"]] = build.ordinary(path)
    members = checked_members(build.ordinary(directory / build.ARCHIVE), build.PROGRAMS, objects)
    result = {"schema": "trnm.hia.generation-bulk-prepare-consumer-readback.v37", "status": "PASS",
        "image": {"bytes": len(image_bytes), "sha256": build.sha(image_bytes)}, "objects": {},
        "archive": before[directory / build.ARCHIVE], "archive_members": members,
        "native_entries": sorted(entries), "rejected_data_controls": [],
        "original_g32_fold_absent": True, "mutation_object_checked_by_this_reader": False,
        "rust_rebuilt": False, "consumer_executed_by_this_reader": False, "altered_images_executed": False}
    for role, program in build.PROGRAMS.items():
        entry, object_bytes = program["public"], objects[program["object_file"]]
        result["objects"][role] = link_readback.check_object(image_bytes, object_bytes, entry, permitted)
        original = link_readback.Image(object_bytes, 1)
        object_section, offset, _, _ = original.function(entry)
        image_section, address, _, _ = linked.function(entry)
        section = linked.sections[image_section]
        changed = bytearray(image_bytes)
        changed[section[4] + address - section[3]] ^= 1
        result["rejected_data_controls"].append(reject(
            lambda: link_readback.check_object(bytes(changed), object_bytes, entry, permitted), entry + "_linked_text_changed"))
        changed, count = bytearray(image_bytes), 0
        for index, symbols in linked.tables.items():
            table = linked.sections[index]
            for position, symbol in enumerate(symbols):
                name, info, target_section, value, _ = symbol
                if name == entry and target_section and info & 15 == 2:
                    struct.pack_into("<Q", changed, table[4] + 24 * position + 8, value + 1)
                    count += 1
        build.need(count > 0, "Consumer entry control has no actual symbol")
        result["rejected_data_controls"].append(reject(
            lambda: link_readback.check_object(bytes(changed), object_bytes, entry, permitted), entry + "_linked_entry_retargeted"))
        relocations = [row for row in original.sections if row[1] == 4 and row[7] == object_section and row[5]]
        build.need(bool(relocations), "Consumer call control has no actual relocation")
        location, info, addend = struct.unpack_from("<QQq", object_bytes, relocations[0][4])
        build.need(info & 0xffffffff == 4 and addend == -4, "Unexpected consumer control relocation")
        changed = bytearray(image_bytes)
        changed[section[4] + address - offset - section[3] + location] ^= 1
        result["rejected_data_controls"].append(reject(
            lambda: link_readback.check_object(bytes(changed), object_bytes, entry, permitted), entry + "_linked_call_retargeted"))
    result["rejected_data_controls"].append(reject(
        lambda: exact(entries | {"trnm_g32_fold_step"}, permitted, "Retained original g32 fold"), "retained_original_g32_fold"))
    for path, expected in before.items():
        exact(build.identity(path), expected, "Actual native archive/object changed during consumer readback")
    return result


def link_pair(root, directory, archive_path, programs, object_directory, role):
    """Keep both actual archive members in each compatibility image."""
    build.need(not directory.exists(), "Linked image output must be fresh")
    directory.mkdir(parents=True)
    need_root = root / "hia/platform/generation_streaming_bulk_fold_v34/qualify_static.py"
    exact(Path(original_reader.__file__).resolve(strict=True), need_root, "Foreign linked-image reader")
    exact(build.sha(build.ordinary(need_root)), V34_READER_SHA256, "The original published linked-image reader differs")
    selected_tools = build.tools()
    anchor = programs[role]["public"]
    source, obj, image = directory / "bridge.c", directory / "bridge.o", directory / (role + ".so")
    source.write_text("#include <stdint.h>\nextern uint64_t " + anchor + "(const void *,uint64_t,void *,uint64_t,void *,uint64_t);\n"
        "uint64_t f0(const void *p,uint64_t n,void *s,uint64_t z,void *b,uint64_t q){return " + anchor + "(p,n,s,z,b,q);}\n")
    compile_argv = [selected_tools["cc"]["path"], "-c", "-fPIC", "-O0", "-fno-stack-protector",
        "-fno-asynchronous-unwind-tables", "-fno-unwind-tables", "-o", str(obj), str(source)]
    link_argv = [selected_tools["cc"]["path"], "-shared", "-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack",
        "-Wl,--build-id=none,--no-relax,-Bsymbolic-functions", "-o", str(image), str(obj),
        "-Wl,--whole-archive", str(archive_path), "-Wl,--no-whole-archive"]
    build.run(compile_argv, directory, "bridge-compile")
    build.run(link_argv, directory, "pair-link")
    raw = build.ordinary(image)
    permitted = {"f0", *(row["public"] for row in programs.values())}
    dynamic = original_reader.dynamic_readback(raw, permitted)
    objects = {row["public"]: build.ordinary(object_directory / row["object_file"]) for row in programs.values()}
    objects["f0"] = build.ordinary(obj)
    linked = link_readback.Image(raw, 3)
    result = {"schema": "trnm.hia.generation-bulk-prepare-linked-pair.v37", "status": "PASS",
        "image": str(image), "identity": build.identity(image), "bridge_source": build.identity(source),
        "compile_argv": compile_argv, "link_argv": link_argv, "public_exports": dynamic["exports"],
        "objects": {}, "rejected_data_controls": list(dynamic["rejected_data_controls"]), "altered_images_executed": False}
    for entry, object_bytes in objects.items():
        result["objects"][entry] = link_readback.check_object(raw, object_bytes, entry, permitted)
        original = link_readback.Image(object_bytes, 1)
        object_section, offset, _, _ = original.function(entry)
        image_section, address, _, _ = linked.function(entry)
        section = linked.sections[image_section]
        changed = bytearray(raw)
        changed[section[4] + address - section[3]] ^= 1
        result["rejected_data_controls"].append(reject(lambda: link_readback.check_object(bytes(changed), object_bytes, entry, permitted), entry + "_linked_text_changed"))
        changed, count = bytearray(raw), 0
        for index, symbols in linked.tables.items():
            table = linked.sections[index]
            for position, symbol in enumerate(symbols):
                name, info, target_section, value, _ = symbol
                if name == entry and target_section and info & 15 == 2:
                    struct.pack_into("<Q", changed, table[4] + 24 * position + 8, value + 1)
                    count += 1
        build.need(count > 0, "Entry-retarget control has no actual symbol")
        result["rejected_data_controls"].append(reject(lambda: link_readback.check_object(bytes(changed), object_bytes, entry, permitted), entry + "_linked_entry_retargeted"))
        relocations = [row for row in original.sections if row[1] == 4 and row[7] == object_section and row[5]]
        build.need(bool(relocations), "Actual relocation control is missing")
        location, info, addend = struct.unpack_from("<QQq", object_bytes, relocations[0][4])
        build.need(info & 0xffffffff == 4 and addend == -4, "Unexpected actual relocation")
        changed = bytearray(raw)
        changed[section[4] + address - offset - section[3] + location] ^= 1
        result["rejected_data_controls"].append(reject(lambda: link_readback.check_object(bytes(changed), object_bytes, entry, permitted), entry + "_linked_call_retargeted"))
    exact(build.ordinary(image), raw, "Data controls changed the actual image")
    exact(build.tools(), selected_tools, "Link tools changed during linked-image readback")
    (directory / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result
