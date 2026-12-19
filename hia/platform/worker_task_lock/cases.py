"""Ordinary finite TaskExecutionLock filesystem and raw Path observations."""
import errno
import itertools

MAX = (1 << 64) - 1
FALLBACK = b"trnm-worker-agent-acks.jsonl"


def std(number):
    return (1 << 32) | number


def semantic(number):
    return (3 << 32) | number


def case(name, ack, prefix, *, task=7, setup="empty", expected=0, umask=0o022):
    # Prefixes are explicit test expectations, not a path implementation.
    sidecar = prefix + b".task-" + str(task).encode() + b".lock"
    return {"name": name, "ack_hex": ack.hex(), "sidecar_hex": sidecar.hex(),
            "task": task, "setup": setup, "expected": expected, "umask": umask}


CASES = (
    case("new", b"acks", b".acks"),
    case("nested", b"deep/more/acks", b"deep/more/.acks"),
    case("existing", b"acks", b".acks", setup="existing"),
    case("raw-parent", b"raw-\xff/acks", b"raw-\xff/.acks"),
    case("raw-leaf-fallback", b"folder/\xff", b"folder/." + FALLBACK),
    case("invalid-utf8-with-nul-fallback", b"folder/\xff\0", b"folder/." + FALLBACK),
    case("unicode", "中文/帳單".encode(), "中文/.帳單".encode()),
    case("empty", b"", b"./." + FALLBACK),
    case("dot", b".", b"." + FALLBACK),
    case("dotdot", b"..", b"." + FALLBACK),
    case("root", b"/", b"./." + FALLBACK),
    case("multiple-root", b"////", b"./." + FALLBACK),
    case("trailing-separator", b"folder/acks///", b"folder/.acks"),
    case("trailing-dot", b"folder/acks/./", b"folder/.acks"),
    case("repeated-separator", b"a//b///acks", b"a//b/.acks"),
    case("parent-dot", b"a/./b/acks", b"a/./b/.acks"),
    case("parent-dotdot", b"a/../acks", b"a/../.acks"),
    case("leading-dot", b"./acks", b"./.acks"),
    case("final-parent", b"folder/..", b"folder/." + FALLBACK),
    case("backslash", b"a\\b", b".a\\b"),
    case("nul-leaf", b"new/ack\0s", b"new/.ack\0s", expected=semantic(6)),
    case("nul-parent", b"new/\0bad/acks", b"new/\0bad/.acks", expected=semantic(6)),
    case("parent-file", b"blocked/acks", b"blocked/.acks", setup="parent-file", expected=std(errno.EEXIST)),
    case("parent-symlink-directory", b"link/acks", b"link/.acks", setup="parent-symlink-directory"),
    case("parent-symlink-file", b"link/acks", b"link/.acks", setup="parent-symlink-file", expected=std(errno.EEXIST)),
    case("parent-dangling", b"link/acks", b"link/.acks", setup="parent-dangling", expected=std(errno.EEXIST)),
    case("parent-loop", b"link/acks", b"link/.acks", setup="parent-loop", expected=std(errno.EEXIST)),
    case("leaf-directory", b"acks", b".acks", setup="leaf-directory", expected=std(errno.EISDIR)),
    case("leaf-symlink", b"acks", b".acks", setup="leaf-symlink", expected=std(errno.ELOOP)),
    case("leaf-hardlink", b"acks", b".acks", setup="leaf-hardlink", expected=semantic(2)),
    case("leaf-writable", b"acks", b".acks", setup="leaf-writable", expected=semantic(2)),
    case("ack-directory", b"acks", b".acks", setup="ack-directory"),
    case("ack-symlink", b"acks", b".acks", setup="ack-symlink"),
    case("overlong-leaf", b"a" * 300, b"." + b"a" * 300, expected=std(errno.ENAMETOOLONG)),
    case("umask-077", b"deep/acks", b"deep/.acks", umask=0o077),
    case("umask-002", b"deep/acks", b"deep/.acks", umask=0o002),
    case("zero-task", b"acks", b".acks", task=0),
    case("full-u64-task", b"acks", b".acks", task=MAX),
)


def path_corpus():
    # Compare the native value with the unchanged Rust function. This corpus
    # enumerates representations; it contains no substitute path algorithm.
    paths = {bytes.fromhex(row["ack_hex"]) for row in CASES}
    components = (b"", b".", b"..", b"a", b"b", b"\xff", b"\0")
    for count in (1, 2, 3):
        for items in itertools.product(components, repeat=count):
            paths.add(b"/".join(items))
            paths.add(b"//".join(items))
    utf8 = (b"\x7f", b"\xc2\x80", b"\xdf\xbf", b"\xe0\xa0\x80", b"\xed\x9f\xbf",
            b"\xee\x80\x80", b"\xf0\x90\x80\x80", b"\xf4\x8f\xbf\xbf",
            b"\x80", b"\xc0\x80", b"\xe0\x80\x80", b"\xed\xa0\x80",
            b"\xf4\x90\x80\x80", b"\xe2\x82", b"\xf8\x80\x80\x80\x80")
    for value in utf8:
        for path in (value, b"parent/" + value, value + b"/acks", value + b"/../acks"):
            paths.add(path)
    paths.update((b"a" * 4096, b"a/" * 8192 + b"acks", b"/./././", b"././", b"//./a"))
    tasks = (0, 1, 9, 10, 99, 100, (1 << 32) - 1, 1 << 32, (1 << 63) - 1, 1 << 63, MAX)
    return tuple((path, task) for path in sorted(paths) for task in tasks)
