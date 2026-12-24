"""Reproduce the exact retained SQLite original archive from immutable Git blobs."""

import argparse
import hashlib
import io
import json
import lzma
from pathlib import Path
import subprocess
import tarfile

from hia.tests import sqlite_owner_stat_original as original


def package(root):
    manifest_raw = original._pinned(root / original.MANIFEST.relative_to(original.ROOT),
                                    original.MANIFEST_SHA256)
    manifest = json.loads(manifest_raw)

    def git(*args, input=None):
        return subprocess.run(["git", "-C", root, *args], input=input, capture_output=True,
                              check=True, timeout=60).stdout

    if git("rev-parse", original.ORIGINAL_COMMIT + ":trillionnium").decode().strip() != original.ORIGINAL_TREE:
        raise ValueError("Frozen original commit tree differs")
    records = {}
    for row in git("ls-tree", "-rz", "--full-tree", original.ORIGINAL_COMMIT,
                   "trillionnium").rstrip(b"\0").split(b"\0"):
        meta, name = row.split(b"\t", 1)
        mode, kind, blob = meta.decode().split()
        path = name.decode("utf-8")
        if mode != "100644" or kind != "blob" or path in records:
            raise ValueError("Frozen original Git member differs")
        records[path] = blob
    if (len(records) != original.FILE_COUNT or records.keys() != manifest.keys()
            or any(records[name] != entry["git_blob"] for name, entry in manifest.items())):
        raise ValueError("Frozen original Git roster differs")
    names = sorted(records)
    source = io.BytesIO(git("cat-file", "--batch", input="".join(
        records[name] + "\n" for name in names).encode()))
    target = io.BytesIO()
    total = 0
    with tarfile.open(fileobj=target, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for name in names:
            header = source.readline().decode().strip().split()
            if len(header) != 3 or header[:2] != [records[name], "blob"]:
                raise ValueError(f"Frozen original Git blob unavailable: {name}")
            size = int(header[2])
            data = source.read(size)
            entry = manifest[name]
            if (source.read(1) != b"\n" or size != len(data) or size != entry["bytes"]
                    or original.git_blob(data) != entry["git_blob"]
                    or hashlib.sha256(data).hexdigest() != entry["sha256"]):
                raise ValueError(f"Frozen original Git bytes differ: {name}")
            member = tarfile.TarInfo(name)
            member.size, member.mode = size, 0o644
            member.uid = member.gid = member.mtime = 0
            member.uname = member.gname = ""
            archive.addfile(member, io.BytesIO(data))
            total += size
    raw = target.getvalue()
    if (source.read() or total != original.SOURCE_BYTES or len(raw) != original.TAR_BYTES
            or hashlib.sha256(raw).hexdigest() != original.TAR_SHA256):
        raise ValueError("Reproduced original tar differs")
    packed = lzma.compress(raw, format=lzma.FORMAT_XZ, preset=6)
    if len(packed) != original.ARCHIVE_BYTES or hashlib.sha256(packed).hexdigest() != original.ARCHIVE_SHA256:
        raise ValueError("Reproduced original archive differs")
    return packed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true")
    group.add_argument("--output", type=Path)
    args = parser.parse_args()
    data = package(original.ROOT)
    if args.check:
        if original.ARCHIVE.read_bytes() != data:
            raise ValueError("Retained original archive differs from exact Git reproduction")
        original.frozen_original()
    else:
        with args.output.open("xb") as target:
            target.write(data)
    print(json.dumps({"result": "PASS", "commit": original.ORIGINAL_COMMIT,
                      "rust_tree": original.ORIGINAL_TREE, "files": original.FILE_COUNT,
                      "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}, sort_keys=True))


if __name__ == "__main__":
    main()
