"""Bind complete original AArch64 text and exact ordinary platform PLT targets."""
import struct
from hia.platform.worker_journal_ingress_snapshot_aarch64_v1.elf_binding import elf
from hia.platform.worker_journal_ingress_snapshot_aarch64_v1.contract import need, identity

INTERNALS = tuple("wis3_" + n for n in ("plan", "ack", "ingress", "digest", "capture"))
READER_SECTIONS = (".wis3_read_rx", ".wis3_read_rw")
IMPORTS = ("abort", "memcpy", "memset")


def file_rx_mapping(raw, address, offset, size):
    header, _, _, _ = elf(raw)
    need(header[9] == 56 and header[10] > 0
         and header[5] + header[9] * header[10] <= len(raw)
         and size > 0 and 0 <= offset <= len(raw) - size
         and 0 <= address < address + size <= 1 << 64,
         "Complete actual executable file-backed range")
    loads = []
    for index in range(header[10]):
        segment = struct.unpack_from("<IIQQQQQQ", raw, header[5] + index * 56)
        kind, flags, at, virtual, physical, file_size, memory_size, alignment = segment
        if kind != 1:
            continue
        need(file_size <= memory_size and at <= len(raw) - file_size
             and virtual + memory_size <= 1 << 64,
             "Complete bounded original PT_LOAD")
        if virtual < address + size and address < virtual + memory_size:
            loads.append((index, segment))
    need(len(loads) == 1, "Unique actual PT_LOAD for every linked instruction")
    index, segment = loads[0]
    kind, flags, at, virtual, physical, file_size, memory_size, alignment = segment
    need(flags == 5 and virtual <= address
         and address + size <= virtual + file_size
         and offset == at + address - virtual,
         "Every linked instruction is exactly file-backed read/execute")
    return {"program_header_index": index, "file_offset": at, "virtual_address": virtual,
            "file_bytes": file_size, "memory_bytes": memory_size, "flags": flags,
            "bound_address": address, "bound_offset": offset, "bound_bytes": size}


def plt_entries(raw):
    _, sections, _, relocations = elf(raw)
    section = sections[".plt"]
    need(section["flags"] == 6 and section["size"] >= 32 and section["size"] % 16 == 0,
         "Complete original AArch64 PLT layout")
    file_rx_mapping(raw, section["addr"], section["offset"], section["size"])
    slots = {}
    for r in relocations:
        if r["type"] == 1026:
            need(r["offset"] not in slots and r["addend"] == 0
                 and r["symbol"]["section"] == "UND", "Unique ordinary JUMP_SLOT")
            slots[r["offset"]] = r["symbol"]["name"]
    result = {}
    for offset in range(32, section["size"], 16):
        a, b, c, d = struct.unpack_from("<IIII", raw, section["offset"] + offset)
        need(a & 0x9f00001f == 0x90000010 and b & 0xffc003ff == 0xf9400211
             and c & 0xffc003ff == 0x91000210 and d == 0xd61f0220,
             "Exact ADRP/LDR/ADD/BR original AArch64 PLT entry")
        immediate = ((a >> 5) & 0x7ffff) << 2 | ((a >> 29) & 3)
        if immediate & (1 << 20):
            immediate -= 1 << 21
        address = section["addr"] + offset
        file_rx_mapping(raw, address, section["offset"] + offset, 16)
        page = (address & ~4095) + immediate * 4096
        target = page + ((b >> 10) & 4095) * 8
        need(target in slots and target == page + ((c >> 10) & 4095)
             and slots[target] not in result, "Exact dynamic slot target and unique PLT entry")
        result[slots[target]] = address
    need(set(IMPORTS) <= set(result), "All three original Ingress libc targets")
    return result


def bind_object(raw, image, role, plt):
    _, sections, symbols, relocations = elf(raw)
    _, final_sections, final_symbols, _ = elf(image)
    origins = [s for s in symbols[".symtab"] if s["name"] == role]
    destinations = [s for s in final_symbols[".symtab"] if s["name"] == role]
    need(len(origins) == len(destinations) == 1
         and origins[0]["section"] == destinations[0]["section"] == ".text",
         "Unique entire static Ingress object anchor")
    base = destinations[0]["value"] - origins[0]["value"]
    text, final_text = sections[".text"], final_sections[".text"]
    start = final_text["offset"] + base - final_text["addr"]
    need(final_text["flags"] == 6 and start >= final_text["offset"]
         and start + text["size"] <= final_text["offset"] + final_text["size"],
         "Entire original Ingress text is linked read/execute")
    text_mapping = file_rx_mapping(image, base, start, text["size"])
    definitions = {}
    for original in symbols[".symtab"]:
        if original["bind"] != 1 or original["section"] != ".text":
            continue
        actual = [s for s in final_symbols[".symtab"] if s["name"] == original["name"]]
        need(len(actual) == 1 and actual[0]["value"] == base + original["value"]
             and actual[0]["size"] == original["size"] and actual[0]["type"] == original["type"]
             and actual[0]["section"] == ".text" and actual[0]["bind"] in (0, 1),
             "Complete static Ingress symbol position, type and size")
        definitions[original["name"]] = actual[0]["value"]
    old = raw[text["offset"]:text["offset"] + text["size"]]
    linked = bytearray(image[start:start + text["size"]])
    changes, occupied = [], set()
    for r in relocations:
        need(r["section"] == ".text" and r["type"] in (282, 283),
             "Only original CALL26 and JUMP26 relocations")
        offset = r["offset"]
        need(offset % 4 == 0 and offset + 4 <= len(old) and offset not in occupied,
             "Complete unique relocated instruction")
        occupied.add(offset)
        symbol, addend = r["symbol"], r["addend"]
        section = symbol["section"]
        if section == ".text":
            target = base + symbol["value"] + addend
        elif section in READER_SECTIONS:
            target = final_sections[section]["addr"] + symbol["value"] + addend
        elif section == "UND" and symbol["name"] in INTERNALS:
            actual = [s for s in final_symbols[".symtab"] if s["name"] == symbol["name"]
                      and s["section"] == ".text" and s["type"] == 2]
            need(len(actual) == 1, "Exactly one linked original HIA dependency")
            target = actual[0]["value"] + addend
        else:
            need(section == "UND" and symbol["name"] in IMPORTS and symbol["name"] in plt,
                 "Only the three original platform imports")
            target = plt[symbol["name"]] + addend
        delta = target - (base + offset)
        need(delta % 4 == 0 and -(1 << 27) <= delta < (1 << 27),
             "Actual static Ingress branch range")
        before = struct.unpack_from("<I", old, offset)[0]
        after = struct.unpack_from("<I", linked, offset)[0]
        opcode = 0x94000000 if r["type"] == 283 else 0x14000000
        need(before & 0xfc000000 == opcode
             and after == (before & 0xfc000000) | ((delta // 4) & 0x03ffffff),
             "Exact original branch opcode and destination")
        linked[offset:offset + 4] = old[offset:offset + 4]
        changes.append({"offset": offset, "type": r["type"], "symbol": symbol["name"],
                        "original_symbol_section": section, "addend": addend, "actual_target": target})
    need(bytes(linked) == old, "Every original instruction and relocation is bound")
    return {"role": role, "object": identity(raw), "text": identity(old), "linked_base": base,
            "definitions": definitions, "relocations": changes,
            "all_nonrelocated_bytes_unchanged": True, "actual_file_backed_rx_mapping": text_mapping}
