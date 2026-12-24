"""Disposable fresh physical SQLite read transport; no reconciliation policy."""
import ctypes
import json
import os
import struct
import sys
from pathlib import Path
from types import SimpleNamespace

from hia.platform.state_import_sqlite.qualification_host import bind, sealed_library

CAP = 32768


def run_native(module, provider, digest, directory, db, pins):
    if (directory.resolve(strict=True) != directory or directory.stat().st_mode & 0o077
            or not directory.name.startswith(("m12-sqlite-reopen-append-",
                                              "m12-sqlite-batch-reopen-"))
            or db.parent != directory or db.is_symlink() or not db.is_file()):
        raise ValueError("Expected a disposable read-only reconciliation fixture")
    path = os.fsencode(db)
    raw = pins + path
    with sealed_library(str(module.library), module.artifact_sha256) as hia, sealed_library(
            str(provider), digest) as sqlite:
        p, u = ctypes.c_void_p, ctypes.c_uint64
        step = bind(hia, "f0", u, p, u, p, u, p, u)
        fetch = bind(sqlite, "trnm_task_provider", u, p, u, p, u, p, u)
        make = bind(sqlite, "trnm_task_provider_new", p)
        reset = bind(sqlite, "trnm_task_provider_reset", u, p)
        free = bind(sqlite, "trnm_task_provider_free", None, p)
        owner = make()
        if not owner:
            raise MemoryError("Cannot allocate fresh SQLite reconciliation provider")
        state, work, result = (ctypes.create_string_buffer(CAP) for _ in range(3))
        trace = []
        try:
            for _ in range(25):
                data = ctypes.create_string_buffer(raw)
                status = step(data, len(raw), state, CAP, work, CAP)
                phase, op, extent, output = struct.unpack_from("<QQQQ", state)
                if output:
                    raise ValueError("Reconciliation has no output loan")
                if status != 198:
                    if status not in (0, 1, 100) or (status in (0, 1) and trace[-1] != (23, 3, 0)):
                        raise ValueError("Unexpected reconciliation status")
                    break
                if op not in (2, 3, 5, 6, 7, 8, 9) or not 8 <= extent <= 1544:
                    raise ValueError("Reconciliation request escaped read-only ABI")
                request = ctypes.addressof(state) + 256
                if op == 2 and (trace or ctypes.string_at(request, extent)
                                != struct.pack("<QQ", 0x1000001, len(path)) + path):
                    raise ValueError("Reconciliation open escaped disposable path")
                size = fetch(owner, op, request, extent, result, CAP)
                if not 24 <= size <= 124:
                    raise ValueError("Unexpected readback provider response")
                raw = result.raw[:size]
                trace.append((phase, op, struct.unpack_from("<Q", raw)[0]))
            else:
                raise RuntimeError("Reconciliation failed to terminate")
            released = reset(owner)
            if status in (0, 1) and released:
                raise ValueError("Classified reconciliation retained physical resources")
            return status, trace
        finally:
            free(owner)

def main():
    request = json.load(sys.stdin)
    artifact, digest = request["reader"]
    module = SimpleNamespace(library=artifact, artifact_sha256=digest)
    provider, provider_hash = request["provider"]
    directory = Path(request["directory"])
    db = Path(request["database"])
    loan = bytes.fromhex(request["pins"])
    status, trace = run_native(module, provider, provider_hash, directory, db, loan)
    json.dump([status, trace], sys.stdout)



if __name__ == "__main__":
    main()
