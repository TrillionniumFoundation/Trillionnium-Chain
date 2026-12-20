"""Exact source recovery for the one qualified task-identity directory-sync change.

This is an observer input adapter. It neither executes the new journal nor accepts
arbitrary source edits. The original whole-file pin remains the historical pin.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import stat

JOURNAL_PATH = "trillionnium/crates/trnm-worker-agent/src/worker_journal.rs"
READER_PATH = "hia/tests/worker_journal_original_v2.py"
SCHEMA = "trnm.worker-journal-original-v2.v1"
ORIGINAL = {
    "bytes": 11258,
    "sha256": "7a9cb50d12fdfbffcf990cb8cbd896e4c1888d60226a64f9c0681bca47193d08",
}
CANDIDATE = {
    "bytes": 17316,
    "sha256": "ad9d72872e44e5a04a84581584eed4506f0ddd2429716689c57f7a975385facc",
}
PREFIX = {
    "bytes": 9343,
    "sha256": "dbd0beae2f3b4bd910a48a6c2cf140432bca0b41e4d5840cbb53bc9b730abee0",
}
ADDED_WRITERS = {
    "bytes": 2100,
    "sha256": "2dbc5b1252bfe0fdbbed03dda60823cf51a3dd3363f4e6741199dd8087256ad3",
}
CHANGED_BODY = {
    "bytes": 1937,
    "sha256": "602a16f06e821081de9c23eeb1ecec8a78e081a0cfd03778a8daa7e187781968",
}
ADDED_TESTS = {
    "bytes": 3799,
    "sha256": "733464dc094295b55a62cf71daa9e5b8f18497520baf2aba415b08fb36aa72e7",
}
DECLARATION = (
    b"fn next_task_id_with_directory_sync<F>(path: &Path, sync_directory: F) -> Result<u64>\n"
    b"where\n"
    b"    F: FnOnce(&File) -> std::io::Result<()>,\n"
)
TEST_MARKER = b"\n#[cfg(test)]\nmod task_identity_directory_sync_tests"
REPLACEMENTS = (
    (b"let guard = lock_snapshot(path)?;", b"let _guard = lock_snapshot(path)?;"),
    (
        b"write_task_identity_snapshot(path, advanced.json(), guard, sync_directory)?;",
        b"atomic_write(path, advanced.json())?;",
    ),
    (
        b"write_task_identity_snapshot(path, &bytes, guard, sync_directory)?;",
        b"atomic_write(path, &bytes)?;",
    ),
)


def identity(raw: bytes) -> dict[str, int | str]:
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def require(value: bool, message: str) -> None:
    if not value:
        raise ValueError(message)


def read_exact_source(path: Path) -> bytes:
    """Keep source readers stricter than the separate Cargo ELF reader."""
    path = Path(os.path.abspath(path))
    require(path.resolve(strict=True) == path, "Aliased journal source path")
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
                "Journal source must be an unaliased regular file")
        raw = stream.read()
        after = os.fstat(stream.fileno())
        named = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid",
              "st_size", "st_mtime_ns", "st_ctime_ns")
    require(all(getattr(before, key) == getattr(after, key) == getattr(named, key)
                for key in fields) and len(raw) == before.st_size,
            "Journal source changed during its descriptor-bound read")
    require(path.resolve(strict=True) == path, "Journal source path changed")
    return raw


def recover_original_worker_journal(raw: bytes) -> bytes:
    require(isinstance(raw, bytes), "Journal recovery requires immutable bytes")
    current = identity(raw)
    if current == ORIGINAL:
        require(identity(raw[:PREFIX["bytes"]]) == PREFIX, "Original journal prefix differs")
        return raw
    require(current == CANDIDATE, "Unrecognized complete journal source")
    prefix_end = PREFIX["bytes"]
    declaration_start = prefix_end + ADDED_WRITERS["bytes"]
    body_start = declaration_start + len(DECLARATION)
    tests_start = body_start + CHANGED_BODY["bytes"]
    require(identity(raw[:prefix_end]) == PREFIX, "Original journal prefix differs")
    require(identity(raw[prefix_end:declaration_start]) == ADDED_WRITERS,
            "The exact new writers block differs")
    require(raw[declaration_start:body_start] == DECLARATION,
            "The exact callback declaration differs")
    body = raw[body_start:tests_start]
    require(identity(body) == CHANGED_BODY, "The exact task identity body differs")
    require(raw[tests_start:].startswith(TEST_MARKER)
            and identity(raw[tests_start:]) == ADDED_TESTS,
            "The complete new test block differs")
    for after, before in REPLACEMENTS:
        require(body.count(after) == 1 and before not in body,
                "A declared journal substitution is ambiguous")
        body = body.replace(after, before, 1)
    original = (raw[:prefix_end]
                + b"pub(crate) fn next_task_id(path: &Path) -> Result<u64> "
                + body)
    require(identity(original) == ORIGINAL, "Historical complete journal pin differs")
    return original


def read_original_journal(path: Path) -> bytes:
    return recover_original_worker_journal(read_exact_source(path))


def original_journal_binding(root: Path) -> dict:
    """Bind actual current input, recovered original, and this exact adapter."""
    root = Path(root)
    raw = read_exact_source(root / JOURNAL_PATH)
    original = recover_original_worker_journal(raw)
    return {
        "schema": SCHEMA,
        "input": {"path": JOURNAL_PATH, **identity(raw)},
        "original": {"path": JOURNAL_PATH, **identity(original)},
        "reader": {"path": READER_PATH, **identity(read_exact_source(Path(__file__)))},
        "unchanged_prefix": dict(PREFIX),
        "projection_applied": identity(raw) == CANDIDATE,
        "only_declared_complete_source_versions": True,
    }
