"""Read back final private HIA machine bytes and their exact call targets.

The canonical native-object reader is reused unchanged. This linked-image
reader applies its PLT32 correspondence rule to named private units without
the unrelated SQLite layout witness required by that provider's reader.
"""
import struct

from hia.platform.task_kernel.readback_provider import elf_object, require


def verify_linked(raw, private_objects):
    require(raw[:7] == b"\x7fELF\x02\x01\x01", "Final image must be ELF64LE")
    h = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    require(h[1] in (2, 3) and h[2:4] == (62, 1) and h[11] == 64,
            "Final image must be x86-64 ET_EXEC/ET_DYN")
    require(h[6] + 64*h[12] <= len(raw), "Final section headers exceed image")
    sections = [struct.unpack_from("<IIQQQQIIQQ", raw, h[6]+64*i) for i in range(h[12])]
    units = [elf_object(value) for value in private_objects]
    wanted = {name for unit in units for name in unit["functions"]}
    require(len(wanted) == sum(len(unit["functions"]) for unit in units), "Duplicate private function name")

    def string(table, at):
        require(at < len(table) and b"\0" in table[at:], "Unbounded ELF symbol string")
        return table[at:table.index(b"\0", at)].decode("ascii")

    tables, functions = {}, {}
    for index, section in enumerate(sections):
        if section[1] not in (2, 11):
            continue
        require(section[9] == 24 and section[6] < len(sections), "Invalid linked symbol table")
        names = sections[section[6]]
        table = raw[names[4]:names[4]+names[5]]
        entries = []
        for at in range(section[4], section[4]+section[5], 24):
            name, info, _, shndx, address, size = struct.unpack_from("<IBBHQQ", raw, at)
            name = string(table, name)
            entries.append(name)
            if shndx and info & 15 == 2 and name in wanted:
                value = (address, size)
                require(name not in functions or functions[name] == value, "Ambiguous private native function")
                functions[name] = value
        tables[index] = entries

    def extract(address, size):
        matches = [s for s in sections if s[1] == 1 and s[2] & 4 and
                   s[3] <= address and address+size <= s[3]+s[5]]
        require(len(matches) == 1, "Native function lies outside exact executable section")
        s = matches[0]
        offset = s[4]+address-s[3]
        require(offset+size <= len(raw), "Native function exceeds image")
        return raw[offset:offset+size]

    jumps = {}
    for section in sections:
        if section[1] != 4:
            continue
        require(section[9] == 24 and section[6] in tables, "Invalid linked relocation table")
        for at in range(section[4], section[4]+section[5], 24):
            address, info, _ = struct.unpack_from("<QQq", raw, at)
            if info & 0xffffffff == 7:
                require(info >> 32 < len(tables[section[6]]), "Invalid PLT target")
                jumps[address] = tables[section[6]][info >> 32]
    require(wanted == set(functions), "A private native function is absent after link")
    calls, checked_bytes = 0, 0
    for unit in units:
        # Selfhost's only ELF function symbol can describe its 78-byte public
        # wrapper while hundreds of KiB of private Core bodies follow without
        # symbols. Locate and compare the whole original .text section, using
        # the single renamed export as an anchor. Symbol sizes alone are not
        # an ownership or instruction-coverage boundary.
        require(len(unit["exports"]) == 1, "Expected one exact private entry")
        anchor, (anchor_offset, anchor_size) = next(iter(unit["exports"].items()))
        address, actual_size = functions[anchor]
        require(actual_size == anchor_size and address >= anchor_offset,
                "Private entry anchor changed")
        base = address-anchor_offset
        for name, (start, size) in unit["functions"].items():
            require(functions[name] == (base+start, size), "Native section mapping changed: " + name)
        expected = bytearray(unit["text"])
        actual = bytearray(extract(base, len(expected)))
        for offset, target in unit["relocations"]:
            target_address = base+offset+4+struct.unpack_from("<i", actual, offset)[0]
            if target in functions and target_address == functions[target][0]:
                pass
            else:
                stub = extract(target_address, 16)
                skip = 4 if stub.startswith(b"\xf3\x0f\x1e\xfa") else 0
                require(stub[skip:skip+2] == b"\xff\x25", "Native call is not an admitted PLT jump")
                got = target_address+skip+6+struct.unpack_from("<i", stub, skip+2)[0]
                require(jumps.get(got) == target, "Native call was retargeted: " + target)
            actual[offset:offset+4] = expected[offset:offset+4]
            calls += 1
        require(actual == expected, "Final linked native instructions differ: " + anchor)
        checked_bytes += len(actual)
    return {"private_functions": len(wanted), "checked_foreign_calls": calls,
            "checked_native_text_bytes": checked_bytes,
            "exact_native_instructions": True, "exact_call_targets": True}
