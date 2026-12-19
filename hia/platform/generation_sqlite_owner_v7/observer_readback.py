"""Read the unchanged test observer and a bounded compiler stack-guard profile.

The original observer/import checker is frozen. This v7-only reader preserves
compiler hardening and admits its sole extra import only with the exact reviewed
two-function machine profile. It also checks the complete linked observer text,
every foreign call and each original read-only option string.
"""
import hashlib
import struct

from hia.platform.generation_sqlite_owner_v2.link_readback import Image

ENTRY = "trnm_generation_owner_v3_observe"
BASE_IMPORTS = {"getenv", "strtoul", "kill", "getpid", "_exit",
                "read", "write", "__errno_location"}
GUARD = "__stack_chk_fail"
OPTIONS = {("TRNM_GHO_" + name).encode("ascii") + b"\0" for name in
           ("TRACE_FD", "GATE_FD", "GATE_ACTION", "GATE_PHASE", "KILL_ACTION", "KILL_PHASE")}
GUARDED_TEXT_SHA256 = "b5f002289345ed8a15216d742ca98575cec1a5f0b54a69af5bf42b0213f987c1"


def need(value, reason):
    if not value:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def section_name(obj, index):
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", obj.raw)
    need(header[13] < len(obj.sections), "Observer section names are absent")
    names = obj.sections[header[13]]
    data = obj.raw[names[4]:names[4] + names[5]]
    offset = obj.sections[index][0]
    need(offset < len(data) and b"\0" in data[offset:], "Observer section name is malformed")
    return data[offset:data.index(b"\0", offset)].decode("ascii")


def layout(raw):
    obj = Image(raw, 1)
    section, offset, length, binding = obj.function(ENTRY)
    need(section < len(obj.sections), "Observer entry section is absent")
    row = obj.sections[section]
    need(binding == 1 and row[1:3] == (1, 6) and length > 0
         and offset + length <= row[5], "Observer entry is not bounded read/execute text")
    need(all(not (r[2] & 1 and r[5]) for r in obj.sections),
         "Observer acquired writable static state")
    need([i for i, r in enumerate(obj.sections) if r[1] == 1 and r[2] & 4 and r[5]]
         == [section], "Observer code escaped its retained text")
    text = raw[row[4]:row[4] + row[5]]
    relocations, used, imports, strings = [], set(), set(), set()
    for rel in obj.sections:
        if rel[1] not in (4, 9):
            continue
        need(rel[1] == 4 and rel[9] == 24 and rel[5] % 24 == 0
             and rel[6] in obj.tables and rel[7] < len(obj.sections),
             "Observer relocation table is malformed")
        table = obj.tables[rel[6]]
        is_text = rel[7] == section
        if not is_text:
            target = obj.sections[rel[7]]
            need(section_name(obj, rel[7]) == ".eh_frame" and target[1:3] == (1, 2),
                 "Observer acquired non-text runtime relocations")
        for pos in range(rel[4], rel[4] + rel[5], 24):
            at, info, addend = struct.unpack_from("<QQq", raw, pos)
            kind, index = info & 0xFFFFFFFF, info >> 32
            need(index < len(table), "Observer relocation symbol is absent")
            name, _info, target_section, address, _size = table[index]
            if not is_text:
                need(kind == 2 and target_section == section and
                     0 <= address + addend < len(text) and at + 4 <= target[5],
                     "Observer unwind metadata escapes its original text")
                continue
            need(kind in (2, 4) and addend == -4 and
                 3 <= at <= len(text) - 4 and not set(range(at, at + 4)) & used,
                 "Observer text relocation shape differs")
            used.update(range(at, at + 4))
            if kind == 4:
                need(target_section == 0 and name in BASE_IMPORTS | {GUARD}
                     and text[at - 1] == 0xE8, "Observer acquired an unreviewed foreign call")
                imports.add(name)
                value = name
            else:
                need(0 < target_section < len(obj.sections)
                     and text[at - 3:at] == b"\x48\x8d\x3d",
                     "Observer constant is not a reviewed RIP-relative option")
                data = obj.sections[target_section]
                need(data[1] == 1 and data[2] & 2 and not data[2] & 5
                     and address < data[5], "Observer option is not read-only data")
                tail = raw[data[4] + address:data[4] + data[5]]
                need(b"\0" in tail, "Observer option is unterminated")
                value = tail[:tail.index(b"\0") + 1]
                need(value in OPTIONS, "Observer acquired an unreviewed environment input")
                strings.add(value)
            relocations.append((at, kind, value))
    need(strings == OPTIONS, "Observer option roster differs")
    need(imports <= BASE_IMPORTS or imports == BASE_IMPORTS | {GUARD},
         "Observer foreign-effect roster differs")
    return obj, section, offset, length, text, relocations, imports


