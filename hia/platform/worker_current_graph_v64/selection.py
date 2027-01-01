"""Exact current Worker selection, with a separately verified historical origin.

The retained V9 transform still executes in its real donor.  This adapter binds
its complete 23-file result, admits six finite source changes and one generated
path rename, and checks the same result against the actual seven current files.
It does not edit the producer or establish native execution qualification.
"""
from __future__ import annotations

import gzip
import io
from pathlib import Path

from . import lineage

HERE = Path(__file__).resolve().parent
SCHEMA = "trnm.worker-current-selected-source-relation.v63"
RELATION = "selected-source-relation.json.gz"
COMPRESSED = {"bytes": 91378, "sha256": "c4a8e0dd3e322a6f0240c0374fb14c303cc465ebbe04ba44978ac787f286008d"}
DECODED = {"bytes": 733793, "sha256": "4d1b3e77dea5ed774ed7c97b4883f346a5365d6781b5791128379863ba09efd6"}
WORKER = "trillionnium/crates/trnm-worker-agent/"
RETAINED_SNAPSHOT = WORKER + "src/ingress_snapshot_consumer_v1.rs"
SELECTED_SNAPSHOT = WORKER + "src/ingress_snapshot_composed_v63.rs"
ORIGINALS = tuple(WORKER + name for name in (
    "Cargo.toml", "build.rs", "src/commit_salt.rs", "src/flush_submission.rs",
    "src/main.rs", "src/native_ingress_flush_update.rs", "src/native_task_lock.rs"))
DERIVED = tuple(WORKER + name for name in (
    "Cargo.toml", "build.rs", "composed_native_v9_build.rs",
    "src/flush_submission.rs", "src/main.rs", "src/worker_journal_cas_v2.rs"))
require = lineage.require
identity = lineage.content_identity


def pin(value):
    require(type(value) is dict and set(value) == {"bytes", "sha256"}
            and type(value["bytes"]) is int and 0 <= value["bytes"] <= lineage.MAX_SOURCE_BYTES
            and type(value["sha256"]) is str and len(value["sha256"]) == 64
            and bytes.fromhex(value["sha256"]).hex() == value["sha256"],
            "invalid selected content identity")
    return value


def apply(raw, relation, *, reverse=False):
    require(type(raw) is bytes and type(relation) is dict
            and set(relation) in ({"kind", "before", "after", "edits"},
                                 {"kind", "before", "after", "edits", "historical_path"})
            and relation["kind"] == "modified", "invalid selected finite relation")
    before, after = pin(relation["before"]), pin(relation["after"])
    require(type(reverse) is bool, "nonboolean selected inverse direction")
    if reverse:
        before, after = after, before
    require(identity(raw) == before, "selected finite preimage differs")
    edits = relation["edits"]
    require(type(edits) is list and edits, "empty selected finite edit list")
    output, cursor, shift = [], 0, 0
    for edit in edits:
        require(type(edit) is dict and set(edit) == {
            "before_offset", "after_offset", "old_hex", "new_hex"}, "invalid selected edit fields")
        first, second = edit["before_offset"], edit["after_offset"]
        require(type(first) is type(second) is int and first >= 0 and second >= 0,
                "noninteger selected edit offset")
        old, new = lineage.decode_hex(edit["old_hex"]), lineage.decode_hex(edit["new_hex"])
        if reverse:
            first, second, old, new = second, first, new, old
        require(second == first + shift and cursor <= first <= len(raw)
                and first + len(old) <= len(raw) and raw[first:first + len(old)] == old
                and old != new, "overlapping, displaced or changed selected edit")
        output.extend((raw[cursor:first], new))
        cursor = first + len(old)
        shift += len(new) - len(old)
    output.append(raw[cursor:])
    result = b"".join(output)
    require(identity(result) == after, "selected finite postimage differs")
    return result


