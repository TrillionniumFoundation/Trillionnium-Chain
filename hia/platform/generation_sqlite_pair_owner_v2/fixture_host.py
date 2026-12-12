"""Invoke the one opaque native owner only on a disposable private fixture."""
from contextlib import ExitStack
import ctypes
import json
import os
from pathlib import Path
import struct
import sys

from hia.platform.generation_sqlite_pair_owner_v2.build import ENTRY
from hia.platform.generation_sqlite_owner_v4.fixture_host import frame as single
from hia.platform.state_import_sqlite.qualification_host import bind, sealed_library


def frame(identity, configuration, first, second, path):
    original = single(identity, configuration, first, path)
    return struct.pack("<II", len(original), len(second)) + original + second


def main():
    message = json.load(sys.stdin)
    directory, database = Path(message["directory"]), Path(message["database"])
    if (directory.resolve(strict=True) != directory or directory.stat().st_mode & 0o077
            or not directory.name.startswith(("m12-sqlite-owner-", "m12-sqlite-batch-reopen-history-pair-")) or database.parent != directory
            or not database.is_absolute() or ".." in database.parts):
        raise ValueError("Expected a canonical private disposable owner fixture")
    raw = bytes.fromhex(message["input"])
    path = os.fsencode(database)
    # Confine this qualification process to one owned fixture. Malformed magic,
    # identity, config, event extent and bytes still reach native admission.
    if len(raw) < 155:
        raise ValueError("Missing paired fixture envelope")
    first, second = struct.unpack_from("<II", raw)
    held = raw[8:8 + first]
    if (8 + first + second != len(raw) or
            held[140:144] != struct.pack("<I", len(path)) or not held.endswith(path)):
        raise ValueError("Fixture input does not retain its owned path")
    incoming = ctypes.create_string_buffer(raw)
    outgoing = ctypes.create_string_buffer(b"\xa5" * 64, 64)
    capacity = message.get("capacity", 64)
    if type(capacity) is not int or not 0 <= capacity <= 64:
        raise ValueError("Invalid private output capacity")
    with ExitStack() as stack:
        if message.get("observe_custody") is True:
            if "TRNM_GHO_CUSTODY_TRACE_FD" not in os.environ:
                raise ValueError("Private custody trace file is not wired")
            anchor = os.open(database, os.O_PATH | os.O_NOFOLLOW | os.O_CLOEXEC)
            stack.callback(os.close, anchor)
            os.environ["TRNM_GHO_CUSTODY_ANCHOR"] = str(anchor)
            os.environ["TRNM_GHO_CUSTODY_PATH"] = os.fsdecode(path)
            for key in ("TRNM_GHO_CUSTODY_ANCHOR", "TRNM_GHO_CUSTODY_PATH"):
                stack.callback(os.environ.pop, key, None)
        image = stack.enter_context(sealed_library(*message["image"]))
        entry = bind(image, ENTRY, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_uint64,
                     ctypes.c_void_p, ctypes.c_uint64)
        status = entry(incoming, len(raw), outgoing, capacity)
    if incoming.raw[:len(raw)] != raw or outgoing.raw[40:] != b"\xa5" * 24:
        raise ValueError("Native owner changed its external input or output suffix")
    if status and outgoing.raw != b"\xa5" * 64:
        raise ValueError("Refused native owner published output")
    json.dump({"status": status, "output": outgoing.raw.hex()}, sys.stdout)


if __name__ == "__main__":
    main()
