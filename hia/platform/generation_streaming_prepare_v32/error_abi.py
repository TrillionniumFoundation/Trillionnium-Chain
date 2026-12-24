"""Reference admission for GE32 and original semantic-error classification.

Physical errors travel as invocation-local tokens for the actual original Rust
objects. This module never reconstructs them from diagnostic text or repeats
generation business decisions.
"""
from dataclasses import dataclass
from enum import IntEnum
import json
from pathlib import Path
import struct

CONTRACT = json.loads(Path(__file__).with_name('error-abi.json').read_bytes())
DISPATCH = json.loads(Path(__file__).with_name('dispatch-errors.json').read_bytes())
INVALID_REASONS = {item['code']: item['reason'] for item in CONTRACT['invalid_codes']}
INVALID_CODES = {reason: code for code, reason in INVALID_REASONS.items()}
SEMANTIC_CODES = {(event['tag'], entry['original_code']): entry['invalid_code']
                  for event in DISPATCH['events'] for entry in event['errors']}
UNMAPPED = (1 << 64) - 1
HEADER = struct.Struct('<4sIIIQQQQIIQ')


class Kind(IntEnum):
    INVALID = 1
    CALLBACK = 2
    STORE = 3
    IO = 4


class CommitPhase(IntEnum):
    NOT_ATTEMPTED = 0
    ATTEMPTED_UNCERTAIN = 1
    ACKNOWLEDGED = 2


@dataclass(frozen=True)
class ErrorPacket:
    kind: Kind
    detail: int
    arg0: int = 0
    arg1: int = 0
    payload0: bytes = b''
    payload1: bytes = b''
    commit_phase: CommitPhase = CommitPhase.NOT_ATTEMPTED


def _need(condition, reason):
    if not condition:
        raise ValueError('GE32: ' + reason)


def decode_error(raw):
    _need(len(raw) == HEADER.size, 'one exact 64-byte error packet is required')
    magic, version, kind, detail, arg0, arg1, size0, size1, phase, zero0, zero1 = HEADER.unpack(raw)
    _need(magic == b'GE32' and version == 1, 'wrong magic or version')
    _need(arg1 == size0 == size1 == zero0 == zero1 == 0, 'nonzero unused or reserved fields')
    try:
        kind, phase = Kind(kind), CommitPhase(phase)
    except ValueError as cause:
        raise ValueError('GE32: unknown kind or commit phase') from cause
    if kind == Kind.INVALID:
        _need(arg0 == 0 and detail in INVALID_REASONS, 'unknown or noncanonical original Invalid reason')
    else:
        _need(detail == 0 and arg0 > 0, 'an original retained error token is required')
        _need(kind != Kind.CALLBACK or phase == CommitPhase.NOT_ATTEMPTED,
              'a prepare callback cannot fail after journal COMMIT')
    return ErrorPacket(kind, detail, arg0, commit_phase=phase)


def encode_error(packet):
    _need(isinstance(packet, ErrorPacket), 'typed diagnostic packet required')
    _need(not packet.payload0 and not packet.payload1, 'original errors are not diagnostic byte payloads')
    try:
        raw = HEADER.pack(b'GE32', 1, packet.kind, packet.detail, packet.arg0, packet.arg1,
                          0, 0, packet.commit_phase, 0, 0)
    except (struct.error, OverflowError) as cause:
        raise ValueError('GE32: field is not representable') from cause
    _need(decode_error(raw) == packet, 'noncanonical diagnostic packet')
    return raw


def dispatch_error(projection, original_code):
    """Map an actual semantic leaf result after original event decoding.

    Malformed GRD2, codec/internal results and tag-inapplicable codes return
    UNMAPPED. They must take their actual original error path, never a generic
    Invalid or an implicit success.
    """
    if not isinstance(original_code, int) or not 0 <= original_code <= 0xffffffff:
        return UNMAPPED
    if len(projection) < 936:
        return UNMAPPED
    magic, event_bytes, records, operations = struct.unpack_from('<4sIII', projection)
    if magic != b'GRD2' or not 1 <= event_bytes <= 16384 or records > 4096 or operations > 8192:
        return UNMAPPED
    if len(projection) != 935 + event_bytes + 64 * records + 32 * operations:
        return UNMAPPED
    tag = projection[935]
    if projection[116] > 1 or projection[326] != 0 or tag > 7:
        return UNMAPPED
    if original_code == 0:
        return 0
    return SEMANTIC_CODES.get((tag, original_code), UNMAPPED)
