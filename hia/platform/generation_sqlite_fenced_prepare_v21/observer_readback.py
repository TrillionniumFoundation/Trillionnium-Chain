"""V21-only readback of the unchanged test observer's reviewed GCC 13 output.

The V7 reader and every prior machine profile remain frozen. This adapter uses
its complete ELF/relocation/readonly-string checks and admits one additional
exact text image, captured from public run 49707619594. No hardening is removed.
"""
import struct
from hia.platform.generation_sqlite_owner_v7.observer_readback import (
    ENTRY, GUARD, Image, guard_profile as frozen_guard_profile, layout, need,
    readonly_bytes, sha,
)

GCC13_TEXT_SHA256 = '90f54de2f1e9f145848f0198d3565d16fc2af576a9f4b7553ebd2f2a75f87087'


def guard_profile(obj, section, text, relocations, imports):
    if sha(text) != GCC13_TEXT_SHA256:
        return frozen_guard_profile(obj, section, text, relocations, imports)
    need(GUARD in imports and len(text) == 597
         and set(obj.functions) == {'option', ENTRY}, 'Reviewed GCC13 observer function roster differs')
    need(obj.function('option') == (section, 0, 121, 0)
         and obj.function(ENTRY) == (section, 128, 469, 1),
         'Reviewed GCC13 observer function extents differ')
    need(text[128:132] == bytes.fromhex('f3 0f 1e fa'), 'GCC13 observer lost actual ENDBR64')
    guards = {at for at, kind, value in relocations if kind == 4 and value == GUARD}
    need(guards == {0x75, 0x251}, 'Reviewed GCC13 canary failure calls differ')
    rows = [
        ('option', 0x04, 0x0D, 8, 0x28, 0x2D, 0x36, 0x74, 0x54, 0x14),
        (ENTRY, 0x9B, 0xA4, 56, 0x125, 0x12A, 0x133, 0x250, 0x44, 0x04),
    ]
    evidence = []
    for name, load, save, slot, restore, compare, branch, fail, reg, fsreg in rows:
        need(text[load:load + 9] == bytes.fromhex('64 48 8b 04 25 28 00 00 00')
             and text[save:save + 5] == b'\x48\x89\x44\x24' + bytes([slot])
             and text[restore:restore + 5] == bytes([0x48, 0x8B, reg, 0x24, slot])
             and text[compare:compare + 9] == bytes([0x64, 0x48, 0x2B, fsreg, 0x25, 0x28, 0, 0, 0]),
             'GCC13 observer did not preserve its actual FS:0x28 canary')
        if text[branch] == 0x75:
            destination = branch + 2 + struct.unpack_from('<b', text, branch + 1)[0]
        else:
            need(text[branch:branch + 2] == b'\x0f\x85', 'GCC13 guard is not JNE')
            destination = branch + 6 + struct.unpack_from('<i', text, branch + 2)[0]
        need(destination == fail and text[fail] == 0xE8 and fail + 1 in guards,
             'GCC13 canary mismatch does not reach the real guard import')
        evidence.append({'function': name, 'stack_slot': slot, 'load_offset': load,
                         'compare_offset': compare, 'failure_call_offset': fail})
    return {'name': 'gcc13-linux-x86_64-fs28-two-functions-v1', 'stack_guard_import': True,
            'guarded_text_sha256': GCC13_TEXT_SHA256, 'functions': evidence}


def check_observer_object(raw, symbols):
    obj, section, _offset, _length, text, relocations, imports = layout(raw)
    need(symbols['defined'] == {ENTRY} and symbols['undefined'] == imports,
         'Observer symbol roster differs from its actual calls')
    return {'object_sha256': sha(raw), 'text_sha256': sha(text), 'imports': sorted(imports),
            'compiler_profile': guard_profile(obj, section, text, relocations, imports),
            'original_observer_source_changed': False}


def check_observer(image, raw):
    original, section, offset, length, text, relocations, imports = layout(raw)
    profile = guard_profile(original, section, text, relocations, imports)
    linked = Image(image, 3)
    _section, address, actual_length, _binding = linked.function(ENTRY)
    need(actual_length == length, 'Linked observer function extent differs')
    start = address - offset
    actual = bytearray(linked.extract(start, len(text)))
    actual_sha256 = sha(actual)
    jumps, calls, constants = linked.jumps(), [], []
    for at, kind, value in relocations:
        target = start + at + 4 + struct.unpack_from('<i', actual, at)[0]
        if kind == 4:
            stub = linked.extract(target, 16)
            skip = 4 if stub.startswith(b'\xf3\x0f\x1e\xfa') else 0
            need(stub[skip:skip + 2] == b'\xff\x25', 'Observer foreign call has an unreviewed PLT shape')
            got = target + skip + 6 + struct.unpack_from('<i', stub, skip + 2)[0]
            need(jumps.get(got) == value, 'Linked observer call was retargeted')
            calls.append({'offset': at, 'target': value})
        else:
            need(readonly_bytes(linked, target, len(value)) == value, 'Linked observer option changed')
            constants.append(value[:-1].decode('ascii'))
        actual[at:at + 4] = text[at:at + 4]
    need(actual == text, 'Linked observer machine instructions changed')
    return {'text_bytes': len(text), 'object_text_sha256': sha(text), 'linked_text_sha256': actual_sha256,
            'complete_text_equal_after_exact_relocations': True, 'calls': calls,
            'option_strings': sorted(constants), 'compiler_profile': profile, 'test_observer_only': True}
