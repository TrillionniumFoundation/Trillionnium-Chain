"""Decode the returned V44 envelope without reconstructing any public field."""
from __future__ import annotations

from hia.platform.generation_sqlite_readback_v8.wire import FIELD_NAMES, _body_fields

REQUEST_MAGIC = b"GQ44\x01\x00\x00\x00"
PUBLICATION_MAGIC = b"GB44"
HEADER_BYTES = 112
MAX_PUBLICATION = 6221


def publication(raw, *, journal, record, sequence, root):
    if type(raw) is not bytes or not 720 <= len(raw) <= MAX_PUBLICATION:
        raise ValueError("V44 publication extent differs")
    if raw[:4] != PUBLICATION_MAGIC or int.from_bytes(raw[4:8], "little") != len(raw) - HEADER_BYTES:
        raise ValueError("V44 publication magic or body extent differs")
    if (raw[8:40] != journal or int.from_bytes(raw[40:48], "little") != sequence
            or raw[48:80] != root or raw[80:112] != record):
        raise ValueError("V44 publication does not bind the actual admitted snapshot and record")
    fields = _body_fields(raw[HEADER_BYTES:])
    if tuple(fields) != FIELD_NAMES:
        raise ValueError("V44 did not publish all nine original fields")
    return fields