def guard_profile(obj, section, text, relocations, imports):
    if GUARD not in imports:
        return {"name": "original-import-roster", "stack_guard_import": False}
    need(sha(text) == GUARDED_TEXT_SHA256 and len(text) == 607
         and set(obj.functions) == {"option", ENTRY},
         "Observer compiler stack-guard profile has not been reviewed")
    need(obj.function("option") == (section, 0, 121, 0)
         and obj.function(ENTRY) == (section, 128, 479, 1),
         "Observer guarded function extents differ")
    guards = {at for at, kind, value in relocations if kind == 4 and value == GUARD}
    need(guards == {0x75, 0x25B}, "Observer stack-guard calls differ")
    rows = [
        ("option", 0x04, 0x0D, 8, 0x28, 0x2D, 0x36, 0x74, 0x54, 0x14),
        (ENTRY, 0x9E, 0xA7, 56, 0x145, 0x14A, 0x153, 0x25A, 0x44, 0x04),
    ]
    evidence = []
    for name, load, save, slot, restore, compare, branch, fail, reg, fsreg in rows:
        need(text[load:load + 9] == bytes.fromhex("64 48 8b 04 25 28 00 00 00")
             and text[save:save + 5] == b"\x48\x89\x44\x24" + bytes([slot])
             and text[restore:restore + 5] == bytes([0x48, 0x8B, reg, 0x24, slot])
             and text[compare:compare + 9] == bytes([0x64, 0x48, 0x2B, fsreg, 0x25, 0x28, 0, 0, 0]),
             "Observer did not preserve its actual FS:0x28 stack canary")
        if text[branch] == 0x75:
            destination = branch + 2 + struct.unpack_from("<b", text, branch + 1)[0]
        else:
            need(text[branch:branch + 2] == b"\x0f\x85", "Observer guard is not JNE")
            destination = branch + 6 + struct.unpack_from("<i", text, branch + 2)[0]
        need(destination == fail and text[fail] == 0xE8 and fail + 1 in guards,
             "Observer canary mismatch does not call the actual guard")
        evidence.append({"function": name, "stack_slot": slot, "load_offset": load,
                         "compare_offset": compare, "failure_call_offset": fail})
    return {"name": "gcc15-linux-x86_64-fs28-two-functions-v1",
            "stack_guard_import": True, "guarded_text_sha256": GUARDED_TEXT_SHA256,
            "functions": evidence}


def check_observer_object(raw, symbols):
    obj, section, _offset, _length, text, relocations, imports = layout(raw)
    need(symbols["defined"] == {ENTRY} and symbols["undefined"] == imports,
         "Observer symbol roster differs from its actual calls")
    profile = guard_profile(obj, section, text, relocations, imports)
    return {"object_sha256": sha(raw), "text_sha256": sha(text),
            "imports": sorted(imports), "compiler_profile": profile,
            "original_observer_source_changed": False}


def readonly_bytes(obj, address, length):
    rows = [r for r in obj.sections if r[1] == 1 and r[2] & 2 and not r[2] & 5
            and r[3] <= address and address + length <= r[3] + r[5]]
    need(len(rows) == 1, "Linked observer option escaped read-only data")
    row = rows[0]
    at = row[4] + address - row[3]
    return obj.raw[at:at + length]


def check_observer(image, raw):
    original, section, offset, length, text, relocations, imports = layout(raw)
    profile = guard_profile(original, section, text, relocations, imports)
    linked = Image(image, 3)
    _section, address, actual_length, _binding = linked.function(ENTRY)
    need(actual_length == length, "Linked observer function extent differs")
    start = address - offset
    actual = bytearray(linked.extract(start, len(text)))
    actual_sha256 = sha(actual)
    jumps, calls, constants = linked.jumps(), [], []
    for at, kind, value in relocations:
        target = start + at + 4 + struct.unpack_from("<i", actual, at)[0]
        if kind == 4:
            stub = linked.extract(target, 16)
            skip = 4 if stub.startswith(b"\xf3\x0f\x1e\xfa") else 0
            need(stub[skip:skip + 2] == b"\xff\x25",
                 "Observer foreign call has an unreviewed PLT shape")
            got = target + skip + 6 + struct.unpack_from("<i", stub, skip + 2)[0]
            need(jumps.get(got) == value, "Linked observer call was retargeted")
            calls.append({"offset": at, "target": value})
        else:
            need(readonly_bytes(linked, target, len(value)) == value,
                 "Linked observer option changed")
            constants.append(value[:-1].decode("ascii"))
        actual[at:at + 4] = text[at:at + 4]
    need(actual == text, "Linked observer machine instructions changed")
    return {"text_bytes": len(text), "object_text_sha256": sha(text),
            "linked_text_sha256": actual_sha256,
            "complete_text_equal_after_exact_relocations": True,
            "calls": calls, "option_strings": sorted(constants),
            "compiler_profile": profile, "test_observer_only": True}
