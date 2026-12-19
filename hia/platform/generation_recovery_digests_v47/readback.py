"""Bind both V47 Cargo archives to fresh HIA emission and the consumer ELF.

The caller supplies the exact executable it ran. This reader does not rebuild
or execute Rust, and does not infer behavioral acceptance from linked bytes.
"""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

from hia.platform.generation_recovery_digests_v47 import build_static as build
from hia.platform.generation_bulk_consumer_v37 import build_static as retained
from hia.platform.generation_witness_constructor_v17 import link_readback

SCHEMA = "trnm.hia.recovery-digests-consumer-readback.v47"
RECEIPT = "v47-native-build.json"


def need(condition, message):
    if not condition:
        raise ValueError(message)


def exact(actual, expected, message):
    need(build.same_typed(actual, expected), message)


def identity(path):
    return build.identity(build.ordinary(Path(path)))


def reject(call, label):
    try:
        call()
    except ValueError as error:
        return {"name": label, "rejected": True, "reason": str(error)}
    raise ValueError("An altered V47 observation was accepted: " + label)


def imported_sources(root):
    """Capture every repository Python helper actually imported by this reader."""
    captured = {}
    for name, module in tuple(sys.modules.items()):
        if name != "hia" and not name.startswith("hia."):
            continue
        location = root.joinpath(*name.split("."))
        package = getattr(module, "__path__", None)
        if package is not None:
            need(list(package) and all(Path(path) == location for path in package),
                 "V47 readback imported a foreign HIA namespace")
            need(location.resolve(strict=True) == location and location.is_dir(),
                 "V47 readback imported a noncanonical HIA namespace")
        source = getattr(module, "__file__", None)
        if source is None:
            need(package is not None, "V47 readback helper has no source")
            continue
        expected = location / "__init__.py" if package is not None else location.with_suffix(".py")
        need(Path(source) == expected, "V47 readback helper belongs to another source tree")
        captured[expected] = build.ordinary(expected)
    captured[Path(__file__).resolve(strict=True)] = build.ordinary(Path(__file__).resolve(strict=True))
    return captured


def receipt_matches(actual, replayed, directory, role):
    """Relocate only recorded output paths; all claims and identities stay exact."""
    expected = copy.deepcopy(replayed)
    expected["compiler_receipt"]["output"] = str(directory / (role + "-raw.o"))
    expected["normalization_argv"][-2:] = [str(directory / (role + "-raw.o")),
                                          str(directory / (role + ".o"))]
    archive_name = build.EXPECTED_AUTHORITY["roles"][role]["archive"]
    expected["archive_argv"][-2:] = [str(directory / archive_name),
                                    str(directory / (role + ".o"))]
    exact(actual, expected, "Actual V47 receipt differs from independent source/Core/native emission")


def checked_members(raw, role, object_bytes):
    public = build.EXPECTED_AUTHORITY["roles"][role]["public"]
    members = retained.archive_members(raw, [(role + ".o", public)])
    exact(members, [(role + ".o", object_bytes)],
          "Actual V47 archive differs from its independently normalized member")
    return [{"name": name, **build.identity(value)} for name, value in members]