def validate(data):
    require(type(data) is dict and set(data) == {
        "schema", "historical_commit", "lineage_commit", "native_executed",
        "changes", "current_reference", "current_snapshot_retained", "derived", "historical_selected"},
        "selected relation envelope differs")
    require(data["schema"] == SCHEMA and data["historical_commit"] == lineage.DONOR
            and data["lineage_commit"] == lineage.CURRENT and data["native_executed"] is False,
            "selected relation source domain differs")
    historical, changes, derived, reference = (data[key] for key in
        ("historical_selected", "changes", "derived", "current_reference"))
    require(all(type(value) is dict for value in (historical, changes, derived, reference))
            and len(historical) == len(changes) == 23
            and set(reference) == set(ORIGINALS) and set(derived) == set(DERIVED)
            and set(changes) == (set(historical) - {RETAINED_SNAPSHOT}) | {SELECTED_SNAPSHOT},
            "complete selected source roster differs")
    for name in set(historical) | set(changes):
        lineage.canonical(name)
        require(name.startswith(WORKER), "selected source escaped the Worker directory")
    for values in (historical, reference):
        for value in values.values():
            pin(value)
    require(data["current_snapshot_retained"] == {
        "mode": "100644", "oid": "ce3533a63642c6ab648fa686dfeadd0765ea6055"},
        "ordinary current snapshot binding differs")
    for name, row in changes.items():
        require(type(row) is dict, "nonobject selected relation")
        pin(row["after"])
        if name in reference:
            require(set(row) == {"kind", "before", "after", "edits"}
                    and row["kind"] == "modified" and row["before"] == reference[name],
                    "current original is not explicitly modified")
        else:
            require(set(row) == {"kind", "after", "payload_hex"} and row["kind"] == "added"
                    and identity(lineage.decode_hex(row["payload_hex"])) == row["after"],
                    "complete added selected source differs")
        old_name = RETAINED_SNAPSHOT if name == SELECTED_SNAPSHOT else name
        if name in derived:
            relation = derived[name]
            require(type(relation) is dict and set(relation) == {
                "kind", "before", "after", "edits", "historical_path"}
                and relation["kind"] == "modified" and relation["historical_path"] == old_name
                and relation["before"] == historical[old_name] and relation["after"] == row["after"],
                "historical selected finite endpoints differ")
        else:
            require(row["after"] == historical[old_name], "unchanged selected source differs")
    return data


def load_relation(directory=HERE):
    raw, _ = lineage.read_exact(Path(directory), RELATION, 0o644)
    require(identity(raw) == COMPRESSED, "selected relation compressed bytes changed")
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        decoded = stream.read(lineage.MAX_SOURCE_BYTES + 1)
        require(len(decoded) <= lineage.MAX_SOURCE_BYTES and stream.read(1) == b"",
                "selected relation exceeds the complete byte bound")
    require(identity(decoded) == DECODED, "selected relation full decoded bytes changed")
    return validate(lineage.unique_json(decoded))


def validate_payload(payload, expected):
    require(type(payload) is dict and set(payload) == set(expected), "selected payload roster differs")
    for name, raw in payload.items():
        require(type(raw) is bytes and identity(raw) == expected[name],
                "selected payload bytes differ: " + name)


def inverse(payload, data=None):
    data = load_relation() if data is None else validate(data)
    validate_payload(payload, {name: row["after"] for name, row in data["changes"].items()})
    restored = {}
    for name, row in data["changes"].items():
        if name in data["current_reference"]:
            restored[name] = apply(payload[name], row, reverse=True)
        else:
            require(payload[name] == lineage.decode_hex(row["payload_hex"]),
                    "added selection cannot be removed exactly")
    validate_payload(restored, data["current_reference"])
    return restored


def from_reference(root, data=None):
    data = load_relation() if data is None else validate(data)
    root = Path(root).resolve(strict=True)
    originals, states = {}, {}
    for name in ORIGINALS:
        originals[name], states[name] = lineage.read_exact(root, name, 0o644)
    validate_payload(originals, data["current_reference"])
    snapshot, states[RETAINED_SNAPSHOT] = lineage.read_exact(root, RETAINED_SNAPSHOT, 0o644)
    require(lineage.identity(snapshot)["git_blob"] == data["current_snapshot_retained"]["oid"],
            "ordinary current snapshot bytes changed")
    result = {}
    for name, row in data["changes"].items():
        if name in originals:
            result[name] = apply(originals[name], row)
        else:
            require(not (root / name).exists() and not (root / name).is_symlink(),
                    "generated selected source already exists: " + name)
            result[name] = lineage.decode_hex(row["payload_hex"])
    require(inverse(result, data) == originals, "current seven-original inverse differs")
    for name, state in states.items():
        require(lineage.file_state((root / name).lstat()) == state, "current selection input changed")
    return result


def historical_inverse(payload, data=None):
    data = load_relation() if data is None else validate(data)
    validate_payload(payload, {name: row["after"] for name, row in data["changes"].items()})
    result = {}
    for name, raw in payload.items():
        old_name = RETAINED_SNAPSHOT if name == SELECTED_SNAPSHOT else name
        result[old_name] = apply(raw, data["derived"][name], reverse=True) if name in data["derived"] else raw
    validate_payload(result, data["historical_selected"])
    return result


def from_historical(payload, root, data=None):
    data = load_relation() if data is None else validate(data)
    validate_payload(payload, data["historical_selected"])
    result = {}
    for old_name, raw in payload.items():
        name = SELECTED_SNAPSHOT if old_name == RETAINED_SNAPSHOT else old_name
        result[name] = apply(raw, data["derived"][name]) if name in data["derived"] else raw
    require(historical_inverse(result, data) == payload, "historical selected inverse differs")
    require(result == from_reference(root, data),
            "historical derivation and actual current selection disagree")
    return dict(sorted(result.items()))
