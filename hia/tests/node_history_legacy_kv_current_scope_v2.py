"""Exact current legacy KV fixture, with unchanged original read/apply ranges."""
from hashlib import sha256
import os
from pathlib import Path
import stat

from hia.tests import node_history_binding_current_scope_v3 as reference

HISTORICAL = "hia/tests/test_node_history_legacy_kv_delta_projection.py"
CURRENT = "hia/tests/test_node_history_legacy_kv_delta_projection_current_v2.py"
HISTORICAL_SHA256 = "bfbdee50f22880f62d616556eee5a46eca2239f726fd2dbcacc14fef7433862d"
ORIGINAL_WORKSPACE_TREE = "738781c06b435f19267409b39bbda6eefcc90ca3"
ORIGINAL_STORE_BLOB = "7942a89b4395834183741df95a43872fa4db002c"
PINNED = {
    "hia/src/node/legacy_kv_delta_projection.hepta":
        "aa6fa8623eb90dc8411cd64ff7b50d3ab4f394835d35ec04edef7a035e1dd7ae",
    "hia/tests/rust_legacy_kv_delta_projection_reference.rs":
        "a63b214bb2e7d77f7fac56b2a9f660e9e66909f2913654ae0b624c7fa141e48b",
    "hia/tests/node_history_binding_current_scope_v3.py":
        "95e05dcb42259b74fd5e8955f2f5ae68d48280ff815e1aeea72a65bac6306baa",
}
SOURCES = frozenset((HISTORICAL, CURRENT, *PINNED))
RELATION = (
    (b'"""Exact original legacy attach/detach row application against real SQLite WAL."""',
     b'"""Current V2 legacy attach/detach WAL comparison; complete historical cases preserved."""'),
    (b"from hia.tests import test_node_history_native_delta_row as retained\n",
     b"from hia.tests import test_node_history_native_delta_row_current_v3 as retained\n"
     b"from hia.tests.node_history_legacy_kv_current_scope_v2 import admit as admit_current\n"),
    (b"def original_application():\n    retained.exact_sources()\n",
     b"def original_application():\n    admit_current(ROOT)\n    retained.exact_sources()\n"),
    (b"class NodeHistoryLegacyKvDeltaProjection(unittest.TestCase):\n",
     b"class NodeHistoryLegacyKvDeltaProjectionCurrentV2(unittest.TestCase):\n"),
    (b"    def test_locked_original_attach_detach_commit_and_staged_refusal(self):\n",
     b"    def test_current_attach_detach_commit_and_staged_refusal(self):\n"),
)
UNCHANGED_SPANS = (
    (b"    fn delta_rows_with_progress(", b"    pub fn state_at(", 796,
     "77cc9faeb59655d5ec562bc229c5c62c9dd0e5e4b588384dc7785d8792f985ae"),
    (b"    fn apply_delta_with_progress(", b"    /// The read-only prefix of activation", 1476,
     "0060b7fb8948f52549457873c1307da5ec82b52f93b3d56910ee1c41496ff6dd"),
)


def require(condition, message):
    if not condition:
        raise ValueError("Current legacy KV source: " + message)


def successor(raw):
    require(type(raw) is bytes and sha256(raw).hexdigest() == HISTORICAL_SHA256,
            "historical comparison bytes changed")
    for before, after in RELATION:
        require(raw.count(before) == 1, "source relation is not unique")
        raw = raw.replace(before, after, 1)
    return raw


def validate_documents(documents):
    require(type(documents) is dict and set(documents) == SOURCES, "source roster differs")
    require(all(type(raw) is bytes for raw in documents.values()), "source documents must be complete bytes")
    require(documents[CURRENT] == successor(documents[HISTORICAL]),
            "current comparison extends beyond the reviewed relation")
    for name, expected in PINNED.items():
        require(sha256(documents[name]).hexdigest() == expected, "unchanged fixture input differs: " + name)
    return {name: reference.reader.identity(raw) for name, raw in sorted(documents.items())}


def regular(root, name):
    require(type(name) is str and name in SOURCES, "unreviewed fixture path")
    path = Path(root).resolve(strict=True) / name
    require(not any(parent.is_symlink() for parent in (path, *path.parents)), "aliased fixture path")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "nonregular or linked fixture")
    require(path.resolve(strict=True) == path, "fixture path changed")

    def physical(value):
        return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
                value.st_uid, value.st_gid, value.st_size, value.st_mtime_ns, value.st_ctime_ns)

    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        require(physical(os.fstat(descriptor)) == physical(before), "fixture changed before reading")
        with os.fdopen(descriptor, "rb", closefd=False) as stream:
            raw = stream.read(before.st_size + 1)
        require(physical(os.fstat(descriptor)) == physical(before)
                and physical(path.lstat()) == physical(before) and len(raw) == before.st_size,
                "fixture changed while reading")
    finally:
        os.close(descriptor)
    return raw


def validate_ranges(raw):
    require(type(raw) is bytes, "complete original store bytes required")
    for first, last, size, expected in UNCHANGED_SPANS:
        value = reference.reader.span(raw, first, last)
        require(len(value) == size and sha256(value).hexdigest() == expected,
                "original legacy read/apply range differs")


def admit(root):
    sources = validate_documents({name: regular(root, name) for name in SOURCES})
    reference.admit(root, "history")
    validate_ranges(reference.reader.regular(root, reference.reader.STORE))
    return {"schema": "trnm.node-legacy-kv-current-source.v2", "status": "SOURCE_ADMITTED",
            "sources": sources, "native_execution_performed": False}
