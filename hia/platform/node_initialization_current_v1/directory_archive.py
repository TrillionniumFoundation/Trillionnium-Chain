"""Validate the separate two-member directory-sync publication and actual ELF bytes.

The nine-member initialization parser is retained without changes. This module
uses its structural reader for the independently emitted directory-sync archive.
No artifact mutation control is written to disk or executed.
"""
from __future__ import annotations
import re
import struct
from node_init_elf import Elf, COMPILER_SHA, exact_refusal, identity, pin, require

DIRECTORY_MEMBERS = ("node_directory_sync_step.o", "node_directory_sync_transport.o")
DIRECTORY_STEP = "trnm_node_directory_sync_step_hia_v1"
DIRECTORY_PUBLIC = "trnm_node_directory_sync_hia_v1"
DIRECTORY_ARCHIVE = (27848, "e8b4436305432406932158d7934452f50ac3aad9f03df060f729420370289365")
DIRECTORY_HEX = (55697, "1b1b65eaf5433eb12bc1065d7e64c72137fa47f72c73867ee78d12c87ff1acfa")
DIRECTORY_PINS = {
    DIRECTORY_MEMBERS[0]: (26336, "67c36354e220c9b29a0bb8c9e8fb412ac4119ae44acb459b290946a1bcfdf59f"),
    DIRECTORY_MEMBERS[1]: (1120, "c858109e6dea39a17a0a972c2dc05039831845e83f000c4121629444d1cdbe2e"),
}
DIRECTORY_TEXT = {
    DIRECTORY_MEMBERS[0]: (25724, "27e9b6ffaecd086701e5f2079f33d6bdb15d42e06915a6a2f73ca8bba45e23f5"),
    DIRECTORY_MEMBERS[1]: (237, "2b96cf892f112013726150d68492cf9596b9679c6aad18ec151dac57cad8f3b5"),
}
DIRECTORY_CALL = {"offset": 81, "type": 4, "symbol": DIRECTORY_STEP, "addend": -4}
DIRECTORY_ORIGINAL = {"bytes": 26304, "sha256": "0bbcaaaf5fe2811af6c031522e8a6ec53abc5c74ef341d21a3951ff43729a635"}
DIRECTORY_SCHEMA = "trnm.node-directory-sync.static-publication.v1"

def directory_members(raw):
    require(raw.startswith(b"!<arch>\n"), "invalid static archive")
    cursor, names, result, order = 8, b"", {}, []
    while cursor < len(raw):
        require(cursor + 60 <= len(raw), "truncated archive header")
        header = raw[cursor:cursor + 60]
        require(header[58:60] == b"\x60\n", "invalid archive header trailer")
        try:
            size = int(header[48:58].strip())
            name = header[:16].rstrip().decode("ascii")
        except (ValueError, UnicodeDecodeError) as error:
            raise ValueError("invalid archive member header") from error
        require(size >= 0 and cursor + 60 + size <= len(raw), "archive member exceeds extent")
        body = raw[cursor + 60:cursor + 60 + size]
        cursor += 60 + size
        if cursor & 1:
            require(cursor < len(raw) and raw[cursor:cursor + 1] == b"\n", "invalid archive padding")
            cursor += 1
        if name == "/":
            continue
        if name == "//":
            require(not names, "duplicate archive filename table")
            names = body
            continue
        if name.startswith("/") and name[1:].isdigit():
            off = int(name[1:])
            require(off < len(names), "archive filename index exceeds table")
            end = names.find(b"/\n", off)
            require(end >= 0, "unterminated archive filename")
            name = names[off:end].decode("ascii")
        elif name.endswith("/"):
            name = name[:-1]
        require(name in DIRECTORY_MEMBERS and name not in result, "unexpected or duplicate archive member")
        result[name] = body
        order.append(name)
    require(cursor == len(raw) and tuple(order) == DIRECTORY_MEMBERS, "archive member roster differs")
    return result

