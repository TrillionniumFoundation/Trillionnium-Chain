"""Deterministic ordinary append fixtures; all files belong to the test root."""
import hashlib
import os
from pathlib import Path
import stat
from hia.platform.worker_journal_append import contract

def literal(raw):
    return {"hex": bytes(raw).hex()}

def repeated(prefix, unit, count, suffix=b""):
    return {"prefix": bytes(prefix).hex(), "unit": bytes(unit).hex(),
            "repeat": count, "suffix": bytes(suffix).hex()}

def materialize(value):
    if "hex" in value:
        return bytes.fromhex(value["hex"])
    return (bytes.fromhex(value["prefix"]) + bytes.fromhex(value["unit"]) * value["repeat"]
            + bytes.fromhex(value["suffix"]))

def case(name, line=b"null", history=None, path=b"nested/log", kind=None, **options):
    return {"name": name, "line": line if isinstance(line, dict) else literal(line),
            "history": None if history is None else (history if isinstance(history, dict) else literal(history)),
            "path": path.hex(), "kind": kind or ("missing" if history is None else "file"), **options}

def cases():
    cap = contract.MAX_BYTES
    large = repeated(b'"', b"a", cap, b'"')
    rows = [
        case("fresh-object", b'{"a":1}'),
        case("existing-array", b"[true,null,0]", b"false\n"),
        case("empty-record-history", b"0", b""),
        case("bare-filename", b"true", path=b"journal", relative=True),
        case("raw-unix-path", b"null", path=b"raw_\xff/log"),
        case("parent-components", b"null", path=b"tree/../journal"),
        case("trailing-components", b"null", path=b"tree/./journal"),
        case("empty-path", b"null", path=b"", relative=True),
        case("trailing-slash", b"null", path=b"nested/log/"),
        case("path-nul", b"null", path=b"leaf\x00"),
        case("parent-nul", b"null", path=b"parent\x00/leaf"),
        case("path-nul-after-line-error", b"invalid\n", path=b"parent\x00/leaf"),
        case("empty-line", b""),
        case("crlf-before-json", b"invalid\n"),
        case("cr-before-json", b'"\r"'),
        case("json-before-mkdir", b"nullx"),
        case("duplicate-value-overflow-new", b'{"x":1e999,"x":0}'),
        case("surrogate-new", b'"\\ud800"'),
        case("nested-127-new", b"["*127+b"0"+b"]"*127),
        case("nested-128-new", b"["*128+b"0"+b"]"*128),
        case("unicode-leading-new", "\u00a0null".encode()),
        case("unicode-blank-history", b"false", "\u00a0\u3000\r\n\t\r\nnull\r\n".encode()),
        case("crlf-history", b"0", b"null\r\ntrue\r\n"),
        case("crlf-string-eof", b"0", b'"open\r\n'),
        case("crcrlf-string-control", b"0", b'"open\r\r\n'),
        case("unicode-leading-history", b"null", "\u00a0null\n".encode()),
        case("incomplete-history", b"0", b"null"),
        case("incomplete-before-utf8", b"0", b"\xff"),
        case("utf8-history", b"0", b"\xff\n"),
        case("utf8-split-scalar", b"0", b'"\xe0\x80\x80"\n'),
        case("invalid-history-value", b"0", b"null\nx\n"),
        case("duplicate-value-overflow-history", b"0", b'{"x":1e999,"x":0}\n'),
        case("surrogate-history", b"0", b'"\\ud800"\n'),
        case("nested-127-history", b"0", b"["*127+b"0"+b"]"*127+b"\n"),
        case("nested-128-history", b"0", b"["*128+b"0"+b"]"*128+b"\n"),
        case("new-json-before-history", b"1e999", b"x"),
        case("record-99999", b"0", repeated(b"", b"0\n", 99999)),
        case("record-100000", b"0", repeated(b"", b"0\n", 100000), expect_status=(3<<32)|10),
        case("history-json-before-append-count", b"0", repeated(b"x\n", b"0\n", 99999),
             expect_status=(9<<32)|9),
        case("reader-count-before-history-json", b"0", repeated(b"x\n", b"0\n", 100000),
             expect_status=(3<<32)|10),
        case("metadata-byte-cap", b"0", repeated(b"", b" ", cap, b"\n"),
             expect_status=(3<<32)|8),
        case("full-valid-history-byte-cap", b"0", repeated(b'"', b"a", cap-3, b'"\n'),
             expect_status=(3<<32)|8),
        case("full-invalid-history-before-byte-cap", b"0", repeated(b"", b" ", cap-2, b"x\n"),
             expect_status=(9<<32)|9),
        case("full-blank-history-byte-cap", b"0", repeated(b"", b" ", cap-1, b"\n"),
             expect_status=(3<<32)|8),
        case("oversized-valid-creates-file", large, expect_status=(3<<32)|8, expect_empty_created=True),
        case("oversized-valid-history-error", large, b"x\n", expect_status=(9<<32)|9),
        case("oversized-valid-record-limit", large, repeated(b"", b"0\n", 100000),
             expect_status=(3<<32)|10),
        case("oversized-line-break-before-mkdir", repeated(b"x", b" ", cap, b"\n"),
             expect_status=(3<<32)|11, expect_no_parent=True),
        case("owned-directory", b"null", kind="directory"),
        case("owned-fifo", b"null", kind="fifo"),
        case("owned-symlink", b"null", b"null\n", kind="symlink"),
        case("owned-hardlink", b"null", b"null\n", kind="hardlink"),
        case("group-writable", b"null", b"null\n", mode=0o620),
        case("read-only-file", b"null", b"null\n", mode=0o400),
        case("readonly-parent", b"null", path=b"blocked/log", kind="readonly-parent"),
        case("line-before-readonly-parent", b"x\n", path=b"blocked/log", kind="readonly-parent"),
        case("parent-is-file", b"null", path=b"blocked/log", kind="parent-file"),
        case("lock-deadline", b"null", b"null\n", hold_lock=True, expect_status=(3<<32)|5),
        case("line-before-lock", b"x\n", b"null\n", hold_lock=True, expect_status=(3<<32)|11),
        case("lock-release-within-deadline", b"null", b"null\n", release_after=0.1, expect_status=0),
    ]
    if len({row["name"] for row in rows}) != len(rows):
        raise AssertionError("Duplicate source-owned append case name")
    return rows

