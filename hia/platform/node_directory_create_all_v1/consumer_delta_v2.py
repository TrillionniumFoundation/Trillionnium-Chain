"""Exact mkdir-call delta after an admitted PathExists21-plus-permissions parent.

This module only checks and transforms complete source bytes. It is not the
Git/capture/post admission authority and never installs or publishes a source.
The frozen pending contract refuses all bound operations until a new, explicitly
reviewed contract and this module's matching identity bind the actual parent.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import re
import stat

ROOT = Path(__file__).resolve().parents[3]
DELTA_PATH = "hia/platform/node_directory_create_all_v1/consumer_delta_v2.json"
DELTA_IDENTITY = {'bytes': 6695, 'sha256': 'f4cf890e53b8973e9ee7de1eca02a2d170c9251ddf930b205b0c140a08615a97'}

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def require(value, message):
    if not value:
        raise ValueError(message)

def regular(path):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path, "canonical source path required")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "single regular source required")
    raw = path.read_bytes()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    require(all(getattr(before, key) == getattr(after, key) for key in fields),
            "source changed during immutable read")
    return raw

def bound_contract(root=ROOT):
    raw = regular(Path(root) / DELTA_PATH)
    require(identity(raw) == DELTA_IDENTITY, "directory-create-all consumer delta identity differs")
    value = json.loads(raw)
    require(value["schema"] == "trnm.node-directory-create-all.consumer-delta.v2"
            and value["required_parent_stage"] == "PathExists21 plus directory permissions"
            and value["required_parent_leaf_namespaces"] == ["node_path_exists_v1", "node_directory_permissions_v1"]
            and value["parent_directory_member_count"] == 2
            and set(value["consumers"]) == {"store", "library"},
            "directory-create-all consumer parent scope differs")
    require(value["status"] == "BOUND_TO_ACTUAL_PUBLISHED_PATHEXISTS21_WITH_PERMISSIONS"
            and value["pending_fields"] == [],
            "actual published PathExists21 plus permissions parent is not bound")
    parent = value["actual_published_parent"]
    require(isinstance(parent, dict)
            and isinstance(parent.get("commit"), str)
            and re.fullmatch(r"[0-9a-f]{40}", parent["commit"])
            and isinstance(parent.get("tree"), str)
            and re.fullmatch(r"[0-9a-f]{40}", parent["tree"]),
            "actual parent commit/tree must be explicit")
    require(value["parent_qualification_evidence"] is not None,
            "independent actual parent qualification evidence is absent")
    prior = {}; current = {}
    for role, row in value["consumers"].items():
        require(type(row["offset"]) is int and row["offset"] >= 0 and row["mode"] == 0o644,
                "actual parent edit position/mode is absent")
        for key in ("parent", "current"):
            pin = row[key]
            require(isinstance(pin, dict) and set(pin) == {"bytes", "sha256"}
                    and type(pin["bytes"]) is int and pin["bytes"] > 0
                    and isinstance(pin["sha256"], str)
                    and re.fullmatch(r"[0-9a-f]{64}", pin["sha256"]),
                    "complete actual source identity is absent")
        prior[row["path"]] = {**row["parent"], "mode": row["mode"]}
        current[row["path"]] = {**row["current"], "mode": row["mode"]}
    require(value["future_parent_consumers"] == prior
            and value["future_current_consumers"] == current,
            "actual consumer source maps differ")
    return value

def _splice(raw, row, direction):
    require(type(raw) is bytes, "complete source bytes required")
    forward = direction == "forward"
    require(direction in ("forward", "inverse"), "unknown direction")
    from_pin, to_pin = (row["parent"], row["current"]) if forward else (row["current"], row["parent"])
    old = bytes.fromhex(row["edit"]["before_hex"])
    new = bytes.fromhex(row["edit"]["after_hex"])
    before, after = (old, new) if forward else (new, old)
    at = row["offset"]
    require(identity(raw) == from_pin, "complete bound source identity differs")
    require(raw.count(before) == 1 and raw[at:at + len(before)] == before,
            "exact unique consumer delta range differs")
    result = raw[:at] + after + raw[at + len(before):]
    require(identity(result) == to_pin, "complete transformed source identity differs")
    require(result[:at] == raw[:at]
            and result[at + len(after):] == raw[at + len(before):]
            and result.count(after) == 1,
            "unrelated actual parent source changed")
    require(result[:at] + before + result[at + len(after):] == raw,
            "complete source delta inverse differs")
    return result

def from_actual_parent(parent_source, role="store", *, root=ROOT):
    value = bound_contract(root)
    require(role in value["consumers"], "unknown consumer role")
    return _splice(parent_source, value["consumers"][role], "forward")

def recover_actual_parent(current_source, role="store", *, root=ROOT):
    value = bound_contract(root)
    require(role in value["consumers"], "unknown consumer role")
    return _splice(current_source, value["consumers"][role], "inverse")

def source_binding(root=ROOT):
    root = Path(root)
    value = bound_contract(root)
    sources = {}; modes = {}
    recovered = {}
    for role, row in value["consumers"].items():
        path = root / row["path"]
        raw = regular(path)
        require(stat.S_IMODE(path.lstat().st_mode) == row["mode"], "actual source mode differs")
        prior = _splice(raw, row, "inverse")
        require(_splice(prior, row, "forward") == raw, "full source roundtrip differs")
        sources[row["path"]] = identity(raw)
        modes[row["path"]] = row["mode"]
        recovered[row["path"]] = identity(prior)
    for relative, pin in value["leaf_sources"].items():
        raw = regular(root / relative)
        require(identity(raw) == pin, "directory-create-all leaf source differs: " + relative)
        mode = stat.S_IMODE((root / relative).lstat().st_mode)
        require(mode == value["leaf_modes"][relative] == 0o644, "directory-create-all leaf mode differs")
        sources[relative] = identity(raw)
        modes[relative] = mode
    return {
        "schema": "trnm.node-directory-create-all.consumer-delta-binding.v2",
        "sources": sources, "source_modes": modes,
        "recovered_parent_consumers": recovered,
        "declared_parent": value["actual_published_parent"],
        "parent_qualification_evidence": value["parent_qualification_evidence"],
        "delta": {"path": DELTA_PATH, "identity": DELTA_IDENTITY},
        "complete_parent_prefix_and_suffix_preserved": True,
        "full_source_roundtrip_verified": True,
        "independent_published_parent_admission_required": True,
        "git_capture_post_parent_admission_performed_here": False,
        "product_qualification_claim": False,
    }
