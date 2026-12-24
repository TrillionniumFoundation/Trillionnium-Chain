"""Disposable actual lstat transport; no filesystem admission decisions."""
import ctypes
import json
import os
from pathlib import Path
import struct
import sys

from hia.platform.state_import_sqlite.qualification_host import bind, sealed_library


def run(request, reader, provider):
    p, u = ctypes.c_void_p, ctypes.c_uint64
    step = bind(reader, "f0", u, p, u, p, u, p, u)
    fetch = bind(provider, "trnm_task_provider", u, p, u, p, u, p, u)
    make = bind(provider, "trnm_task_provider_new", p)
    reset = bind(provider, "trnm_task_provider_reset", u, p)
    free = bind(provider, "trnm_task_provider_free", None, p)
    directory, db = Path(request["directory"]), Path(request["database"])
    if (directory.resolve(strict=True) != directory or directory.stat().st_mode & 0o077
            or not directory.name.startswith("m12-sqlite-preflight-")
            or db.parent not in (directory, directory / "not-directory")
            or db.name != "store.sqlite"):
        raise ValueError("Expected a private generation path fixture")

    owner = make()
    if not owner:
        raise MemoryError("Missing filesystem transport owner")
    state = ctypes.create_string_buffer(8192)
    response = ctypes.create_string_buffer(24)
    work = ctypes.create_string_buffer(8)
    base = ctypes.addressof(state)
    path = os.fsencode(db)
    raw = path
    transcript = []
    try:
        for _ in range(5):
            loan = ctypes.create_string_buffer(raw)
            status = step(loan, len(raw), state, len(state), work, len(work))
            phase, op, extent = struct.unpack_from("<QQQ", state)
            if status != 198:
                if status not in (0, 100) or (status == 0 and phase != 5):
                    raise ValueError("Invalid native lstat continuation result")
                return status, transcript, reset(owner)
            if op != 15 or extent < 25 or extent > 24 + len(path) + 8:
                raise ValueError("Unexpected provider request")
            address = base + 256
            frame = ctypes.string_at(address, extent)
            follow, spare, length = struct.unpack_from("<QQQ", frame)
            raw_path = frame[24:]
            if (follow or spare or length != len(raw_path)
                    or raw_path not in (path, path+b"-journal", path+b"-wal", path+b"-shm")):
                raise ValueError("Generation path inspection escaped the private location")
            out = fetch(owner, op, address, extent, response, len(response))
            if out != 24:
                raise ValueError("Invalid physical lstat reply")
            raw = response.raw
            errno, mode, size = struct.unpack("<QQQ", raw)
            transcript.append([phase, raw_path[len(path):].decode("ascii"), errno, mode, size])
        raise ValueError("Nonterminating filesystem preflight")
    finally:
        free(owner)


def main():
    request = json.load(sys.stdin)
    with sealed_library(*request["reader"]) as reader, sealed_library(*request["provider"]) as provider:
        json.dump(run(request, reader, provider), sys.stdout)


if __name__ == "__main__":
    main()
