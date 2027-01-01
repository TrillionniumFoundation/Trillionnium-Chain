"""A finite M05 v3 source relation; this module does not emit or execute native code."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import stat

ROOT = Path(__file__).resolve().parents[2]
RELATION = "hia/tests/mempool_current_source_epoch_v3.json"
RELATION_BYTES = 25779
RELATION_SHA256 = "841c7b3605c75b69853dcee8c321aab27714745d49d5733b0f7fdd71e6e26a2f"
REGISTRY = "hia/components.json"
FIELDS = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid",
          "st_size", "st_mtime_ns", "st_ctime_ns")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def git_blob(raw):
    return hashlib.sha1(("blob " + str(len(raw)) + "\0").encode() + raw).hexdigest()


def state(value):
    return tuple(getattr(value, field) for field in FIELDS)


def physical(path):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path,
            "M05 v3 input must be a canonical path")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and before.st_size <= 16 * 1024 * 1024, "M05 v3 input physical type differs")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        opened = os.fstat(stream.fileno())
        require(state(before) == state(opened), "M05 v3 input changed before read")
        raw = stream.read(before.st_size + 1)
        require(state(opened) == state(os.fstat(stream.fileno())),
                "M05 v3 input changed during read")
    require(path.resolve(strict=True) == path and state(before) == state(path.lstat())
            and len(raw) == before.st_size, "M05 v3 path interval differs")
    return raw, {**identity(raw), "mode": stat.S_IMODE(before.st_mode), "physical": state(before)}


def read(path):
    return physical(path)[0]


def pin(path):
    return physical(path)[1]


def unchanged(root, before):
    for name, expected in before.items():
        require(pin(Path(root) / name) == expected, "M05 v3 source physical interval changed: " + name)


def load_relation(root=ROOT):
    raw, observed = physical(Path(root) / RELATION)
    require(identity(raw) == {"bytes": RELATION_BYTES, "sha256": RELATION_SHA256}
            and observed["mode"] == 0o644, "M05 v3 relation pin differs")
    value = json.loads(raw)
    require(value["schema"] == "trnm.mempool-current-source-epoch.v3",
            "M05 v3 relation schema differs")
    original, added, complete = (value[key] for key in
        ("original_source_roster", "supplemental_source_roster", "complete_source_roster"))
    require(original == sorted(set(original)) and len(original) == 91
            and added == sorted(set(added)) and not set(original).intersection(added)
            and complete == sorted(set(original) | set(added))
            and value["complete_source_count"] == len(complete),
            "M05 v3 exact source roster differs")
    require(value["additional_pairs"] == [["durable", REGISTRY], ["typed", REGISTRY]]
            and len(value["original_allowed_pairs"]) == 11
            and value["allowed_pairs"] == sorted(value["original_allowed_pairs"] + value["additional_pairs"])
            and len(value["allowed_pairs"]) == 13, "M05 v3 exact pair relation differs")
    return value, observed


def relation(root=ROOT):
    return load_relation(root)[0]


def registry_document(root=ROOT, data=None):
    data = relation(root) if data is None else data
    expected = data["shared_registry_relation"]
    raw, observed = physical(Path(root) / expected["path"])
    require(identity(raw) == {key: expected[key] for key in ("bytes", "sha256")}
            and observed["mode"] == 0o644, "M05 v3 shared registry relation differs")
    result = json.loads(raw)
    require(result["schema"] == expected["schema"] and result["registry"]["path"] == REGISTRY,
            "M05 v3 shared registry owner differs")
    return result, observed


def patch(raw, operations, *, reverse=False):
    result = raw
    for operation in (reversed(operations) if reverse else operations):
        old = operation["before"].encode()
        new = operation["after"].encode()
        before, after = (new, old) if reverse else (old, new)
        require(result.count(before) == operation["count"], "M05 v3 finite edit occurrence differs")
        result = result.replace(before, after)
    return result


def restore_registry(raw, root=ROOT):
    shared, _ = registry_document(root)
    spec = shared["registry"]
    require(identity(raw) == {key: spec["after"][key] for key in ("bytes", "sha256")}
            and git_blob(raw) == spec["after"]["git_blob"],
            "M05 v3 registry successor differs")
    operations = [{"before": old, "after": new, "count": 1} for old, new in spec["patches"]]
    require(len(operations) == 1, "M05 v3 registry relation must have one exact edit")
    restored = patch(raw, operations, reverse=True)
    require(identity(restored) == {key: spec["before"][key] for key in ("bytes", "sha256")}
            and git_blob(restored) == spec["before"]["git_blob"]
            and patch(restored, operations) == raw, "M05 v3 complete registry inverse differs")
    return restored


def restore_caller(name, raw, root=ROOT):
    data = relation(root)
    require(name in data["callers"], "M05 v3 caller is not declared")
    spec = data["callers"][name]
    require(identity(raw) == {key: spec["after"][key] for key in ("bytes", "sha256")},
            "Complete current M05 v3 selector source required")
    restored = patch(raw, spec["patches"], reverse=True)
    require(identity(restored) == {key: spec["before"][key] for key in ("bytes", "sha256")}
            and patch(restored, spec["patches"]) == raw, "M05 v3 complete caller inverse differs")
    start = raw.index(b"mod selected {")
    require(identity(raw[start:]) == spec["retained_selected_suffix"],
            "Retained M05 selected guard changed")
    require(raw[start:] == restored[restored.index(b"mod selected {"):],
            "Retained M05 selected guard bytes changed")
    return restored


def derive_case(name, root=ROOT):
    data = relation(root)
    require(name in data["inherited_case_derivations"], "M05 v3 case source is not declared")
    spec = data["inherited_case_derivations"][name]
    raw = read(Path(root) / spec["origin"])
    require(identity(raw) == spec["before"], "Complete original M05 case source differs")
    result = patch(raw, spec["patches"])
    require(identity(result) == spec["after"] and patch(result, spec["patches"], reverse=True) == raw,
            "Complete inherited M05 case relation differs")
    return result


def verify_cases(root=ROOT):
    root = Path(root)
    data, first = load_relation(root)
    names = sorted({RELATION, *(data["inherited_case_derivations"]),
        *(row["origin"] for row in data["inherited_case_derivations"].values())})
    before = {name: pin(root / name) for name in names}
    require(before[RELATION] == first, "M05 v3 case relation changed")
    require(all(row["mode"] == 0o644 for row in before.values()), "M05 v3 inherited case mode differs")
    for name in data["inherited_case_derivations"]:
        require(read(root / name) == derive_case(name, root), "Complete inherited M05 case source differs: " + name)
    unchanged(root, before)
    return before


def source_names(root=ROOT):
    return relation(root)["complete_source_roster"]


def verify(root=ROOT):
    root = Path(root)
    data, first = load_relation(root)
    names = sorted({RELATION, data["predecessor_manifest"]["path"],
                    data["shared_registry_relation"]["path"], *data["original_source_roster"]})
    observed, raws = {}, {}
    for name in names:
        raws[name], observed[name] = physical(root / name)
    require(observed[RELATION] == first, "M05 v3 relation interval differs")
    require(all(row["mode"] == 0o644 for row in observed.values()), "M05 v3 source mode differs")
    predecessor = data["predecessor_manifest"]
    raw = raws[predecessor["path"]]
    require(identity(raw) == {key: predecessor[key] for key in ("bytes", "sha256")},
            "Complete retained M05 v2 publication differs")
    old = {}
    for line in raw.decode().splitlines():
        if not line.startswith("source "):
            continue
        tag, size, sha, name = line.split(" ", 3)
        require(name not in old and size == str(int(size)), "Retained M05 v2 source row differs")
        old[name] = {"bytes": int(size), "sha256": sha}
    require(list(old) == data["original_source_roster"], "Complete retained M05 v2 roster differs")
    shared, shared_pin = registry_document(root, data)
    require(shared_pin == observed[data["shared_registry_relation"]["path"]],
            "M05 v3 shared registry interval differs")
    registry_old = restore_registry(raws[REGISTRY], root)
    require(identity(registry_old) == old[REGISTRY], "M05 v3 registry does not restore original current input")
    for name, expected in old.items():
        current = raws[name]
        if name == REGISTRY:
            restored = registry_old
        elif name in data["callers"]:
            restored = restore_caller(name, current, root)
        else:
            restored = current
        require(identity(restored) == expected, "Retained M05 v2 source changed outside exact epoch: " + name)
    for name, expected in data["retained_guard_sha256"].items():
        raw = raws[name]
        require(hashlib.sha256(raw[raw.index(b"mod selected {"):]).hexdigest() == expected,
                "Retained M05 selected guard body changed")
    unchanged(root, observed)
    return {"schema": "trnm.mempool-current-source-epoch-verification.v3",
            "status": "PASS_EXACT_CURRENT_M05_SOURCE_EPOCH",
            "original_sources": 91, "complete_sources": data["complete_source_count"],
            "finite_pairs": data["allowed_pairs"], "shared_registry_relation": data["shared_registry_relation"],
            "observed": observed, "native_qualified": False, "production_activation": False}
