"""Disposable transport for the native M13 fence transaction owner.

HIA selects SQL, bindings, transitions, rollback boundaries and publication.
This test process forwards raw mechanical provider calls and records actual
effects. Its explicit fault controls operate only on its private test files.
"""
import ctypes
import importlib.util
import json
import os
from pathlib import Path
import signal
import struct
import subprocess
import sys


def run(message):
    directory, database = Path(message["directory"]), Path(message["database"])
    if (directory.name != "owned" or not directory.parent.name.startswith("m13-handoff-fence-")
            or directory.resolve(strict=True) != directory or directory.stat().st_mode & 0o077
            or database.parent != directory or not database.is_absolute()):
        raise ValueError("Owned disposable handoff-fence directory required")
    shared = Path(__file__).with_name("qualification_host.py")
    spec = importlib.util.spec_from_file_location("m13_fixture_images", shared)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    extent = 1 << 20
    ptr, u64 = ctypes.c_void_p, ctypes.c_uint64
    images = message["reader"], message["provider"]
    with module.sealed_library(*images[0]) as reader, module.sealed_library(*images[1]) as provider:
        step = module.bind(reader, "f0", u64, ptr, u64, ptr, u64, ptr, u64)
        fetch = module.bind(provider, "trnm_task_provider", u64, ptr, u64, ptr, u64, ptr, u64)
        make = module.bind(provider, "trnm_task_provider_new", ptr)
        reset = module.bind(provider, "trnm_task_provider_reset", u64, ptr)
        free = module.bind(provider, "trnm_task_provider_free", None, ptr)
        owner = make()
        if not owner:
            raise MemoryError("Actual provider allocation failed")
        state = ctypes.create_string_buffer(extent)
        work = ctypes.create_string_buffer(extent)
        response = ctypes.create_string_buffer(extent)
        reason = bytes.fromhex(message["reason"])
        if len(reason) != 32:
            raise ValueError("Exact private reason digest required")
        path = os.fsencode(database)
        allowed_paths = {path, *(os.fsencode(p) for p in database.parents)}
        allowed_paths |= {path + suffix for suffix in (b"-wal", b"-shm", b"-journal")}
        raw = reason + path
        transcript, path_calls, sqlite_opens = [], [], 0
        commits, updates, synchronized = 0, 0, 0
        fs_descriptors = {}
        actual_fsync_error = None
        actual_commit_error = None
        closed_wal_descriptor = None
        advanced = False
        blocked_writer = None
        result = None
        try:
            for _ in range(2048):
                argument = ctypes.create_string_buffer(raw)
                status = step(argument, len(raw), state, extent, work, extent)
                phase, operation, length, published = struct.unpack_from("<QQQQ", state)
                command = struct.unpack_from("<Q", state, 48)[0]
                stage = struct.unpack_from("<Q", state, 176)[0]
                if status != 198:
                    if status == 0 and phase == 30 and stage == 1 and published in (455, 831, 1007, 1106):
                        result = ctypes.string_at(ctypes.addressof(state) + 4096, published).hex()
                    elif status != 100 or published:
                        raise ValueError("Unexpected native publication or terminal status")
                    break
                if (published or operation not in (2, 3, 4, 5, 6, 7, 8, 9, 10, 15, 17, 18, 19)
                        or not 8 <= length <= 1544):
                    raise ValueError("Native request escaped its mechanical extent")
                request = ctypes.addressof(state) + 256
                if operation == 15:
                    follow, unused, span = struct.unpack_from("<QQQ", state, 256)
                    requested = ctypes.string_at(request + 24, span) if 0 < span <= 520 else b""
                    if follow or unused or length != 24 + span or requested not in allowed_paths:
                        raise ValueError("Native path observation escaped its disposable scope")
                    path_calls.append(requested.hex())
                if operation == 2:
                    flags, span = struct.unpack_from("<QQ", state, 256)
                    requested = ctypes.string_at(request + 16, span) if 0 < span <= 512 else b""
                    if flags != 16777218 or length != 16 + span or requested != path:
                        raise ValueError("Native SQLite open escaped its exact owned path")
                    sqlite_opens += 1
                if operation == 17:
                    flags, mode, span = struct.unpack_from("<QQQ", state, 256)
                    requested = ctypes.string_at(request + 24, span) if 0 < span <= 512 else b""
                    expected_path = path if phase == 31 else os.fsencode(database.parent) if phase == 34 else None
                    if flags != 524288 or mode or length != 24 + span or requested != expected_path:
                        raise ValueError("Native sync open escaped its exact owned path")
                if message.get("contend_before_update") and command == 6 and phase == 20:
                    if blocked_writer is not None:
                        raise ValueError("Duplicate contention seam")
                    peer = subprocess.run([message["original"], "fence-reason", str(database),
                                           message["peer_reason"]], capture_output=True, timeout=10)
                    blocked_writer = {"returncode": peer.returncode, "stdout": peer.stdout.hex(),
                                      "stderr": peer.stderr.decode(errors="replace")}
                fault_phase = 35 if message.get("fail_fsync") == "parent" else 32
                if message.get("fail_fsync") and operation == 19 and phase == fault_phase:
                    descriptor = struct.unpack_from("<Q", state, 256)[0]
                    opened_phase = 31 if phase == 32 else 34
                    if descriptor != fs_descriptors.get(opened_phase) or actual_fsync_error is not None:
                        raise ValueError("Expected the one actual retained sync descriptor")
                    # The real descriptor is invalidated. The provider itself
                    # performs fsync and returns the OS error; no reply is forged.
                    os.close(descriptor)
                committing = (phase, command, stage, operation) == (21, 7, 0, 7)
                if message.get("fail_commit") and committing:
                    if closed_wal_descriptor is not None:
                        raise ValueError("Duplicate real COMMIT failure seam")
                    wal = str(database) + "-wal"
                    descriptors = []
                    for candidate in Path("/proc/self/fd").iterdir():
                        try:
                            if os.readlink(candidate) == wal:
                                descriptors.append(int(candidate.name))
                        except FileNotFoundError:
                            pass
                    if len(descriptors) != 1:
                        raise ValueError("Expected one actual SQLite WAL descriptor")
                    closed_wal_descriptor = descriptors[0]
                    # SQLite owns this real descriptor. Invalidating it in the
                    # isolated fault process makes its real COMMIT write fail;
                    # the provider still forwards sqlite3_step's actual result.
                    os.close(closed_wal_descriptor)
                amount = fetch(owner, operation, request, length, response, extent)
                response_bytes = ctypes.string_at(response, amount) if amount <= extent else b""
                code = struct.unpack_from("<Q", response_bytes)[0] if len(response_bytes) >= 8 else None
                transcript.append([phase, command, stage, operation, amount, code])
                if operation == 17 and amount == 24 and code == 0:
                    fs_descriptors[phase] = struct.unpack_from("<Q", response_bytes, 8)[0]
                if operation == 19:
                    if amount != 24:
                        raise ValueError("Actual fsync did not return its scalar OS result")
                    if code == 0:
                        synchronized += 1
                    else:
                        actual_fsync_error = code
                updated = (phase, command, operation) == (26, 6, 10)
                if updated and amount == 24 and code == 0:
                    count = struct.unpack_from("<Q", response_bytes, 8)[0]
                    if count == 1:
                        updates += 1
                committed = (phase, command, stage, operation, code) == (21, 7, 0, 7, 101)
                if committing and message.get("fail_commit"):
                    actual_commit_error = code
                if committed:
                    commits += 1
                    if message.get("advance_after_commit"):
                        if advanced:
                            raise ValueError("Duplicate post-COMMIT interleave")
                        peer = subprocess.run([message["original"], "fence-reason", str(database),
                                               message["peer_reason"]], capture_output=True, timeout=10)
                        if peer.returncode or peer.stdout or peer.stderr:
                            raise ValueError("Original post-COMMIT peer did not complete")
                        advanced = True
                kill = message.get("kill_after")
                if ((kill == "update" and updated and updates == 1)
                        or (kill == "commit" and committed)
                        or (kill == "file-sync" and operation == 19 and phase == 32 and code == 0)
                        or (kill == "sync" and operation == 19 and synchronized == 2)):
                    os.kill(os.getpid(), signal.SIGKILL)
                raw = response_bytes
            else:
                raise ValueError("Native fence continuation exceeded its bounded fixture loop")
            released = reset(owner)
            return {"status": status, "result": result, "transcript": transcript,
                    "released": released, "path_calls": path_calls, "sqlite_opens": sqlite_opens,
                    "updates": updates, "commits": commits, "synchronized": synchronized,
                    "actual_fsync_error": actual_fsync_error, "advanced": advanced,
                    "actual_commit_error": actual_commit_error,
                    "closed_wal_descriptor": closed_wal_descriptor,
                    "blocked_writer": blocked_writer}
        finally:
            free(owner)


if __name__ == "__main__":
    print(json.dumps(run(json.load(sys.stdin)), sort_keys=True))
