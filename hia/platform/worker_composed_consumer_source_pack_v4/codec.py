"""Bounded archive transport; source/native admission remains a separate gate."""
from __future__ import annotations

import gzip
from pathlib import Path
import tarfile
import tempfile

from hia.platform.worker_composed_consumer_source_pack_v1.pack import (
    archive_members, file_row, mode, serialized, write_archive,
)
from hia.platform.worker_private_consumer_source_pack_v1 import contract as common

MAX_ARCHIVE_BYTES = 512 * 1024 * 1024
MAX_PAYLOAD_BYTES = 2 * 1024 * 1024 * 1024
MAX_MEMBERS = 30000
READ_BYTES = 64 * 1024
MAX_EXPANDED_BYTES = MAX_PAYLOAD_BYTES + common.common.MAX_SOURCE_BYTES + MAX_MEMBERS * 2048 + tarfile.RECORDSIZE
require = common.require


def expand_bounded(source, destination, *, limit=MAX_EXPANDED_BYTES):
    """Count all gzip output before any tar extension metadata is parsed."""
    require(type(limit) is int and 0 <= limit <= MAX_EXPANDED_BYTES, "Invalid expanded archive budget")
    count = 0
    with gzip.GzipFile(fileobj=source, mode="rb") as expanded:
        while True:
            raw = expanded.read(min(READ_BYTES, limit - count + 1))
            if not raw:
                return count
            count += len(raw)
            require(count <= limit, "Carrier exceeds the complete expanded-input byte budget")
            destination.write(raw)


class TarInput:
    """Bound parser reads, including extension metadata read before a yield."""
    def __init__(self, source, size):
        self.source, self.size = source, size

    def read(self, size=-1):
        require(type(size) is int and 0 <= size <= READ_BYTES,
                "Tar parser requested an unbounded or oversized metadata read")
        return self.source.read(size)

    def tell(self):
        return self.source.tell()

    def seek(self, offset, whence=0):
        require(type(offset) is int and whence in (0, 1, 2), "Invalid bounded tar seek")
        position = (0 if whence == 0 else self.tell() if whence == 1 else self.size) + offset
        require(0 <= position <= self.size, "Tar parser sought outside the bounded expanded input")
        return self.source.seek(position)


def member_header(member):
    """Validate a regular deterministic member before reading or creating it."""
    common.common.canonical(member.name)
    require(member.type == tarfile.REGTYPE and not member.linkname
            and member.sparse is None and 0 <= member.size <= common.common.MAX_SOURCE_BYTES
            and member.mode in (0o644, 0o755) and member.uid == member.gid == 0
            and member.uname == member.gname == "" and member.mtime == 0
            and set(member.pax_headers) <= {"path"}
            and (not member.pax_headers or member.pax_headers["path"] == member.name),
            "Carrier has a linked, irregular, noncanonical or oversized member")


def declared_members(value):
    """Validate the transport universe without claiming native admission."""
    require(isinstance(value, dict), "Carrier transport manifest is not an object")
    for field in ("reference_sources", "selected_sources", "tools", "derived"):
        require(isinstance(value.get(field), dict), "Carrier transport roster is absent")
        for name, row in value[field].items():
            common.common.canonical(name)
            require(isinstance(row, dict) and set(row) == {"mode", "bytes", "sha256"}
                    and row["mode"] in ("100644", "100755")
                    and common.common.valid_identity({key: row[key] for key in ("bytes", "sha256")}),
                    "Carrier transport member identity is invalid")
    members = archive_members(value)
    require(1 < len(members) <= MAX_MEMBERS
            and sum(row["bytes"] for row in members.values() if row is not None) <= MAX_PAYLOAD_BYTES,
            "Carrier transport exceeds its bounded file or byte budget")
    names = set(members)
    require(all(parent.as_posix() not in names for name in names
                for parent in Path(name).parents if parent.as_posix() != "."),
            "Carrier transport has a file/directory prefix collision")
    return members


def unpack_members(archive_path, destination, *, manifest_sha256, admit_manifest):
    """Read bytes only; the caller must perform full directory admission.

    admit_manifest is a trusted in-process contract, never archive-selected
    code. Public v4 unpack always supplies the fixed schema/source verifier.
    Codec controls exercise only this transport and grant no native scope.
    """
    destination = Path(destination)
    require(destination.is_absolute() and destination.resolve() == destination
            and not destination.exists() and not destination.is_symlink(),
            "Extract only into a fresh canonical directory")
    archive_path = Path(archive_path)
    require(not archive_path.is_symlink() and archive_path.is_file()
            and archive_path.stat().st_nlink == 1
            and archive_path.stat().st_size <= MAX_ARCHIVE_BYTES,
            "Carrier archive is aliased, irregular or oversized")
    destination.mkdir(parents=True)
    with archive_path.open("rb") as compressed, tempfile.TemporaryFile(dir=destination.parent) as expanded:
        size = expand_bounded(compressed, expanded)
        expanded.seek(0)
        transport = TarInput(expanded, size)
        with tarfile.open(fileobj=transport, mode="r:") as archive:
            return _unpack_members(archive, transport, destination, manifest_sha256, admit_manifest)


def _unpack_members(archive, transport, destination, manifest_sha256, admit_manifest):
    seen, declared, value = set(), None, None
    for member in archive:
        member_header(member)
        require(member.name not in seen, "Carrier contains a duplicate member")
        stream = archive.extractfile(member)
        require(stream is not None, "Carrier regular member has no byte stream")
        parts, remaining = [], member.size
        while remaining:
            part = stream.read(min(READ_BYTES, remaining))
            require(part, "Carrier member ended before its declared byte count")
            parts.append(part)
            remaining -= len(part)
        raw = b"".join(parts)
        require(len(raw) == member.size, "Carrier member byte count differs")
        if not seen:
            require(member.name == "manifest.json" and member.mode == 0o644
                    and common.identity(raw)["sha256"] == manifest_sha256,
                    "First carrier member is not the externally selected manifest")
            value = admit_manifest(common.common.unique_json(raw))
            declared = declared_members(value)
        require(declared is not None and member.name in declared, "Undeclared carrier member")
        expected = declared[member.name]
        if expected is not None:
            require({"mode": "100755" if member.mode == 0o755 else "100644", **common.identity(raw)}
                    == expected, "Carrier member differs from its admitted bytes or mode")
        target = destination / member.name
        require(not any(parent.is_symlink() for parent in target.parents),
                "Carrier extraction encountered a linked parent")
        target.parent.mkdir(parents=True, exist_ok=True)
        require(not target.exists() and not target.is_symlink(),
                "Carrier extraction encountered an existing or linked target")
        with target.open("xb") as held:
            held.write(raw)
        target.chmod(member.mode)
        seen.add(member.name)
    while transport.tell() < transport.size:
        require(not any(transport.read(min(READ_BYTES, transport.size - transport.tell()))),
                "Carrier contains nonzero trailing tar data")
    require(declared is not None and seen == set(declared),
            "Carrier is truncated or missing a declared member")
    return value
