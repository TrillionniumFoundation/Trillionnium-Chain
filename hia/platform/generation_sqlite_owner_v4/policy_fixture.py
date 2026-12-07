"""Transparent disposable provider transport for native policy qualification.

Normal calls forward every actual reply unchanged. Explicit negative cases
record both the actual reply and the single injected reply; neither belongs to
the public owner ABI or the plain linked artifact.
"""
import ctypes
import json
import os
from pathlib import Path
import struct
import sys

from hia.platform.state_import_sqlite.qualification_host import bind, sealed_library

CAP = 1 << 20
WORK = 1328


def run(message, reader, provider):
    directory, database = Path(message["directory"]), Path(message["database"])
    if (directory.resolve(strict=True) != directory or directory.stat().st_mode & 0o077
            or not directory.name.startswith("m12-sqlite-owner-") or database.parent != directory
            or database.is_symlink() or not database.is_file()):
        raise ValueError("Expected one disposable owned policy fixture")
    identity = bytes.fromhex(message["identity"])
    if len(identity) != 32:
        raise ValueError("Expected original journal identity")
    path = os.fsencode(database)
    ptr, u64 = ctypes.c_void_p, ctypes.c_uint64
    step = bind(reader, "f0", u64, ptr, u64, ptr, u64, ptr, u64)
    fetch = bind(provider, "trnm_task_provider", u64, ptr, u64, ptr, u64, ptr, u64)
    make = bind(provider, "trnm_task_provider_new", ptr)
    reset = bind(provider, "trnm_task_provider_reset", u64, ptr)
    free = bind(provider, "trnm_task_provider_free", None, ptr)
    state = ctypes.create_string_buffer(bytes(CAP) + b"guard", CAP + 5)
    work = ctypes.create_string_buffer(bytes(WORK) + b"guard", WORK + 5)
    response = ctypes.create_string_buffer(16408)
    owner = make()
    if not owner:
        raise MemoryError("Actual provider allocation failed")
    trace, sql, values, inspections = [], [], [], []
    raw = identity + path
    injected = False
    result = None
    try:
        for _ in range(4 * 49152 + 128):
            incoming = ctypes.create_string_buffer(raw)
            result = step(incoming, len(raw), state, CAP, work, WORK)
            if result >> 32 or incoming.raw[:len(raw)] != raw or state.raw[CAP:] != b"guard" or work.raw[WORK:] != b"guard":
                raise ValueError("Native ABI or external guard changed")
            phase, op, width, published = struct.unpack_from("<4Q", state)
            if result != 198:
                if result == 0 and (phase, op) != (24, 0):
                    raise ValueError("Native policy leaf ended outside the held boundary")
                break
            if published or op not in (2, 4, 5, 7, 8, 9, 15) or not 8 <= width <= 1544:
                raise ValueError("Native request escaped the configured snapshot protocol")
            request = state.raw[256:256 + width]
            if op == 15:
                suffix = (b"", b"-journal", b"-wal", b"-shm")[len(inspections)]
                if request != struct.pack("<QQQ", 0, 0, len(path + suffix)) + path + suffix:
                    raise ValueError("Native filesystem inspection escaped its owned fixture")
                inspections.append(suffix.decode())
            if op == 2:
                if request != struct.pack("<QQ", 0x1000002, len(path)) + path:
                    raise ValueError("Native policy did not use read/write no-follow without create")
            if op == 5:
                if struct.unpack_from("<Q", request, 8)[0] != len(request) - 16:
                    raise ValueError("Native SQL extent changed")
                sql.append([phase, request[16:].decode("ascii")])
            outgoing = ctypes.create_string_buffer(request)
            length = fetch(owner, op, outgoing, len(request), response, len(response))
            if not 24 <= length <= len(response) or outgoing.raw[:len(request)] != request:
                raise ValueError("Actual provider violated transport extent")
            actual = response.raw[:length]
            raw = actual
            query = struct.unpack_from("<Q", state, 3080)[0]
            if phase == 63:
                values.append({"query": query, "reply": actual.hex()})
            fault = message.get("fault")
            if not injected:
                if fault == "timeout-status" and phase == 60:
                    raw = struct.pack("<Q", 1) + actual[8:]
                    injected = True
                elif fault == "sync-value" and phase == 63 and query == 1:
                    raw = actual[:24] + struct.pack("<Q", 1)
                    injected = True
                elif fault == "wal-value" and phase == 63 and query == 5:
                    raw = actual[:24] + b"del"
                    injected = True
                elif fault == "prepare-tail" and phase == 61 and query == 3:
                    raw = actual[:16] + struct.pack("<Q", len(request) - 17)
                    injected = True
                elif fault == "extra-row" and phase == 64 and query == 2:
                    raw = struct.pack("<Q", 100) + actual[8:]
                    injected = True
            trace.append({"phase": phase, "op": op, "query": query,
                          "request": request.hex(), "actual": actual.hex(), "forwarded": raw.hex()})
        else:
            raise TimeoutError("Native policy did not reach a terminal state")
        if message.get("fault") and not injected:
            raise ValueError("Requested negative reply was not exercised")
        terminal = list(struct.unpack_from("<6Q", state))
        snapshot = state.raw[4096:4096 + terminal[3]].hex() if result == 0 else None
        released = reset(owner)
        if reset(owner) != 0:
            raise ValueError("Actual provider cleanup retained resources")
    finally:
        reset(owner)
        free(owner)
    return {"status": result, "terminal": terminal, "snapshot": snapshot,
            "trace": trace, "sql": sql, "values": values, "inspected": inspections,
            "released": released, "injected": injected}


def main():
    message = json.load(sys.stdin)
    with sealed_library(*message["reader"]) as reader, sealed_library(*message["provider"]) as provider:
        json.dump(run(message, reader, provider), sys.stdout)


if __name__ == "__main__":
    main()