def archive(root, directory, output, backend, role, compiler=None, compiler_sha256=None,
            *, recorded_directory=None):
    """Independently emit HIA, preserving the actual Cargo archive unchanged."""
    root = Path(root).resolve(strict=True)
    directory = Path(directory).resolve(strict=True)
    recorded_directory = directory if recorded_directory is None else Path(recorded_directory)
    need(recorded_directory.is_absolute() and ".." not in recorded_directory.parts,
         "The V47 recorded producer directory must be an explicit absolute path")
    output = Path(output).resolve()
    need(not output.exists() and not output.is_relative_to(root)
         and not output.is_relative_to(directory) and not directory.is_relative_to(output),
         "V47 readback needs a fresh output outside the source and Cargo archive")
    output.mkdir(parents=True)
    result = {"schema": SCHEMA + ".archive", "status": "RUNNING", "backend": backend, "role": role,
              "artifact_directory": str(directory), "recorded_producer_directory": str(recorded_directory),
              "altered_objects_executed": False, "rust_rebuilt": False,
              "rust_consumer_execution_claimed": False}
    try:
        declaration, captured = build.bind(root, role)
        captured.update(imported_sources(root))
        selected_tools, selected_environment = retained.tools(), retained.environment()
        kwargs, compiler_identity = retained.select_compiler(backend, compiler, compiler_sha256)
        names = (RECEIPT, role + "-raw.o", role + ".o", declaration["archive"])
        artifacts = {directory / name: build.ordinary(directory / name) for name in names}
        actual = json.loads(artifacts[directory / RECEIPT], object_pairs_hook=build.unique_object)
        replay_directory = output / "fresh-source-emission"
        replay_directory.mkdir()
        replayed = build.emit(root, replay_directory, backend, role, **kwargs)
        # Emission imports additional real helpers. Every one is retained before
        # independent link inspection and checked again at interval close.
        for path, raw in imported_sources(root).items():
            need(path not in captured or captured[path] == raw,
                 "V47 reader source changed before emission completed")
            captured[path] = raw
        receipt_matches(actual, replayed, recorded_directory, role)
        for name in names[1:]:
            exact(artifacts[directory / name], build.ordinary(replay_directory / name),
                  "Actual V47 Cargo artifact differs from independently emitted bytes: " + name)
        raw = artifacts[directory / (role + "-raw.o")]
        normalized = artifacts[directory / (role + ".o")]
        raw_archive = artifacts[directory / declaration["archive"]]
        members = checked_members(raw_archive, role, normalized)
        controls = []
        changed_receipt = copy.deepcopy(actual)
        changed_receipt["source_sha256"].pop(next(iter(changed_receipt["source_sha256"])))
        controls.append(reject(lambda: receipt_matches(changed_receipt, replayed, recorded_directory, role),
                               role + "_omitted_source_input"))
        changed_receipt = copy.deepcopy(actual)
        changed_receipt["compiler_receipt"]["chain_migration"]["core_sha256"] = "0" * 64
        controls.append(reject(lambda: receipt_matches(changed_receipt, replayed, recorded_directory, role),
                               role + "_changed_core_receipt"))
        changed_receipt = copy.deepcopy(actual)
        changed_receipt["production_activation"] = 0
        controls.append(reject(lambda: receipt_matches(changed_receipt, replayed, recorded_directory, role),
                               role + "_changed_boolean_type"))
        original = link_readback.Image(raw, 1)
        section, offset, _, _ = original.function("f0")
        changed = bytearray(raw)
        changed[original.sections[section][4] + offset] ^= 1
        changed_receipt = copy.deepcopy(actual)
        changed_receipt["raw_identity"] = build.identity(bytes(changed))
        for key in ("artifact_sha256", "object_sha256"):
            changed_receipt["compiler_receipt"][key] = build.identity(bytes(changed))["sha256"]
        controls.append(reject(lambda: receipt_matches(changed_receipt, replayed, recorded_directory, role),
                               role + "_raw_text_and_receipt_hash_rewritten"))
        original = link_readback.Image(normalized, 1)
        section, offset, _, _ = original.function(declaration["public"])
        changed = bytearray(normalized)
        changed[original.sections[section][4] + offset] ^= 1
        controls.append(reject(lambda: exact(bytes(changed), build.ordinary(replay_directory / (role + ".o")),
                                            "Changed normalized V47 body despite a new claimed digest"),
                               role + "_normalized_text_changed"))
        changed = bytearray(raw_archive)
        at = raw_archive.find(normalized)
        need(at >= 0, "Actual V47 archive member cannot be located")
        changed[at] ^= 1
        controls.append(reject(lambda: checked_members(bytes(changed), role, normalized),
                               role + "_archive_member_changed"))
        controls.append(reject(lambda: checked_members(raw_archive + raw_archive[8:], role, normalized),
                               role + "_archive_extra_members"))
        controls.append(reject(lambda: checked_members(raw_archive[:-1], role, normalized),
                               role + "_archive_truncated"))
        for path, raw in artifacts.items():
            exact(build.ordinary(path), raw, "V47 Cargo producer artifact changed during readback")
        for path, raw in captured.items():
            exact(build.ordinary(path), raw, "V47 source changed during independent readback")
        exact(retained.tools(), selected_tools, "Native tools changed during V47 archive readback")
        exact(retained.environment(), selected_environment, "Native environment changed during V47 archive readback")
        if compiler_identity is not None:
            exact(identity(compiler_identity["path"]),
                  {key: compiler_identity[key] for key in ("bytes", "sha256")},
                  "The V47 selfhost compiler changed during readback")
        from hia.tools import toolchain
        toolchain.pinned_toolchain()
        result.update(status="PASS", public=declaration["public"],
            artifacts={path.name: build.identity(raw) for path, raw in artifacts.items()},
            archive_members=members, independent_receipt=replayed,
            rejected_data_controls=controls, source_core_and_fresh_raw_objects_replayed=True,
            normalization_independently_replayed=True, source_tool_and_artifact_intervals_unchanged=True,
            tools=selected_tools, environment=selected_environment, compiler=compiler_identity,
            source_inputs={path.relative_to(root).as_posix(): build.identity(raw) for path, raw in captured.items()})
    except BaseException as error:
        result.update(status="FAIL", failure=repr(error))
        raise
    finally:
        (output / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


def linked_image(image_bytes, objects):
    """Check both complete object texts and their exact relocation destinations."""
    expected = {build.EXPECTED_AUTHORITY["roles"][role]["public"] for role in build.ROLE_NAMES}
    exact(set(objects), set(build.ROLE_NAMES), "V47 readback requires both actual digest objects")
    linked = link_readback.Image(image_bytes, 3)
    actual = {name for rows in linked.tables.values() for name, _, section, _, _ in rows
              if section and name.startswith("trnm_g47_")}
    exact(actual, expected, "Actual consumer V47 native entry roster differs")
    static_tables = [index for index in linked.tables if linked.sections[index][1] == 2]
    need(len(static_tables) == 1, "V47 consumer needs its actual unstripped static symbol table")
    for entry in expected:
        definitions = [row for row in linked.tables[static_tables[0]] if row[0] == entry and row[2]]
        need(len(definitions) == 1 and definitions[0][1] == 18,
             "V47 consumer needs one exact global function definition: " + entry)
    result = {"image": build.identity(image_bytes), "native_entries": sorted(actual),
              "objects": {}, "rejected_data_controls": [], "altered_images_executed": False,
              "consumer_executed_by_this_reader": False, "rust_rebuilt": False}
    for role in build.ROLE_NAMES:
        object_bytes = objects[role]
        entry = build.EXPECTED_AUTHORITY["roles"][role]["public"]
        result["objects"][role] = link_readback.check_object(image_bytes, object_bytes, entry, expected)
        original = link_readback.Image(object_bytes, 1)
        object_section, offset, _, _ = original.function(entry)
        image_section, address, _, _ = linked.function(entry)
        section = linked.sections[image_section]
        changed = bytearray(image_bytes)
        changed[section[4] + address - section[3]] ^= 1
        result["rejected_data_controls"].append(reject(
            lambda: link_readback.check_object(bytes(changed), object_bytes, entry, expected),
            entry + "_linked_text_changed"))
        changed, count = bytearray(image_bytes), 0
        for index, symbols in linked.tables.items():
            table = linked.sections[index]
            for position, symbol in enumerate(symbols):
                name, info, target_section, value, _ = symbol
                if name == entry and target_section and info & 15 == 2:
                    struct.pack_into("<Q", changed, table[4] + 24 * position + 8, value + 1)
                    count += 1
        need(count > 0, "V47 entry control has no actual function symbol")
        result["rejected_data_controls"].append(reject(
            lambda: link_readback.check_object(bytes(changed), object_bytes, entry, expected),
            entry + "_linked_entry_retargeted"))
        relocations = [row for row in original.sections if row[1] == 4 and row[7] == object_section and row[5]]
        changed = bytearray(image_bytes)
        if relocations:
            location, info, addend = struct.unpack_from("<QQq", object_bytes, relocations[0][4])
            need(info & 0xffffffff == 4 and addend == -4, "Unexpected V47 call relocation shape")
            changed[section[4] + address - offset - section[3] + location] ^= 1
            label = entry + "_linked_call_retargeted"
        else:
            # Selfhost can resolve every call while emitting the object. Those
            # displacement bytes must remain exactly equal as part of the whole
            # text comparison; there is no link-time relocation to mutate.
            text = original.sections[object_section]
            changed[section[4] + address - offset - section[3] + text[5] - 1] ^= 1
            label = entry + "_linked_complete_text_tail_changed"
            result["objects"][role]["static_call_displacements_compared_as_text"] = True
        result["rejected_data_controls"].append(reject(
            lambda: link_readback.check_object(bytes(changed), object_bytes, entry, expected),
            label))
    return result


def require_executable(raw):
    """A shared compatibility library cannot stand in for the supplied executable."""
    link_readback.Image(raw, 3)
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    entry, phoff, phsize, phnum = header[4], header[5], header[9], header[10]
    need(entry > 0 and phsize == 56 and phnum > 0 and phoff >= 64
         and phoff + phsize * phnum <= len(raw), "V47 consumer lacks an executable program table")
    programs = [struct.unpack_from("<IIQQQQQQ", raw, phoff + phsize * index) for index in range(phnum)]
    need(sum(row[0] == 3 for row in programs) == 1, "V47 consumer must retain its actual program interpreter")
    need(any(row[0] == 1 and row[1] & 1 and row[3] <= entry < row[3] + row[5] for row in programs),
         "V47 consumer entry is outside its executable load segment")


def qualify(cargo_out_dir, consumer, output, backend, compiler=None, compiler_sha256=None,
            *, recorded_cargo_out_dir=None):
    directory = Path(cargo_out_dir).resolve(strict=True)
    recorded_directory = directory if recorded_cargo_out_dir is None else Path(recorded_cargo_out_dir)
    need(recorded_directory.is_absolute() and ".." not in recorded_directory.parts,
         "The recorded Cargo OUT_DIR must be an explicit absolute path")
    consumer = Path(consumer).absolute()
    image_bytes = build.ordinary(consumer)
    require_executable(image_bytes)
    output = Path(output).resolve()
    need(not output.exists() and not output.is_relative_to(ROOT)
         and not output.is_relative_to(directory) and not directory.is_relative_to(output),
         "Use a fresh V47 consumer readback directory outside the source and Cargo artifacts")
    output.mkdir(parents=True)
    result = {"schema": SCHEMA, "status": "RUNNING", "backend": backend,
              "cargo_out_dir": str(directory), "consumer": str(consumer),
              "recorded_cargo_out_dir": str(recorded_directory),
              "consumer_identity": build.identity(image_bytes), "archives": {},
              "consumer_executed_by_this_reader": False, "rust_rebuilt": False,
              "all_current_contexts_qualified": False, "whole_chain_native": False,
              "production_activation": False}
    try:
        sources = imported_sources(ROOT)
        _, bound = build.bind(ROOT, "context")
        sources.update(bound)
        objects, before = {}, {}
        for role in build.ROLE_NAMES:
            role_dir = directory / ("recovery-" + role + "-v47")
            declaration = build.EXPECTED_AUTHORITY["roles"][role]
            for name in (RECEIPT, role + "-raw.o", role + ".o", declaration["archive"]):
                path = role_dir / name
                before[path] = build.ordinary(path)
            result["archives"][role] = archive(ROOT, role_dir, output / role, backend, role,
                                               compiler, compiler_sha256,
                                               recorded_directory=recorded_directory / ("recovery-" + role + "-v47"))
            objects[role] = before[role_dir / (role + ".o")]
        result["linked_image"] = linked_image(image_bytes, objects)
        for path, raw in before.items():
            exact(build.ordinary(path), raw, "V47 Cargo artifact changed across the complete pair readback")
        for path, raw in sources.items():
            exact(build.ordinary(path), raw, "V47 source changed across the complete pair readback")
        exact(build.ordinary(consumer), image_bytes, "Actual consumer ELF changed during V47 readback")
        result.update(status="ACTUAL_CARGO_ARCHIVES_AND_CONSUMER_ELF_READBACK_PASS",
                      source_and_artifact_pair_interval_unchanged=True,
                      rejected_data_controls=sum(len(row["rejected_data_controls"]) for row in result["archives"].values())
                                             + len(result["linked_image"]["rejected_data_controls"]))
    except BaseException as error:
        result.update(status="FAIL", failure=repr(error))
        raise
    finally:
        (output / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cargo-out-dir", type=Path, required=True)
    parser.add_argument("--recorded-cargo-out-dir", type=Path,
                        help="Original absolute OUT_DIR retained in byte-identical copied producer receipts")
    parser.add_argument("--consumer", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--backend", choices=("direct", "selfhost"), required=True)
    parser.add_argument("--compiler", type=Path)
    parser.add_argument("--compiler-sha256")
    args = parser.parse_args()
    report = qualify(args.cargo_out_dir, args.consumer, args.output, args.backend,
                     args.compiler, args.compiler_sha256,
                     recorded_cargo_out_dir=args.recorded_cargo_out_dir)
    print(json.dumps({key: report[key] for key in ("status", "backend", "consumer_identity", "rejected_data_controls")}, sort_keys=True))
