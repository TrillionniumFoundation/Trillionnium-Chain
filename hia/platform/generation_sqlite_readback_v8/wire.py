"""Strict representation of the private v8 historical readback core boundary.

No host replay or resource-priority result is provided to HIA. The request
contains only pinned configuration/identity, one id, and the captured raw
snapshot. Native HIA independently admits and replays every row before output.
"""
from __future__ import annotations

import struct

REQUEST_MAGIC = b"GRQ8"
PUBLICATION_MAGIC = b"GRB8"
MAX_SNAPSHOT = 1_044_480
MAX_REQUEST = 1_044_652
MAX_BODY = 6_109
MAX_PUBLICATION = 6_221
WORK_BYTES = 1_328
OUTPUT_HEADER = 112
FIELD_NAMES = (
    "statement", "dispatch_intent", "job", "verified", "failure",
    "cancellation", "settlement", "historical_payment", "resource_charge",
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def request(journal: bytes, configuration: bytes, query: bytes, snapshot: bytes) -> bytes:
    """Encode transport bytes; acceptance is determined by the native core."""
    require(type(journal) is bytes and len(journal) == 32, "journal width")
    require(type(configuration) is bytes and len(configuration) == 100, "configuration width")
    require(type(query) is bytes and len(query) == 32, "query width")
    require(type(snapshot) is bytes and 172 <= len(snapshot) <= MAX_SNAPSHOT, "snapshot extent")
    return REQUEST_MAGIC + journal + configuration + query + struct.pack("<I", len(snapshot)) + snapshot


def _body_fields(body: bytes) -> dict[str, bytes]:
    """Split complete original Borsh fields without changing their bytes.

    These are serialization extents, not an alternative business evaluator.
    In particular, no resource charge or optional payload is reconstructed.
    """
    require(type(body) is bytes and 608 <= len(body) <= MAX_BODY, "body extent")
    position = 0

    def take(width: int) -> bytes:
        nonlocal position
        require(type(width) is int and width >= 0 and position + width <= len(body),
                "truncated original field")
        value = body[position:position + width]
        position += width
        return value

    def vector() -> None:
        width = int.from_bytes(take(4), "little")
        take(width)

    def optional(kind: str) -> bytes:
        start = position
        tag = take(1)
        require(tag in (b"\x00", b"\x01"), "noncanonical Borsh Option tag")
        if tag == b"\x01":
            if kind == "job":
                take(96)
                vector()
            elif kind == "verified":
                take(192)
                vector()
                vector()
                take(96)
            elif kind == "failure":
                take(33)
                measured = take(1)
                require(measured in (b"\x00", b"\x01"), "noncanonical consumed Option")
                if measured == b"\x01":
                    take(32)
            elif kind == "cancellation":
                take(32)
            elif kind == "settlement":
                take(32)
                vector()
            elif kind == "historical_payment":
                take(321)
            else:
                raise ValueError("unknown original field")
        return body[start:position]

    result = {"statement": take(569), "dispatch_intent": take(1)}
    require(result["dispatch_intent"] in (b"\x00", b"\x01"), "noncanonical Borsh bool")
    for name in FIELD_NAMES[2:-1]:
        result[name] = optional(name)
    result["resource_charge"] = take(32)
    require(position == len(body), "trailing original field bytes")
    require(tuple(result) == FIELD_NAMES, "incomplete original field roster")
    return result


def publication(raw: bytes, *, expected_journal: bytes, expected_query: bytes,
                expected_snapshot: bytes) -> dict[str, bytes]:
    """Admit an already returned native packet and retain all nine field wires."""
    require(type(raw) is bytes and 720 <= len(raw) <= MAX_PUBLICATION, "publication extent")
    require(raw[:4] == PUBLICATION_MAGIC, "publication magic")
    require(int.from_bytes(raw[4:8], "little") == len(raw) - OUTPUT_HEADER, "publication body extent")
    require(raw[8:40] == expected_journal, "publication journal binding")
    require(raw[40:80] == expected_snapshot[132:172], "publication sequence/root binding")
    require(raw[80:112] == expected_query, "publication record binding")
    return _body_fields(raw[OUTPUT_HEADER:])


def compare_original_fields(native_body: bytes, original_body: bytes) -> dict[str, dict[str, int | bool]]:
    """Require equality of every original field, including all payload bytes."""
    native = _body_fields(native_body)
    original = _body_fields(original_body)
    rows = {}
    for name in FIELD_NAMES:
        require(native[name] == original[name], "original public readback differs: " + name)
        rows[name] = {"equal": True, "bytes": len(native[name])}
    require(native_body == original_body, "complete original body differs")
    return rows