def validate_directory_archive(encoded, manifest):
    require(isinstance(manifest, dict) and manifest.get("schema") == DIRECTORY_SCHEMA
            and manifest.get("status") == "EMITTED_NOT_EXECUTED",
            "directory publication state differs")
    require(manifest.get("target") == "x86_64-linux-gnu"
            and manifest.get("profile") == "selfhost"
            and manifest.get("compiler") == {"bytes": 673903, "sha256": COMPILER_SHA},
            "directory publication target or compiler differs")
    require(manifest.get("source_interval_unchanged") is True
            and manifest.get("minimum_caller_binding_present") is True
            and manifest.get("native_io_executed_by_this_build") is False
            and manifest.get("whole_node_qualified") is False
            and manifest.get("production_activation") is False,
            "directory publication scope differs")
    require(manifest.get("member_order") == list(DIRECTORY_MEMBERS)
            and set(manifest.get("archive_members", {})) == set(DIRECTORY_MEMBERS)
            and manifest.get("public_symbol") == DIRECTORY_PUBLIC
            and manifest.get("private_step_symbol") == DIRECTORY_STEP,
            "directory publication member or symbol roster differs")
    require(manifest.get("transport_call") == {
                "offset": 81, "relocation": "R_X86_64_PLT32",
                "addend": -4, "target": DIRECTORY_STEP},
            "directory publication transport contract differs")
    require(re.fullmatch(rb"[0-9a-f]+\n", encoded) is not None,
            "directory archive hex framing differs")
    try:
        archive = bytes.fromhex(encoded[:-1].decode("ascii"))
    except (ValueError, UnicodeDecodeError) as error:
        raise ValueError("directory archive hex encoding differs") from error
    require(encoded == archive.hex().encode("ascii") + b"\n",
            "directory archive hex is not canonical")
    pin(encoded, DIRECTORY_HEX, "reviewed directory archive hex differs")
    pin(archive, DIRECTORY_ARCHIVE, "reviewed directory archive bytes differ")
    require(identity(archive) == manifest.get("archive")
            and identity(encoded) == manifest.get("archive_hex"),
            "directory archive manifest identity differs")
    members = directory_members(archive)
    for name, symbol in zip(DIRECTORY_MEMBERS, (DIRECTORY_STEP, DIRECTORY_PUBLIC)):
        body = members[name]
        pin(body, DIRECTORY_PINS[name], "reviewed directory object differs: " + name)
        parsed = Elf(body)
        require(parsed.kind == 1, "directory archive member is not ET_REL")
        text = parsed.section(".text")
        pin(parsed.bytes(text), DIRECTORY_TEXT[name], "reviewed directory object text differs: " + name)
        for section in parsed.sections:
            if section["size"] and section["flags"] & 2:
                require(section["name"] == ".text",
                        "directory object contains unexpected allocated section")
        actual = {s["name"] for s in parsed.symbols
                  if s["section"] != 0 and s["info"] >> 4 in (1, 2)}
        undefined = {s["name"] for s in parsed.symbols
                     if s["section"] == 0 and s["info"] >> 4 in (1, 2)}
        require(actual == {symbol}
                and undefined == ({DIRECTORY_STEP} if name == DIRECTORY_MEMBERS[1] else set()),
                "directory object symbol closure differs")
        row = manifest["archive_members"][name]
        require(row.get("object") == identity(body)
                and row.get("text") == identity(parsed.bytes(text))
                and row.get("defined_symbols") == [symbol],
                "directory object manifest differs")
        relocations = {s["name"]: identity(parsed.bytes(s)) for s in parsed.sections
                       if s["type"] in (4, 9) and s["size"]}
        require(relocations == row.get("relocation_sections"),
                "directory relocation section binding differs")
        require(parsed.relocations(text) ==
                ([DIRECTORY_CALL] if name == DIRECTORY_MEMBERS[1] else []),
                "directory relocation contract differs")
        if name == DIRECTORY_MEMBERS[0]:
            require(not relocations, "directory HIA object gained an external relocation")
    receipt = manifest.get("step_receipt", {})
    require(manifest.get("original_step") == DIRECTORY_ORIGINAL
            and receipt.get("schema") == "trnm.hia.selfhost-build.v1"
            and receipt.get("ok") is True and receipt.get("kind") == "object"
            and receipt.get("status") == "native_emitted_not_executed"
            and receipt.get("exports") == ["f0"]
            and receipt.get("compiler_sha256") == COMPILER_SHA
            and receipt.get("artifact_bytes") == DIRECTORY_ORIGINAL["bytes"]
            and receipt.get("artifact_sha256") == DIRECTORY_ORIGINAL["sha256"]
            and receipt.get("object_sha256") == DIRECTORY_ORIGINAL["sha256"],
            "directory original emission receipt differs")
    require(receipt.get("claims") == {
                "direct_machine_code": True, "external_linker_used": False,
                "fallback_used": False, "python_emitter_used": False,
                "self_hosted": True, "whole_native_delivery_qualified": False},
            "directory emission claim scope differs")
    sources = manifest.get("sources", {})
    inputs = ("hia/platform/node_directory_sync_v1/step.hepta",
              "hia/components.json", "hia/platform/node_init_cleanup_v1/step.hepta")
    require(all(isinstance(sources.get(name), dict)
                and set(sources[name]) == {"bytes", "sha256"} for name in inputs),
            "directory emission source bindings are absent")
    chain = receipt.get("chain_migration", {})
    require(chain.get("backend") == "selfhost"
            and chain.get("toolchain_repository") == "TrillionniumFoundation/Hepta"
            and chain.get("toolchain_revision") == "f33d8da316de8fdf27b504371f1a5310997ff548"
            and chain.get("hosted_build_driver") is True
            and chain.get("whole_chain_native") is False
            and chain.get("source_sha256") == sources[inputs[0]]["sha256"]
            and chain.get("composed_source_sha256") ==
                "d025b50101e390eb7807e7a66c07227c82271c1e13ca6556a6caa1c11b631d77"
            and chain.get("inputs") == [
                {"path": name.removeprefix("hia/"), "sha256": sources[name]["sha256"]}
                for name in inputs],
            "directory emission does not bind its complete current source closure")
    return archive, members

