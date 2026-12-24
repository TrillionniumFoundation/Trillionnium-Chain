"""Reconstruct complete owned text and each genuine x86-64 relocation."""
import struct
from hia.platform.worker_journal_write.contract import elf
from . import contract
require = contract.require
SECTIONS = contract.SECTIONS


def unique(table, name):
    rows = [row for row in table if row["name"] == name and row["section"]]
    require(len(rows) == 1 and rows[0]["info"] >> 4 in (0, 1), "Native definition is not unique: " + name)
    return rows[0]


def mapped(raw, loads, address, size, offset, flags, name):
    owners = [row for row in loads if row[3] <= address and address + size <= row[3] + row[6]]
    require(size > 0 and len(owners) == 1 and owners[0][1] == flags
            and offset == owners[0][2] + address - owners[0][3]
            and offset + size <= owners[0][2] + owners[0][5] <= len(raw),
            "Complete native span is not file backed in its required PT_LOAD: " + name)
    return {"address": address, "bytes": size, "offset": offset, "flags": flags}


def plt_target(raw, sections, symbols, name, loads, relro):
    dynamic = symbols(".dynsym")
    destinations = []
    for section in sections.values():
        if section["type"] != 4 or section["link"] != sections[".dynsym"]["index"]:
            continue
        require(section["entry_bytes"] == 24 and section["bytes"] % 24 == 0, "Unknown actual dynamic relocation")
        for address, info, addend in struct.iter_unpack("<QQq", section["data"]):
            index, kind = info >> 32, info & 0xffffffff
            if kind in (6, 7) and index < len(dynamic) and dynamic[index]["name"] == name:
                require(addend == 0, "Lookup platform import has a GOT addend")
                if relro is not None:
                    require(relro[3] <= address and address + 8 <= relro[3] + relro[6],
                            "Lookup platform import is not an eager RELRO GOT binding")
                else:
                    # Qualification DSO layout may omit GNU_RELRO. Actual final
                    # PIE admission always requires RELRO and passes that row.
                    owners = [p for p in loads if p[1] == 6 and p[3] <= address
                              and address + 8 <= p[3] + p[5]]
                    require(len(owners) == 1, "Fixture DSO GOT is not wholly file-backed RW")
                destinations.append(address)
    require(destinations, "Lookup platform import has no GOT relocation: " + name)
    matches = []
    for label, step in ((".plt", 16), (".plt.sec", 16), (".plt.got", 8)):
        section = sections.get(label)
        if section is None:
            continue
        require(section["flags"] == 6 and section["entry_bytes"] in (0, step) and section["bytes"] % step == 0,
                "Unsupported actual PLT section")
        for at in range(0, section["bytes"], step):
            body = section["data"][at:at + step]
            prefix = 4 if body[:4] == b"\xf3\x0f\x1e\xfa" else 0
            if body[prefix:prefix + 2] != b"\xff\x25":
                continue
            displacement, = struct.unpack_from("<i", body, prefix + 2)
            target = section["address"] + at + prefix + 6 + displacement
            if target in destinations:
                mapped(raw, loads, section["address"] + at, step, section["offset"] + at, 5, name + " PLT")
                matches.append(section["address"] + at)
    require(len(matches) == 1, "Lookup platform import has no unique complete PLT entry: " + name)
    return matches[0]


def complete_text(member, original, raw, sections, linked, symbols, globals_, imports, loads, relro):
    header, inputs, input_symbols, _ = elf(original)
    table = input_symbols(".symtab")
    text = inputs[".text"]
    entries = [row for row in table if row["section"] == text["index"] and row["info"] >> 4 == 1]
    require(entries, "Native lookup member has no complete-text anchor")
    anchor = min(entries, key=lambda row: (row["value"], row["name"]))
    selected = unique(linked, anchor["name"])
    destination = next(row for row in sections.values() if row["index"] == selected["section"])
    base = selected["value"] - anchor["value"]
    require(destination["flags"] == 6, "Native lookup text is not read/execute")
    for entry in entries:
        actual = unique(linked, entry["name"])
        require(actual["value"] == base + entry["value"] and actual["bytes"] == entry["bytes"]
                and actual["section"] == destination["index"] and actual["info"] & 15 == entry["info"] & 15,
                "Final native lookup definition extent differs: " + entry["name"])
    expected, resolved, occupied = bytearray(text["data"]), [], set()
    by_index = {row["index"]: name for name, row in inputs.items()}
    for label, section in inputs.items():
        if section["type"] not in (4, 9) or not section["bytes"]:
            continue
        require(label == ".rela.text" and section["type"] == 4 and section["entry_bytes"] == 24
                and section["bytes"] % 24 == 0 and section["link"] == inputs[".symtab"]["index"]
                and struct.unpack_from("<I", original, header[6] + section["index"] * 64 + 44)[0] == text["index"],
                "Lookup native relocation section has an unadmitted target")
        for offset, info, addend in struct.iter_unpack("<QQq", section["data"]):
            index, kind = info >> 32, info & 0xffffffff
            span = set(range(offset, offset + 4))
            require(kind in (2, 4) and index < len(table) and offset + 4 <= len(expected)
                    and not span & occupied and expected[offset:offset + 4] == bytes(4), "Unknown native lookup relocation")
            occupied.update(span)
            reference = table[index]
            if reference["section"] == text["index"]:
                target = base + reference["value"]
            elif reference["section"]:
                name = by_index.get(reference["section"])
                require(name in SECTIONS, "Native lookup relocation reaches another owned section")
                target = sections[name]["address"] + reference["value"]
            elif reference["name"] in imports:
                require(kind == 4 and addend == -4, "Lookup runtime import is not a reviewed PLT branch")
                target = plt_target(raw, sections, symbols, reference["name"], loads, relro)
            else:
                require(reference["name"] in globals_, "Native lookup references an unadmitted global")
                target = unique(linked, reference["name"])["value"]
            if kind == 4:
                require(offset > 0 and expected[offset - 1] in (0xe8, 0xe9) and addend == -4,
                        "Lookup PLT32 relocation is not a complete reviewed branch")
            relative = target + addend - base - offset
            require(-(1 << 31) <= relative < 1 << 31, "Lookup rel32 target cannot represent its placement")
            struct.pack_into("<i", expected, offset, relative)
            resolved.append({"offset": offset, "symbol": reference["name"], "kind": kind, "addend": addend, "target": target})
    at = base - destination["address"]
    require(0 <= at and at + len(expected) <= destination["bytes"]
            and destination["data"][at:at + len(expected)] == expected, "Complete final lookup instructions differ: " + member)
    placement = mapped(raw, loads, base, len(expected), destination["offset"] + at, 5, member)
    return {"placement": placement, "original_text_sha256": contract.digest(text["data"]),
            "linked_text_sha256": contract.digest(expected), "relocations": resolved, "all_instruction_bytes_compared": True}
