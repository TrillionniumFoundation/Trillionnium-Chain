"""Bounded native-feature partition snapshots; commitments are not permissions.

All five roles are explicit, including an empty unused calibration role. Cross-role
task, cluster, event, outcome and feature reuse is refused. Replaying the same
evaluation snapshot for parent and candidate is allowed. Original trajectory
authenticity and the actual trainer's complete input history remain unverified.
"""
from dataclasses import dataclass
import os
from pathlib import Path
import stat

import dev_native_head_evaluation as native

SCHEMA = "trnm-native-head-partition-set-v2"
ROLES = ("training", "calibration", "future", "retention", "next_use")
ROW_LIMITS = {"training": (1, 16384), "calibration": (0, 4096),
              "future": (1, 4096), "retention": (1, 4096), "next_use": (1, 4096)}
MAX_BODY_BYTES = 16 * 1024 * 1024
MAX_TOTAL_BYTES = 32 * 1024 * 1024
MAX_LINE_BYTES = 65536
IDENTITIES = ("cluster_id", "source_event_sha256", "outcome_receipt_sha256", "feature_digest")
require = native.require


def validate_manifest(manifest):
    native.fields(manifest, ("schema", "partitions"), "partition set")
    require(manifest["schema"] == SCHEMA, "partition set namespace differs")
    native.fields(manifest["partitions"], ROLES, "complete partition roster")
    for role in ROLES:
        item = manifest["partitions"][role]
        native.fields(item, ("sha256", "bytes", "rows"), role + " commitment")
        native.hex_pin(item["sha256"], role + " body")
        native.integer(item["bytes"], 0, MAX_BODY_BYTES, role + " bytes")
        native.integer(item["rows"], *ROW_LIMITS[role], role + " rows")
        require((item["rows"] == 0) == (item["bytes"] == 0), "empty partition declaration differs")
    require(sum(item["bytes"] for item in manifest["partitions"].values()) <= MAX_TOTAL_BYTES,
            "complete partition byte bound exceeded")
    require(sum(manifest["partitions"][role]["rows"] for role in ("future", "retention")) <= 4096,
            "combined native evaluation row bound exceeded")
    return manifest


def _decode_rows(raw):
    if not raw:
        return []
    require(raw.endswith(b"\n"), "partition JSONL requires final newline")
    require(raw.count(b"\n") <= 16384, "partition row bound exceeded")
    lines = raw.split(b"\n")[:-1]
    require(all(0 < len(line) <= MAX_LINE_BYTES for line in lines), "partition line bound differs")
    return [native.owned.decode(line) for line in lines]


@dataclass(frozen=True, slots=True)
class PartitionSnapshotV2:
    """Immutable input bytes, not an authorization or trainer-history receipt."""
    _manifest: bytes
    _bodies: tuple

    def manifest(self):
        return native.owned.decode(self._manifest)

    def body_items(self):
        return self._bodies

    def rows(self, role):
        require(role in ROLES, "unknown partition role")
        return _decode_rows(dict(self._bodies)[role])


def _identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _read_bounded(fd, before, expected):
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and before.st_size == expected["bytes"], "bounded unique partition file required")
    raw = bytearray()
    while len(raw) <= before.st_size:
        block = os.read(fd, min(65536, before.st_size + 1 - len(raw)))
        if not block:
            break
        raw.extend(block)
    require(len(raw) == before.st_size and _identity(os.fstat(fd)) == _identity(before),
            "partition changed during read")
    require(native.sha(raw) == expected["sha256"], "partition body digest differs")
    return bytes(raw)


def _validate_rows(bodies, manifest, width, action_ids):
    tasks, identities = set(), {key: {} for key in IDENTITIES}
    for role, raw in bodies:
        require(raw.count(b"\n") == manifest["partitions"][role]["rows"], "partition row count differs")
        rows = _decode_rows(raw)
        for row in rows:
            native.fields(row, native.ROW_META | native.ROW_DATA, role + " complete row")
            task = native.stable_id(row["task_id"], "task")
            require(task not in tasks, "task repeated within or across partitions")
            tasks.add(task)
            native.stable_id(row["cluster_id"], "cluster")
            for key in ("source_event_sha256", "outcome_receipt_sha256"):
                native.hex_pin(row[key], key)
            native.vector(row["features_q24"], width, role + " features")
            require(row["feature_digest"] == native.feature_digest(row["features_q24"]),
                    "partition feature digest differs")
            require(type(row["expected_action_id"]) is str and row["expected_action_id"] in action_ids,
                    "partition target action differs")
            for key in IDENTITIES:
                prior_role = identities[key].setdefault(row[key], role)
                require(prior_role == role, key + " overlaps across partition roles")


def read_partitions(directory, manifest, width, action_ids):
    """Read fixed children through one directory fd and retain exact private bytes.

    Fds, final child identities, byte/count/digest limits and all declared bodies
    are checked together. This is a controlled-directory read, not a filesystem
    transaction or proof that every ancestor directory is immutable.
    """
    manifest_raw = native.canonical(manifest)
    manifest = validate_manifest(native.owned.decode(manifest_raw))
    action_ids = tuple(action_ids)
    directory = Path(native.absolute(str(directory)))
    directory_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW)
    opened, bodies = [], []
    try:
        for role in ROLES:
            name = role + ".jsonl"
            fd = os.open(name, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK,
                         dir_fd=directory_fd)
            before = os.fstat(fd)
            opened.append((name, fd, before))
            raw = _read_bounded(fd, before, manifest["partitions"][role])
            bodies.append((role, raw))
        _validate_rows(bodies, manifest, width, action_ids)
        for name, fd, before in opened:
            require(_identity(before) == _identity(os.fstat(fd))
                    == _identity(os.stat(name, dir_fd=directory_fd, follow_symlinks=False)),
                    "partition set changed during read")
        return PartitionSnapshotV2(manifest_raw, tuple(bodies))
    finally:
        for _, fd, _ in opened:
            os.close(fd)
        os.close(directory_fd)
