"""Mechanical transport for the private HIA observation of a disposable database."""
import ctypes
import json
import os
from pathlib import Path
import sqlite3
import struct
import sys

from hia.platform.state_import_sqlite.qualification_host import bind, sealed_library

EXTENT = 32768
PROVIDER_MAX = 16408


def run(message, reader, provider):
    p, u = ctypes.c_void_p, ctypes.c_uint64
    step = bind(reader, "f0", u, p, u, p, u, p, u)
    fetch = bind(provider, "trnm_task_provider", u, p, u, p, u, p, u)
    make = bind(provider, "trnm_task_provider_new", p)
    reset = bind(provider, "trnm_task_provider_reset", u, p)
    free = bind(provider, "trnm_task_provider_free", None, p)
    directory = Path(message["directory"])
    db = Path(message["database"])
    if (directory.resolve(strict=True) != directory or directory.stat().st_mode & 0o077
            or not directory.name.startswith("m12-sqlite-observation-")
            or db.parent != directory or db.is_symlink() or not db.is_file()):
        raise ValueError("Expected an original disposable SQLite observation fixture")
    expected = bytes.fromhex(message["identity"])
    selector = message["sequence"]
    if len(expected) != 32 or type(selector) is not int or not 0 <= selector < 1 << 64:
        raise ValueError("Invalid private test input")
    path = os.fsencode(db)
    raw = expected + struct.pack("<Q", selector) + path
    state, work, response = (ctypes.create_string_buffer(EXTENT) for _ in range(3))
    owner = make()
    if not owner:
        raise MemoryError("Failed to allocate native provider owner")
    transcript, result, altered, released = [], None, False, None
    try:
        for _ in range(25):
            argument = ctypes.create_string_buffer(raw)
            status = step(argument, len(raw), state, EXTENT, work, EXTENT)
            phase, op, length, published = struct.unpack_from("<QQQQ", state)
            if status != 198:
                if status == 0 and phase == 23 and transcript[-1][:2] == [23, 3] and (
                        published == 172 if selector == 0 else 221 <= published <= 16604):
                    result = ctypes.string_at(ctypes.addressof(state) + 4096, published).hex()
                elif status != 100 or published:
                    raise ValueError("Invalid terminal status or partial observation")
                break
            if published or op not in (2, 3, 5, 6, 7, 8, 9) or not 8 <= length <= 1544:
                raise ValueError("Request escaped the observation ABI")
            call = ctypes.addressof(state) + 256
            if op == 2:
                opened = ctypes.string_at(call, length)
                if transcript or opened != struct.pack("<QQ", 0x1000001, len(path)) + path:
                    raise ValueError("SQLite request escaped read-only fixture path")
            if op == 6:
                _, index, sqlite_type, bits = struct.unpack("<QQQQ", ctypes.string_at(call, length))
                if (phase, index, sqlite_type, bits) != (9, 1, 1, selector):
                    raise ValueError("SQLite argument was not a typed binding")
            if (phase, op) == (12, 8) and message.get("rewind_fixture"):
                if altered:
                    raise ValueError("Unexpected repeated writer cut")
                # Synthetic test-only writer: coherently restore the second
                # real committed prefix after the reader's first column.
                with sqlite3.connect(db) as writer:
                    prev = writer.execute(
                        "SELECT root FROM native_generation_events_v2 WHERE sequence=2").fetchone()[0]
                    writer.execute("DELETE FROM native_generation_events_v2 WHERE sequence=3")
                    writer.execute(
                        "UPDATE native_generation_meta_v2 SET sequence=2,root=? WHERE singleton=1",
                        (prev,))
                writer.close()
                altered = True
            observed = fetch(owner, op, call, length, response, EXTENT)
            if not 24 <= observed <= PROVIDER_MAX:
                raise ValueError("Provider returned an invalid response extent")
            raw = response.raw[:observed]
            transcript.append([phase, op, observed, struct.unpack_from("<Q", raw)[0]])
        else:
            raise TimeoutError("Native observation did not close")
        released = reset(owner)
        if status == 0 and released != 0:
            raise ValueError("Success retained physical provider resources")
    finally:
        free(owner)
    return {"status": status, "result": result, "released": released,
            "altered": altered, "transcript": transcript}


def main():
    message = json.load(sys.stdin)
    with sealed_library(*message["reader"]) as r, sealed_library(*message["provider"]) as p:
        json.dump(run(message, r, p), sys.stdout)


if __name__ == "__main__":
    main()
