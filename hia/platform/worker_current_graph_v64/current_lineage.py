"""Exact finite relation from the genuine retained Worker/types tree to the committed ARM source checkpoint.

This module validates source provenance only. It never changes a source tree,
imports a legacy module under another root, or accepts a native test result.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat

from . import epoch

HERE = Path(__file__).resolve().parent
DONOR = "d7624f818394c5d365f5d610dbd125396aa3cf7d"
CURRENT = "10cb977cbe800b282ba304f63ddc96b3f181f2ba"
PREFIXES = ("trillionnium/crates/trnm-worker-agent/", "trillionnium/crates/trnm-types/")
SCHEMA = "trnm.worker-current-finite-lineage.v64"
RELATION = "source-transition-current.json.gz"
RELATION_IDENTITY = {'bytes': 316877, 'sha256': '859b30ba1be7224afe8b9aefecb54360b4142f49f023b62c7b855890f2e7682d'}
RAW_IDENTITY = {'bytes': 2719830, 'sha256': '6b2635f24f0d714e82ef4f74fd4016771b5c020a8d060987d12b6ac20fd6c1b6'}
MAX_SOURCE_BYTES = 32 * 1024 * 1024


def require(value, message):
    if not value:
        raise ValueError("Worker current lineage: " + message)


def canonical(name):
    require(type(name) is str and name and "\0" not in name and "\\" not in name,
            "invalid source name")
    path = PurePosixPath(name)
    require(not path.is_absolute() and path.as_posix() == name
            and all(part not in ("", ".", "..") for part in path.parts),
            "noncanonical source name")
    return name


def identity(raw):
    require(type(raw) is bytes, "source is not bytes")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def content_identity(raw):
    row = identity(raw)
    return {key: row[key] for key in ("bytes", "sha256")}


def file_state(value):
    return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
            value.st_uid, value.st_gid, value.st_size, value.st_mtime_ns, value.st_ctime_ns)


def read_exact(root, name, mode=None):
    name = canonical(name)
    root = Path(root)
    require(root.resolve(strict=True) == root and root.is_dir(), "noncanonical source root")
    path = root / name
    for item in (path, *path.parents):
        require(not item.is_symlink(), "source contains a symlink: " + name)
        if item == root:
            break
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_size <= MAX_SOURCE_BYTES, "nonregular, aliased or oversized source: " + name)
        if mode is not None:
            require(type(mode) is int and stat.S_IMODE(before.st_mode) == mode,
                    "source mode differs: " + name)
        chunks, count = [], 0
        while True:
            block = os.read(fd, 1024 * 1024)
            if not block:
                break
            chunks.append(block)
            count += len(block)
            require(count <= MAX_SOURCE_BYTES, "source grew beyond bound: " + name)
        after = os.fstat(fd)
        require(file_state(before) == file_state(after) == file_state(path.lstat())
                and count == before.st_size, "source changed while reading: " + name)
        return b"".join(chunks), file_state(after)
    finally:
        os.close(fd)


def unique_json(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def decode_hex(value):
    require(type(value) is str, "non-text finite payload")
    raw = bytes.fromhex(value)
    require(raw.hex() == value, "noncanonical finite payload")
    return raw


def verify_pin(pin):
    require(type(pin) is dict and set(pin) == {"bytes", "sha256", "git_blob", "mode"}
            and type(pin["bytes"]) is int and 0 <= pin["bytes"] <= MAX_SOURCE_BYTES
            and type(pin["mode"]) is int and pin["mode"] in (0o644, 0o755)
            and type(pin["sha256"]) is str and len(pin["sha256"]) == 64
            and type(pin["git_blob"]) is str and len(pin["git_blob"]) == 40,
            "malformed complete source pin")
    require(bytes.fromhex(pin["sha256"]).hex() == pin["sha256"]
            and bytes.fromhex(pin["git_blob"]).hex() == pin["git_blob"], "noncanonical digest")


def matches(raw, pin):
    verify_pin(pin)
    return identity(raw) == {key: pin[key] for key in ("bytes", "sha256", "git_blob")}


def apply_modified(raw, relation, reverse=False):
    require(type(relation) is dict and relation.get("kind") == "modified",
            "not a modified source relation")
    before, after = relation["before"], relation["after"]
    verify_pin(before)
    verify_pin(after)
    if reverse:
        before, after = after, before
    require(matches(raw, before), "finite source preimage differs")
    output, cursor = [], 0
    edits = relation["edits"]
    require(type(edits) is list and edits, "empty modified-source relation")
    for edit in edits:
        require(type(edit) is dict and set(edit) == {"before_offset", "after_offset", "old_hex", "new_hex"},
                "malformed finite source edit")
        offset = edit["after_offset" if reverse else "before_offset"]
        old = decode_hex(edit["new_hex" if reverse else "old_hex"])
        new = decode_hex(edit["old_hex" if reverse else "new_hex"])
        require(type(offset) is int and cursor <= offset <= len(raw)
                and raw[offset:offset + len(old)] == old and old != new,
                "overlapping or changed finite source edit")
        output.extend((raw[cursor:offset], new))
        cursor = offset + len(old)
    output.append(raw[cursor:])
    result = b"".join(output)
    require(matches(result, after), "finite source postimage differs")
    return result


def validate_relation(data):
    require(type(data) is dict and set(data) == {
        "schema", "donor", "current", "historical_entries", "current_entries",
        "changes", "portability", "native_execution_qualified", "historical_tests_relabelled"},
        "finite relation envelope differs")
    require(data["schema"] == SCHEMA and data["donor"] == DONOR and data["current"] == CURRENT
            and data["native_execution_qualified"] is False
            and data["historical_tests_relabelled"] is False, "finite relation authority differs")
    old, current = data["historical_entries"], data["current_entries"]
    require(type(old) is dict and type(current) is dict and len(old) == 301 and len(current) == 363
            and set(old) <= set(current), "complete Worker/types source roster differs")
    for entries in (old, current):
        for name, row in entries.items():
            canonical(name)
            require(name.startswith(PREFIXES) and type(row) is dict
                    and set(row) == {"mode", "blob"} and row["mode"] in ("100644", "100755")
                    and type(row["blob"]) is str and len(row["blob"]) == 40
                    and bytes.fromhex(row["blob"]).hex() == row["blob"], "invalid genuine Git entry")
    modified = {name for name in old if old[name] != current[name]}
    added = set(current) - set(old)
    changes = data["changes"]
    require(type(changes) is dict and len(modified) == 18 and len(added) == 62
            and set(changes) == modified | added, "finite eighty-path delta differs")
    for name, relation in changes.items():
        kind = "modified" if name in modified else "added"
        require(relation["kind"] == kind, "source change kind differs")
        after = relation["after"]
        verify_pin(after)
        require(after["git_blob"] == current[name]["blob"]
                and after["mode"] == (int(current[name]["mode"], 8) & 0o777),
                "current content pin differs from genuine Git tree")
        if kind == "modified":
            require(set(relation) == {"kind", "before", "after", "edits"},
                    "modified relation fields differ")
            before = relation["before"]
            verify_pin(before)
            require(before["git_blob"] == old[name]["blob"]
                    and before["mode"] == (int(old[name]["mode"], 8) & 0o777),
                    "donor content pin differs from genuine Git tree")
        else:
            require(set(relation) == {"kind", "after", "payload_hex"}
                    and matches(decode_hex(relation["payload_hex"]), after),
                    "added source complete payload differs")
    inventory = data["portability"]
    require(set(inventory) == {"path", "relation", "added_packages"}
            and inventory["path"] == "config/portability-inventory-v1.json"
            and inventory["added_packages"] == [
                "trnm-generation-prepare-boundary", "trnm-pq-public-verify-bridge"],
            "finite portability relation differs")
    return data


def load_relation(directory=HERE):
    compressed, _ = read_exact(Path(directory), RELATION, 0o644)
    require(content_identity(compressed) == RELATION_IDENTITY, "committed relation archive changed")
    import io
    with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as stream:
        raw = stream.read(MAX_SOURCE_BYTES + 1)
        require(len(raw) <= MAX_SOURCE_BYTES and stream.read(1) == b"", "oversized finite relation")
    require(content_identity(raw) == RAW_IDENTITY, "complete finite relation bytes changed")
    data = validate_relation(unique_json(raw))
    epoch.verify(data, Path(directory))
    return data


def worker_entries(entries):
    require(type(entries) is dict and all(type(name) is str for name in entries), "absent actual Git map")
    return {name: value for name, value in entries.items() if name.startswith(PREFIXES)}


def bind_entry_maps(historical, current, data=None):
    data = load_relation() if data is None else validate_relation(data)
    old, actual = worker_entries(historical), worker_entries(current)
    require(old == data["historical_entries"] and actual == data["current_entries"],
            "actual complete Worker/types Git maps differ from the finite lineage")
    return {"schema": SCHEMA, "historical_commit": DONOR, "lineage_commit": CURRENT,
            "historical_entry_count": len(old), "current_entry_count": len(actual),
            "modified_paths": sorted(name for name, row in data["changes"].items() if row["kind"] == "modified"),
            "added_paths": sorted(name for name, row in data["changes"].items() if row["kind"] == "added"),
            "historical_bytes_relabelled_as_current": False, "native_execution_qualified": False}


def admit_files(historical_root, current_root, historical_entries, current_entries, data=None):
    data = load_relation() if data is None else validate_relation(data)
    proof = bind_entry_maps(historical_entries, current_entries, data)
    old_raw, before = {}, {"historical": {}, "current": {}}
    old_rows, current_rows = {}, {}
    for name, row in data["historical_entries"].items():
        raw, state = read_exact(Path(historical_root), name, int(row["mode"], 8) & 0o777)
        pin = identity(raw)
        require(pin["git_blob"] == row["blob"], "genuine historical bytes differ: " + name)
        old_raw[name], before["historical"][name], old_rows[name] = raw, state, pin
    for name, row in data["current_entries"].items():
        raw, state = read_exact(Path(current_root), name, int(row["mode"], 8) & 0o777)
        pin = identity(raw)
        require(pin["git_blob"] == row["blob"], "genuine current bytes differ: " + name)
        relation = data["changes"].get(name)
        if relation is None:
            require(raw == old_raw[name], "unchanged source differs")
        elif relation["kind"] == "modified":
            require(apply_modified(raw, relation, reverse=True) == old_raw[name]
                    and apply_modified(old_raw[name], relation) == raw, "finite bidirectional source proof differs")
        else:
            require(raw == decode_hex(relation["payload_hex"]), "complete added source differs")
        before["current"][name], current_rows[name] = state, pin
    inventory = data["portability"]
    old, old_state = read_exact(Path(historical_root), inventory["path"], inventory["relation"]["before"]["mode"])
    new, new_state = read_exact(Path(current_root), inventory["path"], inventory["relation"]["after"]["mode"])
    require(apply_modified(old, inventory["relation"]) == new
            and apply_modified(new, inventory["relation"], reverse=True) == old,
            "finite inventory inverse differs")
    left, right = unique_json(old), unique_json(new)
    require(set(left) == set(right)
            and all(left[key] == right[key] for key in left if key != "packages"),
            "non-package portability fields changed")
    additions = [row for row in right["packages"] if row not in left["packages"]]
    require([row["package"] for row in additions] == inventory["added_packages"]
            and [row for row in right["packages"] if row not in additions] == left["packages"]
            and all(row["migration_auxiliary"] is True
                    and row["consensus_authority"] is False and row["production_activation"] is False
                    for row in additions), "finite portability addition semantics differ")
    for label, root in (("historical", Path(historical_root)), ("current", Path(current_root))):
        for name, wanted in before[label].items():
            require(file_state((root / name).lstat()) == wanted, "source interval changed: " + name)
    require(file_state((Path(historical_root) / inventory["path"]).lstat()) == old_state
            and file_state((Path(current_root) / inventory["path"]).lstat()) == new_state,
            "portability interval changed")
    return {**proof, "historical_sources": old_rows, "current_sources": current_rows,
            "all_eighty_finite_changes_verified": True, "source_interval_unchanged": True,
            "portability_added_packages": additions, "original_tests_execution_claimed": False,
            "current_tests_execution_claimed": False}
