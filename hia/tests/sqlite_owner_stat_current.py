"""Admit complete current SQLite sources without relabelling historical evidence.

The frozen archive and reader stay independent. This captures the actual current
Rust tree and checks the selected owner's historical byte identity. Source
admission does not certify compiled features, external native providers, or
production activation; ordinary build/witness/backend checks remain mandatory.
"""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess

from hia.tests import current_cell_reference as current_cell
from hia.tests import sqlite_owner_stat_original as frozen
from hia.tools import current_rust_reference

ROOT = Path(__file__).resolve().parents[2]
SELF = "hia/tests/sqlite_owner_stat_current.py"
MANIFEST = ROOT / "hia/tests/oracles/sqlite_owner_stat_current_sources_v1.json"
SOURCES_SCHEMA = "trnm.hia.sqlite-owner-stat-current-sources.v1"
RECORD_SCHEMA = "trnm.hia.sqlite-owner-stat-current-source-record.v1"


def canonical(value):
    return current_rust_reference.canonical(value)


def expected_manifest():
    raw = frozen._pinned(frozen.MANIFEST, frozen.MANIFEST_SHA256)
    original = json.loads(raw)
    owner = {name: deepcopy(value) for name, value in original.items()
             if Path(name).is_relative_to(frozen.CRATE)}
    return {
        "schema": SOURCES_SCHEMA,
        "historical_reference": {
            "commit": frozen.ORIGINAL_COMMIT,
            "rust_tree": frozen.ORIGINAL_TREE,
            "manifest": {
                "path": frozen.MANIFEST.relative_to(ROOT).as_posix(),
                "bytes": len(raw), "sha256": frozen.MANIFEST_SHA256,
            },
            "archive": {
                "path": frozen.ARCHIVE.relative_to(ROOT).as_posix(),
                "bytes": frozen.ARCHIVE_BYTES, "sha256": frozen.ARCHIVE_SHA256,
            },
            "files": frozen.FILE_COUNT,
            "source_bytes": frozen.SOURCE_BYTES,
        },
        "current_profile": current_cell.source_profile(),
        "unchanged_sqlite_owner": owner,
        "unchanged_workspace_manifest": {
            "path": "trillionnium/Cargo.toml",
            **deepcopy(original["trillionnium/Cargo.toml"]),
        },
        "source_admission_only": True,
        "compiled_features_attested": False,
        "external_native_build_qualified": False,
        "native_or_production_qualification_granted": False,
        "historical_results_requalified": False,
    }


def require_manifest(value):
    if not isinstance(value, dict) or value.get("schema") != SOURCES_SCHEMA:
        raise ValueError("Current SQLite source namespace differs")
    current_cell.require_source_profile(value, schema=SOURCES_SCHEMA)
    if canonical(value) != canonical(expected_manifest()):
        raise ValueError("Current SQLite source contract differs")
    return value


def read_manifest(path=MANIFEST):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("Duplicate current SQLite source field")
        return result
    return require_manifest(json.loads(frozen._ordinary(path), object_pairs_hook=unique))


def _git(root, *args, input=None):
    result = subprocess.run(
        ["git", "--no-replace-objects", "--no-lazy-fetch",
         "-c", "protocol.allow=never", "-C", str(root), *args],
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
        input=input, capture_output=True, timeout=30,
    )
    if result.returncode:
        raise ValueError("Current SQLite source object or metadata unavailable "
                         "(offline Git; explicit preparation required): "
                         + result.stderr.decode(errors="replace")[-2048:])
    return result.stdout


