"""Typed caller inputs; no expected plan, evaluation, or hash is computed here."""
from __future__ import annotations
import json
import random
import struct

MISSING = object()
DEFAULT = object()


def key(number):
    return number.to_bytes(32, 'big').hex()


def slot(value):
    raw = value.encode('ascii')
    if len(raw) > 64:
        raise ValueError('Private ASCII slot exceeds 64 bytes')
    return struct.pack('<Q', len(raw)) + raw.ljust(64, b'\0')


def atom(value):
    if isinstance(value, str): return 0, slot(value)
    if value is MISSING: kind = 9
    elif value is None: kind = 1
    elif value is False: kind = 2
    elif value is True: kind = 3
    elif type(value) is int and value == 0: kind = 4
    elif type(value) is int and value == -1: kind = 5
    elif type(value) is float and value == 1.0: kind = 6
    elif value == []: kind = 7
    elif value == {}: kind = 8
    else: raise ValueError('Private diagnostic atom is unsupported')
    return kind, bytes(72)


def frame(*, height=128, max_score=1_000_000, roster=None, excluded=(), owner=DEFAULT,
          parent=DEFAULT, network=b'\x11'*32, parameters=b'\x22'*32,
          family=b'\x33'*32, plan=b'\x44'*32, dataset=b'\x55'*32,
          candidate=b'\x66'*32, artifact=b'\x77'*32, components=b'\x88'*32):
    if roster is None: roster = [key(i) for i in range(1, 5)]
    if owner is DEFAULT: owner = key(100)
    if parent is DEFAULT: parent = key(200)
    owner_kind, owner_slot = atom(owner); parent_kind, parent_slot = atom(parent)
    raw = b'MEF00001' + struct.pack('<8Q', height, max_score, len(roster), len(excluded),
        owner_kind, int.from_bytes(owner_slot[:8], 'little'), parent_kind,
        int.from_bytes(parent_slot[:8], 'little'))
    raw += network + parameters + family + plan + dataset + candidate + artifact + components
    raw += owner_slot[8:] + parent_slot[8:]
    return raw + b''.join(slot(s) for s in (*roster, *excluded))


