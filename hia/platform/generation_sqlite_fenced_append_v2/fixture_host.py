"""Qualification-only mechanical transport for one disposable M12 CAS."""
import ctypes
import os
import struct

from hia.platform.state_import_sqlite.qualification_host import bind, sealed_library

EXTENT = 65536


def run_native(module, provider, provider_sha, directory, db, inputs, *, cut_after=None):
    """Return actual native status and transcript, without host-selected SQL."""
    if (directory.resolve(strict=True) != directory or directory.stat().st_mode & 0o077
            or not directory.name.startswith("m12-sqlite-fenced-append-")
            or db.parent != directory):
        raise ValueError("Expected a private disposable SQLite fixture")
    pathname = os.fsencode(db)
    raw = inputs + pathname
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
        try:
            for _ in range(39):
                argument = ctypes.create_string_buffer(raw)
                status = step(argument, len(raw), state, EXTENT, work, EXTENT)
                phase, op, length, published = struct.unpack_from("<QQQQ", state)
                if status != 198:
                    if status == 0 and (phase, op, published) == (34, 3, 40):
                        result = state.raw[20652:20692]
                    elif status != 100 or published:
                        raise ValueError("Unexpected terminal state")
                    break
                if published or op not in (2, 3, 5, 6, 7, 9, 10, 15) or not 8 <= length <= 16408:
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
                if op == 2 and (len(transcript) != 4 or ctypes.string_at(request, length)
                                != struct.pack("<QQ", 0x1000002, len(pathname)) + pathname):
                    raise ValueError("Provider open escaped inspected disposable path")
                count = fetch(owner, op, request, length, observed, EXTENT)
                if count != 24:
                    raise ValueError("Unexpected SQLite provider response extent")
                raw = observed.raw[:count]
                transcript.append((phase, op, struct.unpack_from("<Q", raw)[0]))
                if cut_after == phase:
                    status = 199
                    break
            else:
                raise RuntimeError("Native CAS did not finish")
            released = reset(owner)
            if status == 0 and released:
                raise ValueError("Successful close retained provider resources")
        finally:
            free(owner)
    return status, result, transcript
