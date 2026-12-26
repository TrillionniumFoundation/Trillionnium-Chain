"""Exact, source-only inverse for the ordinary directory metadata snapshot.

This recovers an explicitly prepared composition. It does not admit a Git
parent, execute the leaf, or install any source or archive.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import stat

ROOT = Path(__file__).resolve().parents[3]
INVERSE_PATH = "hia/platform/node_directory_metadata_statx_v1/consumer_inverse.json"
INVERSE_IDENTITY = {'bytes': 17218, 'sha256': '809eb009cc41dd02a4d3a54e393417a49aea2bde99222dbf95b1ad7859fb8553'}

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def require(value, message):
    if not value:
        raise ValueError(message)

def regular(path, mode=0o644):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path, "canonical source path required")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and stat.S_IMODE(before.st_mode) == mode, "single regular source and exact mode required")
    raw = path.read_bytes()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    require(all(getattr(before, key) == getattr(after, key) for key in fields),
            "source changed during immutable read")
    return raw

def contract(root=ROOT):
    raw = regular(Path(root) / INVERSE_PATH)
    require(identity(raw) == INVERSE_IDENTITY, "directory metadata inverse identity differs")
    value = json.loads(raw)
    require(value["schema"] == "trnm.node-directory-metadata-statx.consumer-inverse.v1"
            and value["actual_published_parent"] is None
            and set(value["consumers"]) == {"store", "library"},
            "directory metadata source-only inverse scope differs")
    return value

def forward_source(prior, role="store", *, root=ROOT):
    row = contract(root)["consumers"][role]
    require(isinstance(prior, bytes) and identity(prior) == row["prior"],
            "complete prepared directory metadata predecessor differs")
    current = prior
    for edit in sorted(row["edits"], key=lambda item: item["prior_offset"], reverse=True):
        old = bytes.fromhex(edit["before_hex"])
        new = bytes.fromhex(edit["after_hex"])
        at = edit["prior_offset"]
        require(type(at) is int and at >= 0 and current[at:at + len(old)] == old
                and prior.count(old) == 1, "directory metadata forward edit differs")
        current = current[:at] + new + current[at + len(old):]
    require(identity(current) == row["current"], "complete current directory metadata source differs")
    return current

def recover_source(current, role="store", *, root=ROOT):
    value = contract(root)
    require(role in value["consumers"], "unknown directory metadata consumer")
    row = value["consumers"][role]
    require(isinstance(current, bytes) and identity(current) == row["current"],
            "not the complete fixed directory metadata source")
    prior = current
    for edit in sorted(row["edits"], key=lambda item: item["current_offset"], reverse=True):
        old = bytes.fromhex(edit["before_hex"])
        new = bytes.fromhex(edit["after_hex"])
        at = edit["current_offset"]
        require(type(at) is int and at >= 0 and prior[at:at + len(new)] == new
                and current.count(new) == 1, "directory metadata inverse edit differs")
        prior = prior[:at] + old + prior[at + len(new):]
    require(identity(prior) == row["prior"], "complete directory metadata prepared predecessor differs")
    require(forward_source(prior, role, root=root) == current, "directory metadata inverse round trip differs")
    return prior

def source_binding(root=ROOT):
    root = Path(root)
    value = contract(root)
    sources = {}
    modes = {}
    for role, row in value["consumers"].items():
        raw = regular(root / row["path"], row["mode"])
        require(identity(raw) == row["current"], "directory metadata current consumer differs")
        recover_source(raw, role, root=root)
        sources[row["path"]] = identity(raw)
        modes[row["path"]] = row["mode"]
    for name, wanted in value["leaf_sources"].items():
        raw = regular(root / name, value["leaf_modes"][name])
        require(identity(raw) == wanted, "directory metadata leaf source differs: " + name)
        sources[name] = identity(raw)
        modes[name] = value["leaf_modes"][name]
    return {
        "schema": "trnm.node-directory-metadata-statx.consumer-binding.v1",
        "sources": sources, "source_modes": modes,
        "inverse": {"path": INVERSE_PATH, "identity": INVERSE_IDENTITY},
        "complete_store_and_library_inverse_verified": True,
        "actual_published_parent": None,
        "source_only_prepared_composition": True,
        "product_qualification_claim": False,
    }