def inspect_directory_elf(raw, members, mode):
    require(mode in ("default", "selected"), "unknown directory artifact role")
    require(tuple(members) == DIRECTORY_MEMBERS, "complete directory inspection roster differs")
    linked = Elf(raw)
    require(linked.kind in (2, 3), "directory artifact is not executable ELF")
    names = {s["name"] for s in linked.symbols}
    if mode == "default":
        require(not names.intersection({DIRECTORY_STEP, DIRECTORY_PUBLIC}),
                "default ELF contains directory-sync HIA symbols")
        return {"mode": mode, "native_entries_absent": True, "elf": identity(raw)}
    target = linked.section(".text")
    require(target["flags"] & 4 and not target["flags"] & 1,
            "directory text section is not executable read-only")
    rows = []
    for name, anchor in zip(DIRECTORY_MEMBERS, (DIRECTORY_STEP, DIRECTORY_PUBLIC)):
        pin(members[name], DIRECTORY_PINS[name], "reviewed directory object differs: " + name)
        obj = Elf(members[name])
        text = obj.section(".text")
        original = obj.symbol(anchor)
        selected = linked.symbol(anchor)
        require(original["section"] == text["index"]
                and 0 <= original["value"] < text["size"]
                and selected["section"] == target["index"],
                "directory entry section or offset differs")
        start = selected["value"] - original["value"]
        wanted = bytearray(obj.bytes(text))
        relocations = obj.relocations(text)
        require(relocations == ([DIRECTORY_CALL] if name == DIRECTORY_MEMBERS[1] else []),
                "directory relocation contract differs")
        for relocation in relocations:
            offset = relocation["offset"]
            require(wanted[offset - 1] == 0xe8, "directory transport CALL opcode differs")
            destination = linked.symbol(DIRECTORY_STEP)["value"]
            displacement = destination - 4 - (start + offset)
            require(-(1 << 31) <= displacement < (1 << 31),
                    "directory transport CALL exceeds signed rel32")
            struct.pack_into("<i", wanted, offset, displacement)
            relocation["resolved_target"] = destination
        require(target["address"] <= start
                and start + len(wanted) <= target["address"] + target["size"],
                "directory text exceeds linked executable section")
        offset = target["offset"] + start - target["address"]
        require(raw[offset:offset + len(wanted)] == wanted,
                "directory native text differs: " + name)
        segments = [p for p in linked.segments if p["type"] == 1 and p["vaddr"] <= start
                    and start + len(wanted) <= p["vaddr"] + p["filesz"]]
        require(len(segments) == 1 and segments[0]["flags"] == 5,
                "directory text lacks one complete R-X PT_LOAD mapping")
        segment = segments[0]
        mapped = segment["offset"] + start - segment["vaddr"]
        require(raw[mapped:mapped + len(wanted)] == wanted,
                "directory actual PT_LOAD bytes differ: " + name)
        rows.append({"member": name, "anchor": anchor, "address": start,
                     "file_offset": offset, "mapped_file_offset": mapped,
                     "complete_text": identity(bytes(wanted)), "segment": segment,
                     "relocations": relocations})
    return {"mode": mode, "elf": identity(raw), "objects": rows}


