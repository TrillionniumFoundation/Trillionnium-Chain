"""Complete-operation fixtures; no production decision is implemented here."""
import errno
import os
import struct
from hia.platform.worker_journal_append.fixtures import case, repeated
from hia.tests.test_worker_automatic_submission_replay import record, line, vectors
from .contract import request

MAX_BYTES = 64 << 20
WORKER, RESULT, PROPOSED, RETAINED = b"worker", b"ab" * 32, b"12" * 32, b"CD" * 32
SECONDS, NANOS = 1700000000, 123456789
MILLIS = SECONDS * 1000 + NANOS // 1000000


def domain(code):
    return (3 << 32) | code


def standard(error):
    return (1 << 32) | error


def rustix(error):
    return (2 << 32) | error


def specimen(name, history=None, *, task=7, worker=WORKER, result=RESULT, proposed=PROPOSED,
             expect=0, returned=None, clock_calls=None, **options):
    if returned is None and expect == 0:
        returned = proposed
    if clock_calls is None:
        clock_calls = 1 if expect == 0 and returned == proposed else 0
    return case(name, request(task, worker, result, proposed), history, expect=expect,
                returned_salt=(returned or b"").hex(), clock_calls=clock_calls,
                seconds=SECONDS, nanoseconds=NANOS, **options)


def ordinary(euid=None):
    euid = os.geteuid() if euid is None else euid
    rows = []
    # The independent, source-owned replay roster also runs through the entire
    # unchanged Rust filesystem function here, including all later parse rows.
    for row in vectors():
        raw = row["raw"]
        task, nw, nr, ns, nh = struct.unpack_from("<5Q", raw, 8)
        end = len(raw) - nh
        status = row["status"]
        expected = 0 if status == 0 else domain(status if status <= 3 else status + 1)
        rows.append(specimen("replay-" + row["label"], raw[end:], task=task,
            worker=raw[48:48 + nw], result=raw[48 + nw:48 + nw + nr],
            proposed=raw[48 + nw + nr:end], expect=expected, returned=row["salt"],
            clock_calls=int(status == 0 and row["salt"] is None)))
    rows += [specimen("fresh-missing"), specimen("bare-relative-new", path=b"journal", relative=True,
                expect=standard(errno.ENOENT), clock_calls=1),
             specimen("bare-relative-retained", line(record()), path=b"journal", relative=True,
                returned=RETAINED, clock_calls=0),
             specimen("explicit-dot-parent", path=b"./journal", relative=True),
             specimen("raw-unix-path", path=b"raw_\xff/log"),
             specimen("parent-components", path=b"tree/../journal"),
             specimen("dot-components", path=b"tree/./journal"),
             specimen("empty-path", path=b"", relative=True, expect=rustix(errno.ENOENT)),
             specimen("current-directory", path=b".", relative=True, expect=rustix(errno.EISDIR)),
             specimen("filename-nul", path=b"made/leaf\x00", expect=rustix(errno.EINVAL)),
             specimen("parent-nul", path=b"parent\x00/leaf", expect=standard(65538)),
             specimen("worker-before-parent-nul", worker=b"", path=b"parent\x00/leaf", expect=domain(1)),
             specimen("result-before-mkdir-error", result=b"", fault=1, expect=domain(2)),
             specimen("salt-before-directory", proposed=b"", kind="directory", expect=domain(3)),
             specimen("parent-is-file", path=b"blocked/log", kind="parent-file", expect=standard(errno.EEXIST)),
             specimen("owned-directory", kind="directory", expect=rustix(errno.EISDIR)),
             specimen("owned-fifo", kind="fifo", expect=domain(4)),
             specimen("owned-symlink", line(record()), kind="symlink", expect=rustix(errno.ELOOP)),
             specimen("owned-hardlink", line(record()), kind="hardlink", expect=domain(4)),
             specimen("group-readable", b"", mode=0o640, expect=domain(4)),
             specimen("other-readable", b"", mode=0o604, expect=domain(4)),
             specimen("owner-read-only", b"", mode=0o400,
                expect=domain(4) if euid == 0 else rustix(errno.EACCES)),
             specimen("owner-executable-allowed", b"", mode=0o700),
             specimen("readonly-parent", path=b"blocked/log", kind="readonly-parent",
                expect=0 if euid == 0 else rustix(errno.EACCES))]
    workers = [bytes([n]) for n in (0, 9, 10, 13, 31, 32, 34, 39, 65, 92, 127)]
    workers += ["工🙂e\u0301é".encode(), b"'" * 4096, b"a" * 4096,
                "界".encode() * 1365 + b"x", b" \0'\r\n\\"]
    for i, worker in enumerate(workers):
        rows.append(specimen("new-worker-" + str(i), task=(1 << 64) - 1 if i % 2 else 0,
                             worker=worker, result=b"EF" * 32, proposed=RETAINED))
    for label, seconds, nanos in (("epoch", 0, 0), ("sub-ms", 0, 999999),
                                  ("one-ms", 0, 1000000), ("negative", -2, 900000000),
                                  ("beyond-u64-ms", (1 << 63) - 1, 999999999)):
        row = specimen("clock-" + label, task=(1 << 64) - 1)
        row.update(seconds=seconds, nanoseconds=nanos)
        rows.append(row)
    for index, value in enumerate((b"\xff", b"\xc0\x80", b"\xe0\x80\x80", b"\xed\xa0\x80",
                                    b"\xf4\x90\x80\x80", b"\xe2(\xa1", b"\xf0\x90(\x80")):
        rows.append(specimen("utf8-complete-diagnostic-" + str(index), b"ab" + value + b"\n", expect=domain(7)))
    framed = request(7, WORKER, RESULT, PROPOSED)
    history = bytearray(framed); struct.pack_into("<Q", history, 40, 1)
    invalid = request(7, b"\xff", RESULT, PROPOSED)
    for label, raw in (("empty", b""), ("short", framed[:47]), ("tag", b"wrongtag" + framed[8:]),
                       ("trailing", framed + b"x"), ("history", bytes(history)), ("utf8", invalid)):
        row = specimen("private-frame-" + label, expect=(4 << 32) | 2)
        row["line"] = {"hex": raw.hex()}
        rows.append(row)
    require_names(rows)
    return rows


