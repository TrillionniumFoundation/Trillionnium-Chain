"""Disposable-only carrier for native initialization requests, with negative cuts."""
from pathlib import Path
import ctypes
import json
import os
import struct
import sys

from hia.platform.state_import_sqlite.qualification_host import bind, sealed_library

CAP = 8192


def run(request, module, provider):
    directory, db = Path(request["directory"]), Path(request["database"])
    if (directory.resolve(strict=True) != directory or directory.stat().st_mode & 0o077
            or not directory.name.startswith(("m12-sqlite-initialize-",
                                              "m12-sqlite-owner-batch-handoff-init-"))
            or db.parent != directory or db.is_symlink()):
        raise ValueError("Expected a disposable existing parent, not a live journal")
    config = bytes.fromhex(request["config"])
    if len(config) != 100:
        raise ValueError("Expected exactly 100 configuration bytes")
    short_after = request.get("short_after")
    if short_after not in (None, "insert", "commit", "close"):
        raise ValueError("Unknown qualification interruption")
    path = os.fsencode(db)
    raw = config + path
    p, u = ctypes.c_void_p, ctypes.c_uint64
    step = bind(module, "f0", u, p, u, p, u, p, u)
    fetch = bind(provider, "trnm_task_provider", u, p, u, p, u, p, u)
    make = bind(provider, "trnm_task_provider_new", p)
    reset = bind(provider, "trnm_task_provider_reset", u, p)
    free = bind(provider, "trnm_task_provider_free", None, p)
    owner = make()
    if not owner:
        raise MemoryError("Cannot allocate native initialization owner")
    state, work, result = (ctypes.create_string_buffer(CAP) for _ in range(3))
    output = None
    trace, sql, tainted = [], [], False
    stmt = ""
    try:
        for _ in range(100):
            data = ctypes.create_string_buffer(raw)
            status = step(data, len(raw), state, CAP, work, CAP)
            phase, op, width, public = struct.unpack_from("<QQQQ", state)
            if status != 198:
                if status == 0 and (phase, op, public) == (10, 3, 32):
                    if not trace or trace[-1] != [10, 3, 24, 0]:
                        raise ValueError("Native result preceded physical CLOSE")
                    output = state.raw[4096:4128].hex()
                elif status not in (100, 106) or public:
                    raise ValueError("Invalid native initialization terminal")
                break
            if public or op not in (2, 3, 4, 5, 6, 7, 8, 9, 10, 15) or not 8 <= width <= 1544:
                raise ValueError("Unexpected initialization request")
            pointer = ctypes.addressof(state) + 256
            packet = ctypes.string_at(pointer, width)
            if op == 15:
                n = len(trace)
                suffixes = (b"", b"-journal", b"-wal", b"-shm")
                if n >= len(suffixes):
                    raise ValueError("Unexpected filesystem request")
                target = path + suffixes[n]
                if phase != 40 + n or packet != struct.pack("<QQQ", 0, 0, len(target)) + target:
                    raise ValueError("Unbound filesystem request")
            if op == 2 and (len(trace) != 4
                            or packet != struct.pack("<QQ", 0x1000006, len(path)) + path):
                raise ValueError("Not the exact inspected disposable open")
            if op == 5:
                _, size = struct.unpack_from("<QQ", packet)
                if size + 16 != len(packet):
                    raise ValueError("Wrong SQL wire extent")
                stmt = packet[16:].decode("ascii")
                sql.append(stmt)
            received = fetch(owner, op, pointer, width, result, CAP)
            if not 24 <= received <= 124:
                raise ValueError("Invalid actual provider envelope")
            raw = result.raw[:received]
            trace.append([phase, op, received, struct.unpack_from("<Q", raw)[0]])
            if ((short_after == "insert" and op == 7 and stmt.startswith("INSERT INTO "))
                    or (short_after == "commit" and op == 7 and stmt == "COMMIT")
                    or (short_after == "close" and op == 3)):
                if tainted:
                    raise ValueError("Duplicate qualification reply cut")
                tainted = True
                raw = raw[:23]
        else:
            raise TimeoutError("Native initialization failed to finish")
        released = reset(owner)
        if status == 0 and released:
            raise ValueError("Success retained SQLite resources")
        return {"status": status, "output": output, "trace": trace,
                "sql": sql, "released": released, "tainted": tainted}
    finally:
        free(owner)


def main():
    request = json.load(sys.stdin)
    with sealed_library(*request["image"]) as module, sealed_library(*request["provider"]) as provider:
        json.dump(run(request, module, provider), sys.stdout)


if __name__ == "__main__":
    main()
