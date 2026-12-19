"""Read the complete linked carrier text and every real relocation target."""
import hashlib
import struct

from hia.platform.generation_sqlite_owner_v2.link_readback import Image

ENTRY = "trnm_generation_native_current_v14_new"
EXPORTS = {"trnm_generation_native_current_v14_" + role for role in
           ("new", "read", "is_quarantined", "is_witness_unavailable", "close")}
UNITS = ({"trnm_generation_native_current_v14_callback"}
         | {"trnm_generation_current_v11_" + role
            for role in ("new", "read", "is_quarantined", "close")}
         | {"trnm_witness_current_v13_" + role
            for role in ("new", "current", "is_unavailable", "close")})
PROVIDER = set()
LIBC = {"calloc", "free", "memcpy"}


def need(value, reason):
    if not value:
        raise ValueError(reason)


def check_carrier(image, object_bytes, *, observed):
    need(observed is False, "v14 has no C observer variant")
    original, linked = Image(object_bytes, 1), Image(image, 3)
    section, entry_offset, entry_size, entry_binding = original.function(ENTRY)
    _, entry_address, actual_size, _ = linked.function(ENTRY)
    need(entry_binding == 1 and entry_size > 0 and entry_size == actual_size,
         "Carrier entry identity or extent differs after link")
    text = original.sections[section]
    need(text[1:3] == (1, 6) and entry_offset + entry_size <= text[5],
         "Carrier is not one bounded read/execute object")
    need(all(not (row[2] & 1 and row[5]) for row in original.sections),
         "Carrier acquired writable static state")
    code_sections = [i for i, row in enumerate(original.sections)
                     if row[1] == 1 and row[2] & 4 and row[5]]
    need(code_sections == [section], "Carrier code escaped its retained text")
    start = entry_address - entry_offset
    for name in EXPORTS:
        os,oa,on,ob=original.function(name)
        ls,la,ln,lb=linked.function(name)
        need(os==section and ob==1 and on>0 and la==start+oa and ln==on,
             "complete public carrier function extent changed: "+name)
    expected = bytearray(object_bytes[text[4]:text[4] + text[5]])
    actual = bytearray(linked.extract(start, len(expected)))
    private = UNITS | PROVIDER
    if observed:
        private |= {"trnm_generation_owner_v3_observe"}
    jumps = linked.jumps()
    targets, locations = [], set()
    for row in original.sections:
        if row[1] not in (4, 9):
            continue
        need(row[1] == 4 and row[7] == section and row[9] == 24
             and row[5] % 24 == 0 and row[6] in original.tables,
             "Carrier has an unreviewed relocation section")
        symbols = original.tables[row[6]]
        for pos in range(row[4], row[4] + row[5], 24):
            offset, info, addend = struct.unpack_from("<QQq", object_bytes, pos)
            kind, symbol_index = info & 0xFFFFFFFF, info >> 32
            need(kind == 4 and addend == -4 and symbol_index < len(symbols)
                 and 3 <= offset <= len(expected) - 4 and offset not in locations,
                 "Carrier relocation shape differs")
            locations.add(offset)
            name, _info, target_section, _address, _size = symbols[symbol_index]
            need(target_section == 0 and name in private | LIBC,
                 "Carrier acquired an unreviewed foreign target")
            need(expected[offset - 1] == 0xE8, "Carrier relocation is not a direct call")
            actual_target = start + offset + 4 + struct.unpack_from("<i", actual, offset)[0]
            if name in private:
                need(actual_target == linked.function(name)[1],
                     "Carrier direct call was retargeted: " + name)
            else:
                need(kind == 4, "Carrier libc address escaped a direct PLT call")
                stub = linked.extract(actual_target, 16)
                skip = 4 if stub.startswith(b"\xf3\x0f\x1e\xfa") else 0
                need(stub[skip:skip + 2] == b"\xff\x25", "Carrier libc call has another target shape")
                got = actual_target + skip + 6 + struct.unpack_from("<i", stub, skip + 2)[0]
                need(jumps.get(got) == name, "Carrier libc call was retargeted")
            actual[offset:offset + 4] = expected[offset:offset + 4]
            targets.append(name)
    need(actual == expected, "Actual linked carrier machine instructions changed")
    need(set(targets) == private | LIBC, "Carrier omitted or added a runtime dependency")
    return {
        "text_bytes": len(expected), "text_sha256": hashlib.sha256(expected).hexdigest(),
        "relocations": len(targets), "targets": sorted(set(targets)),
        "complete_text_equal_after_exact_relocations": True,
        "runtime_c_carrier": False,
        "actual_physical_effect_callback_retained": True,
        "optional_readonly_audit_callback": True,
        "all_public_entry_extents_checked": sorted(EXPORTS),
    }
