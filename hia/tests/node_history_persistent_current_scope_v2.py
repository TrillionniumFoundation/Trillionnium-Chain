"""Finite current-source binding for the complete persistent WAL comparison.

The historical test is immutable. Only the reference provider, versioned test
identity and explicit source admission differ in its current successor.
"""
from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import tomllib

from hia.tests.node_history_binding_current_scope_v2 import (
    AUTHORITY, CURRENT_LOCK, CURRENT_SERDE, ROLE_PATHS,
)

HISTORICAL = "hia/tests/test_node_history_persistent_state_merge_head.py"
CURRENT = "hia/tests/test_node_history_persistent_state_merge_head_current_v2.py"
HISTORICAL_SHA256 = "fbbb1743ae39552d6550fbc9f92adb83edf226658fee450198c9072cd39c7687"
PINNED = {
    "hia/tests/rust_persistent_state_merge_head_reference.rs":
        "31efae9b2b3af129cccfd262b73debb9c4f519137763f07d63ff1e3659cab78a",
    "hia/src/node/persistent_state_merge_head.hepta":
        "e1a9fad048bf6004fe14716d3b41edecac75568de54843e44b08d1cc4ffb74cf",
    "trillionnium/crates/trnm-pon-node/src/store/state_merge.rs":
        "e7f840bd380e42cb7e4e1b32ab7220b104fc8895ad2f3eef8f0fbe215ce25b7f",
    "trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs":
        "86365541647e8ded120c87c43959074578ad78c933baeab4e4b0b9387b2c5059",
}
SOURCE_PATHS = frozenset((HISTORICAL, CURRENT, *PINNED))
# The previous complete source authority remains byte-frozen. The two changed
# complete files are admitted only at this new binding; all actual reader and
# writer extracts below are exactly equal to their fd0842de source bytes.
BASELINE_COMMIT = "fd0842de3cbf6b04e358a8203ba4d3976275126a"
REVIEWED_CURRENT_COMMIT = "010f1261d7afa6de31965a71b9ad878f9a0c4060"
AUTHORITY_SHA256 = "8e4a074d63d89ca23e4aee1a8ac8ffadeecbff8debc7431750c47be489d3327f"
READER_PATHS = frozenset(ROLE_PATHS["history"])
LOCK = "trillionnium/Cargo.lock"
LIB = "trillionnium/crates/trnm-pon-node/src/lib.rs"
STORE = "trillionnium/crates/trnm-pon-node/src/store.rs"
AUTHENTICATED = "trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs"
CURRENT_NODE_FILES = {
    LIB: {"bytes": 38091, "sha256": "62ef01f168ad961054af83c29b14530775e172c9abe90ea1b54d3f57e8bc3bd0"},
    STORE: {"bytes": 415529, "sha256": "4a012e28a1a0d45dd71b63ba2dd9d394d0ff54c6451e5e1591e30a2fb50f5346"},
}
# Complete historical range identities, independently read from the fixed
# authority commit. The current Node owner file is broader than this fixture.
UNCHANGED_SPANS = (
    (LIB, b"pub(crate) fn ensure(", b"pub fn digest(", 138,
     "4028b5b5397cca032fd17a0918d258e698d559bbe3fa032b782c642693dcc64c"),
    (STORE, b"fn canonical<T:", b"type ReorgRow", 164,
     "99223a3699cf937efc0445469140b65cc38229d27dfcb67ddf1ab09635f7aae9"),
    (STORE, b"            let mut expected_deltas = Vec::new();\n            {\n                let mut insert = tx.prepare_cached(\"INSERT INTO deltas",
     b"            // Authenticated admission otherwise reconstructs", 1684,
     "050518fffc54473b34054d067f1aeac8df04c81d3b93c9555b1f617c316248d6"),
)
REPLACEMENTS = (
    (b'"""Same-backend persistent HIA write/read parity under the original SQLite owner."""',
     b'"""Current serde157 persistent HIA writer/reader parity; historical owner tests remain exact."""'),
    (b"from hia.tests import test_node_history_native_delta_row as retained\n",
     b"from hia.tests import test_node_history_native_delta_row_current_v2 as retained\n"
     b"from hia.tests.node_history_persistent_current_scope_v2 import reader_sources as current_reader_sources\n"),
    (b"    reader = retained.exact_sources()\n",
     b"    reader = current_reader_sources(ROOT)\n"),
    (b"class NodeHistoryPersistentStateMergeHead(unittest.TestCase):\n",
     b"class NodeHistoryPersistentStateMergeHeadCurrentV2(unittest.TestCase):\n"),
    (b"    def test_original_delta_writer_reader_commit_rollback_and_cold_reopen(self):\n",
     b"    def test_current_delta_writer_reader_commit_rollback_and_cold_reopen(self):\n"),
)


def require(condition, message):
    if not condition:
        raise ValueError("Current persistent WAL source: " + message)


