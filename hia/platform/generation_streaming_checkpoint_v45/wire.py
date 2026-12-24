"""Private G45 transport for the original public two-field checkpoint.

The public Rust structure has no Borsh serialization contract. This new private
packet uses little-endian u64 sequence followed by the original 64-byte root.
It changes neither a journal schema nor a signed recovery domain.
"""
from __future__ import annotations
import struct

REQUEST_MAGIC = b"GC45\x01\x00\x00\x00"
REQUEST_BYTES = 148
OPERATION = 10
PUBLICATION_BYTES = 72


def checkpoint(raw):
    if type(raw) is not bytes or len(raw) != PUBLICATION_BYTES:
        raise ValueError("G45 needs exactly one 72-byte checkpoint")
    sequence = struct.unpack_from("<Q", raw)[0]
    if sequence == 0:
        raise ValueError("A public recovery checkpoint sequence must be positive")
    return {"sequence": sequence, "root": raw[8:].hex()}
