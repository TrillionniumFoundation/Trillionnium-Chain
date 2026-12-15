"""Invoke the opaque v9 entry only against this gate's private disposable file."""
from __future__ import annotations
import ctypes
import json
import os
from pathlib import Path
import struct
import sys

from hia.platform.generation_sqlite_readback_owner_v9.build import ENTRY
from hia.platform.generation_sqlite_readback_owner_v9.wire import MAX_PUBLICATION
from hia.platform.state_import_sqlite.qualification_host import bind, sealed_library


def fixture_descriptors(database):
    wanted = {str(database) + suffix for suffix in ("", "-wal", "-shm", "-journal")}
    found = []
    for descriptor in Path("/proc/self/fd").iterdir():
        try:
            target = os.readlink(descriptor)
        except FileNotFoundError:
            continue
        if target in wanted:
            found.append([descriptor.name, target])
    return sorted(found)


def main():
    message = json.load(sys.stdin)
    directory, database = Path(message["directory"]), Path(message["database"])
    if (directory.resolve(strict=True) != directory or directory.stat().st_mode & 0o077
            or directory.name != "cases"
            or not directory.parent.name.startswith("m12-readback-owner-v9-")
            or directory.parent.stat().st_mode & 0o077
            or database.parent != directory or not database.is_absolute()
            or ".." in database.parts or database.is_symlink()):
        raise ValueError("Expected the gate's canonical private disposable readback fixture")
    raw = bytes.fromhex(message["input"])
    path = os.fsencode(database)
    if (not 173 <= len(raw) <= 684 or raw[168:172] != struct.pack("<I", len(path))
            or raw[172:] != path):
        raise ValueError("Readback input does not retain its private fixture pathname")
    incoming = ctypes.create_string_buffer(raw)
    capacity = MAX_PUBLICATION
    canary = b"\xa5" * (capacity + 17)
    outgoing = ctypes.create_string_buffer(canary, len(canary))
    if fixture_descriptors(database):
        raise ValueError("Fixture was already open before the native owner")
    with sealed_library(*message["image"]) as image:
        entry = bind(image, ENTRY, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_uint64,
                     ctypes.c_void_p, ctypes.c_uint64)
        status = entry(incoming, len(raw), outgoing, capacity)
    descriptors = fixture_descriptors(database)
    if incoming.raw != raw + b"\0" or descriptors:
        raise ValueError("Native owner changed input or retained a fixture descriptor")
    size = 0
    if status == 0:
        size = 112 + int.from_bytes(outgoing.raw[4:8], "little")
        if not 720 <= size <= capacity or outgoing.raw[size:] != canary[size:]:
            raise ValueError("Native publication extent or untouched suffix differs")
    elif outgoing.raw != canary:
        raise ValueError("Refused or unknown native readback published bytes")
    json.dump({"status": status, "publication_bytes": size,
               "output": outgoing.raw.hex(), "open_fixture_descriptors": descriptors,
               "input_and_output_guards": True}, sys.stdout, sort_keys=True)


if __name__ == "__main__":
    main()
