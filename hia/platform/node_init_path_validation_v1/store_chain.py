"""Exact pathname -> marker -> cleanup -> initialization -> original source chain.

The retained marker chain and every earlier inverse keep their original bytes.
This layer adds only the approved whole-store and whole-library outer inverse.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import stat
import types

ROOT = Path(__file__).absolute().parents[3]
PREFIX = "hia/platform/node_init_path_validation_v1/"
PRIOR_CHAIN = "hia/platform/node_init_marker_validation_v1/store_chain.py"
OUTER_HELPER = PREFIX + "store_original.py"
OUTER_INVERSE = PREFIX + "store_inverse.json"
SOURCE_PINS = {
    PRIOR_CHAIN: {"bytes": 11589, "sha256": "5ce20be05f9005aaabfefe29aca5fc2fa06bec15a539f48a36f55b06af36b96b"},
    OUTER_HELPER: {"bytes": 3357, "sha256": "757797c54101eb478ff91604ca0fa2ac142f7b9e5ceddc910993135676fda86d"},
    OUTER_INVERSE: {"bytes": 10877, "sha256": "59dc133bd3d770d4652302fe099bbda1e6007ab55ffba63ac42dd74cc94360ef"},
}
STORE = "trillionnium/crates/trnm-pon-node/src/store.rs"
LIBRARY = "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs"

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def _read(root, name, expected=None):
    path = root / name
    require(not Path(name).is_absolute() and Path(name).as_posix() == name
            and ".." not in Path(name).parts and path.resolve() == path,
            "pathname chain input is not canonical")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            "pathname chain input is not one regular file")
    def frame(st):
        return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size,
                st.st_mtime_ns, st.st_ctime_ns)
    raw = path.read_bytes()
    require(frame(before) == frame(path.lstat()), "pathname chain input changed while reading")
    if expected is not None:
        require(identity(raw) == expected, "pathname chain fixed input differs: " + name)
    return raw, frame(before)

def _capture(root, pins):
    raw, frames = {}, {}
    for name, expected in sorted(pins.items()):
        raw[name], frames[name] = _read(root, name, expected)
    return raw, frames

def _module(root, name, source, raw):
    module = types.ModuleType(name)
    module.__file__ = str(root / source)
    exec(compile(raw, module.__file__, "exec"), module.__dict__)
    return module

def _context(root=ROOT):
    root = Path(root)
    require(root.is_absolute() and root.resolve() == root and root.is_dir(),
            "pathname chain root is not one canonical directory")
    raw, frames = _capture(root, SOURCE_PINS)
    prior = _module(root, "_node_path_prior_chain", PRIOR_CHAIN, raw[PRIOR_CHAIN])
    prior_context = prior._context(root)
    outer = _module(root, "_node_path_outer_inverse", OUTER_HELPER, raw[OUTER_HELPER])
    info = json.loads(raw[OUTER_INVERSE])
    require(info.get("schema") == "trnm.node-init.path-validation.source-inverse.v1"
            and outer.metadata() == info, "pathname outer inverse contract differs")
    require(info["parent_store"] == prior_context["marker_info"]["current_store"]
            and info["parent_library"] == prior_context["marker_info"]["current_library"],
            "pathname and marker inverse chains do not join")
    for field, name in (("helper", prior.MARKER_ORIGINAL), ("metadata", prior.MARKER_INVERSE)):
        require(info["predecessor_outer_inverse"][field]
                == {"path": name, **prior.SOURCE_PINS[name]},
                "pathname retained inverse provenance differs")
    return {"root": root, "raw": raw, "frames": frames, "prior": prior,
            "prior_context": prior_context, "outer": outer, "info": info}

def _close(context):
    context["prior"]._close(context["prior_context"])
    raw, frames = _capture(context["root"], SOURCE_PINS)
    require(raw == context["raw"] and frames == context["frames"],
            "pathname chain source interval changed")

def _store_chain(context, raw):
    prior_raw = context["outer"].recover_store(raw)
    stages = {"path_validation": raw,
              **context["prior"]._store_chain(context["prior_context"], prior_raw)}
    require(identity(raw) == context["info"]["current_store"],
            "whole pathname store differs")
    context["prior"]._tests(raw)
    return stages

def _library_chain(context, raw):
    prior_raw = context["outer"].recover_library(raw)
    stages = {"path_validation": raw,
              **context["prior"]._library_chain(context["prior_context"], prior_raw)}
    require(identity(raw) == context["info"]["current_library"],
            "whole pathname library differs")
    return stages

def contract():
    context = _context()
    result = context["info"]
    _close(context)
    return result

def recover_original_store(raw, inverse):
    context = _context()
    require(inverse == context["info"], "pathname inverse contract content differs")
    result = _store_chain(context, raw)["original"]
    _close(context)
    return result

def read_original_store(root):
    context = _context(root)
    raw, frame = _read(context["root"], STORE, context["info"]["current_store"])
    result = _store_chain(context, raw)["original"]
    require(_read(context["root"], STORE)[1] == frame, "pathname store interval changed")
    _close(context)
    return result

def recover_initialization_library(raw):
    context = _context()
    result = _library_chain(context, raw)["initialization"]
    _close(context)
    return result

def validate_library(root):
    context = _context(root)
    raw, frame = _read(context["root"], LIBRARY, context["info"]["current_library"])
    result = {name: identity(value) for name, value in _library_chain(context, raw).items()}
    require(_read(context["root"], LIBRARY)[1] == frame, "pathname library interval changed")
    _close(context)
    return result

def current_binding(root):
    context = _context(root)
    pins = context["info"]["required_sources"]
    current, frames = _capture(context["root"], pins)
    retained_pins = {name: pin for name, pin in context["prior_context"]["marker_info"]["required_sources"].items()
                     if name not in (STORE, LIBRARY)}
    retained_current, retained_frames = _capture(context["root"], retained_pins)
    context["outer"].current_binding(context["root"])
    stores = _store_chain(context, current[STORE])
    libraries = _library_chain(context, current[LIBRARY])
    after, after_frames = _capture(context["root"], pins)
    require(after == current and after_frames == frames, "pathname consumer interval changed")
    retained_after, retained_after_frames = _capture(context["root"], retained_pins)
    require(retained_after == retained_current and retained_after_frames == retained_frames,
            "retained marker consumer interval changed")
    _close(context)
    retained = context["prior_context"]
    sources = {name: identity(raw) for name, raw in
               {**retained["raw"], **context["raw"], **retained_current, **current}.items()}
    return {
        "schema": "trnm.node-init-path.strict-source-chain.v1",
        "store_chain": {name: identity(raw) for name, raw in stores.items()},
        "library_chain": {name: identity(raw) for name, raw in libraries.items()},
        "original_tests": context["prior"].ORIGINAL_TESTS, "sources": sources,
        "original_function": {"path": context["prior"].INITIALIZATION_COMMON,
                              "name": "recover_original_store", **retained["original_function"]},
        "path_validation_projection_applied": True, "marker_projection_applied": True,
        "cleanup_projection_applied": True, "initialization_store_projection_applied": True,
        "source_interval_unchanged": True,
        "actual_accepted_node17_parent": context["info"]["actual_accepted_node17_parent"],
    }
