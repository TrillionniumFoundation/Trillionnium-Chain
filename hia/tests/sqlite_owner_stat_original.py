"""Read the immutable SQLite comparator workspace and bind its live dependency.

The archive contains the original 1,710-file Rust tree, not a refreshed witness
or a current-workspace approximation. No extraction command or network fetch is
used during qualification. The current SQLite crate and workspace manifests
must still be exactly the frozen inputs before and after each original run.
"""

import hashlib
import io
import json
import lzma
from pathlib import Path
import stat
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "hia/platform/service_settlement/qualification/original_sources.json"
ARCHIVE = Path(__file__).with_name("fixtures") / "sqlite_owner_stat_original.tar.xz"
ORIGINAL_COMMIT = "03dbb3a2f33f179aa06978c3029c3ff1c37a0609"
ORIGINAL_TREE = "07aa0e024e9133f8ea152e0d868e5995ba3a8660"
MANIFEST_SHA256 = "550069046f636b11b1536aa6fe0f3bf72149d02867f39cd17c53f16417897102"
ARCHIVE_SHA256 = "e6d09e0ef663efc0c09f249cb88b8911f470f829bd2813479ac2bc10adc808cb"
ARCHIVE_BYTES = 3813944
TAR_SHA256 = "2a121e00b2c5893ca03051730edb7b4a1fc1273374269e9acc7c4b52d94e5183"
TAR_BYTES = 30484480
FILE_COUNT = 1710
SOURCE_BYTES = 29073850
CRATE = Path("trillionnium/crates/trnm-sqlite-io-boundary")
WORKSPACE = (Path("trillionnium/Cargo.toml"), Path("trillionnium/Cargo.lock"))


def _ordinary(path):
    path = Path(path)
    if path.resolve(strict=True) != path or not stat.S_ISREG(path.stat().st_mode):
        raise ValueError(f"Nonordinary frozen original input: {path}")
    return path.read_bytes()


def _pinned(path, digest, size=None):
    data = _ordinary(path)
    if (size is not None and len(data) != size) or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Immutable original input differs: {Path(path).name}")
    return data


def git_blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def git_tree(captured):
    """Reconstruct the exact Git tree identity without a historical object store."""
    tree = {}
    for path, (data, mode) in captured.items():
        parts = path.parts
        if parts[0] != "trillionnium" or len(parts) < 2 or mode != 0o644:
            raise ValueError("Frozen original tree path or mode differs")
        node = tree
        for part in parts[1:-1]:
            child = node.setdefault(part, {})
            if not isinstance(child, dict):
                raise ValueError("Frozen original tree path collision")
            node = child
        if parts[-1] in node:
            raise ValueError("Duplicate frozen original tree path")
        node[parts[-1]] = bytes.fromhex(git_blob(data))

    def digest(node):
        entries = []
        for name, value in node.items():
            raw_name = name.encode("utf-8")
            directory = isinstance(value, dict)
            oid = digest(value) if directory else value
            entries.append((raw_name + (b"/" if directory else b""),
                            (b"40000" if directory else b"100644") + b" "
                            + raw_name + b"\0" + oid))
        raw = b"".join(value for _, value in sorted(entries))
        return hashlib.sha1(f"tree {len(raw)}\0".encode() + raw).digest()

    return digest(tree).hex()


def frozen_original(*, manifest_path=MANIFEST, archive_path=ARCHIVE):
    manifest = json.loads(_pinned(manifest_path, MANIFEST_SHA256))
    if len(manifest) != FILE_COUNT or sum(row["bytes"] for row in manifest.values()) != SOURCE_BYTES:
        raise ValueError("Original immutable source roster differs")
    packed = _pinned(archive_path, ARCHIVE_SHA256, ARCHIVE_BYTES)
    raw = lzma.decompress(packed)
    if len(raw) != TAR_BYTES or hashlib.sha256(raw).hexdigest() != TAR_SHA256:
        raise ValueError("Original immutable tar bytes differ")
    captured = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
        members = list(archive)
        if [member.name for member in members] != sorted(manifest):
            raise ValueError("Original immutable archive roster differs")
        for member in members:
            path = Path(member.name)
            if (member.type != tarfile.REGTYPE or path.is_absolute() or ".." in path.parts
                    or path.as_posix() != member.name or member.mode != 0o644
                    or (member.uid, member.gid, member.mtime) != (0, 0, 0)
                    or member.uname or member.gname or member.linkname
                    or member.pax_headers not in ({}, {"path": member.name})):
                raise ValueError(f"Nonordinary original archive member: {member.name}")
            data = archive.extractfile(member).read()
            entry = manifest[member.name]
            if (len(data) != member.size or len(data) != entry["bytes"]
                    or hashlib.sha256(data).hexdigest() != entry["sha256"]
                    or git_blob(data) != entry["git_blob"]):
                raise ValueError(f"Original immutable bytes differ: {member.name}")
            captured[path] = (data, member.mode)
    if git_tree(captured) != ORIGINAL_TREE:
        raise ValueError("Original immutable Git tree differs")
    return captured


def require_current(captured, *, root=ROOT):
    """Keep the tested crate, its manifest and the entire locked graph current."""
    root = Path(root)
    if root.resolve(strict=True) != root:
        raise ValueError("Noncanonical current original workspace")
    expected = {path: value for path, value in captured.items()
                if path.is_relative_to(CRATE) or path in WORKSPACE}
    result = subprocess.run(["git", "-C", root, "ls-tree", "-rz", "--full-tree", "HEAD",
                             "--", CRATE, *WORKSPACE], check=True, capture_output=True, timeout=30)
    records = {}
    for row in result.stdout.rstrip(b"\0").split(b"\0"):
        meta, name = row.split(b"\t", 1)
        mode, kind, blob = meta.decode().split()
        path = Path(name.decode("utf-8"))
        if kind != "blob" or mode != "100644" or path in records:
            raise ValueError(f"Nonordinary current SQLite source: {path}")
        records[path] = blob
    if records.keys() != expected.keys():
        raise ValueError("Current SQLite source roster differs")
    present = set(WORKSPACE)
    for path in (root / CRATE).rglob("*"):
        if path.is_symlink() or (not path.is_file() and not path.is_dir()):
            raise ValueError("Nonordinary current SQLite workspace entry")
        if path.is_file():
            present.add(path.relative_to(root))
    if present != expected.keys():
        raise ValueError("Current SQLite workspace roster differs")
    for rel, (data, mode) in expected.items():
        path = root / rel
        if (records[rel] != git_blob(data) or _ordinary(path) != data
                or stat.S_IMODE(path.stat().st_mode) != mode):
            raise ValueError(f"Current SQLite immutable bytes or mode differ: {rel}")


def checked_original(*, root=ROOT, manifest_path=MANIFEST, archive_path=ARCHIVE):
    captured = frozen_original(manifest_path=manifest_path, archive_path=archive_path)
    require_current(captured, root=root)
    return captured