def successor(raw):
    require(type(raw) is bytes and sha256(raw).hexdigest() == HISTORICAL_SHA256,
            "historical comparison bytes changed")
    for before, after in REPLACEMENTS:
        require(raw.count(before) == 1, "source relation is not unique")
        raw = raw.replace(before, after, 1)
    return raw


def validate_documents(documents):
    require(type(documents) is dict and set(documents) == SOURCE_PATHS,
            "source roster differs")
    require(all(type(raw) is bytes for raw in documents.values()),
            "source documents must be complete bytes")
    require(documents[CURRENT] == successor(documents[HISTORICAL]),
            "current comparison extends beyond the reviewed source relation")
    for name, expected in PINNED.items():
        require(sha256(documents[name]).hexdigest() == expected,
                "unchanged writer input differs: " + name)
    return {name: {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}
            for name, raw in sorted(documents.items())}


def regular(root, name):
    require(type(name) is str and name in SOURCE_PATHS | READER_PATHS | {AUTHORITY, LOCK},
            "unreviewed source path")
    root = Path(root).resolve(strict=True)
    path = root / name
    require(not any(parent.is_symlink() for parent in (path, *path.parents)),
            "aliased source path: " + name)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            "nonregular or linked source: " + name)
    require(path.resolve(strict=True) == path, "source path changed: " + name)
    def physical(value):
        return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
                value.st_uid, value.st_gid, value.st_size,
                value.st_mtime_ns, value.st_ctime_ns)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        require(physical(os.fstat(descriptor)) == physical(before),
                "source changed before reading: " + name)
        with os.fdopen(descriptor, "rb", closefd=False) as stream:
            raw = stream.read(before.st_size + 1)
        require(physical(os.fstat(descriptor)) == physical(before)
                and physical(path.lstat()) == physical(before)
                and len(raw) == before.st_size,
                "source changed while reading: " + name)
    finally:
        os.close(descriptor)
    return raw


def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def span(raw, first, last):
    require(raw.count(first) == 1, "reader source anchor differs")
    start = raw.index(first)
    stop = raw.index(last, start)
    return raw[start:stop]


def validate_reader(documents):
    require(type(documents) is dict and set(documents) == READER_PATHS | {AUTHORITY, LOCK},
            "current reader source roster differs")
    require(all(type(raw) is bytes for raw in documents.values()),
            "reader source documents must be complete bytes")
    require(sha256(documents[AUTHORITY]).hexdigest() == AUTHORITY_SHA256,
            "retained current reader authority changed")
    authority = json.loads(documents[AUTHORITY])
    pins = dict(authority["roles"]["history"])
    require(set(pins) == READER_PATHS and set(CURRENT_NODE_FILES) == {LIB, STORE},
            "current reader role or successor changed")
    pins.update(CURRENT_NODE_FILES)
    require(identity(documents[LOCK]) == CURRENT_LOCK
            and authority["current_lock"] == CURRENT_LOCK
            and [row for row in tomllib.loads(documents[LOCK].decode())["package"]
                 if row["name"] == "serde_json"] == [CURRENT_SERDE],
            "current reader locked dependency graph differs")
    for name, expected in pins.items():
        require(identity(documents[name]) == expected,
                "current reader source differs: " + name)
    for name, first, last, size, digest in UNCHANGED_SPANS:
        require(identity(span(documents[name], first, last)) == {"bytes": size, "sha256": digest},
                "historical writer/reader range changed: " + name)
    return pins


def admit(root):
    root = Path(root).resolve(strict=True)
    sources = validate_documents({name: regular(root, name) for name in SOURCE_PATHS})
    reader = validate_reader({name: regular(root, name)
                              for name in READER_PATHS | {AUTHORITY, LOCK}})
    return {"schema": "trnm.node-persistent-current-source.v2",
            "status": "SOURCE_ADMITTED", "sources": sources,
            "current_reader_sources": reader, "native_execution_performed": False}


def reader_sources(root):
    """Keep the exact SQL/type/canonical reader and one native predicate hook."""
    admit(root)
    root = Path(root).resolve(strict=True)
    ensure = span(regular(root, LIB), b"pub(crate) fn ensure(", b"pub fn digest(")
    canonical = span(regular(root, STORE), b"fn canonical<T:", b"type ReorgRow")
    raw = regular(root, AUTHENTICATED)
    local = span(raw, b"fn local<T>(", b"fn complete(")
    sql_and_visit = span(raw, b"const DELTA_ROWS_SQL:", b"pub(crate) fn deltas(")
    visit = sql_and_visit[sql_and_visit.index(b"fn visit_deltas("):]
    original_gate = b"""previous.as_ref().is_none_or(|key| key < &row.0)
                    && row.1 != row.2
                    && count < 131_072"""
    require(visit.count(original_gate) == 1, "retained relational gate differs")
    candidate = visit.replace(b"fn visit_deltas(", b"fn visit_deltas_with_native_gate(", 1)
    candidate = candidate.replace(original_gate, b"native_row_gate(previous.as_deref(), &row, count)", 1)
    return ensure + canonical + local + sql_and_visit + candidate
