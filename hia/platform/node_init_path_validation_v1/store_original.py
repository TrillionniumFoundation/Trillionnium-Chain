"""Strict outer source inverse for the initialization pathname HIA verdict."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import stat

INVERSE_ID = {'bytes': 10877, 'sha256': '59dc133bd3d770d4652302fe099bbda1e6007ab55ffba63ac42dd74cc94360ef'}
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
            "noncanonical path-validation source")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            "nonregular path-validation source")
    raw = path.read_bytes()
    after = path.lstat()
    require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns) ==
            (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns),
            "path-validation source changed while reading")
    return raw

def metadata():
    raw = regular(Path(__file__).resolve().with_name("store_inverse.json"))
    require(identity(raw) == INVERSE_ID, "path-validation inverse identity differs")
    return json.loads(raw)

def region(row, which):
    raw = bytes.fromhex(row[which]["hex"])
    require(identity(raw) == row[which]["identity"], "path-validation region identity differs")
    return raw

def replace_one(raw, before, after):
    require(raw.count(before) == 1, "path-validation current region is not unique")
    return raw.replace(before, after, 1)

def recover_store(raw):
    meta = metadata()
    require(identity(raw) == meta["current_store"], "current path-validation store differs")
    for key in ("metadata", "first_loop", "second_loop"):
        row = meta["regions"][key]
        raw = replace_one(raw, region(row,"current"), region(row,"parent"))
    require(identity(raw) == meta["parent_store"], "path-validation complete parent store differs")
    return raw

def recover_library(raw):
    meta = metadata()
    require(identity(raw) == meta["current_library"], "current path-validation library differs")
    raw = replace_one(raw, bytes.fromhex(meta["library_addition"]["hex"]), b"")
    require(identity(raw) == meta["parent_library"], "path-validation complete parent library differs")
    return raw

def current_binding(root):
    root = Path(root).resolve()
    meta = metadata()
    sources = {}
    for name, expected in meta["required_sources"].items():
        path = Path(name)
        require(not path.is_absolute() and ".." not in path.parts and path.as_posix() == name,
                "noncanonical path-validation relative source")
        sources[name] = identity(regular(root / name))
        require(sources[name] == expected, "path-validation bound source differs: " + name)
    old_store = recover_store(regular(root / STORE))
    old_library = recover_library(regular(root / LIBRARY))
    return {"schema":"trnm.node-init.path-validation.original-binding.v1",
            "path_validation_projection_applied":True, "sources":sources,
            "parent_store":identity(old_store), "parent_library":identity(old_library)}
