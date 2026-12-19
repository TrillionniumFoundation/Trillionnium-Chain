"""Rust final-image profile; the frozen C/C++ image profile is unchanged.

The exact dynamic dependency list is supplied by the ordinary unselected Rust
test binary built with the same pinned toolchain and locked graph. All eleven
complete native text bodies and their exact allocation-call relocations remain
verified. Extra dependencies are not silently admitted.
"""
from pathlib import Path
import json
import struct
from hia.platform.worker_private_automatic_submission_v2 import static_owner as owner

contract, identity, elf = owner.contract, owner.identity, owner.elf
unique, plt_target = owner.unique, owner.plt_target
PUBLIC, IMPORTS, RENAMES, GENUINE = owner.PUBLIC, owner.IMPORTS, owner.RENAMES, owner.GENUINE


def needed(path):
    _, sections, _, string = elf(Path(path).read_bytes())
    return [string(sections[".dynstr"]["data"], value)
            for tag, value in struct.iter_unpack("<QQ", sections[".dynamic"]["data"]) if tag == 1]


def inspect_consumer(path, directory, expected_runtime):
    directory = Path(directory)
    manifest = json.loads((directory / "static-owner.json").read_bytes())
    contract.require(identity(directory / "owner.a") == manifest["archive"],
                     "Qualified static archive changed")
    contract.require(identity(directory / "owner_sections.ld") ==
                     {key: manifest["linker_script"][key] for key in ("bytes", "sha256")},
                     "Qualified static section plan changed")
    for member, expected in manifest["members"].items():
        contract.require(identity(directory / "objects" / member) == expected,
                         "Qualified static member changed: " + member)
    raw = Path(path).read_bytes()
    header, sections, symbols, string = elf(raw)
    contract.require(header[1] == 3 and header[9] == 56 and header[10] > 0,
                     "Ordinary static owner consumer must be an ELF PIE")
    segments = [struct.unpack_from("<IIQQQQQQ", raw, header[5] + index * 56)
                for index in range(header[10])]
    loads = [row for row in segments if row[0] == 1]
    contract.require(loads and all(row[1] in (4, 5, 6) and row[5] <= row[6]
                     and row[2] + row[5] <= len(raw) for row in loads),
                     "Static owner consumer has invalid or writable executable mappings")
    contract.require([row[1] for row in segments if row[0] == 0x6474e551] == [6],
                     "Static owner consumer requires one non-executable stack")
    contract.require(len([row for row in segments if row[0] == 0x6474e552 and row[1] == 4]) == 1,
                     "Static owner consumer requires GNU RELRO")
    rx, rw = sections[".wpm_file_rx"], sections[".wpm_file_rw"]
    original_file = directory / "native/v1/automatic/manual/file/owner.elf"
    contract.require((rx["bytes"], rw["bytes"], rx["flags"], rw["flags"]) == (8192, 4096, 6, 3)
                     and rx["address"] % 4096 == 0 and rw["address"] == rx["address"] + 8192
                     and rx["data"] + rw["data"] == original_file.read_bytes(),
                     "Static private File image or one-cache layout differs")
    for section, flags in ((rx, 5), (rw, 6)):
        owners = [row for row in loads if row[3] <= section["address"]
                  and section["address"] + section["bytes"] <= row[3] + row[6]]
        contract.require(len(owners) == 1 and owners[0][1] == flags
                         and section["offset"] - owners[0][2] == section["address"] - owners[0][3],
                         "Static File section has incorrect mapping permissions")
    linked = symbols(".symtab")
    shared = {name: unique(linked, name)["value"] for name in
              ("wpm_context", "wpm_context_acquire", "wpm_context_release", "wpm_statx_state")}
    contract.require(shared["wpm_statx_state"] == rw["address"], "Static metadata cache is not shared")
    for name in manifest["defined_globals"]:
        unique(linked, name)
    contract.require(not any(row["name"] in manifest["defined_globals"] for row in symbols(".dynsym")),
                     "Static owner symbol crossed a runtime dynamic boundary")
    contract.require(not any(row["name"] in {old for old, _ in RENAMES} for row in linked),
                     "Frozen shared clock names escaped static namespace isolation")
    dynamics = list(struct.iter_unpack("<QQ", sections[".dynamic"]["data"]))
    needed = [string(sections[".dynstr"]["data"], value) for tag, value in dynamics if tag == 1]
    contract.require(set(expected_runtime) <= {"libgcc_s.so.1", "libc.so.6", "ld-linux-x86-64.so.2", "libm.so.6"}
                     and "libc.so.6" in expected_runtime and len(set(expected_runtime)) == len(expected_runtime)
                     and needed == expected_runtime and not any(tag in (15, 22, 29) for tag, _ in dynamics),
                     "Unexpected static consumer dependency, search path or text relocation")
    contract.require(any(tag == 30 and value & 8 for tag, value in dynamics)
                     and any(tag == 0x6ffffffb and value & 1 for tag, value in dynamics),
                     "Static consumer requires eager binding")
    targets = {name: plt_target(sections, symbols, name) for name in ("calloc", "free")}
    observations = {}
    for member, entry_name, _ in GENUINE:
        _, original, original_symbols, _ = elf((directory / "objects" / member).read_bytes())
        table = original_symbols(".symtab")
        source_entry = unique(table, entry_name)
        contract.require(source_entry["value"] == 0
                         and source_entry["section"] == original[".text"]["index"],
                         "Genuine HIA object origin changed")
        entry = unique(linked, entry_name)
        destination = next(section for section in sections.values() if section["index"] == entry["section"])
        contract.require(destination["flags"] == 6, "Genuine static HIA text is not read/execute")
        expected = bytearray(original[".text"]["data"])
        relocations, positions = [], set()
        for section_name, section in original.items():
            if section["type"] not in (4, 9) or not section["bytes"]:
                continue
            contract.require(section_name == ".rela.text" and section["type"] == 4
                             and section["entry_bytes"] == 24 and section["bytes"] % 24 == 0,
                             "Unexpected genuine HIA relocation section")
            for offset, information, addend in struct.iter_unpack("<QQq", section["data"]):
                index, kind = information >> 32, information & 0xffffffff
                contract.require(kind == 4 and addend == -4 and index < len(table)
                                 and 1 <= offset <= len(expected) - 4 and offset not in positions,
                                 "Unexpected genuine HIA static relocation")
                imported = table[index]
                contract.require(imported["name"] in targets and imported["section"] == 0
                                 and expected[offset - 1] == 0xe8 and expected[offset:offset + 4] == bytes(4),
                                 "Genuine HIA relocation is not an exact calloc/free call")
                positions.add(offset)
                target = targets[imported["name"]]
                relative = target + addend - (entry["value"] + offset)
                contract.require(-(1 << 31) <= relative < 1 << 31, "Static allocation call exceeds rel32")
                struct.pack_into("<i", expected, offset, relative)
                relocations.append({"offset": offset, "symbol": imported["name"], "kind": kind,
                                    "addend": addend, "target": target})
        at = entry["value"] - destination["address"]
        contract.require(0 <= at and at + len(expected) <= destination["bytes"]
                         and destination["data"][at:at + len(expected)] == expected,
                         "Final static consumer changed genuine HIA bytes: " + entry_name)
        observations[entry_name] = {"bytes": len(expected), "original_text_sha256": contract.digest(original[".text"]["data"]),
                                    "linked_text_sha256": contract.digest(expected), "relocations": relocations,
                                    "all_instruction_bytes_compared": True}
    contract.require(len(observations) == 11, "Complete static HIA roster differs")
    return {"artifact": identity(path), "shared_symbols": shared, "genuine_hia_text": observations,
            "public": list(PUBLIC), "archive_runtime_imports": list(IMPORTS), "needed": needed,
            "private_file_image": identity(original_file), "exactly_one_private_context_and_cache": True,
            "static_owner_dynamic_symbols": [], "rwx": False, "executable_stack": False,
            "relro": True, "bind_now": True, "whole_executable_static": False}
