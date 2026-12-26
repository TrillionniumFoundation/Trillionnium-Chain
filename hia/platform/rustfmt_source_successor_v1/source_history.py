"""Exact reversible Rust 1.95 formatting admission for retained native readers."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import stat

ROOT = Path(__file__).resolve().parents[3]
PREFIX = "hia/platform/rustfmt_source_successor_v1/"
CONTRACT = PREFIX + "source_history.json"
CONTRACT_SHA256 = "e85a5b46a7e8f829d3b2473fd2d259c0f1550861dc6bc8028af30e3697cd1296"
OWN_INPUTS = (CONTRACT, PREFIX + "source_history.py", PREFIX + "qualify.py",
              PREFIX + "CONTRACT.md", "hia/tests/test_rustfmt_current_source_history.py")


def need(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(root, name):
    root = Path(root).absolute()
    relative = Path(name)
    need(name and relative.as_posix() == name and not relative.is_absolute()
         and ".." not in relative.parts, "noncanonical format source path")
    path = root / name
    need(root.resolve() == root and path.resolve() == path,
         "linked format source path: " + name)
    before = path.stat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
         "nonordinary format source: " + name)
    raw = path.read_bytes()
    after = path.stat()
    frame = lambda row: (row.st_dev, row.st_ino, row.st_mode, row.st_nlink,
                         row.st_size, row.st_mtime_ns, row.st_ctime_ns)
    need(frame(before) == frame(after), "format source changed during read: " + name)
    return raw, {**identity(raw), "mode": stat.S_IMODE(after.st_mode)}


def contract(root=ROOT):
    raw = read(root, CONTRACT)[0]
    need(identity(raw)["sha256"] == CONTRACT_SHA256,
         "exact Rust formatting successor contract differs")
    value = json.loads(raw)
    need(value["schema"] == "trnm.rust195-format-source-successor.v1"
         and len(value["formats"]) == 6
         and value["projected_sources"] == [
             "trillionnium/crates/trnm-bench/src/main.rs",
             "trillionnium/crates/trnm-mempool/src/lib.rs"]
         and value["original_reader_assertions_changed"] is False,
         "exact format successor scope differs")
    return value


def inverse(name, raw, value):
    need(name in value["formats"], "unreviewed format successor path")
    row = value["formats"][name]
    need(identity(raw) == {key: row["after"][key] for key in ("bytes", "sha256")},
         "exact formatted source differs: " + name)
    restored = raw
    for region in reversed(row["regions"]):
        current, previous = region["after"].encode(), region["before"].encode()
        need(current and previous and restored.count(current) == 1,
             "exact format region is missing or ambiguous: " + name)
        restored = restored.replace(current, previous, 1)
    need(identity(restored) == {key: row["before"][key] for key in ("bytes", "sha256")},
         "complete retained source was not restored: " + name)
    forward = restored
    for region in row["regions"]:
        current, previous = region["after"].encode(), region["before"].encode()
        need(forward.count(previous) == 1, "retained format region is ambiguous: " + name)
        forward = forward.replace(previous, current, 1)
    need(forward == raw, "format successor does not roundtrip exactly: " + name)
    return restored


def capture(root=ROOT):
    value = contract(root)
    names = set(value["preserved_inputs"]) | set(value["formats"]) | set(OWN_INPUTS)
    sources = {name: read(root, name) for name in sorted(names)}
    for name, expected in value["preserved_inputs"].items():
        need(sources[name][1] == expected,
             "retained reader, fixture or HIA source changed: " + name)
    restored = {}
    for name, row in value["formats"].items():
        need(sources[name][1] == row["after"], "format source mode or bytes differ: " + name)
        previous = inverse(name, sources[name][0], value)
        if name in value["projected_sources"]:
            restored[name] = previous
    return value, sources, restored
