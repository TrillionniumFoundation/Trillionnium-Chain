#!/usr/bin/env python3
"""Stream and verify every archived record without extracting or following links."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath
import tarfile


def require(value, message):
    if not value:
        raise ValueError(message)


def digest_stream(stream):
    h = hashlib.sha256(); size = 0
    while block := stream.read(1048576):
        h.update(block); size += len(block)
    return size, h.hexdigest()


def verify(archive, manifest_path):
    manifest_raw = manifest_path.read_bytes(); manifest = json.loads(manifest_raw)
    with archive.open("rb") as stream: size, digest = digest_stream(stream)
    require((size, digest) == (manifest["bytes"], manifest["sha256"]), "Archive identity differs")
    records = manifest["members"]
    expected = {row["path"]: row for row in records}
    require(len(expected) == len(records) == manifest["member_files"], "Duplicate/missing declared members")
    verified = {}; types = {"0": 0, "1": 0, "2": 0}; physical_bytes = 0; logical_bytes = 0
    symbolic = []
    with tarfile.open(archive, "r|gz") as tar:
        for member in tar:
            path = PurePosixPath(member.name)
            require(not path.is_absolute() and ".." not in path.parts and str(path) == member.name,
                    "Noncanonical archive member")
            require(member.name in expected and member.name not in verified, "Unexpected/duplicate archive member")
            row = expected[member.name]; kind = member.type.decode("ascii")
            require(kind in types and row["type"] == kind and member.mode == row["mode"]
                    and member.linkname == row["link"], "Archive member type/mode/link differs")
            if kind == "0":
                require(member.isfile(), "Regular member type differs")
                stream = tar.extractfile(member); require(stream is not None, "Regular payload missing")
                actual_size, actual_digest = digest_stream(stream)
                require(actual_size == member.size == row["bytes"] and actual_digest == row["sha256"],
                        "Regular member payload differs: " + member.name)
                physical_bytes += actual_size
            elif kind == "1":
                require(member.islnk() and member.size == 0 and member.linkname in verified,
                        "Hardlink has no previously verified target")
                target = verified[member.linkname]
                require(target["resolved_type"] == "0" and target["mode"] == row["mode"],
                        "Hardlink target identity/mode differs")
                actual_size, actual_digest = target["bytes"], target["sha256"]
                require((actual_size, actual_digest) == (row["bytes"], row["sha256"]),
                        "Hardlink logical payload differs")
            else:
                require(member.issym() and member.size == 0, "Symlink type/size differs")
                raw = member.linkname.encode("utf-8")
                actual_size, actual_digest = len(raw), hashlib.sha256(raw).hexdigest()
                require((actual_size, actual_digest) == (row["bytes"], row["sha256"]),
                        "Original symlink text differs")
                require(row["symlink_target_archive_member"] in expected, "Symlink fixture target not retained")
                symbolic.append((member.name, row["symlink_target_archive_member"]))
            verified[member.name] = {"bytes": actual_size, "sha256": actual_digest, "mode": row["mode"],
                                     "resolved_type": "2" if kind == "2" else "0"}
            types[kind] += 1; logical_bytes += actual_size
    require(set(verified) == set(expected), "Missing archive member")
    for name, target in symbolic:
        require(verified[target]["resolved_type"] == "0", "Symlink fixture target is not retained file data")
        require(PurePosixPath(name).parent == PurePosixPath(target).parent, "Symlink fixture mapping changed")
    require(types["1"] == manifest["content_deduplicated_hardlinks"]
            and types["2"] == manifest["actual_symlink_fixtures"]
            and logical_bytes == manifest["logical_file_bytes"], "Archive count/byte totals differ")
    with gzip.open(archive, "rb") as stream: uncompressed_size, uncompressed_sha = digest_stream(stream)
    require({"bytes": uncompressed_size, "sha256": uncompressed_sha} == manifest["whole_gzip_crc_readback"],
            "Complete gzip CRC/uncompressed identity differs")
    require(manifest_path.read_bytes() == manifest_raw, "Manifest changed during readback")
    with archive.open("rb") as stream: ending = digest_stream(stream)
    require(ending == (size, digest), "Archive changed during readback")
    return {"schema": "trnm.hia.snapshot-archive-independent-readback.v1", "status": "PASS",
            "archive_bytes": size, "archive_sha256": digest, "manifest_bytes": len(manifest_raw),
            "manifest_sha256": hashlib.sha256(manifest_raw).hexdigest(), "members": len(verified),
            "regular_members": types["0"], "hardlink_members": types["1"], "symlink_members": types["2"],
            "regular_payload_bytes": physical_bytes, "logical_file_bytes_including_symlink_text": logical_bytes,
            "complete_gzip_crc_and_identity_verified": True, "input_unchanged_at_end": True,
            "files_extracted": False, "symlinks_followed": False, "native_code_executed": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--members", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(); report = verify(args.archive, args.members)
    with args.output.open("x") as stream: stream.write(json.dumps(report, indent=2, sort_keys=True)+"\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__": main()