def faults():
    expected = {1: standard(errno.EACCES), 2: rustix(errno.EACCES), 3: rustix(errno.EINTR),
        4: standard(errno.EIO), 5: standard(errno.EIO), 6: standard(errno.EIO),
        7: standard(errno.EIO), 8: standard(errno.EIO), 9: standard(errno.ENOENT),
        10: standard(errno.EACCES), 11: standard(errno.EIO), 12: 0, 13: 0, 14: 0, 15: 0,
        16: standard(65536), 17: 0, 18: standard(errno.EFBIG), 19: standard(errno.EFBIG),
        20: rustix(errno.EINTR), 21: rustix(errno.EACCES)}
    encoded = len(line(record(salt=PROPOSED, timestamp=MILLIS))) - 1
    rows = [specimen("fault-" + str(mode), fault=mode, expect=value,
                    clock_calls=int(mode in (7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19)),
                    file_limit=encoded) for mode, value in expected.items()]
    rows += [specimen("held-fds-fault-" + str(mode), fault=mode, held=4, expect=expected[mode],
                      clock_calls=int(mode in (7, 8, 9, 10, 11, 13, 14, 15, 16)), file_limit=encoded)
             for mode in (2, 4, 7, 8, 9, 10, 11, 13, 14, 15, 16, 20)]
    for mode in (7, 8, 9, 10, 11, 13, 14, 16):
        fail = mode == 9
        rows.append(specimen("retained-fault-" + str(mode), line(record()), fault=mode,
            expect=standard(errno.ENOENT) if fail else 0, returned=None if fail else RETAINED,
            clock_calls=0, file_limit=encoded))
    rows.append(specimen("read-zero-keeps-initial-metadata", line(record(task=99)), fault=17, clock_calls=1))
    require_names(rows)
    return rows


def padded(size, *, first=b"", invalid=False):
    prefix = first + b'{"ts_unix_ms":0,"task_id":99,"worker":"","nonce":null,"commit_hash":"","result_hash":"","salt_hex":"","commit_cmd":"","reveal_cmd":"","padding":"'
    suffix = b'"}\n'
    if invalid:
        suffix = b'\xff"}\n'
    count = size - len(prefix) - len(suffix)
    if count < 0:
        raise AssertionError("Source-owned real capacity fixture is too short")
    return repeated(prefix, b"x", count, suffix)


def capacity():
    rows = []
    for size in (MAX_BYTES - 1, MAX_BYTES, MAX_BYTES + 1):
        accepted = size <= MAX_BYTES
        rows.append(specimen("retained-history-" + str(size), padded(size, first=line(record())),
            expect=0 if accepted else domain(5), returned=RETAINED if accepted else None, clock_calls=0))
    appended = len(line(record(salt=PROPOSED, timestamp=MILLIS)))
    for delta in (-1, 0, 1):
        rows.append(specimen("new-total-capacity-" + str(delta), padded(MAX_BYTES - appended + delta),
                             expect=0 if delta <= 0 else domain(5), clock_calls=1))
    rows += [specimen("full-utf8-before-identity", padded(MAX_BYTES,
                first=line({**record(), "worker": "wrong"}), invalid=True), expect=domain(7)),
             specimen("full-incomplete-history", repeated(b"", b"x", MAX_BYTES), expect=domain(6)),
             specimen("privacy-before-initial-capacity", padded(MAX_BYTES + 1), mode=0o640, expect=domain(4)),
             specimen("initial-capacity-before-read-error", padded(MAX_BYTES + 1), fault=6, expect=domain(5))]
    unrelated = b'[0,99,"",null,"","","","",""]\n'
    rows += [specimen("100001-records-retained", repeated(b"", unrelated, 100000,
                line(record(task=(1 << 64) - 1))), task=(1 << 64) - 1, returned=RETAINED, clock_calls=0),
             specimen("100001-records-new", repeated(b"", unrelated, 100001)),
             specimen("100001-records-late-bad", repeated(b"", unrelated, 100000,
                line(record()) + b'[0,99,"","wrong type","","","","",""]\n'), expect=domain(9))]
    require_names(rows)
    return rows


def require_names(rows):
    if len({row["name"] for row in rows}) != len(rows):
        raise AssertionError("Duplicate complete private automatic fixture")