def _tracked_workspace(root):
    """Capture every real tracked Rust byte; this alone admits no profile."""
    root = Path(root)
    if root.resolve(strict=True) != root:
        raise ValueError("Noncanonical current SQLite workspace")
    head = _git(root, "rev-parse", "HEAD").decode().strip()
    expected_tree = _git(root, "rev-parse", "HEAD:trillionnium").decode().strip()
    rows = _git(root, "ls-tree", "-rz", "--full-tree", "HEAD", "--", "trillionnium")
    records = {}
    for row in rows.rstrip(b"\0").split(b"\0"):
        meta, name = row.split(b"\t", 1)
        mode, kind, blob = meta.decode().split()
        path = Path(name.decode("utf-8"))
        if (mode != "100644" or kind != "blob" or path in records
                or path.is_absolute() or ".." in path.parts
                or path.as_posix().encode() != name
                or len(path.parts) < 2 or path.parts[0] != "trillionnium"):
            raise ValueError("Nonordinary current SQLite Rust source")
        records[path] = blob
    # Prove the source objects are already present. Do not let qualification
    # silently fetch them or substitute worktree bytes for a missing object.
    objects = _git(root, "cat-file",
                   "--batch-check=%(objectname) %(objecttype) %(objectsize)",
                   input="".join(blob + "\n" for blob in records.values()).encode())
    metadata = objects.decode().splitlines()
    if len(metadata) != len(records):
        raise ValueError("Current SQLite source object inventory incomplete")
    sizes = {}
    for (path, blob), row in zip(records.items(), metadata, strict=True):
        parts = row.split()
        if len(parts) != 3 or parts[:2] != [blob, "blob"] or not parts[2].isdigit():
            raise ValueError("Current SQLite source object missing or mismatched: " + str(path))
        sizes[path] = int(parts[2])
    present = set()
    for path in (root / "trillionnium").rglob("*"):
        if path.is_symlink() or (not path.is_file() and not path.is_dir()):
            raise ValueError("Nonordinary current SQLite Rust workspace entry")
        if path.is_file():
            present.add(path.relative_to(root))
    if present != records.keys():
        raise ValueError("Current SQLite Rust workspace roster differs")
    captured = {}
    for rel, blob in records.items():
        path = root / rel
        data = frozen._ordinary(path)
        if (len(data) != sizes[rel] or frozen.git_blob(data) != blob
                or stat.S_IMODE(path.stat().st_mode) != 0o644):
            raise ValueError("Current SQLite Rust bytes or mode differ: " + str(rel))
        captured[rel] = (data, 0o644)
    if (frozen.git_tree(captured) != expected_tree
            or _git(root, "rev-parse", "HEAD").decode().strip() != head):
        raise ValueError("Current SQLite Rust tree changed during capture")
    return captured, head, expected_tree


def capture(*, root=ROOT):
    """Return complete current build inputs and a fresh source-only record."""
    root = Path(root)
    if Path(__file__).resolve(strict=True) != root / SELF:
        raise ValueError("Current SQLite helper imported from another source")
    historical = frozen.frozen_original()
    manifest = read_manifest()
    readers = (
        Path(__file__), Path(frozen.__file__), MANIFEST, frozen.MANIFEST,
        frozen.ARCHIVE,
        ROOT / "hia/tests/fixtures/sqlite_owner_stat_original.provenance.json",
        ROOT / "hia/tests/test_sqlite_owner_stat_reference.py",
        ROOT / "hia/tests/rust_sqlite_owner_stat_reference.rs",
        ROOT / "rust-toolchain.toml",
    )
    captured, head, tree = _tracked_workspace(root)
    if tree != current_cell.CURRENT_RUST_TREE:
        raise ValueError("Current SQLite Rust profile tree differs")
    admitted = current_cell.capture(root, readers=readers)
    owner = {path: value for path, value in historical.items()
             if path.is_relative_to(frozen.CRATE)}
    present_owner = {path: value for path, value in captured.items()
                     if path.is_relative_to(frozen.CRATE)}
    if present_owner != owner:
        raise ValueError("Current SQLite implementation differs from historical owner")
    workspace = Path("trillionnium/Cargo.toml")
    if captured[workspace] != historical[workspace]:
        raise ValueError("Current SQLite workspace manifest differs from history")
    inputs = {
        path.as_posix(): {
            "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob": frozen.git_blob(data), "mode": mode,
        }
        for path, (data, mode) in sorted(captured.items())
    }
    current_cell.require_record(admitted, root, readers=readers)
    if read_manifest() != manifest:
        raise ValueError("Current SQLite source manifest changed during capture")
    record = {
        "schema": RECORD_SCHEMA,
        "source_commit": head,
        "rust_subtree": tree,
        "current_reference": admitted,
        "historical_reference": manifest["historical_reference"],
        "current_workspace_files": len(inputs),
        "current_workspace_bytes": sum(value["bytes"] for value in inputs.values()),
        "source_inputs": inputs,
        "source_set_sha256": hashlib.sha256(canonical(inputs)).hexdigest(),
        "unchanged_sqlite_owner_files": len(owner),
        "compiled_features_attested": False,
        "external_native_build_qualified": False,
        "native_or_production_qualification_granted": False,
        "historical_results_requalified": False,
    }
    return captured, record


def require_record(record, *, root=ROOT):
    if not isinstance(record, dict) or record.get("schema") != RECORD_SCHEMA:
        raise ValueError("Current SQLite source record namespace differs")
    _, actual = capture(root=root)
    if canonical(record) != canonical(actual):
        raise ValueError("Current SQLite source record differs")
    return actual


def checked_current(*, root=ROOT):
    """Provide current source bytes to the ordinary comparison body."""
    return capture(root=root)[0]
