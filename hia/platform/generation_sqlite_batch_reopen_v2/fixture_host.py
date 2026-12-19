"""Qualification-only physical transport for one disposable two-event M12 CAS and fresh read."""
import ctypes
import json
import os
import sqlite3
import struct
import sys
from pathlib import Path
from types import SimpleNamespace

from hia.platform.state_import_sqlite.qualification_host import bind, sealed_library

EXTENT = 65536


def run_native(module, provider, provider_sha, directory, db, frames, *, cut_after=None, perturb=None, invalid_reply_after=None):
    """Return actual native status and transcript, without host-selected SQL."""
    if (directory.resolve(strict=True) != directory or directory.stat().st_mode & 0o077
            or not directory.name.startswith(("m12-sqlite-batch-reopen-",
                                              "m12-sqlite-owner-batch-handoff-"))
            or db.parent != directory):
        raise ValueError("Expected a private disposable SQLite fixture")
    if invalid_reply_after not in (None, 28, 31, 32, 33, 34, 101, 123):
        raise ValueError("Unsupported qualification-only response boundary")
    pathname = os.fsencode(db)
    a, b = (frame + pathname for frame in frames)
    raw = struct.pack("<QQ", len(a), len(b)) + a + b
    with sealed_library(str(module.library), module.artifact_sha256) as hia, sealed_library(
            str(provider), provider_sha) as sqlite:
        p, u = ctypes.c_void_p, ctypes.c_uint64
        step = bind(hia, "f0", u, p, u, p, u, p, u)
        fetch = bind(sqlite, "trnm_task_provider", u, p, u, p, u, p, u)
        make = bind(sqlite, "trnm_task_provider_new", p)
        reset = bind(sqlite, "trnm_task_provider_reset", u, p)
        free = bind(sqlite, "trnm_task_provider_free", None, p)
        owner = make()
        if not owner:
            raise MemoryError("Failed to create disposable provider")
        state, work, observed = (ctypes.create_string_buffer(EXTENT) for _ in range(3))
        transcript = []
        result = None
        statements = []
        independent = []
        try:
            for _ in range(71):
                argument = ctypes.create_string_buffer(raw)
                status = step(argument, len(raw), state, EXTENT, work, EXTENT)
                phase, op, length, published = struct.unpack_from("<QQQQ", state)
                if status != 198:
                    if status == 0 and (phase, op, published) == (123, 3, 40):
                        result = state.raw[20652:20692]
                    elif status not in (100, 106) or published:
                        raise ValueError("Unexpected terminal state")
                    break
                if published or op not in (2, 3, 5, 6, 7, 8, 9, 10, 15) or not 8 <= length <= 16408:
                    raise ValueError("Provider request escaped private CAS ABI")
                request = ctypes.addressof(state) + 256
                if op == 15:
                    i = len(transcript)
                    if i >= 4 or phase != 40 + i:
                        raise ValueError("Unexpected private lstat")
                    suffix = (b"", b"-journal", b"-wal", b"-shm")[i]
                    expected = struct.pack("<QQQ", 0, 0, len(pathname) + len(suffix))
                    if ctypes.string_at(request, length) != expected + pathname + suffix:
                        raise ValueError("Provider lstat escaped disposable path")
                if op == 2:
                    fresh = phase == 101
                    flags = 0x1000001 if fresh else 0x1000002
                    if ctypes.string_at(request, length) != struct.pack("<QQ", flags, len(pathname)) + pathname:
                        raise ValueError("Native open escaped the inspected disposable path")
                    if fresh:
                        if not transcript or transcript[-1] != (34, 3, 0) or reset(owner):
                            raise ValueError("Fresh read issued before actual writer closure")
                        free(owner)
                        owner = make()
                        if not owner:
                            raise MemoryError("Cannot allocate fresh independent read provider")
                    elif phase != 1 or len(transcript) != 4:
                        raise ValueError("Write open issued before filesystem preflight")
                if op == 5:
                    packet = ctypes.string_at(request, length)
                    handle, sql_len = struct.unpack_from("<QQ", packet)
                    if sql_len + 16 != len(packet):
                        raise ValueError("Native SQLite statement extent differs")
                    statements.append([phase, handle, packet[16:].decode("ascii")])
                count = fetch(owner, op, request, length, observed, EXTENT)
                if not 24 <= count <= (124 if phase >= 100 else 24):
                    raise ValueError("Unexpected SQLite provider response extent")
                raw = observed.raw[:count]
                transcript.append((phase, op, struct.unpack_from("<Q", raw)[0]))
                if phase in (20, 70, 28) and struct.unpack_from("<Q", raw)[0] == 101:
                    # Concurrent observer has its own actual read-only connection.
                    with sqlite3.connect(db.as_uri() + "?mode=ro", uri=True) as reader:
                        seen = reader.execute(
                            "SELECT sequence,root FROM native_generation_meta_v2 WHERE singleton=1").fetchone()
                        count = reader.execute("SELECT count(*) FROM native_generation_events_v2").fetchone()[0]
                    reader.close()
                    independent.append([phase, seen[0], seen[1].hex(), count])
                if invalid_reply_after == phase:
                    # Preserve the real reply in the transcript, but present a
                    # malformed one-byte response to the next continuation.
                    raw = raw[:1]
                if cut_after == phase:
                    status = 199
                    break
                if phase == 34 and perturb is not None:
                    # Controlled fixture-only post-close actor; no native acceptance logic.
                    with sqlite3.connect(db) as other:
                        if perturb == "root":
                            other.execute("UPDATE native_generation_meta_v2 SET root=zeroblob(32)")
                        elif isinstance(perturb, list) and len(perturb) == 2:
                            payload, root = map(bytes.fromhex, perturb)
                            other.execute("INSERT INTO native_generation_events_v2 VALUES(3,?,?)",
                                          (payload, root))
                            other.execute("UPDATE native_generation_meta_v2 SET sequence=3,root=?", (root,))
                        else:
                            raise ValueError("Invalid owned post-close fixture operation")
                    other.close()
            else:
                raise RuntimeError("Native CAS did not finish")
            released = reset(owner)
            if status == 0 and released:
                raise ValueError("Successful close retained provider resources")
        finally:
            free(owner)
    return status, result, transcript, statements, independent

def main():
    r = json.load(sys.stdin)
    module = SimpleNamespace(library=r["image"][0], artifact_sha256=r["image"][1])
    status, result, trace, statements, independent = run_native(
        module, Path(r["provider"][0]), r["provider"][1], Path(r["directory"]),
        Path(r["database"]), [bytes.fromhex(frame) for frame in r["frames"]],
        cut_after=r.get("cut_after"), perturb=r.get("perturb"),
        invalid_reply_after=r.get("invalid_reply_after"))
    json.dump([status, None if result is None else result.hex(), trace, statements, independent], sys.stdout)


if __name__ == "__main__":
    main()
