"""Promote only the pinned local Unix methods symbol for private observation."""
import struct

from hia.platform.generation_sqlite_owner_v2.link_readback import Image, require

SYMBOL = "posixIoMethods"


def alloc_view(raw, promoted):
    image = Image(raw, 1)
    names_row = image.sections[struct.unpack_from("<H", raw, 62)[0]]
    names = raw[names_row[4]:names_row[4]+names_row[5]]

    def name(index):
        if not 0 < index < len(image.sections):
            return index
        off = image.sections[index][0]
        return names[off:names.index(b"\0", off)]

    allocated, relocations, bindings = {}, {}, []
    for index, row in enumerate(image.sections):
        if row[2] & 2:
            require(name(index) not in allocated, "Duplicate allocated section")
            allocated[name(index)] = (row[1:4], row[5], row[8:10],
                                      b"" if row[1] == 8 else raw[row[4]:row[4]+row[5]])
    for index, row in enumerate(image.sections):
        if row[1] != 4 or name(row[7]) not in allocated:
            continue
        require(row[9] == 24 and row[5] % 24 == 0 and row[6] in image.tables,
                "Unreviewed SQLite relocation section")
        symbols = image.tables[row[6]]
        entries = []
        for at in range(row[4], row[4]+row[5], 24):
            where, info, add = struct.unpack_from("<QQq", raw, at)
            sym, flags, section, address, size = symbols[info >> 32]
            if sym == SYMBOL:
                flags &= 15
            entries.append((where, info & 0xffffffff, sym, flags, name(section), address, size, add))
        require(name(index) not in relocations, "Duplicate SQLite relocation table")
        relocations[name(index)] = (name(row[7]), tuple(entries))
    for table in image.tables.values():
        for sym, info, section, address, size in table:
            if sym == SYMBOL:
                bindings.append((info, name(section), address, size))
    require(len(bindings) == 1 and bindings[0][0] == (17 if promoted else 1)
            and bindings[0][3] == 152 and bindings[0][1] in allocated,
            "Unexpected Unix methods symbol")
    return allocated, relocations, bindings[0][1:]


def promote(objcopy, command, original, output):
    command([objcopy, "--globalize-symbol=" + SYMBOL, original, output])
    require(alloc_view(original.read_bytes(), False) == alloc_view(output.read_bytes(), True),
            "Observer symbol promotion changed SQLite data/instructions or relocations")
