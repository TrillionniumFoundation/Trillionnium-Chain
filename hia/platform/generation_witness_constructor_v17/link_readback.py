"""Read complete native object text and every link-time call target."""
import hashlib
import struct

from hia.platform.generation_sqlite_owner_v2.link_readback import Image

LIBC = {'abort', 'calloc', 'free', 'memcpy', 'memset', 'memmove'}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def check_object(image, object_bytes, anchor, permitted_native):
    original, linked = Image(object_bytes, 1), Image(image, 3)
    section, offset, size, binding = original.function(anchor)
    _, address, linked_size, _ = linked.function(anchor)
    need(binding == 1 and size > 0 and size == linked_size,
         'Actual linked object anchor extent differs: ' + anchor)
    text = original.sections[section]
    need(text[1:3] == (1, 6) and offset + size <= text[5], 'Actual object code section differs')
    need(all(not (row[2] & 1 and row[5]) for row in original.sections),
         'Unexpected writable static native data')
    need([index for index, row in enumerate(original.sections)
          if row[1] == 1 and row[2] & 4 and row[5]] == [section],
         'Actual code escaped the retained object text')
    start = address - offset
    expected = bytearray(object_bytes[text[4]:text[4] + text[5]])
    actual = bytearray(linked.extract(start, len(expected)))
    jumps = linked.jumps()
    locations, targets, local_targets = set(), [], []
    for row in original.sections:
        if row[1] not in (4, 9):
            continue
        need(row[1] == 4 and row[7] == section and row[9] == 24
             and row[5] % 24 == 0 and row[6] in original.tables,
             'Unreviewed native relocation section')
        symbols = original.tables[row[6]]
        for position in range(row[4], row[4] + row[5], 24):
            location, info, addend = struct.unpack_from('<QQq', object_bytes, position)
            kind, index = info & 0xffffffff, info >> 32
            need(kind == 4 and addend == -4 and index < len(symbols)
                 and 1 <= location <= len(expected) - 4 and location not in locations,
                 'Unexpected direct native call relocation')
            locations.add(location)
            name, symbol_info, target_section, target_address, target_size = symbols[index]
            need(expected[location - 1] in (0xe8, 0xe9), 'Native relocation is not CALL/JMP rel32')
            destination = start + location + 4 + struct.unpack_from('<i', actual, location)[0]
            if target_section:
                need(target_section == section and symbol_info == 2 and target_size > 0
                     and target_address + target_size <= len(expected)
                     and destination == start + target_address,
                     'Private Direct call escaped its exact retained function: ' + name)
                local_targets.append(name)
            elif name in permitted_native:
                need(destination == linked.function(name)[1], 'Native owner call was retargeted: ' + name)
            else:
                need(name in LIBC, 'Unreviewed native imported function: ' + name)
                stub = linked.extract(destination, 16)
                skip = 4 if stub.startswith(b'\xf3\x0f\x1e\xfa') else 0
                need(stub[skip:skip + 2] == b'\xff\x25', 'Native libc PLT target shape changed')
                got = destination + skip + 6 + struct.unpack_from('<i', stub, skip + 2)[0]
                need(jumps.get(got) == name, 'Native libc target differs: ' + name)
            actual[location:location + 4] = expected[location:location + 4]
            if not target_section:
                targets.append(name)
    need(actual == expected, 'Actual linked machine text differs: ' + anchor)
    return {'anchor': anchor, 'text_bytes': len(expected),
            'text_sha256': hashlib.sha256(expected).hexdigest(),
            'relocations': len(locations), 'targets': sorted(set(targets)),
            'private_direct_call_relocations': len(local_targets),
            'private_direct_functions': sorted(set(local_targets)),
            'complete_text_equal_after_exact_relocations': True,
            'actual_native_targets_bound_inside_image': True}
