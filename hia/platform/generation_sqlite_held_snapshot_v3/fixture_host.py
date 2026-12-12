"""Disposable normal-path transport for the private held-snapshot protocol.

The one fixture COMMIT between modes is a real provider operation that sets up
mode 1's documented post-write-commit precondition. It is recorded separately;
it is not attributed to the HIA snapshot leaf or a production coordinator.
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
            or not directory.name.startswith("m12-sqlite-held-") or database.parent != directory
            or database.is_symlink() or not database.is_file()):
        raise ValueError("Expected a private disposable held-snapshot fixture")
    identity = bytes.fromhex(message["identity"])
    write_head = bytes.fromhex(message["write_head"])
    read_head = bytes.fromhex(message["read_head"])
    if len(identity) != 32 or len(write_head) != 172 or len(read_head) != 172:
        raise ValueError("Expected exact private fixture identity and headers")
    path = os.fsencode(database)
    ptr, u64 = ctypes.c_void_p, ctypes.c_uint64
    step = bind(reader, "f0", u64, ptr, u64, ptr, u64, ptr, u64)
    fetch = bind(provider, "trnm_task_provider", u64, ptr, u64, ptr, u64, ptr, u64)
    make = bind(provider, "trnm_task_provider_new", ptr)
    reset = bind(provider, "trnm_task_provider_reset", u64, ptr)
    free = bind(provider, "trnm_task_provider_free", None, ptr)
    state = ctypes.create_string_buffer(CAP)
    work = ctypes.create_string_buffer(b"\0" * WORK + b"guard", WORK + 5)
    response = ctypes.create_string_buffer(16408)
    base = ctypes.addressof(state)
    owner = make()
    if not owner:
        raise MemoryError("Actual provider allocation failed")
    transcript, sql, snapshots, handles, inspected = [], [], [], [], []

    def provider_call(op, request):
        raw = ctypes.create_string_buffer(request)
        amount = fetch(owner, op, raw, len(request), response, len(response))
        if not 24 <= amount <= len(response) or raw.raw[:len(request)] != request:
            raise ValueError("Provider transport extent or immutable input changed")
        return response.raw[:amount]

    def drive(raw, stage):
        for _ in range(4 * 49152 + 32):
            incoming = ctypes.create_string_buffer(raw)
            result = step(incoming, len(raw), state, CAP, work, len(work))
            if result >> 32 or incoming.raw[:len(raw)] != raw or work.raw[WORK:] != b"guard":
                raise ValueError("Native ABI or input/work guard changed")
            phase, op, width, published = struct.unpack_from("<4Q", state)
            if result != 198:
                expected_phase = 23 if stage == 2 else 24
                expected_op = 3 if stage == 2 else 0
                if result or phase != expected_phase or op != expected_op or not 172 <= published <= CAP - 4096:
                    raise ValueError(f"Invalid held-snapshot terminal: {result, phase, op, published}")
                handle, statement = struct.unpack_from("<QQ", state, 32)
                if statement or (stage == 2 and handle) or (stage != 2 and not handle):
                    raise ValueError("Native terminal did not retain or close the proper handle")
                snapshots.append(ctypes.string_at(base + 4096, published).hex())
                handles.append(handle)
                return
            if published or op not in (2, 3, 5, 7, 8, 9, 15) or not 8 <= width <= 1544:
                raise ValueError("Native request escaped the held-snapshot protocol")
            request = ctypes.string_at(base + 256, width)
            if op == 15:
                if stage or len(inspected) >= 4 or len(request) < 25:
                    raise ValueError("Unexpected held-snapshot path inspection")
                follow, unused, size = struct.unpack_from("<3Q", request)
                suffix = (b"", b"-journal", b"-wal", b"-shm")[len(inspected)]
                if follow or unused or size != len(request) - 24 or request[24:] != path + suffix:
                    raise ValueError("Native path inspection escaped its owned fixture")
                inspected.append(suffix.decode())
            if op == 2:
                if stage or len(transcript) != 4 or request != struct.pack("<QQ", 0x1000002, len(path)) + path:
                    raise ValueError("Expected one inspected read/write no-follow open")
            if op == 5:
                length = struct.unpack_from("<Q", request, 8)[0]
                if length != len(request) - 16:
                    raise ValueError("Malformed native SQL request extent")
                sql.append([stage, phase, request[16:].decode("ascii")])
            raw = provider_call(op, request)
            transcript.append([stage, phase, op, len(raw), struct.unpack_from("<Q", raw)[0]])
        raise TimeoutError("Held snapshot did not reach a terminal state")

    fixture_commit = []
    released = None
    try:
        drive(identity + path, 0)
        drive(b"GHS3RPT!" + struct.pack("<Q", 0) + write_head, 1)
        if handles[0] != handles[1]:
            raise ValueError("Same-transaction rescan changed its database handle")
        database_handle = handles[1]
        # Establish the documented mode-1 precondition using an actual COMMIT.
        # The production owner supplies its own native write/commit leaf.
        prepared = provider_call(5, struct.pack("<QQ", database_handle, 6) + b"COMMIT")
        code, statement, length = struct.unpack("<3Q", prepared)
        if code or not statement or length != 6:
            raise ValueError(f"Fixture write COMMIT was not prepared: {code, statement, length}")
        fixture_commit.append([5, code])
        for op, expected in ((7, 101), (9, 0)):
            reply = provider_call(op, struct.pack("<Q", statement))
            code = struct.unpack_from("<Q", reply)[0]
            if code != expected:
                raise ValueError("Fixture write COMMIT did not complete")
            fixture_commit.append([op, code])
        drive(b"GHS3RPT!" + struct.pack("<Q", 1) + read_head, 2)
        released = reset(owner)
        if released:
            raise ValueError("Native read COMMIT/CLOSE left actual provider resources")
    finally:
        if released is None:
            reset(owner)
        free(owner)
    return {"snapshots": snapshots, "handles": handles, "released": released,
            "transcript": transcript, "native_sql": sql, "inspected": inspected,
            "fixture_commit": fixture_commit, "fixture_commit_is_native_leaf": False}


def main():
    message = json.load(sys.stdin)
    with sealed_library(*message["reader"]) as reader, sealed_library(*message["provider"]) as provider:
        json.dump(run(message, reader, provider), sys.stdout)


if __name__ == "__main__":
    main()
