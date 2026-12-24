"""Exact schema -> guards -> pathname -> marker -> cleanup -> initialization chain."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import stat
import types

ROOT = Path(__file__).absolute().parents[3]
PREFIX = "hia/platform/node_init_schema_validation_v1/"
PRIOR_CHAIN = "hia/platform/node_init_guard_validation_v1/store_chain.py"
OUTER_HELPER = PREFIX + "store_original.py"
OUTER_INVERSE = PREFIX + "store_inverse.json"
SOURCE_PINS = {
    PRIOR_CHAIN: {"bytes": 8097, "sha256": "265ad2681504510ce3a434c2fbc8985ba7ac23d27c3c16e7fe361111a226bb92"},
    OUTER_HELPER: {"bytes": 1622, "sha256": "12c912a53f3c05f303a4fb9924a0b73c1c649b6255a86b4e7d93512ed7d26a87"},
    OUTER_INVERSE: {"bytes": 20477, "sha256": "1f62361545c50fe6c30d2b653e2f9633d9f79b2152cfb3ff305be2e11290f207"},
    PREFIX + "CONTRACT.md": {"bytes": 7499, "sha256": "14947d8508e48992d7efcf0f531d6227b35869e7bea681b11a8fe3b4005cffee"},
}
STORE = "trillionnium/crates/trnm-pon-node/src/store.rs"
LIBRARY = "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs"
ORIGINAL_TESTS = {"bytes": 17519, "sha256": "bd964d320f797adab4cc1cf8adbbdf2be13d98053c9bc7013ce57f799c94eb2b"}

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def _read(root, name, expected=None):
    path = root / name
    require(not Path(name).is_absolute() and Path(name).as_posix() == name
            and ".." not in Path(name).parts and path.resolve() == path,
            "schema chain input is not canonical")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            "schema chain input is not one regular file")
    def frame(st):
        return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size,
                st.st_mtime_ns, st.st_ctime_ns)
    raw = path.read_bytes()
    require(frame(before) == frame(path.lstat()), "schema chain input changed while reading")
    if expected is not None:
        require(identity(raw) == expected, "schema chain fixed input differs: " + name)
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
            "schema chain root is not one canonical directory")
    raw, frames = _capture(root, SOURCE_PINS)
    prior = _module(root, "_node_schema_prior_chain", PRIOR_CHAIN, raw[PRIOR_CHAIN])
    prior_context = prior._context(root)
    outer = _module(root, "_node_schema_outer_inverse", OUTER_HELPER, raw[OUTER_HELPER])
    info = json.loads(raw[OUTER_INVERSE])
    require(info.get("schema") == "trnm.node-init-schema.store-inverse.v1"
            and outer.contract() == info, "schema outer inverse contract differs")
    require(info["original"] == prior_context["info"]["current"]
            and info["library"]["original"] == prior_context["info"]["library"]["current"],
            "schema and guard inverse chains do not join")
    require(info["original_initialization_test_module"] == ORIGINAL_TESTS
            and prior.ORIGINAL_TESTS == ORIGINAL_TESTS,
            "schema and retained original test identities differ")
    return {"root": root, "raw": raw, "frames": frames, "prior": prior,
            "prior_context": prior_context, "outer": outer, "info": info}

def _close(context):
    context["prior"]._close(context["prior_context"])
    raw, frames = _capture(context["root"], SOURCE_PINS)
    require(raw == context["raw"] and frames == context["frames"],
            "schema chain source interval changed")

def _store_chain(context, raw):
    prior_raw = context["outer"].recover_store(raw)
    stages = {"initialization_schema": raw,
              **context["prior"]._store_chain(context["prior_context"], prior_raw)}
    require(identity(raw) == context["info"]["current"], "whole schema store differs")
    context["prior_context"]["prior_context"]["prior"]._tests(raw)
    return stages

def _library_chain(context, raw):
    prior_raw = context["outer"].recover_library(raw)
    stages = {"initialization_schema": raw,
              **context["prior"]._library_chain(context["prior_context"], prior_raw)}
    require(identity(raw) == context["info"]["library"]["current"], "whole schema library differs")
    return stages

def contract():
    context = _context()
    result = context["info"]
    _close(context)
    return result

def recover_original_store(raw, inverse):
    context = _context()
    require(inverse == context["info"], "schema inverse contract content differs")
    result = _store_chain(context, raw)["original"]
    _close(context)
    return result

def read_original_store(root):
    context = _context(root)
    raw, frame = _read(context["root"], STORE, context["info"]["current"])
    result = _store_chain(context, raw)["original"]
    require(_read(context["root"], STORE)[1] == frame, "schema store interval changed")
    _close(context)
    return result

def recover_initialization_library(raw):
    context = _context()
    result = _library_chain(context, raw)["initialization"]
    _close(context)
    return result

def validate_library(root):
    context = _context(root)
    raw, frame = _read(context["root"], LIBRARY, context["info"]["library"]["current"])
    result = {name: identity(value) for name, value in _library_chain(context, raw).items()}
    require(_read(context["root"], LIBRARY)[1] == frame, "schema library interval changed")
    _close(context)
    return result

def current_binding(root):
    context = _context(root)
    guard_context = context["prior_context"]
    path_context = guard_context["prior_context"]
    marker_context = path_context["prior_context"]
    current_pins = {STORE: context["info"]["current"],
                    LIBRARY: context["info"]["library"]["current"],
                    **context["info"]["source_bindings"]}
    current, current_frames = _capture(context["root"], current_pins)
    retained_pins = {
        name: pin for name, pin in {
            **marker_context["marker_info"]["required_sources"],
            **path_context["info"]["required_sources"],
            **guard_context["info"]["source_bindings"],
        }.items() if name not in (STORE, LIBRARY)
    }
    retained, retained_frames = _capture(context["root"], retained_pins)
    stores = _store_chain(context, current[STORE])
    libraries = _library_chain(context, current[LIBRARY])
    require(_capture(context["root"], current_pins) == (current, current_frames),
            "schema consumer interval changed")
    require(_capture(context["root"], retained_pins) == (retained, retained_frames),
            "retained ordinary consumer interval changed")
    _close(context)
    sources = {name: identity(raw) for name, raw in {
        **marker_context["raw"], **path_context["raw"], **guard_context["raw"], **context["raw"],
        **retained, **current,
    }.items()}
    marker = path_context["prior"]
    return {
        "schema": "trnm.node-init-schema.strict-source-chain.v1",
        "store_chain": {name: identity(raw) for name, raw in stores.items()},
        "library_chain": {name: identity(raw) for name, raw in libraries.items()},
        "original_tests": ORIGINAL_TESTS, "sources": sources,
        "original_function": {"path": marker.INITIALIZATION_COMMON,
                              "name": "recover_original_store", **marker_context["original_function"]},
        "schema_projection_applied": True, "guard_projection_applied": True,
        "path_validation_projection_applied": True,
        "marker_projection_applied": True, "cleanup_projection_applied": True,
        "initialization_store_projection_applied": True,
        "source_interval_unchanged": True,
        "actual_accepted_node19_parent": context["info"]["actual19_parent"],
        "actual19_receipt": context["info"]["actual19_receipt"],
    }
