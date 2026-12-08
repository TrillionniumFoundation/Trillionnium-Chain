"""Mechanical, disposable-only carrier for the checked native historical reconciliation."""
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
            or not directory.name.startswith("m12-sqlite-batch-reopen-history-")
            or db.parent != directory or db.is_symlink() or not db.is_file()):
        raise ValueError("Expected an original disposable SQLite snapshot fixture")
    pin = bytes.fromhex(request["pins"])
    if len(pin) != 172:
        raise ValueError("Expected exact private reconciliation pins")
    path = os.fsencode(db)
    raw = pin + path
    state, work, response = (ctypes.create_string_buffer(CAP) for _ in range(3))
    base = ctypes.addressof(state)
    owner = make()
    if not owner:
        raise MemoryError("Provider allocation failed")
    transcript, changed, released = [], False, None
    try:
        for _ in range(4 * 49152 + 32):
            inp = ctypes.create_string_buffer(raw)
            status = step(inp, len(raw), state, CAP, work, CAP)
            phase, op, width, published = struct.unpack_from("<QQQQ", state)
            if status != 198:
                if published or status not in (0, 1, 2, 100, 102):
                    raise ValueError("Unexpected classification or output loan")
                if status in (0, 1, 2) and (not transcript or transcript[-1] != [23, 3, 24, 0]):
                    raise ValueError("Classification without actual successful CLOSE")
                break
            if published or op not in (2, 3, 5, 7, 8, 9) or not 8 <= width <= 1544:
                raise ValueError("Native request escaped read-only snapshot ABI")
            call = base + 256
            if op == 2 and (transcript or ctypes.string_at(call, width)
                            != struct.pack("<QQ", 0x1000001, len(path)) + path):
                raise ValueError("Native open escaped read-only disposable fixture")
            if (phase, op) == (12, 8) and request.get("rewind_fixture"):
                if changed:
                    raise ValueError("Second physical writer cut")
                # Controlled independent fixture writer, not a native policy hook.
                with sqlite3.connect(db) as other:
                    root = other.execute(
                        "SELECT root FROM native_generation_events_v2 WHERE sequence=2").fetchone()[0]
                    other.execute("DELETE FROM native_generation_events_v2 WHERE sequence=3")
                    other.execute(
                        "UPDATE native_generation_meta_v2 SET sequence=2,root=? WHERE singleton=1",
                        (root,))
                other.close()
                changed = True
            returned = fetch(owner, op, call, width, response, CAP)
            if not 24 <= returned <= 16408:
                raise ValueError("Unexpected mechanical SQLite response extent")
            raw = response.raw[:returned]
            transcript.append([phase, op, returned, struct.unpack_from("<Q", raw)[0]])
            if phase == 23 and request.get("short_close_reply"):
                raw = raw[:23]  # After physical CLOSE, not a substitute provider action.
        else:
            raise TimeoutError("Native snapshot did not reach a terminal state")
        released = reset(owner)
        if status in (0, 1, 2) and released != 0:
            raise ValueError("Success retained physical resources")
    finally:
        free(owner)
    return {"status": status, "changed": changed,
            "released": released, "transcript": transcript}


def main():
    request = json.load(sys.stdin)
    with sealed_library(*request["reader"]) as reader, sealed_library(*request["provider"]) as provider:
        json.dump(run(request, reader, provider), sys.stdout)


if __name__ == "__main__":
    main()
