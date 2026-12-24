"""Source-owned ordinary private append cases, including the actual 64MiB domain."""
import errno
import os
from hia.platform.worker_journal_append.fixtures import case, repeated
from .contract import MAX_BYTES


def domain(code):
    return (3 << 32) | code


def standard(error):
    return (1 << 32) | error


def rustix(error):
    return (2 << 32) | error


def ordinary(euid=None):
    euid = os.geteuid() if euid is None else euid
    read_only = domain(2) if euid == 0 else rustix(errno.EACCES)
    blocked_parent = 0 if euid == 0 else rustix(errno.EACCES)
    rows = [
        case("empty-line", b"", expect=0),
        case("non-json-line", b"not JSON and deliberately valid", expect=0),
        case("nul-in-new-line", b"a\x00b", expect=0),
        case("unicode-separators", "中文\u0085\u2028\u2029\U0010ffff".encode(), expect=0),
        case("escaped-line-breaks", b"literal\\r\\n", expect=0),
        case("literal-cr", b"a\rb", expect=domain(1)),
        case("literal-lf", b"a\nb", expect=domain(1)),
        case("literal-crlf", b"\r\n", expect=domain(1)),
        case("invalid-utf8-new-line", b"\xed\xa0\x80", expect=(4 << 32) | 2),
        case("opaque-invalid-history", b"anything", b"\xff\x00\r\n", expect=0),
        case("opaque-non-json-history", b"", b"unclosed {\nnot json\n", expect=0),
        case("existing-empty-history", b"x", b"", expect=0),
        case("incomplete-tail", b"x", b"old", expect=domain(5)),
        case("cr-only-tail", b"x", b"old\r", expect=domain(5)),
        case("100001-non-json-records", b"new", repeated(b"", b"x\n", 100001), expect=0),
        case("100001-empty-records", b"new", repeated(b"", b"\n", 100001), expect=0),
        case("bare-relative-filename", b"written before parent error", path=b"journal", relative=True,
             expect=standard(errno.ENOENT)),
        case("explicit-dot-parent", b"x", path=b"./journal", relative=True, expect=0),
        case("raw-unix-path", b"x", path=b"raw_\xff/log", expect=0),
        case("parent-components", b"x", path=b"tree/../journal", expect=0),
        case("dot-components", b"x", path=b"tree/./journal", expect=0),
        case("empty-path", b"x", path=b"", relative=True, expect=rustix(errno.ENOENT)),
        case("current-directory-path", b"x", path=b".", relative=True, expect=rustix(errno.EISDIR)),
        case("filename-nul", b"x", path=b"made/leaf\x00", expect=rustix(errno.EINVAL)),
        case("parent-nul", b"x", path=b"parent\x00/leaf", expect=standard(65538)),
        case("cr-before-parent-nul", b"\r", path=b"parent\x00/leaf", expect=domain(1)),
        case("parent-is-file", b"x", path=b"blocked/log", kind="parent-file", expect=standard(errno.EEXIST)),
        case("owned-directory", b"x", kind="directory", expect=rustix(errno.EISDIR)),
        case("owned-fifo", b"x", kind="fifo", expect=domain(2)),
        case("owned-symlink", b"x", b"old\n", kind="symlink", expect=rustix(errno.ELOOP)),
        case("owned-hardlink", b"x", b"old\n", kind="hardlink", expect=domain(2)),
        case("group-readable", b"x", b"old\n", mode=0o640, expect=domain(2)),
        case("other-readable", b"x", b"old\n", mode=0o604, expect=domain(2)),
        case("owner-read-only", b"x", b"old\n", mode=0o400, expect=read_only),
        case("owner-executable-allowed", b"x", b"old\n", mode=0o700, expect=0),
        case("readonly-parent", b"x", path=b"blocked/log", kind="readonly-parent", expect=blocked_parent),
        case("cr-before-readonly-parent", b"\r", path=b"blocked/log", kind="readonly-parent", expect=domain(1)),
    ]
    return rows


def faults():
    expected = {1: standard(errno.EACCES), 2: rustix(errno.EACCES), 3: rustix(errno.EINTR),
        4: standard(errno.EIO), 5: standard(errno.EIO), 6: standard(errno.EIO),
        7: standard(errno.EIO), 8: standard(errno.EIO), 9: standard(errno.ENOENT),
        10: standard(errno.EACCES), 11: standard(errno.EIO), 12: 0, 13: 0, 14: 0, 15: 0,
        16: standard(65536), 17: standard(65537), 18: standard(errno.EFBIG), 19: standard(errno.EFBIG),
        20: rustix(errno.EINTR), 21: rustix(errno.EACCES)}
    rows = [case("fault-" + str(mode), b"ordinary", b"old\n" if mode in (5, 6, 17) else None,
                 fault=mode, expect=value) for mode, value in expected.items()]
    rows.extend(case("held-fds-fault-" + str(mode), b"ordinary", fault=mode, held=4, expect=expected[mode])
                for mode in (2, 4, 7, 8, 9, 10, 11, 13, 14, 15, 16, 20))
    rows.extend((case("empty-line-write-zero", b"", fault=16, expect=standard(65536)),
                 case("empty-history-seek-error", b"ordinary", fault=5, expect=standard(errno.EIO)),
                 case("cr-before-mkdir-error", b"\r", fault=1, expect=domain(1))))
    return rows


def capacity():
    cap = MAX_BYTES
    rows = [case("new-line-" + str(size), repeated(b"", b"x", size),
                 expect=0 if size == cap - 1 else domain(4)) for size in (cap - 1, cap, cap + 1)]
    rows += [case("old-history-" + str(size), b"", repeated(b"", b"\x00", size - 1, b"\n"),
                  expect=0 if size == cap - 1 else domain(4)) for size in (cap - 1, cap, cap + 1)]
    rows += [case("capacity-before-tail-and-read", b"", repeated(b"", b"x", cap),
                  fault=6, expect=domain(4)),
             case("privacy-before-capacity", b"", repeated(b"", b"x", cap - 1, b"\n"),
                  mode=0o640, expect=domain(2)),
             case("crlf-before-create-at-full-size", repeated(b"", b"x", cap, b"\n"), expect=domain(1))]
    return rows
