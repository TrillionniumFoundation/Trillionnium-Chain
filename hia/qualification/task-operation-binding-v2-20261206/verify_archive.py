#!/usr/bin/env python3
"""Read every retained regular archive member and the complete XZ stream."""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import lzma
import tarfile


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(archive, members, receipt):
    expected = json.loads(members.read_bytes())
    binding = json.loads(receipt.read_bytes())
    assert isinstance(expected, dict)
    for name, row in expected.items():
        path = PurePosixPath(name)
        assert not path.is_absolute() and ".." not in path.parts
        assert path.as_posix() == name and name != "MEMBERS.json"
        assert type(row["bytes"]) is int and row["bytes"] >= 0
        assert type(row["mode"]) is int and 0 <= row["mode"] <= 0o7777
        assert len(row["sha256"]) == 64
    before = digest(archive)
    assert before == binding["sha256"] and archive.stat().st_size == binding["bytes"]
    seen, payload, manifest_count = set(), 0, 0
    with tarfile.open(archive, "r|xz") as source:
        for member in source:
            assert member.isreg() and member.name not in seen
            seen.add(member.name)
            stream = source.extractfile(member)
            assert stream is not None
            if member.name == "MEMBERS.json":
                raw = stream.read()
                assert json.loads(raw) == expected
                assert hashlib.sha256(raw).hexdigest() == binding["manifest_sha256"]
                manifest_count += 1
            else:
                row = expected[member.name]
                assert member.size == row["bytes"] and member.mode == row["mode"]
                assert hashlib.file_digest(stream, "sha256").hexdigest() == row["sha256"]
            payload += member.size
    assert manifest_count == 1 and seen == set(expected) | {"MEMBERS.json"}
    whole, expanded = hashlib.sha256(), 0
    with lzma.open(archive, "rb") as source:
        while chunk := source.read(1024 * 1024):
            whole.update(chunk)
            expanded += len(chunk)
    assert digest(archive) == before
    return {
        "schema": "trnm.hia.regular-evidence-archive-independent-readback.v1",
        "status": "PASS", "archive_bytes": archive.stat().st_size,
        "archive_sha256": before, "data_files": len(expected),
        "total_regular_members": len(seen), "regular_payload_bytes": payload,
        "complete_xz_stream_bytes": expanded, "complete_xz_stream_sha256": whole.hexdigest(),
        "full_xz_integrity_verified": True, "all_member_modes_verified": True,
        "files_extracted": False, "native_execution_performed": False,
        "full_runtime_qualification_granted": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "members", "receipt", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    result = verify(args.archive, args.members, args.receipt)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))
