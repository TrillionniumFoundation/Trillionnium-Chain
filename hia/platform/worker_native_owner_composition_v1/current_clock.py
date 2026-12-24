"""Separate source-bound static clock owner for the ordinary Worker selection.

The seven pure decisions retain their no-import/no-relocation contract. This
archive contains the existing clock platform object and its unchanged genuine
HIA conversion. Only three declared call relocations may be resolved by linking.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess

from hia.platform.worker_profiles_successor_v5 import clock_owner_v2 as owner
from hia.platform.worker_profiles_successor_v5.clock_preflight_v2 import read_source
from hia.platform.worker_profiles_successor_v6.closure import additional_sources
from hia.platform.worker_journal_write.contract import elf
from hia.tests import worker_shell_canonical_merge_original as original

ROOT, HERE = owner.ROOT, owner.HERE
BOUNDARY = ROOT / "trillionnium/crates/trnm-worker-task-state-boundary"
COMPILER = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
TOOLCHAIN = "f33d8da316de8fdf27b504371f1a5310997ff548"
PUBLICATION = ("worker_clock_source.json", "worker_clock_binding.rs", "worker_clock_selfhost.hex")
ARCHIVE_NAME = "libtrnm_worker_clock_hia.a"
SYMBOLS = ("trnm_worker_now_ms_v1", "wnow_millis_hia")
OBJECTS = (
    ("clock_platform", "adapter.o", SYMBOLS[0],
     "fc8ec937e30a266df6740e50efe322134113fcfa04f52465700e846783d82f3f"),
    ("clock_millis", "conversion-renamed.o", SYMBOLS[1],
     "edbbf140602813e38dda34de22a4ec4af61df1d7d563f6888818b15fa60664af"),
)
CALLERS = ('hia/platform/worker_journal_file/contract.py', 'hia/platform/worker_native_owner_composition_v1/current_clock.py', 'hia/platform/worker_runtime_activation/CONTRACT.md', 'hia/platform/worker_shell_program/canonical_merge_source_inverse.json', 'hia/platform/worker_shell_program/runtime_activation_parent_inverse.json', 'hia/platform/worker_shell_program/source_inverse.json', 'hia/platform/worker_shell_program_v1/integration_source_inverse.json', 'hia/platform/worker_shell_program_v1/source_inverse.json', 'hia/tests/rust_worker_runtime_activation.rs', 'hia/tests/test_worker_clock_main_original.py', 'hia/tests/test_worker_clock_static.py', 'hia/tests/worker_clock_main_original.py', 'hia/tests/worker_retry_main_original.py', 'hia/tests/worker_retry_main_original_before_shell_v1.py', 'hia/tests/worker_shell_canonical_merge_original.py', 'hia/tests/worker_shell_path_merge_original.py', 'hia/tests/worker_shell_program_integrated_original.py', 'hia/tests/worker_shell_program_original.py', 'trillionnium/crates/trnm-worker-agent/Cargo.toml', 'trillionnium/crates/trnm-worker-agent/build.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime.rs', 'trillionnium/crates/trnm-worker-agent/src/command_runtime_parse.rs', 'trillionnium/crates/trnm-worker-agent/src/commit_salt.rs', 'trillionnium/crates/trnm-worker-agent/src/flush.rs', 'trillionnium/crates/trnm-worker-agent/src/llm_runtime_exec.rs', 'trillionnium/crates/trnm-worker-agent/src/main.rs', 'trillionnium/crates/trnm-worker-agent/src/tests_clock.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml', 'trillionnium/crates/trnm-worker-task-state-boundary/build.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/clock_build.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/decisions_build.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/clock.rs', 'trillionnium/crates/trnm-worker-task-state-boundary/src/lib.rs')
require, save = owner.require, owner.save


def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def source_map():
    original.original_main_binding(ROOT)
    from hia.tests import worker_shell_canonical_merge_original as shell_reference
    shell_binding = shell_reference.original_audit_binding(ROOT)
    require(shell_binding.get("raw_path_merge_source_inverse", {}).get("complete_roundtrip") is True
            and shell_binding.get("canonical_library_source_inverse", {}).get("complete_roundtrip") is True,
            "Current successor complete shell provider inverses required")
    from hia.tests import worker_journal_original_v7 as journal_reference
    require(Path(journal_reference.__file__).resolve() == ROOT / journal_reference.READER_PATH,
            "Journal projection reader belongs to another checkout")
    binding = journal_reference.original_journal_binding(ROOT)
    require(binding["input"] == {"path": journal_reference.JOURNAL_PATH, **journal_reference.CANDIDATE}
            and binding["projection_applied"] is True
            and binding["ordinary_consumer_code_modified"] is True
            and binding["complete_new_to_previous_to_original_source_inverses"] is True,
            "Current clock publication requires the exact task identity lock repair revision")
    result = owner.sources()
    for name in (*CALLERS, journal_reference.JOURNAL_PATH, journal_reference.READER_PATH,
                 journal_reference.RETAINED_READER_PATH):
        result[name] = identity(read_source(ROOT, name))
    for name, row in additional_sources(ROOT).items():
        require(name not in result or result[name]==row, "successor clock source disagrees")
        result[name]=row
    return dict(sorted(result.items()))


def command(argv, prefix):
    args = list(map(str, argv))
    process = subprocess.run(args, cwd=ROOT, capture_output=True, timeout=60)
    Path(str(prefix) + ".stdout.raw").write_bytes(process.stdout)
    Path(str(prefix) + ".stderr.raw").write_bytes(process.stderr)
    save(Path(str(prefix) + ".json"), {"argv": args, "exit_code": process.returncode,
         "stdout": identity(process.stdout), "stderr": identity(process.stderr)})
    require(process.returncode == 0, "Actual static clock command failed: " + str(prefix))
    return process.stdout


def object_record(raw, role, symbol):
    header, sections, symbols, _ = elf(raw)
    require(header[1] == 1, "Clock object is not ET_REL")
    table = symbols(".symtab")
    globals_ = [row for row in table if row["section"] and row["info"] >> 4 == 1]
    require(len(globals_) == 1 and globals_[0]["name"] == symbol,
            "Clock object global symbol roster differs")
    text = sections[".text"]
    require(text["flags"] == 6 and globals_[0]["section"] == text["index"],
            "Clock object is not immutable executable text")
    imports = sorted({row["name"] for row in table if row["name"] and not row["section"]})
    relocations = []
    for name, section in sections.items():
        if section["type"] not in (4, 9) or not section["bytes"]:
            continue
        require(role == "clock_platform" and name == ".rela.text" and section["type"] == 4
                and section["entry_bytes"] == 24 and section["bytes"] % 24 == 0
                and section["link"] == sections[".symtab"]["index"],
                "Clock object has an undeclared relocation section")
        section_header = struct.unpack_from("<IIQQQQIIQQ", raw, header[6] + 64 * section["index"])
        require(section_header[7] == text["index"], "Clock relocation does not target text")
        for at in range(0, section["bytes"], 24):
            offset, info, addend = struct.unpack_from("<QQq", section["data"], at)
            index, kind = info >> 32, info & 0xffffffff
            require(index < len(table) and kind == 4 and addend == -4
                    and 0 < offset and offset + 4 <= text["bytes"]
                    and text["data"][offset - 1] == 0xe8
                    and text["data"][offset:offset + 4] == bytes(4),
                    "Clock relocation is not an exact declared relative call")
            relocations.append({"offset": offset, "type": kind, "addend": addend,
                                "symbol": table[index]["name"]})
    if role == "clock_platform":
        require(imports == ["__errno_location", "clock_gettime", "wnow_millis_hia"]
                and [row["symbol"] for row in relocations]
                == ["clock_gettime", "wnow_millis_hia", "__errno_location"],
                "Clock platform imports or call relocation order differ")
    else:
        require(role == "clock_millis" and not imports and not relocations,
                "Genuine clock conversion acquired imports or relocations")
    return {"role": role, "symbol": symbol, "object": identity(raw),
            "code": identity(text["data"]), "entry_offset": globals_[0]["value"],
            "imports": imports, "relocations": relocations}


def build(output):
    output = Path(output).absolute()
    require(output.resolve() == output and not output.is_relative_to(ROOT),
            "Use a canonical new static clock output outside the checkout")
    output.mkdir(parents=True, exist_ok=False)
    owner.pinned_toolchain()
    command(["bash", ROOT / "scripts/project-preflight.sh", "--dev"], output / "preflight")
    before = source_map()
    save(output / "source-before.json", before)
    for name, expected in before.items():
        raw = read_source(ROOT, name)
        require(identity(raw) == expected, "Clock source changed during snapshot")
        path = output / "source" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    _, owner_proof = owner.build(output / "owner")
    require(owner_proof["status"] == "PASS", "Existing native clock build did not pass")
    for name in ("conversion-receipt.json", "constructor-receipt.json"):
        receipt = json.loads((output / "owner" / name).read_bytes())
        require(receipt["compiler_sha256"] == COMPILER and receipt["claims"]["self_hosted"]
                and not receipt["claims"]["fallback_used"], "Clock object used another compiler or fallback")
    objects, records = [], []
    for role, filename, symbol, digest in OBJECTS:
        raw = (output / "owner" / filename).read_bytes()
        require(sha256(raw).hexdigest() == digest, "Previously qualified clock object changed")
        target = output / filename
        target.write_bytes(raw)
        row = object_record(raw, role, symbol)
        row["object_name"] = filename
        records.append(row)
        objects.append(target)
    archive = output / ARCHIVE_NAME
    command(["/usr/bin/ar", "crsD", archive, *objects], output / "archive")
    require(command(["/usr/bin/ar", "t", archive], output / "archive-members")
            == b"adapter.o\nconversion-renamed.o\n", "Clock archive member roster differs")
    raw = archive.read_bytes()
    compact = raw.hex()
    encoded = ("\n".join(compact[at:at + 96] for at in range(0, len(compact), 96)) + "\n").encode()
    (output / PUBLICATION[2]).write_bytes(encoded)
    after = source_map()
    save(output / "source-after.json", after)
    require(before == after, "Clock static source changed during emission")
    manifest = {"schema": "trnm.worker-clock-static.v1", "backend": "selfhost",
                "compiler_sha256": COMPILER, "toolchain_commit": TOOLCHAIN,
                "target": "x86_64-unknown-linux-gnu", "sources": before,
                "objects": records, "archive": identity(raw), "archive_hex": identity(encoded),
                "self_hosted": True, "fallback_used": False,
                "owner_build": identity((output / "owner/build.json").read_bytes())}
    save(output / PUBLICATION[0], manifest)
    manifest_raw = (output / PUBLICATION[0]).read_bytes()
    constants = [
        "// Generated from the pinned full clock owner; reproduce before changing.",
        'pub const MANIFEST_SHA256: &str = "' + sha256(manifest_raw).hexdigest() + '";',
        "pub const MANIFEST_BYTES: usize = " + str(len(manifest_raw)) + ";",
        'pub const COMPILER_SHA256: &str = "' + COMPILER + '";',
        'pub const TOOLCHAIN_COMMIT: &str = "' + TOOLCHAIN + '";',
        "pub const ARCHIVE_BYTES: usize = " + str(len(raw)) + ";",
        "pub const ARCHIVE_HEX_BYTES: usize = " + str(len(encoded)) + ";",
        'pub const ARCHIVE_SHA256: &str = "' + sha256(raw).hexdigest() + '";',
        'pub const ARCHIVE_HEX_SHA256: &str = "' + sha256(encoded).hexdigest() + '";',
        "pub const SOURCES: &[(&str, usize, &str)] = &[",
    ]
    constants += ['    (' + json.dumps(name) + ", " + str(row["bytes"]) + ', "' + row["sha256"] + '"),'
                  for name, row in before.items()]
    constants.append("];")
    (output / PUBLICATION[1]).write_text("\n".join(constants) + "\n")
    save(output / "result.json", {"status": "EMITTED_NOT_EXECUTED", "source_unchanged": True,
                                 "manifest": manifest, "whole_worker_native": False})
    return output


def _at(sections, address, length, flags):
    matching = [section for section in sections.values() if section["type"] != 8
                and section["flags"] == flags and section["address"] <= address
                and address + length <= section["address"] + section["bytes"]]
    require(len(matching) == 1, "Clock link address is outside a unique declared section")
    section = matching[0]
    offset = address - section["address"]
    return section["data"][offset:offset + length]


def _libc_target(sections, symbols, target, expected):
    stub = _at(sections, target, 6, 6)
    require(stub[:2] == b"\xff\x25", "Clock external call is not the declared GNU PLT jump")
    slot = target + 6 + struct.unpack_from("<i", stub, 2)[0]
    _at(sections, slot, 8, 3)
    dynamic = symbols(".dynsym")
    observed = []
    for section in sections.values():
        if section["type"] != 4 or section["link"] != sections[".dynsym"]["index"]:
            continue
        require(section["entry_bytes"] == 24 and section["bytes"] % 24 == 0,
                "Clock dynamic relocation table is malformed")
        for at in range(0, section["bytes"], 24):
            offset, info, addend = struct.unpack_from("<QQq", section["data"], at)
            if offset != slot:
                continue
            index, kind = info >> 32, info & 0xffffffff
            require(index < len(dynamic) and kind in (6, 7) and addend == 0,
                    "Clock PLT slot has another relocation contract")
            entry = dynamic[index]
            require(entry["name"] == expected and entry["section"] == 0,
                    "Clock PLT call names another runtime provider")
            observed.append({"symbol": expected, "plt_address": target,
                             "got_address": slot, "relocation_type": kind})
    require(len(observed) == 1, "Clock libc call has no unique actual relocation")
    return observed[0]


def inspect_linked_text(raw, native_directory):
    native = Path(native_directory)
    manifest = json.loads((native / PUBLICATION[0]).read_bytes())
    require(manifest["schema"] == "trnm.worker-clock-static.v1"
            and manifest["backend"] == "selfhost" and manifest["self_hosted"] is True
            and manifest["fallback_used"] is False and manifest["compiler_sha256"] == COMPILER
            and manifest["toolchain_commit"] == TOOLCHAIN
            and manifest["target"] == "x86_64-unknown-linux-gnu"
            and identity((native / ARCHIVE_NAME).read_bytes()) == manifest["archive"]
            and identity((native / "owner/build.json").read_bytes()) == manifest["owner_build"],
            "Clock static publication identity differs")
    require([(row["role"], row["object_name"], row["symbol"]) for row in manifest["objects"]]
            == [(role, name, symbol) for role, name, symbol, _ in OBJECTS],
            "Clock object roster differs")
    header, sections, symbols, _ = elf(raw)
    require(header[1] in (2, 3) and header[9] == 56 and header[10] > 0
            and header[5] + 56 * header[10] <= len(raw), "Clock consumer ELF header differs")
    program = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + 56 * index)
               for index in range(header[10])]
    table = symbols(".symtab")
    locations = {}
    for name in SYMBOLS:
        rows = [row for row in table if row["name"] == name and row["section"]]
        require(len(rows) == 1, "Clock entry is absent or duplicated in the ordinary ELF")
        locations[name] = rows[0]["value"]
        require(not any(row["name"] == name for row in symbols(".dynsym")),
                "Clock private static entry is dynamically exported")
    observations, edges = [], []
    for row, frozen in zip(manifest["objects"], OBJECTS):
        obj = (native / row["object_name"]).read_bytes()
        require(identity(obj) == row["object"] and sha256(obj).hexdigest() == frozen[3],
                "Clock object differs from the qualified bytes")
        observed = object_record(obj, row["role"], row["symbol"])
        require(all(observed[key] == row[key] for key in observed), "Clock object metadata differs")
        _, source_sections, _, _ = elf(obj)
        code = source_sections[".text"]["data"]
        address = locations[row["symbol"]] - row["entry_offset"]
        linked = _at(sections, address, len(code), 6)
        canonical = bytearray(linked)
        for relocation in row["relocations"]:
            offset = relocation["offset"]
            target = address + offset + 4 + struct.unpack_from("<i", linked, offset)[0]
            if relocation["symbol"] == SYMBOLS[1]:
                require(target == locations[SYMBOLS[1]], "Clock does not call the linked genuine HIA conversion")
                edge = {"symbol": SYMBOLS[1], "target_address": target}
            else:
                edge = _libc_target(sections, symbols, target, relocation["symbol"])
            edge["call_address"] = address + offset - 1
            edges.append(edge)
            canonical[offset:offset + 4] = code[offset:offset + 4]
        require(bytes(canonical) == code, "Linking changed undeclared clock instructions")
        loads = [p for p in program if p[0] == 1 and p[3] <= address
                 and address + len(code) <= p[3] + p[5]]
        require(len(loads) == 1 and loads[0][1] == 5 and loads[0][2] + loads[0][5] <= len(raw)
                and loads[0][5] <= loads[0][6], "Clock text is not in a complete R-X load segment")
        load = loads[0]
        file_at = load[2] + address - load[3]
        require(raw[file_at:file_at + len(linked)] == linked,
                "Clock section bytes differ from the actual executable segment mapping")
        observations.append({"symbol": row["symbol"], "role": row["role"], "code": row["code"],
            "text_address": address, "complete_native_object": True,
            "relocation_slots": row["relocations"],
            "load_segment": {"address": load[3], "file_offset": load[2], "file_bytes": load[5],
                             "memory_bytes": load[6], "flags": "R-X"}})
    require([edge["symbol"] for edge in edges]
            == ["clock_gettime", SYMBOLS[1], "__errno_location"], "Clock linked call roster differs")
    return {"objects": observations, "calls": edges,
            "full_genuine_conversion_text": True, "undeclared_instruction_changes": False}


def install(output):
    rows = [(Path(output) / name, BOUNDARY / "native/current_profiles_v6" / name) for name in PUBLICATION]
    for source, destination in rows:
        require(source.is_file() and not destination.exists(), "Clock publication already exists or is missing")
    for source, destination in rows:
        with destination.open("xb") as stream:
            stream.write(source.read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    result = build(args.output)
    if args.install:
        install(result)
    print(json.dumps({"status": "EMITTED_NOT_EXECUTED", "output": str(result)}))