def directory_mutation_controls(raw, members):
    baseline = inspect_directory_elf(raw, members, "selected")
    parsed = Elf(raw)
    records = []
    for row in baseline["objects"]:
        changed = bytearray(raw)
        offset = row["file_offset"]
        changed[offset] ^= 1
        result = exact_refusal(
            lambda data=bytes(changed): inspect_directory_elf(data, members, "selected"),
            "directory native text differs: " + row["member"])
        records.append({"name": "complete-text-" + row["member"],
                        "mutation_offset": offset, "mutant": identity(bytes(changed)), **result})
    transport = baseline["objects"][1]
    changed = bytearray(raw)
    offset = transport["file_offset"] + DIRECTORY_CALL["offset"]
    changed[offset] ^= 1
    result = exact_refusal(
        lambda: inspect_directory_elf(bytes(changed), members, "selected"),
        "directory native text differs: " + DIRECTORY_MEMBERS[1])
    records.append({"name": "resolved-directory-transport-call", "mutation_offset": offset,
                    "mutant": identity(bytes(changed)), **result})
    symtab = parsed.section(".symtab")
    for name in (DIRECTORY_STEP, DIRECTORY_PUBLIC):
        symbol = parsed.symbol(name)
        changed = bytearray(raw)
        offset = symtab["offset"] + 24 * symbol["index"]
        struct.pack_into("<I", changed, offset, 0)
        result = exact_refusal(
            lambda data=bytes(changed): inspect_directory_elf(data, members, "selected"),
            "ELF symbol missing or duplicated: " + name)
        records.append({"name": "missing-" + name, "mutation_offset": offset,
                        "mutant": identity(bytes(changed)), **result})
    result = exact_refusal(lambda: inspect_directory_elf(raw, members, "default"),
                           "default ELF contains directory-sync HIA symbols")
    records.append({"name": "selected-directory-elf-as-default", **result})
    first = baseline["objects"][0]
    segment = first["segment"]
    changed = bytearray(raw)
    delta = 1 if segment["offset"] + segment["filesz"] + 1 <= len(raw) else -1
    require(segment["offset"] + delta >= 0, "cannot construct directory PT_LOAD control")
    offset = segment["header_offset"] + 8
    struct.pack_into("<Q", changed, offset, segment["offset"] + delta)
    result = exact_refusal(lambda: inspect_directory_elf(bytes(changed), members, "selected"),
                           "directory actual PT_LOAD bytes differ: " + DIRECTORY_MEMBERS[0])
    records.append({"name": "directory-actual-PT_LOAD-mapping", "mutation_offset": offset,
                    "mutant": identity(bytes(changed)), **result})
    require(len(records) == 7 and len({row["name"] for row in records}) == 7,
            "directory ELF negative-control roster differs")
    return {"schema": "trnm.node-initialization-current.directory-elf-controls.v1",
            "status": "PASS", "cases": records, "mutants_executed": 0,
            "original_elf_unchanged": identity(raw)}