def cases():
    result = []
    def add(name, expected_status, **fields):
        result.append({'name': name, 'frame_hex': frame(**fields).hex(), 'expected_status': expected_status})
    add('ordinary-author-absent', 0)
    add('author-present-and-removed', 0, owner=key(4))
    add('unordered-duplicate-author-and-roster', 0,
        roster=[key(4), key(2), key(4), key(1), key(3), key(2), key(4)], owner=key(4))
    add('unordered-duplicate-exclusions-and-outsiders', 0,
        roster=[key(5), key(1), key(4), key(3), key(2), key(1)],
        excluded=[key(4), key(500), key(4), 'not-a-roster-identity', key(100)])
    for count in range(19):
        roster = [key(i) for i in range(1, count + 1)]
        add('roster-size-' + str(count), 0 if 3 <= count <= 16 else 3, roster=roster)
        if 3 <= count <= 16:
            allowed = count - (2 * count + 2) // 3
            add('quorum-exact-' + str(count), 0, roster=roster, excluded=roster[:allowed])
            add('quorum-below-' + str(count), 3, roster=roster, excluded=roster[:allowed + 1])
    add('maximum-transport-roster-duplicates', 0, roster=[key(i % 16 + 1) for i in range(32)], excluded=[key(1)]*32)
    add('maximum-roster-author-removal', 0, roster=[key(i) for i in range(1, 18)], owner=key(17))
    add('duplicate-roster-does-not-inflate-quorum', 3, roster=[key(1), key(2), key(3)]*10, excluded=[key(1), key(2)])
    add('duplicate-author-removal-before-roster-lower-bound', 3,
        roster=[key(1), key(1), key(2), key(2), key(3)], owner=key(3))
    for height in (0, 1, 14, 15, 16, 31, 56, 127, 128, 129, 143, 144, 255, 256,
                   (1 << 64)-128, (1 << 64)-113, (1 << 64)-112, (1 << 64)-1):
        add('candidate-period-' + str(height), 0 if height % 128 <= 15 else 1, height=height)
    for value, name in ((MISSING, 'missing'), (None, 'null'), (False, 'false'), (True, 'true'),
                        (0, 'unsigned'), (-1, 'signed'), (1.0, 'float'), ([], 'array'), ({}, 'object')):
        add('author-type-' + name, 2, owner=value); add('parent-type-' + name, 2, parent=value)
    for invalid, name in (('', 'empty'), ('1', 'short-numeric-string'), ('A'*64, 'uppercase'),
                           ('g'*64, 'nonhex'), ('\0'*64, 'embedded-nul')):
        add('author-string-' + name, 4, owner=invalid)
        add('parent-string-' + name, 2, parent=invalid)
        add('roster-string-' + name, 4, roster=[key(1), key(2), invalid])
    add('string-digits-are-valid-identity', 0, owner='1'*64)
    add('phase-before-author-type-and-roster', 1, height=16, owner=0, roster=[])
    add('author-type-before-roster', 2, owner=0, roster=[])
    add('initial-roster-size-before-identity', 3, roster=['invalid'])
    add('initial-roster-upper-bound-before-identity', 3, roster=['invalid']+[key(i) for i in range(17)])
    add('roster-key-before-quorum-minimum', 4, roster=[key(1), 'invalid'])
    add('quorum-before-parent-and-author-identities', 3, owner='invalid', parent=0, excluded=[key(1), key(2)])
    add('parent-type-before-author-identity', 2, owner='invalid', parent=0)
    add('parent-hash-before-author-identity', 2, owner='invalid', parent='invalid')
    add('empty-author-is-filtered-before-identity', 3, owner='', roster=['', key(1), key(2)])
    add('invalid-author-matching-roster-is-removed', 4, owner='invalid', roster=['invalid', key(1), key(2), key(3)])
    for score in (0, 1, (1 << 32)-1, 1 << 63, (1 << 64)-1):
        add('max-score-typed-u64-' + str(score), 0, max_score=score)
    for field in ('network', 'parameters', 'family', 'plan', 'dataset', 'candidate', 'artifact', 'components'):
        add('independent-context-field-' + field, 0, **{field: bytes(range(32))})
    rng = random.Random(0x51465332)
    for index in range(80):
        count = rng.randrange(3, 17)
        roster = [key(rng.getrandbits(256)) for _ in range(count)]
        roster += rng.choices(roster, k=rng.randrange(min(10, 32-count) + 1)); rng.shuffle(roster)
        owner = key(rng.getrandbits(256)) if index % 3 else roster[0]
        unique = sorted(set(roster) - {owner})
        excluded = rng.sample(unique, rng.randrange(len(unique) + 1)) + [key(rng.getrandbits(256))]
        rng.shuffle(excluded)
        eligible = len(unique) - len(set(excluded) & set(unique))
        status = 0 if len(unique) >= 3 and eligible >= (2*len(unique)+2)//3 else 3
        add('deterministic-roster-' + str(index), status, roster=roster, excluded=excluded,
            owner=owner, height=rng.randrange(1 << 55)*128 + rng.randrange(16), max_score=rng.getrandbits(64))
    return result


def canonical(rows):
    return b''.join(json.dumps(row, sort_keys=True, separators=(',', ':')).encode()+b'\n' for row in rows)


def framing_controls():
    valid = frame()
    controls = [('empty', b''), ('short-header', valid[:455]), ('truncated-slot', valid[:-1]), ('trailing-data', valid+b'x')]
    for name, offset, value in (('magic', 0, 0), ('roster-count', 24, 33), ('excluded-count', 32, 33),
                                ('author-kind', 40, 10), ('parent-kind', 56, 10),
                                ('author-length', 48, 65), ('parent-length', 64, 65), ('roster-length', 456, 65)):
        changed = bytearray(valid); struct.pack_into('<Q', changed, offset, value); controls.append((name, bytes(changed)))
    for name, offset, value in (('nonascii-author', 328, 128), ('nonascii-parent', 392, 255), ('nonascii-roster', 464, 128)):
        changed = bytearray(valid); changed[offset] = value; controls.append((name, bytes(changed)))
    changed = bytearray(frame(owner='short')); changed[333] = 1; controls.append(('noncanonical-padding', bytes(changed)))
    changed = bytearray(valid); struct.pack_into('<Q', changed, 40, 1); controls.append(('nonstring-author-payload', bytes(changed)))
    return controls
