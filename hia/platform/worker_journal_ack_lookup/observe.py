"""Disposable native-only caller; standard-library orchestration, no HIA compiler."""
from pathlib import Path
import ctypes
import fcntl
import hashlib
import json
import os
import struct
import sys


def run(request):
    artifact = Path(request["library"])
    if hashlib.sha256(artifact.read_bytes()).hexdigest() != request["sha256"]:
        raise AssertionError("Native library identity changed")
    library = ctypes.CDLL(str(artifact))
    ptr = ctypes.c_void_p
    u64 = ctypes.c_uint64
    load = library.trnm_worker_journal_ack_lookup_load_v1
    load.argtypes = [ptr, u64, ctypes.POINTER(ptr), ptr]
    load.restype = u64
    view = library.trnm_worker_journal_ack_lookup_view_v1
    view.argtypes = [ptr, ctypes.POINTER(ptr), ctypes.POINTER(u64)]
    view.restype = u64
    contains = library.trnm_worker_journal_ack_lookup_contains_v1
    contains.argtypes = [ptr, u64, ctypes.POINTER(u64)]
    contains.restype = u64
    release = library.trnm_worker_journal_ack_lookup_release_v1
    release.argtypes = [ptr]
    release.restype = u64
    direct = library.trnm_worker_journal_ack_lookup_is_task_acked_v1
    direct.argtypes = [ptr, u64, u64, ctypes.POINTER(u64), ptr]
    direct.restype = u64
    raw_path = bytes.fromhex(request["path_hex"])
    path = ctypes.create_string_buffer(raw_path, max(1, len(raw_path)))
    sentinel = 0xA7A7A7A7A7A7A7A7
    owner = ptr(sentinel)
    error = ctypes.create_string_buffer(b"\xa7" * 320, 320)
    status = load(path, len(raw_path), ctypes.byref(owner), error)
    answer = {"status": status, "error_hex": error.raw.hex(), "owner_published": status == 0}
    if status:
        if owner.value != sentinel:
            raise AssertionError("Refused complete Ack load published an owner")
        answer["owner_unchanged"] = True
    else:
        body = ptr()
        length = u64()
        if view(owner, ctypes.byref(body), ctypes.byref(length)):
            raise AssertionError("Owned Ack set view failed")
        raw = ctypes.string_at(body, length.value)
        header = struct.unpack("<8Q", ctypes.string_at(owner, 64))
        if len(raw) < 16 or raw[:8] != b"WJACKS01":
            raise AssertionError("Owned accepted-set encoding differs")
        count = struct.unpack_from("<Q", raw, 8)[0]
        if len(raw) != 16 + 8 * count or header[2] != len(raw):
            raise AssertionError("Owned accepted-set extent differs")
        values = list(struct.unpack_from("<" + "Q" * count, raw, 16))
        mappings = []
        for row in Path("/proc/self/maps").read_text().splitlines():
            span, perms, *_ = row.split()
            lo, hi = (int(x, 16) for x in span.split("-"))
            if lo <= owner.value < hi:
                mappings.append(perms)
        if mappings != ["r--p"]:
            raise AssertionError("Published Ack set is not independently read-only")
        # The original file lock and descriptor are no longer retained.
        if os.path.isfile(raw_path):
            with open(raw_path, "rb") as stream:
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        if request.get("replace_after_load"):
            Path(os.fsdecode(raw_path)).write_bytes(b"")
        if request.get("unlink_after_load"):
            os.unlink(raw_path)
        members = []
        for query in request["queries"]:
            observed = u64(sentinel)
            if contains(owner, query, ctypes.byref(observed)) or observed.value not in (0, 1):
                raise AssertionError("Actual HIA owned membership call failed")
            members.append(bool(observed.value))
        if ctypes.string_at(body, length.value) != raw:
            raise AssertionError("Owned set changed after read-only queries or source changes")
        if release(owner):
            raise AssertionError("Public owner release failed")
        answer.update({"values": values, "members": members, "owner_header": list(header),
                       "read_only_mapping": True, "file_lock_released": True,
                       "set_sha256": hashlib.sha256(raw).hexdigest(), "released": True})
    if not request.get("replace_after_load") and not request.get("unlink_after_load"):
        result = u64(sentinel)
        direct_error = ctypes.create_string_buffer(b"\xa7" * 320, 320)
        direct_status = direct(path, len(raw_path), request["queries"][0], ctypes.byref(result), direct_error)
        if direct_status != status or direct_error.raw != error.raw:
            raise AssertionError("Whole file-to-membership read/error result differs")
        if status:
            if result.value != sentinel:
                raise AssertionError("Failed complete membership published a Boolean")
        elif result.value != int(answer["members"][0]):
            raise AssertionError("Whole file-to-membership result differs from loaded set")
        answer["direct_status"] = direct_status
        answer["direct_result_unchanged"] = bool(status)
        answer["direct_member"] = None if status else bool(result.value)
    if path.raw[:len(raw_path)] != raw_path:
        raise AssertionError("Native read changed caller path bytes")
    if hashlib.sha256(artifact.read_bytes()).hexdigest() != request["sha256"]:
        raise AssertionError("Native artifact changed during calls")
    if any(name.startswith(("hia", "hepta")) for name in sys.modules):
        raise AssertionError("Compiler loaded into native-only observation process")
    return answer


if __name__ == "__main__":
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (1536 << 20, 1536 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
    print(json.dumps(run(json.load(sys.stdin)), sort_keys=True))
