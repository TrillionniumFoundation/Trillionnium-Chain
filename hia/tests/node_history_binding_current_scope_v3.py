"""Finite current Node reader admission; retain the original binding role."""
from __future__ import annotations

from hashlib import sha256
import os
from pathlib import Path
import stat

from hia.tests import node_history_binding_current_scope_v2 as previous
from hia.tests import node_history_persistent_current_scope_v2 as reader

OLD_ROW = "hia/tests/test_node_history_native_delta_row_current_v2.py"
CURRENT_ROW = "hia/tests/test_node_history_native_delta_row_current_v3.py"
OLD_CONTROLS = "hia/tests/test_node_history_binding_current_scope_v2.py"
CURRENT_CONTROLS = "hia/tests/test_node_history_binding_current_scope_v3.py"
READER_RELATION = "hia/tests/node_history_persistent_current_scope_v2.py"
READER_RELATION_SHA256 = "89fbe600d054ebc53788406420e68ad305c8f4077f5eb2c28bf778e1269e0036"
ROW_SHA256 = "20ebe29a00a45353a89e100816cbabe64a213d5b077b076cfdba68ba1da0d374"
CONTROL_SHA256 = "dd9faed01da58fc2e6575dde15752dfb4bfa9693c26df72ace04576f3599881f"
SOURCES = frozenset((OLD_ROW, CURRENT_ROW, OLD_CONTROLS, CURRENT_CONTROLS, READER_RELATION))
ROW_RELATION = (
    (b'"""Current exact serde157 Node SQLite delta-row gate differential; historical original stays immutable."""',
     b'"""Current V3 Node SQLite delta-row differential with the complete V2 suite preserved."""'),
    (b"from hia.tests.node_history_binding_current_scope_v2 import admit, serde_artifact\n",
     b"from hia.tests.node_history_binding_current_scope_v2 import serde_artifact\n"
     b"from hia.tests.node_history_binding_current_scope_v3 import admit\n"),
    (b"class NodeHistoryNativeDeltaRowCurrentV2(unittest.TestCase):\n",
     b"class NodeHistoryNativeDeltaRowCurrentV3(unittest.TestCase):\n"),
    (b"    def test_actual_current_locked_wal_row_gate_composition(self):\n",
     b"    def test_actual_current_v3_locked_wal_row_gate_composition(self):\n"),
)
CONTROL_RELATION = (
    (b"from hia.tests.node_history_binding_current_scope_v2 import admit, serde_artifact\n",
     b"from hia.tests.node_history_binding_current_scope_v2 import serde_artifact\n"
     b"from hia.tests.node_history_binding_current_scope_v3 import admit\n"),
    (b"class CurrentOrdinaryReferenceScopeTests(TestCase):\n",
     b"class CurrentOrdinaryReferenceScopeTestsV3(TestCase):\n"),
)


def require(condition, message):
    if not condition:
        raise ValueError("Current V3 Node reader source: " + message)


def transform(raw, expected, replacements):
    require(type(raw) is bytes and sha256(raw).hexdigest() == expected,
            "retained comparison bytes changed")
    for before, after in replacements:
        require(raw.count(before) == 1, "source relation is not unique")
        raw = raw.replace(before, after, 1)
    return raw


def validate_documents(documents):
    require(type(documents) is dict and set(documents) == SOURCES,
            "source roster differs")
    require(all(type(raw) is bytes for raw in documents.values()),
            "source documents must be complete bytes")
    require(documents[CURRENT_ROW] == transform(documents[OLD_ROW], ROW_SHA256, ROW_RELATION),
            "current row comparison extends beyond the reviewed relation")
    require(documents[CURRENT_CONTROLS] == transform(documents[OLD_CONTROLS], CONTROL_SHA256, CONTROL_RELATION),
            "current admission controls extend beyond the reviewed relation")
    require(sha256(documents[READER_RELATION]).hexdigest() == READER_RELATION_SHA256,
            "reviewed current reader relation changed")
    return {name: reader.identity(raw) for name, raw in sorted(documents.items())}


def regular(root, name):
    require(type(name) is str and name in SOURCES, "unreviewed comparison path")
    root = Path(root).resolve(strict=True)
    path = root / name
    require(not any(parent.is_symlink() for parent in (path, *path.parents)),
            "aliased comparison path: " + name)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            "nonregular or linked comparison: " + name)
    require(path.resolve(strict=True) == path, "comparison path changed: " + name)

    def physical(value):
        return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
                value.st_uid, value.st_gid, value.st_size,
                value.st_mtime_ns, value.st_ctime_ns)

    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        require(physical(os.fstat(descriptor)) == physical(before),
                "comparison changed before reading: " + name)
        with os.fdopen(descriptor, "rb", closefd=False) as stream:
            raw = stream.read(before.st_size + 1)
        require(physical(os.fstat(descriptor)) == physical(before)
                and physical(path.lstat()) == physical(before)
                and len(raw) == before.st_size,
                "comparison changed while reading: " + name)
    finally:
        os.close(descriptor)
    return raw


def admit(root, role):
    require(role in ("history", "binding"), "unreviewed source role")
    root = Path(root).resolve(strict=True)
    validate_documents({name: regular(root, name) for name in SOURCES})
    if role == "binding":
        # This role has no changed source and keeps its original authority.
        return previous.admit(root, role)
    documents = {name: reader.regular(root, name)
                 for name in reader.READER_PATHS | {reader.AUTHORITY, reader.LOCK}}
    return reader.validate_reader(documents)
