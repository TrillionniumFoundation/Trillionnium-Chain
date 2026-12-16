"""Mechanically derive the V24 owner emitter from the pinned frozen literal ELF.

This authoring tool does not build or execute a runtime carrier. Production
builds compile owned_emitter.hepta and execute that real HIA emitter.
"""
from __future__ import annotations
from pathlib import Path
import argparse
import hashlib
import json
import re
import struct

HERE = Path(__file__).resolve().parent.parent
ROOT = HERE.parents[2]
FROZEN = ROOT / 'hia/platform/pq_auth/owned_emitter.hepta'
SOURCE_SHA256 = '010490633124b499d356c4ea50edc387a0ee3486bc65eb8d5e97e026f3b06960'
OLD_OBJECT_SHA256 = 'f2ce7390aa8bdefaac79f57b9a232235d1f17975847fccd1154d4fc3d37a3f5e'
NEW_OBJECT_SHA256 = '67d49b06c7bb9875029fabfbb4e1b595799ca0d3f3c69e1baebcfc076799c706'
OLD_WORK_BYTES, WORK_BYTES = 131328, 162056
OBJECT_BYTES, TEXT_FILE_OFFSET, CAPACITY_FILE_OFFSET = 24296, 0x40, 0x41f


def need(value, reason):
    if not value:
        raise ValueError(reason)


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def literal_object(source):
    """Read the emitter's complete constant-word table for authoring/readback."""
    rows = []
    pattern = r'(?ms)^fn (pe_chunk_[0-9]+)\([^\n]*\n(.*?)^end\n'
    chunks = list(re.finditer(pattern, source))
    need([match[1] for match in chunks] == ['pe_chunk_' + str(i) for i in range(12)],
         'Unexpected frozen emitter chunk roster')
    for match in chunks:
        values = {}
        for line in match[2].splitlines():
            constant = re.fullmatch(r'  (v\d+):u64 = const\(\) \{"value":(\d+)\}', line)
            if constant:
                need(constant[1] not in values, 'Repeated literal variable')
                values[constant[1]] = int(constant[2])
            call = re.fullmatch(r'  v\d+:u64 = call\(v0,(v\d+),(v\d+)\) \{"function":"pe_put"\}', line)
            if call:
                need(call[1] in values and call[2] in values, 'Nonconstant emitter word')
                rows.append((values[call[1]] - 8, values[call[2]]))
    need([offset for offset, _ in rows] == list(range(0, OBJECT_BYTES, 8)),
         'Emitter table is not one complete nonoverlapping object')
    return b''.join(value.to_bytes(8, 'little') for _, value in rows)


def derive(source_raw):
    need(identity(source_raw)['sha256'] == SOURCE_SHA256, 'Frozen owner emitter changed')
    source = source_raw.decode('utf-8')
    original = literal_object(source)
    need(identity(original)['sha256'] == OLD_OBJECT_SHA256, 'Frozen literal ELF changed')
    need(original[:6] == b'\x7fELF\x02\x01' and len(original) == OBJECT_BYTES,
         'Unexpected original ELF profile')
    need(struct.unpack_from('<Q', original, CAPACITY_FILE_OFFSET)[0] == OLD_WORK_BYTES
         and original[CAPACITY_FILE_OFFSET - 2:CAPACITY_FILE_OFFSET] == b'\x49\xba',
         'Capacity is not the reviewed movabs r10 immediate')
    changed = bytearray(original)
    struct.pack_into('<Q', changed, CAPACITY_FILE_OFFSET, WORK_BYTES)
    need([i for i, (a, b) in enumerate(zip(original, changed)) if a != b]
         == [0x41f, 0x420], 'Carrier change escaped the two reviewed bytes')
    need(identity(changed)['sha256'] == NEW_OBJECT_SHA256, 'Unexpected derived owner ELF')
    replacements = (
        ('  v368:u64 = const() {"value":52434610017013796}',
         '  v368:u64 = const() {"value":628895362320437284}'),
        ('  v371:u64 = const() {"value":5476377146882523649}',
         '  v371:u64 = const() {"value":5476377146882523769}'),
    )
    for before, after in replacements:
        need(source.count(before) == 1, 'Ambiguous frozen emitter word')
        source = source.replace(before, after)
    header = 'hia-asm.v1 hepta.hia.program.v8 trnm_pq_owned_native_emitter_v1\n'
    need(source.startswith(header), 'Unexpected frozen emitter module')
    source = source.replace(header, 'hia-asm.v1 hepta.hia.program.v8 trnm_pq_owned_matrix_cache_emitter_v24\n', 1)
    need(literal_object(source) == bytes(changed), 'Derived HIA literals differ from reviewed ELF')
    return source.encode('utf-8'), bytes(changed)


def source_report(source_raw, emitted, object_raw):
    return {
        'schema': 'trnm.pq-sign-matrix-cache-owned-source.v24',
        'frozen_source': {'path': FROZEN.relative_to(ROOT).as_posix(), **identity(source_raw)},
        'frozen_literal_object_sha256': OLD_OBJECT_SHA256,
        'derived_source': identity(emitted), 'derived_literal_object': identity(object_raw),
        'auth_work_bytes_before': OLD_WORK_BYTES, 'auth_work_bytes_after': WORK_BYTES,
        'text_file_offset': TEXT_FILE_OFFSET, 'capacity_instruction_text_offset': 0x3dd,
        'capacity_immediate_file_offset': CAPACITY_FILE_OFFSET,
        'changed_object_byte_offsets': [0x41f, 0x420],
        'all_other_elf_bytes_unchanged': True,
        'profile_state_tail_offset_unchanged': 131328,
        'profile_work_bytes_unchanged': 131360,
        'verify_work_bytes_unchanged': 32768,
        'production_emission_requires_actual_hia_execution': True,
        'runtime_business_decisions_changed': False,
        'resource_lifecycle_executed': False, 'whole_chain_native': False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    raw = FROZEN.read_bytes()
    emitted, object_raw = derive(raw)
    report = source_report(raw, emitted, object_raw)
    targets = {HERE / 'owned_emitter.hepta': emitted,
               HERE / 'owned-source-inputs.json': (json.dumps(report, sort_keys=True, indent=2) + '\n').encode()}
    for path, expected in targets.items():
        if args.check:
            need(path.read_bytes() == expected, 'Derived source differs: ' + path.name)
        else:
            need(not path.is_symlink(), 'Linked authoring target')
            path.write_bytes(expected)
    print(json.dumps({'status': 'SOURCE_DERIVATION_PASS', 'source': identity(emitted),
                      'literal_object': identity(object_raw), 'runtime_executed': False}, sort_keys=True))


if __name__ == '__main__':
    main()
