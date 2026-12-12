"""Check the qualified provider after private, static SQLite symbol binding.

The canonical provider reader still checks the original provider.so unchanged.
Its public SQLite PLT layout differs from this one-export artifact: the linker
resolves SQLite calls inside the same ELF. This reader additionally checks
those exact targets against the captured, locked SQLite object. It does not
admit arbitrary local calls or change the canonical provider's gate.
"""
import struct

from hia.platform.task_kernel.readback_provider import WITNESS, elf_object, require


class Image:
    def __init__(self, raw, kind):
        require(len(raw) >= 64 and raw[:7] == b"\x7fELF\x02\x01\x01", "Expected ELF64LE")
        self.raw = raw
        header = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
        require(header[1:4] == (kind, 62, 1) and header[11] == 64
                and 0 < header[12] <= 65535 and header[6] + 64 * header[12] <= len(raw),
                "Unexpected native ELF shape")
        self.sections = [struct.unpack_from("<IIQQQQIIQQ", raw, header[6] + 64 * i)
                         for i in range(header[12])]
        for row in self.sections:
            require(row[1] == 8 or row[4] <= len(raw) and row[5] <= len(raw) - row[4],
                    "Native section exceeds captured image")
        self.tables, self.functions = {}, {}
        for index, row in enumerate(self.sections):
            if row[1] not in (2, 11):
                continue
            require(row[9] == 24 and row[5] % 24 == 0 and row[6] < len(self.sections),
                    "Malformed native symbol table")
            strings = self.sections[row[6]]
            table = raw[strings[4]:strings[4] + strings[5]]
            entries = []
            for pos in range(row[4], row[4] + row[5], 24):
                name, info, other, section, address, size = struct.unpack_from("<IBBHQQ", raw, pos)
                require(name < len(table) and b"\0" in table[name:], "Unterminated native symbol")
                name = table[name:table.index(b"\0", name)].decode("ascii")
                entries.append((name, info, section, address, size))
                if section and info & 15 == 2 and name:
                    found = (section, address, size, info >> 4)
                    self.functions.setdefault(name, set()).add(found)
            self.tables[index] = entries

    def function(self, name):
        found = self.functions.get(name, set())
        require(len(found) == 1, "Missing or ambiguous linked function: " + name)
        return next(iter(found))

    def extract(self, address, length):
        matches = [s for s in self.sections if s[1] == 1 and s[2] & 4
                   and s[3] <= address and address + length <= s[3] + s[5]]
        require(len(matches) == 1, "Actual native function exceeds executable section")
        section = matches[0]
        begin = section[4] + address - section[3]
        return self.raw[begin:begin + length]

    def jumps(self):
        result = {}
        for section in self.sections:
            if section[1] != 4:
                continue
            require(section[9] == 24 and section[5] % 24 == 0 and section[6] in self.tables,
                    "Malformed actual relocation table")
            table = self.tables[section[6]]
            for at in range(section[4], section[4] + section[5], 24):
                address, info, _addend = struct.unpack_from("<QQq", self.raw, at)
                if info & 0xFFFFFFFF == 7:
                    require(info >> 32 < len(table), "Unknown PLT target")
                    require(address not in result, "Duplicate actual GOT relocation")
                    result[address] = table[info >> 32][0]
        return result


def checked_sqlite_function(original, linked, name):
    section, offset, length, binding = original.function(name)
    _actual_section, address, actual_length, _binding = linked.function(name)
    require(binding == 1 and length > 0 and actual_length == length,
            "Private SQLite call does not bind the exact compiled global function")
    require(section < len(original.sections), "SQLite function section is absent")
    source_section = original.sections[section]
    require(source_section[1] == 1 and source_section[2] & 4 and
            offset + length <= source_section[5], "SQLite function exceeds its original text")
    begin = source_section[4] + offset
    expected = bytearray(original.raw[begin:begin + length])
    actual = bytearray(linked.extract(address, length))
    for row in original.sections:
        if row[1] != 4 or row[7] != section:
            continue
        require(row[9] == 24 and row[5] % 24 == 0, "Malformed original SQLite relocations")
        for pos in range(row[4], row[4] + row[5], 24):
            location, info, _addend = struct.unpack_from("<QQq", original.raw, pos)
            if not offset <= location < offset + length:
                continue
            relocation = info & 0xFFFFFFFF
            require(relocation in (1, 2, 4, 9, 41, 42), "Unreviewed SQLite text relocation")
            width = 8 if relocation == 1 else 4
            relative = location - offset
            require(relative + width <= length, "SQLite relocation straddles a function")
            actual[relative:relative + width] = expected[relative:relative + width]
    require(actual == expected, "Private SQLite target's actual instructions differ: " + name)
    return address


def check_linked_provider(raw, provider_object, witness_object, sqlite_object):
    provider, witness = elf_object(provider_object), elf_object(witness_object)
    linked, sqlite = Image(raw, 3), Image(sqlite_object, 1)
    admitted = set(provider["functions"]) | set(WITNESS)
    functions = {name: linked.function(name)[1:3] for name in admitted}
    jumps = linked.jumps()
    checked_targets = set()
    for name, (start, size) in provider["functions"].items():
        address, actual_size = functions[name]
        require(actual_size == size, "Linked native provider function extent differs")
        expected = bytearray(provider["text"][start:start + size])
        actual = bytearray(linked.extract(address, size))
        for offset, target in provider["relocations"]:
            if not start <= offset < start + size:
                continue
            relative = offset - start
            actual_target = address + relative + 4 + struct.unpack_from("<i", actual, relative)[0]
            if target in functions and actual_target == functions[target][0]:
                pass
            elif target.startswith("sqlite3_") and target in sqlite.functions:
                exact = checked_sqlite_function(sqlite, linked, target)
                require(actual_target == exact, "Native provider call targets another SQLite function")
                checked_targets.add(target)
            else:
                stub = linked.extract(actual_target, 16)
                skip = 4 if stub.startswith(b"\xf3\x0f\x1e\xfa") else 0
                require(stub[skip:skip + 2] == b"\xff\x25", "Native call escapes reviewed local/PLT targets")
                got = actual_target + skip + 6 + struct.unpack_from("<i", stub, skip + 2)[0]
                require(jumps.get(got) == target, "Native provider foreign call was retargeted")
            actual[relative:relative + 4] = expected[relative:relative + 4]
        require(actual == expected, "Linked native provider instructions changed: " + name)
    witness_start = functions["trnm_io_witness_layout"][0]
    for name, (offset, size) in WITNESS.items():
        require(functions[name] == (witness_start + offset, size), "Native witness function moved")
    require(linked.extract(witness_start, len(witness["text"])) == witness["text"],
            "Linked native ABI witness bytes changed")
    require(checked_targets, "No actual native-to-SQLite binding was checked")
    return sorted(checked_targets)
