"""Transport framing for the additive physical historical-readback owner."""
from __future__ import annotations
import os
import struct

REQUEST_MAGIC = b"GRP9"
REQUEST_HEADER = 172
MAX_PATH = 512
MAX_REQUEST = 684
MIN_PUBLICATION = 720
MAX_PUBLICATION = 6221


def request(journal: bytes, configuration: bytes, query: bytes, path) -> bytes:
    """Carry caller pins and a pathname; no snapshot or decoded verdict is supplied."""
    if type(journal) is not bytes or len(journal) != 32:
        raise ValueError("journal width")
    if type(configuration) is not bytes or len(configuration) != 100:
        raise ValueError("configuration width")
    if type(query) is not bytes or len(query) != 32:
        raise ValueError("query width")
    raw = os.fsencode(path)
    if not 1 <= len(raw) <= MAX_PATH or 0 in raw:
        raise ValueError("pathname extent")
    return REQUEST_MAGIC + journal + configuration + query + struct.pack("<I", len(raw)) + raw
