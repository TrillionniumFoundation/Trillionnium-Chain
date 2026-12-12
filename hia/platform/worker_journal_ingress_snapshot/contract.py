"""Source-bound native ingress snapshot composition; ordinary owned spans only."""
from hia.platform.worker_journal_typed_read.contract import (
    COMPILER_SHA256, READER_SHA256, PLANNER_SHA256, ERROR_BYTES,
    digest, require, reader, offsets, sections, reader_holes, inspect_blob,
)

REQUEST = b"WJISIMG1"
OWNER_OBJECT_SHA256 = "5629e0a93d62dd5af03d8eed527a0b443007fdb43dc7dc0031430b63601fc56f"
DIGEST_OBJECT_SHA256 = "ffbc126f5f4bf8e52b05ea4d7226bca0204055716d6d45f64254939fbdcad9c8"
PRIVATE_TAIL_BYTES = 40
PUBLIC = tuple(sorted("trnm_worker_journal_ingress_snapshot_" + name + "_v1"
                      for name in ("read", "digest", "metadata", "record", "release", "view")))


def inspect_object(raw):
    require(digest(raw) == OWNER_OBJECT_SHA256, "Snapshot constructor object changed")
    return sections(raw)
