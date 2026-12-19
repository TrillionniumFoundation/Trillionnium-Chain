"""Versioned same-decode diagnostics for the complete native ingress reader."""
from hia.platform.worker_journal_typed_read.contract import (
    COMPILER_SHA256, READER_SHA256, PLANNER_SHA256, ERROR_BYTES,
    digest, require, reader, offsets, sections, reader_holes, inspect_blob,
)

REQUEST = b"WJISIMG2"
OWNER_OBJECT_SHA256 = "48de16c6645f2bf029832fc94a60bee3a4954737a667464afad21c769b6c1c4f"
DIGEST_OBJECT_SHA256 = "ffbc126f5f4bf8e52b05ea4d7226bca0204055716d6d45f64254939fbdcad9c8"
CAPTURE_OBJECT_SHA256 = "43441c9b1a64bfa52443bc6914cef51fba8b46aca4554b755dcb7e677a4b8e48"
PRIVATE_TAIL_BYTES = 40
DIAGNOSTIC_MAGIC = b"WJIDG002"
DIAGNOSTIC_HEADER_BYTES = 288
PUBLIC = tuple(sorted("trnm_worker_journal_ingress_snapshot_" + name + "_v2"
                      for name in ("read", "digest", "metadata", "record", "release", "view",
                                   "diagnostic_view", "diagnostic_context", "diagnostic_release")))


def inspect_object(raw):
    require(digest(raw) == OWNER_OBJECT_SHA256, "V2 snapshot constructor object changed")
    return sections(raw)


def inspect_diagnostic(raw):
    import struct
    require(len(raw) >= DIAGNOSTIC_HEADER_BYTES, "Short diagnostic view")
    magic, size, present, count = struct.unpack_from("<4Q", raw)
    require(magic == int.from_bytes(DIAGNOSTIC_MAGIC, "little") and size == len(raw)
            and present in (0, 1) and count == len(raw) - DIAGNOSTIC_HEADER_BYTES
            and (present == 1 or count == 0), "Diagnostic framing differs")
    header = struct.unpack_from("<32Q", raw, 32)
    require(header[0] == int.from_bytes(b"WJINGD01", "little") and header[1] == 256
            and (1 <= header[5] <= 19 or 40 <= header[5] <= 49), "Decoder header differs")
    expected_present = int(header[5] >= 43 and header[6] == 6)
    require(present == expected_present and count == (header[7] if present else 0),
            "Decoded unexpected-string identity differs")
    payload = raw[DIAGNOSTIC_HEADER_BYTES:]
    if present:
        payload.decode("utf-8", errors="strict")
    return header, payload if present else None
