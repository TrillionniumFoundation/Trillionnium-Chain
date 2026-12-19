"""Author fixed canonical Value layouts; dynamic fields are written by HIA.

These layouts use the original owner's immutable Value representation, including
every node descriptor. They are source-generation inputs, never runtime values.
Only the exact update, stored-model metadata and submitted-result schemas occur.
"""
from __future__ import annotations

import struct


def literal(name: str, raw: bytes) -> str:
    lines = [f"def {name}(heap: mutbuf, target: u64) -> u64:"]
    for offset in range(0, len(raw), 8):
        part = raw[offset:offset + 8]
        lines.append(f"    ms_putn(heap, target + {offset}, {int.from_bytes(part, 'little')}, {len(part)})")
    lines.append("    return 0\n")
    return "\n".join(lines)


def value_template(name: str, fields: dict) -> str:
    raw = bytearray(b'JVT1')
    rows = []
    dynamic = []

    def node(value, parent=0, key_offset=0, key_size=0):
        position = len(raw)
        rows.append((position, parent, key_offset, key_size, 0))
        ordinal = len(rows)
        if isinstance(value, dict):
            raw.extend(b'\x08' + bytes(4) + struct.pack('<I', len(value)))
            for key, child in sorted(value.items()):
                encoded = key.encode('ascii')
                raw.extend(struct.pack('<I', len(encoded)))
                key_at = len(raw)
                raw.extend(encoded)
                node(child, ordinal, key_at, len(encoded))
        elif isinstance(value, tuple):
            kind, source = value
            if kind == 'hash':
                raw.extend(b'\x06' + struct.pack('<I', 64))
                dynamic.append(('hash', len(raw), source))
                raw.extend(b'0' * 64)
            elif kind in ('u64', 'byte'):
                raw.extend(b'\x03' + struct.pack('<I', 8))
                dynamic.append((kind, len(raw), source))
                raw.extend(bytes(8))
            else:
                raise ValueError('Unknown dynamic field')
        elif isinstance(value, str):
            encoded = value.encode('ascii')
            raw.extend(b'\x06' + struct.pack('<I', len(encoded)) + encoded)
        elif type(value) is int and 0 <= value < 1 << 64:
            raw.extend(b'\x03' + struct.pack('<I', 8) + struct.pack('<Q', value))
        else:
            raise TypeError(value)
        struct.pack_into('<I', raw, position + 1, len(raw) - position - 5)

    node(fields)
    table_offset = (32 + len(raw) + 7) & ~7
    record = bytearray(struct.pack('<4Q', 1, len(raw), len(rows), table_offset))
    record.extend(raw)
    record.extend(bytes(table_offset - len(record)))
    for row in rows:
        record.extend(struct.pack('<5Q', *row))
    # Zero fields and alignment before writing the canonical constant template.
    lines = [f'def {name}(wire: readbuf, heap: mutbuf, target: u64) -> u64:',
             f'    fill(heap, target, {len(record)}, 0)']
    for offset in range(0, len(record), 8):
        part = record[offset:offset + 8]
        value = int.from_bytes(part, 'little')
        if value:
            lines.append(f'    ms_putn(heap, target + {offset}, {value}, {len(part)})')
    for kind, offset, source in dynamic:
        if kind == 'hash':
            lines.append(f'    ma_hash_input(wire, heap, {source}, target + {32 + offset})')
        elif kind == 'u64':
            lines.append(f'    ev_p(heap, target + {32 + offset}, ev_r(wire, {source}, 8))')
        else:
            lines.append(f'    ev_p(heap, target + {32 + offset}, byte(wire, {source}))')
    lines.append('    return 0\n')
    return '\n'.join(lines)


def source() -> str:
    # The 64-byte owner header precedes the 160-byte explicit context and ILF3.
    update = {'schema': 'integer-model-update-v3', 'parent': ('hash', 266),
              'parent_artifact': ('hash', 298), 'round': ('u64', 458),
              'family': ('hash', 128), 'artifact': ('hash', 330)}
    metadata = {'schema': 'integer-model-chunks-v3', 'bytes': 7758,
                'chunks': 8, 'family': ('hash', 128)}
    receipt = {'owner': ('hash', 160), 'artifact': ('hash', 330),
               'artifact_bytes': 7758, 'components_root': ('hash', 426),
               'family': ('hash', 128), 'parent': ('hash', 266),
               'votes': {}, 'score': 0, 'status': 'submitted',
               'submitted_height': ('u64', 32), 'submission_round': ('u64', 458),
               'evolution_profile': 'linear-model-evolution-dev-v5',
               'factor_parent_artifact': ('hash', 298),
               'function_update_id': ('hash', 362), 'active_experts': ('byte', 230)}
    helper = '''def ma_hash_input(wire: readbuf, heap: mutbuf, source: u64, target: u64) -> u64:
    i = 0
    while i < 32:
        value = byte(wire, source + i)
        high = value >> 4
        low = value & 15
        store_byte(heap, target + i * 2, high + 48 if high < 10 else high + 87)
        store_byte(heap, target + i * 2 + 1, low + 48 if low < 10 else low + 87)
        i = i + 1
    return 0
'''
    return '\n'.join((helper, literal('ma_literal_update', b'linear-update-v3:'),
                       value_template('ma_update_value', update),
                       value_template('ma_model_value', metadata),
                       value_template('ma_receipt_value', receipt)))