def prepare(directory, specification):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    raw_root = os.fsencode(directory)
    suffix = bytes.fromhex(specification["path"])
    requested = suffix if specification.get("relative") else raw_root+b"/"+suffix
    physical = os.path.join(raw_root, suffix)
    kind = specification["kind"]
    history = materialize(specification["history"]) if specification["history"] is not None else b"null\n"
    if kind in {"file", "directory", "fifo", "symlink", "hardlink"}:
        os.makedirs(os.path.dirname(physical), exist_ok=True)
    if kind == "file":
        with open(physical, "wb") as stream:
            stream.write(history)
        os.chmod(physical, specification.get("mode", 0o600))
    elif kind == "directory":
        os.makedirs(physical, exist_ok=True)
    elif kind == "fifo":
        os.mkfifo(physical, 0o600)
    elif kind in {"symlink", "hardlink"}:
        target = os.path.join(raw_root, b"owned-target")
        with open(target, "wb") as stream:
            stream.write(history)
        os.chmod(target, 0o600)
        if kind == "symlink":
            os.symlink(os.path.relpath(target, os.path.dirname(physical)), physical)
        else:
            os.link(target, physical)
    elif kind == "readonly-parent":
        os.makedirs(os.path.dirname(physical), exist_ok=True)
        os.chmod(os.path.dirname(physical), 0o500)
    elif kind == "parent-file":
        with open(os.path.dirname(physical), "wb") as stream:
            stream.write(b"owned-parent-file")
        os.chmod(os.path.dirname(physical), 0o600)
    elif kind != "missing":
        raise AssertionError("Unknown ordinary fixture kind: "+kind)
    return requested, physical

def snapshot(directory):
    root = Path(directory)
    rows = {}
    for path in sorted(root.rglob("*"), key=lambda item: os.fsencode(item)):
        metadata = path.lstat()
        mode = metadata.st_mode
        record = {"mode": stat.S_IMODE(mode), "links": metadata.st_nlink,
                  "uid": metadata.st_uid, "gid": metadata.st_gid}
        if stat.S_ISREG(mode):
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for block in iter(lambda: stream.read(1 << 20), b""):
                    digest.update(block)
            record.update(type="file", bytes=metadata.st_size, sha256=digest.hexdigest())
        elif stat.S_ISDIR(mode):
            record["type"] = "directory"
        elif stat.S_ISLNK(mode):
            record.update(type="symlink", target=os.fsencode(os.readlink(path)).hex())
        elif stat.S_ISFIFO(mode):
            record["type"] = "fifo"
        else:
            raise AssertionError("Unexpected fixture object")
        rows[os.fsencode(path.relative_to(root)).hex()] = record
    return rows
