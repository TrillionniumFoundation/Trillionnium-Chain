"""Strict outer source inverse for the marker-intake HIA state owner."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import stat

INVERSE_ID = {'bytes': 17256, 'sha256': '18ffa1fdaccaeff3aad50debee4d0daa9450b6727debe914aa790b3302ee14aa'}
STORE = "trillionnium/crates/trnm-pon-node/src/store.rs"
LIBRARY = "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs"

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def regular(path):
    path = Path(path)
    require(path.is_absolute() and not any(p.is_symlink() for p in (path, *path.parents)),
            "noncanonical marker-validation source")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            "nonregular marker-validation source")
    raw = path.read_bytes()
    after = path.lstat()
    require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns) ==
            (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns),
            "marker-validation source changed while reading")
    return raw

def metadata():
    raw = regular(Path(__file__).resolve().with_name("store_inverse.json"))
    require(identity(raw) == INVERSE_ID, "marker-validation inverse identity differs")
    return json.loads(raw)

def region(row, which):
    raw = bytes.fromhex(row[which]["hex"])
    require(identity(raw) == row[which]["identity"], "marker-validation region identity differs")
    return raw

def replace_one(raw, before, after):
    require(raw.count(before) == 1, "marker-validation current region is not unique")
    return raw.replace(before, after, 1)

def recover_store(raw):
    meta = metadata()
    require(identity(raw) == meta["current_store"], "current marker-validation store differs")
    for key in ("marker", "caller"):
        row = meta["regions"][key]
        raw = replace_one(raw, region(row,"current"), region(row,"parent"))
    require(identity(raw) == meta["parent_store"], "marker-validation complete parent store differs")
    return raw

def recover_library(raw):
    meta = metadata()
    require(identity(raw) == meta["current_library"], "current marker-validation library differs")
    raw = replace_one(raw, bytes.fromhex(meta["library_addition"]["hex"]), b"")
    require(identity(raw) == meta["parent_library"], "marker-validation complete parent library differs")
    return raw

def current_binding(root):
    root = Path(root).resolve()
    meta = metadata()
    sources = {}
    for name, expected in meta["required_sources"].items():
        path = Path(name)
        require(not path.is_absolute() and ".." not in path.parts and path.as_posix() == name,
                "noncanonical marker-validation relative source")
        sources[name] = identity(regular(root / name))
        require(sources[name] == expected, "marker-validation bound source differs: " + name)
    old_store = recover_store(regular(root / STORE))
    old_library = recover_library(regular(root / LIBRARY))
    return {"schema":"trnm.node-init.marker-validation.original-binding.v1",
            "marker_validation_projection_applied":True, "sources":sources,
            "parent_store":identity(old_store), "parent_library":identity(old_library)}
