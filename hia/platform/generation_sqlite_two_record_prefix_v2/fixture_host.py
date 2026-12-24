"""Mechanical, disposable-only carrier for the physical two-record semantic prefix."""
import ctypes
import json
import os
from pathlib import Path
import sqlite3
import struct
import sys

from hia.platform.state_import_sqlite.qualification_host import bind, sealed_library

CAP = 1 << 20


def run(request, reader, provider):
    ptr, u64 = ctypes.c_void_p, ctypes.c_uint64
    step = bind(reader, "f0", u64, ptr, u64, ptr, u64, ptr, u64)
    fetch = bind(provider, "trnm_task_provider", u64, ptr, u64, ptr, u64, ptr, u64)
    make = bind(provider, "trnm_task_provider_new", ptr)
    reset = bind(provider, "trnm_task_provider_reset", u64, ptr)
    free = bind(provider, "trnm_task_provider_free", None, ptr)
    directory, db = Path(request["directory"]), Path(request["database"])
    if (directory.resolve(strict=True) != directory or directory.stat().st_mode & 0o077
            or not directory.name.startswith("m12-sqlite-two-record-")
            or db.parent != directory):
        raise ValueError("Expected an original disposable SQLite snapshot fixture")
    pin = bytes.fromhex(request["identity"])
    if len(pin) != 32:
        raise ValueError("Expected exact private journal pin")
    path = os.fsencode(db)
    raw = pin + path
    state, work, response = (ctypes.create_string_buffer(CAP) for _ in range(3))
    base = ctypes.addressof(state)
    owner = make()
    if not owner:
        raise MemoryError("Provider allocation failed")
    transcript, result, changed, released = [], None, False, None
    inspected = []
    staged_extent = 0
    try:
        for _ in range(4 * 49152 + 32):
            inp = ctypes.create_string_buffer(raw)
            status = step(inp, len(raw), state, CAP, work, CAP)
            phase, op, width, published = struct.unpack_from("<QQQQ", state)
            if status != 198:
                if status == 0 and phase == 23 and published == 66:
                    if transcript[-1] != [23, 3, 24, 0]:
                        raise ValueError("Unclosed physical provider")
                    result = ctypes.string_at(base + 4096, published).hex()
                elif status not in (100, 102) or published:
                    raise ValueError("Invalid terminal state or premature publication")
                if (status == 100 and request.get("confirm_terminal")
                        and transcript and transcript[-1] == [18, 7, 24, sqlite3.SQLITE_DONE]):
                    if phase != 29:
                        raise ValueError("Native semantic refusal did not seal its continuation")
                    frozen = bytes(state)
                    repeated = step(inp, len(raw), state, CAP, work, CAP)
                    if repeated != 100 or bytes(state) != frozen:
                        raise ValueError("Native semantic refusal was not terminal")
                break
            if published or op not in (2, 3, 5, 7, 8, 9, 15) or not 8 <= width <= 1544:
                raise ValueError("Native request escaped read-only snapshot ABI")
            if phase == 19:
                if staged_extent:
                    raise ValueError("Second semantic candidate staging")
                staged_extent, = struct.unpack_from("<Q", state, 56)
                if staged_extent != 66:
                    raise ValueError("Finalization preceded private semantic staging")
            call = base + 256
            if op == 15:
                frame = ctypes.string_at(call, width)
                if len(frame) < 25 or len(inspected) == 4:
                    raise ValueError("Invalid private lstat extent or count")
                follow, unused, extent = struct.unpack_from("<QQQ", frame)
                suffix = (b"", b"-journal", b"-wal", b"-shm")[len(inspected)]
                if (phase != 30 + len(inspected) or follow or unused or extent != len(frame)-24
                        or frame[24:] != path + suffix):
                    raise ValueError("Native lstat escaped the disposable path")
                inspected.append(suffix.decode("ascii"))
            if op == 2 and (len(inspected) != 4 or len(transcript) != 4
                            or ctypes.string_at(call, width)
                            != struct.pack("<QQ", 0x1000001, len(path)) + path):
                raise ValueError("Native open escaped the inspected read-only fixture")
            if (phase, op) == (12, 8) and request.get("rewind_fixture"):
                if changed:
                    raise ValueError("Second physical writer cut")
                # Controlled independent fixture writer, not a native policy hook.
                with sqlite3.connect(db) as other:
                    root = other.execute(
                        "SELECT root FROM native_generation_events_v2 WHERE sequence=5").fetchone()[0]
                    other.execute("DELETE FROM native_generation_events_v2 WHERE sequence=6")
                    other.execute(
                        "UPDATE native_generation_meta_v2 SET sequence=5,root=? WHERE singleton=1",
                        (root,))
                other.close()
                changed = True
            returned = fetch(owner, op, call, width, response, CAP)
            if not 24 <= returned <= 16408:
                raise ValueError("Unexpected mechanical SQLite response extent")
            raw = response.raw[:returned]
            transcript.append([phase, op, returned, struct.unpack_from("<Q", raw)[0]])
        else:
            raise TimeoutError("Native snapshot did not reach a terminal state")
        released = reset(owner)
        if status == 0 and released != 0:
            raise ValueError("Success retained physical resources")
    finally:
        free(owner)
    return {"status": status, "result": result, "changed": changed,
            "released": released, "transcript": transcript, "inspected": inspected,
            "staged_extent": staged_extent}


def main():
    request = json.load(sys.stdin)
    with sealed_library(*request["reader"]) as reader, sealed_library(*request["provider"]) as provider:
        json.dump(run(request, reader, provider), sys.stdout)


if __name__ == "__main__":
    main()
