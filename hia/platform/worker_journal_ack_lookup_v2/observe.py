"""Disposable native-only observer of genuine complete set and failure owners."""
from pathlib import Path
import ctypes
import fcntl
import hashlib
import json
import os
import struct
import sys

ERROR = int.from_bytes(b"WJTRER2\0", "little")
CONTEXT = int.from_bytes(b"WJALD02\0", "little")
SET = int.from_bytes(b"TWJALK2\0", "little")
RAW = int.from_bytes(b"WJRAW003", "little")
SENTINEL = 0xA7A7A7A7A7A7A7A7


def require(value, message):
    if not value:
        raise AssertionError(message)


def read_only(address, size):
    rows = []
    for row in Path("/proc/self/maps").read_text().splitlines():
        span, perms, *_ = row.split()
        lo, hi = (int(x, 16) for x in span.split("-"))
        if lo <= address and address + size <= hi:
            rows.append(perms)
    require(rows == ["r--p"], "Published owner is not fully covered by read-only memory")


def run(request):
    artifact = Path(request["library"])
    artifact_before = artifact.read_bytes()
    require(hashlib.sha256(artifact_before).hexdigest() == request["sha256"], "Native artifact changed")
    source = Path(request["source_raw_path"]).read_bytes()
    require(hashlib.sha256(source).hexdigest() == request["source_raw_sha256"], "Original fixture bytes changed")
    library = ctypes.CDLL(str(artifact))
    ptr, u64 = ctypes.c_void_p, ctypes.c_uint64
    def bind(name, arguments):
        function = getattr(library, "trnm_worker_journal_ack_lookup_" + name + "_v2")
        function.argtypes, function.restype = arguments, u64
        return function
    load = bind("load", [ptr, u64, ctypes.POINTER(ptr), ptr, ctypes.POINTER(ptr)])
    view = bind("view", [ptr, ctypes.POINTER(ptr), ctypes.POINTER(u64)])
    contains = bind("contains", [ptr, u64, ctypes.POINTER(u64)])
    release = bind("release", [ptr])
    direct = bind("is_task_acked", [ptr, u64, u64, ctypes.POINTER(u64), ptr, ctypes.POINTER(ptr)])
    failed_view = bind("diagnostic_view", [ptr, ctypes.POINTER(ptr), ctypes.POINTER(u64)])
    failed_context = bind("diagnostic_context", [ptr, ptr])
    failed_release = bind("diagnostic_release", [ptr])
    raw_path = bytes.fromhex(request["path_hex"])
    path = ctypes.create_string_buffer(raw_path, max(1, len(raw_path)))
    loans = []
    public_calls = 0

    def diagnostic(status, token, error):
        nonlocal public_calls
        words = struct.unpack("<40Q", error)
        require(words[:2] == (ERROR, 1), "Actual error diagnostic identity differs")
        owned = status == 6 << 32 or status >> 32 == 9
        require(bool(token.value) == owned, "Failure ownership does not match the exact original error")
        if not owned:
            return None
        body, length, context = ptr(), u64(), (u64 * 16)()
        require(not failed_view(token, ctypes.byref(body), ctypes.byref(length)), "Genuine failure view failed")
        require(not failed_context(token, context), "Genuine failure context failed")
        public_calls += 2
        w = list(context)
        kind = 1 if status == 6 << 32 else 2
        require(w[0] == CONTEXT and w[1] == kind and w[2] == len(source)
                and w[3] <= len(source) and w[4] == length.value <= len(source) - w[3]
                and w[5] >= 1 and w[6] == len(source) and w[7] == 67117056 and w[8] == status,
                "Failure context does not belong to the actual raw read")
        require(body.value == token.value + 4096 + w[3], "Failure view is not borrowed from its own raw owner")
        header = struct.unpack("<16Q", ctypes.string_at(token, 128))
        require(header[0] == RAW and header[1] == w[7] and header[3] == w[2]
                and header[5] == w[5] and header[7] == w[6], "Original raw owner metadata changed")
        actual = ctypes.string_at(body, length.value)
        require(ctypes.string_at(token.value + 4096, len(source)) == source
                and actual == source[w[3]:w[3] + w[4]], "Failure owner lost the same-read original bytes")
        read_only(token.value, w[7])
        if kind == 1:
            require(words[2] == 1 and words[3:6] == (0, 0, 0) and not any(words[8:])
                    and w[3] == 0 and w[4] == len(source) and not any(w[9:14])
                    and w[14:] == list(words[6:8]), "UTF-8 ownership diagnostic fields differ")
        else:
            require(words[2] == 2 and w[3:5] == list(words[4:6])
                    and w[9:14] == [words[3], *words[10:14]] and w[14:] == [0, 0]
                    and words[8] == int.from_bytes(b"WJACKR01", "little") and words[9] == 256
                    and words[13] == status & 0xffffffff, "Typed JSON ownership diagnostic fields differ")
            require((w[3] == 0 or source[w[3] - 1:w[3]] == b"\n")
                    and source[w[3] + w[4]:].startswith((b"\n", b"\r\n")),
                    "JSON loan is not the complete original untrimmed str::lines row")
            actual.decode("utf-8")
        # This checks File cleanup; it never supplies later bytes to the error.
        with open(raw_path, "rb") as stream:
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        row = {"context": w, "view_hex": actual.hex(), "raw_sha256": hashlib.sha256(source).hexdigest(),
               "view_sha256": hashlib.sha256(actual).hexdigest(), "read_only_mapping": True,
               "file_lock_released": True}
        loans.append((token, body.value, length.value, actual, row))
        return row

    owner, failure = ptr(SENTINEL), ptr()
    error = ctypes.create_string_buffer(b"\xa7" * 320, 320)
    status = load(path, len(raw_path), ctypes.byref(owner), error, ctypes.byref(failure))
    public_calls += 1
    answer = {"status": status, "error_hex": error.raw.hex(), "owner_published": status == 0}
    answer["diagnostic"] = diagnostic(status, failure, error.raw)
    if status:
        require(owner.value == SENTINEL, "Refused complete Ack load published a set")
        answer["owner_unchanged"] = True
    else:
        require(struct.unpack("<40Q", error.raw) == (ERROR, 1, *((0,) * 38)), "Success left a nonzero failure diagnostic")
        body, length = ptr(), u64()
        require(not view(owner, ctypes.byref(body), ctypes.byref(length)), "Owned set view failed")
        public_calls += 1
        header = struct.unpack("<8Q", ctypes.string_at(owner, 64))
        raw = ctypes.string_at(body, length.value)
        require(header[0] == SET and header[7] == 0 and body.value == owner.value + 64
                and len(raw) >= 16 and raw[:8] == b"WJACKS01", "Actual successful set header differs")
        count, = struct.unpack_from("<Q", raw, 8)
        require(len(raw) == 16 + 8 * count == header[2] and count == header[5]
                and count <= header[4] <= header[3] <= 100000
                and header[1] == (80 + 8 * header[3] + 4095) // 4096 * 4096
                and header[6] <= 64 << 20, "Owned set allocation/extent differs")
        values = list(struct.unpack_from("<" + "Q" * count, raw, 16))
        require(values == sorted(set(values)), "Actual HIA set is not unique unsigned ascending")
        read_only(owner.value, header[1])
        if os.path.isfile(raw_path):
            with open(raw_path, "rb") as stream:
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        if request.get("replace_after_load"):
            Path(os.fsdecode(raw_path)).write_bytes(b"")
        if request.get("unlink_after_load"):
            os.unlink(raw_path)
        members = []
        for query in request["queries"]:
            present = u64(SENTINEL)
            require(not contains(owner, query, ctypes.byref(present)) and present.value in (0, 1),
                    "Actual HIA set membership failed")
            public_calls += 1
            members.append(bool(present.value))
        require(ctypes.string_at(body, length.value) == raw, "Set changed after source changes or membership")
        require(not release(owner), "Public set release failed")
        public_calls += 1
        answer.update(values=values, members=members, owner_header=list(header), read_only_mapping=True,
                      file_lock_released=True, set_sha256=hashlib.sha256(raw).hexdigest(), released=True)
    direct_rows = []
    if not request.get("replace_after_load") and not request.get("unlink_after_load"):
        for query in request["queries"]:
            result, token = u64(SENTINEL), ptr()
            direct_error = ctypes.create_string_buffer(b"\xa7" * 320, 320)
            observed = direct(path, len(raw_path), query, ctypes.byref(result), direct_error, ctypes.byref(token))
            public_calls += 1
            require(observed == status and direct_error.raw == error.raw, "Complete fresh membership differs from loaded result")
            require(result.value == SENTINEL if status else result.value in (0, 1),
                    "Failed membership published a Boolean")
            row = {"status": observed, "error_hex": direct_error.raw.hex(),
                   "result_unchanged": bool(status), "present": None if status else bool(result.value),
                   "diagnostic": diagnostic(observed, token, direct_error.raw)}
            direct_rows.append(row)
    answer["direct"] = direct_rows
    answer["direct_result_unchanged"] = all(row["result_unchanged"] for row in direct_rows) if status else False
    if loans and request.get("mutate_failure_path"):
        if request["mutate_failure_path"] == "replace":
            replacement = Path(os.fsdecode(raw_path) + ".new")
            replacement.write_bytes(b"replacement is not a diagnostic\n")
            os.replace(replacement, raw_path)
        elif request["mutate_failure_path"] == "unlink":
            os.unlink(raw_path)
        else:
            raise AssertionError("Unknown ordinary failure-lifetime fixture")
    require(len({token.value for token, *_ in loans}) == len(loans), "Independent failed reads shared one owner")
    # Release in reverse order; never mutate or dereference a released owner.
    for token, address, count, actual, row in reversed(loans):
        require(ctypes.string_at(address, count) == actual, "Live failure loan changed after other reads or path replacement")
        require(not failed_release(token), "Checked failure release failed")
        public_calls += 1
        row.update(released=True, independent_owner=True, stable_after_path_change=bool(request.get("mutate_failure_path")))
    require(path.raw[:len(raw_path)] == raw_path and artifact.read_bytes() == artifact_before, "Caller input/artifact changed")
    require(not any(name.startswith(("hia", "hepta")) for name in sys.modules), "Compiler entered native-only observation")
    answer["public_calls"] = public_calls
    answer["same_read_failure_owners"] = len(loans)
    return answer


if __name__ == "__main__":
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (1536 << 20, 1536 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
    print(json.dumps(run(json.load(sys.stdin)), sort_keys=True))
