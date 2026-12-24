"""Strict marker -> cleanup -> initialization -> original source recovery.

Every retained inverse module and metadata file stays byte-exact. The earliest
store inverse function is loaded from its pinned original source definition.
No temporary projected checkout or alternate inverse is accepted.
"""
from __future__ import annotations
import ast
import hashlib
import json
from pathlib import Path
import stat
import types

SOURCE_PINS = {
  "hia/platform/node_init_cleanup_v1/store_inverse.json": {
    "bytes": 3708,
    "sha256": "acef5f83dbaf2600b7441d26725d14b69c14a46ede5d6d90003af37e74eb3425"
  },
  "hia/platform/node_init_cleanup_v1/store_original.py": {
    "bytes": 3154,
    "sha256": "69170f9dbe334a1f92856ba808476e917ce2306df7a9303ed76a2bc1a2b5e962"
  },
  "hia/platform/node_init_io_v1/qualification_common.py": {
    "bytes": 34597,
    "sha256": "54d83811fb73108211f1b104ddb099ae808365c2eed740d683ceca2eaf0b79a1"
  },
  "hia/platform/node_init_io_v1/store_inverse.json": {
    "bytes": 12442,
    "sha256": "a71ba3908021509f8eb5ea616d96917c5add03949366b2540125712a3ccf058f"
  },
  "hia/platform/node_init_marker_validation_v1/store_inverse.json": {
    "bytes": 17256,
    "sha256": "18ffa1fdaccaeff3aad50debee4d0daa9450b6727debe914aa790b3302ee14aa"
  },
  "hia/platform/node_init_marker_validation_v1/store_original.py": {
    "bytes": 3358,
    "sha256": "c428e743e85deba67c37b004f58ed0bd40079372c6541b9d27734d7febcb927b"
  }
}

ROOT = Path(__file__).absolute().parents[3]
STORE = "trillionnium/crates/trnm-pon-node/src/store.rs"
LIBRARY = "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs"
MARKER_ORIGINAL = "hia/platform/node_init_marker_validation_v1/store_original.py"
MARKER_INVERSE = "hia/platform/node_init_marker_validation_v1/store_inverse.json"
CLEANUP_ORIGINAL = "hia/platform/node_init_cleanup_v1/store_original.py"
CLEANUP_INVERSE = "hia/platform/node_init_cleanup_v1/store_inverse.json"
INITIALIZATION_COMMON = "hia/platform/node_init_io_v1/qualification_common.py"
INITIALIZATION_INVERSE = "hia/platform/node_init_io_v1/store_inverse.json"
ORIGINAL_STORE = {"bytes": 394623, "sha256": "9d79fd3c37db4a664d0a01b89e943276e07d2800cc64cb4986a1452ccf8fb820"}
ORIGINAL_TESTS = {"bytes": 17519, "sha256": "bd964d320f797adab4cc1cf8adbbdf2be13d98053c9bc7013ce57f799c94eb2b"}
TEST_MARKER = b"#[cfg(test)]\nmod init_marker_tests {"

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def require(condition, diagnostic):
    if not condition:
        raise ValueError(diagnostic)

def _directory(root):
    root = Path(root)
    require(root.is_absolute() and root.resolve() == root and root.is_dir(),
            "source-chain root is not one canonical directory")
    return root

def _read(root, name, expected=None):
    path = root / name
    require(not Path(name).is_absolute() and Path(name).as_posix() == name
            and ".." not in Path(name).parts and path.resolve() == path,
            "source-chain path is not canonical")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
            "source-chain input is not one regular file: " + name)
    def frame(st):
        return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size,
                st.st_mtime_ns, st.st_ctime_ns)
    raw = path.read_bytes()
    after = path.lstat()
    require(frame(before) == frame(after), "source-chain input changed while reading: " + name)
    if expected is not None:
        require(identity(raw) == expected, "source-chain fixed input differs: " + name)
    return raw, frame(after)

def _capture(root, pins=SOURCE_PINS):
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
    root = _directory(root)
    raw, frames = _capture(root)
    marker_info, cleanup_info, initialization_info = (
        json.loads(raw[name]) for name in (MARKER_INVERSE, CLEANUP_INVERSE, INITIALIZATION_INVERSE))
    require(marker_info.get("schema") == "trnm.node-init.marker-validation.source-inverse.v1"
            and cleanup_info.get("schema") == "trnm.node-init-cleanup.store-inverse.v2"
            and initialization_info.get("schema") == "trnm.node-init-io.store-inverse.v1",
            "retained source-chain schemas differ")
    require(marker_info["parent_store"] == cleanup_info["selected"]
            and cleanup_info["parent"] == initialization_info["current"]
            and initialization_info["original"] == ORIGINAL_STORE,
            "retained whole-store inverse chain does not join")
    require(marker_info["parent_library"] == cleanup_info["library"]["selected"],
            "retained whole-library inverse chain does not join")
    require(cleanup_info["parent_inverse"] == {
        "path": INITIALIZATION_INVERSE, "identity": SOURCE_PINS[INITIALIZATION_INVERSE]},
        "cleanup no longer names the exact initialization inverse")
    marker = _module(root, "_node_marker_original_chain", MARKER_ORIGINAL, raw[MARKER_ORIGINAL])
    cleanup = _module(root, "_node_cleanup_original_chain", CLEANUP_ORIGINAL, raw[CLEANUP_ORIGINAL])
    require(marker.metadata() == marker_info and cleanup.contract() == cleanup_info,
            "retained inverse module observed different metadata")
    original_text = raw[INITIALIZATION_COMMON].decode("utf-8")
    tree = ast.parse(original_text, filename=str(root / INITIALIZATION_COMMON))
    definitions = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                   and node.name == "recover_original_store"]
    require(len(definitions) == 1 and not definitions[0].decorator_list,
            "original initialization inverse function is not unique")
    function_source = ast.get_source_segment(original_text, definitions[0])
    require(function_source is not None, "original initialization inverse source is unavailable")
    scope = {"identity": identity, "require": require}
    # Compile only the untouched definition from the pinned original common.
    # This does not import its qualifier/process environment or alter globals.
    exec(compile(ast.Module(body=definitions, type_ignores=[]),
                 str(root / INITIALIZATION_COMMON), "exec"), scope)
    return {"root": root, "raw": raw, "frames": frames,
            "marker_info": marker_info, "cleanup_info": cleanup_info,
            "initialization_info": initialization_info, "marker": marker, "cleanup": cleanup,
            "original": scope["recover_original_store"],
            "original_function": identity(function_source.encode("utf-8"))}

def _close(context):
    raw, frames = _capture(context["root"])
    require(raw == context["raw"] and frames == context["frames"],
            "source-chain input interval changed")

def _tests(raw):
    require(raw.count(TEST_MARKER) == 1, "source-chain initialization tests are not unique")
    offset = raw.index(TEST_MARKER)
    require(identity(raw[offset:offset + ORIGINAL_TESTS["bytes"]]) == ORIGINAL_TESTS,
            "source-chain original initialization tests differ")

def _store_chain(context, raw):
    marker = raw
    cleanup = context["marker"].recover_store(marker)
    initialization = context["cleanup"].recover_store(cleanup)
    original = context["original"](initialization, context["initialization_info"])
    stages = {"marker": marker, "cleanup": cleanup, "initialization": initialization, "original": original}
    expected = {
        "marker": context["marker_info"]["current_store"],
        "cleanup": context["cleanup_info"]["selected"],
        "initialization": context["initialization_info"]["current"],
        "original": ORIGINAL_STORE,
    }
    for name, source in stages.items():
        require(identity(source) == expected[name], "source-chain whole store differs: " + name)
        _tests(source)
    return stages

def _library_chain(context, raw):
    cleanup = context["marker"].recover_library(raw)
    initialization = context["cleanup"].recover_library(cleanup)
    stages = {"marker": raw, "cleanup": cleanup, "initialization": initialization}
    expected = {
        "marker": context["marker_info"]["current_library"],
        "cleanup": context["cleanup_info"]["library"]["selected"],
        "initialization": context["cleanup_info"]["library"]["parent"],
    }
    for name, source in stages.items():
        require(identity(source) == expected[name], "source-chain whole library differs: " + name)
    return stages

def contract():
    """Return the unchanged outer marker inverse contract."""
    context = _context()
    result = context["marker_info"]
    _close(context)
    return result

def recover_original_store(raw, inverse):
    """Require the current marker store and exact outer contract before all three inverses."""
    context = _context()
    require(inverse == context["marker_info"], "marker inverse contract content differs")
    result = _store_chain(context, raw)["original"]
    _close(context)
    return result

def read_original_store(root):
    context = _context(root)
    raw, before = _read(context["root"], STORE, context["marker_info"]["current_store"])
    result = _store_chain(context, raw)["original"]
    require(_read(context["root"], STORE)[1] == before, "current store changed during source recovery")
    _close(context)
    return result

def recover_initialization_library(raw):
    """Recover the exact Node14 library; no earlier library projection is asserted."""
    context = _context()
    result = _library_chain(context, raw)["initialization"]
    _close(context)
    return result

def validate_library(root):
    context = _context(root)
    raw, before = _read(context["root"], LIBRARY, context["marker_info"]["current_library"])
    stages = _library_chain(context, raw)
    require(_read(context["root"], LIBRARY)[1] == before, "current library changed during source recovery")
    _close(context)
    return {name: identity(source) for name, source in stages.items()}

def current_binding(root):
    """Bind the complete retained inverse provenance and all exact marker consumer inputs."""
    context = _context(root)
    pins = context["marker_info"]["required_sources"]
    current, frames = _capture(context["root"], pins)
    context["marker"].current_binding(context["root"])
    store_stages = _store_chain(context, current[STORE])
    library_stages = _library_chain(context, current[LIBRARY])
    after, after_frames = _capture(context["root"], pins)
    require(after == current and after_frames == frames, "marker consumer source interval changed")
    _close(context)
    sources = {name: identity(raw) for name, raw in {**context["raw"], **current}.items()}
    return {
        "schema": "trnm.node-init-marker.strict-source-chain.v1",
        "store_chain": {name: identity(raw) for name, raw in store_stages.items()},
        "library_chain": {name: identity(raw) for name, raw in library_stages.items()},
        "original_tests": ORIGINAL_TESTS, "sources": sources,
        "original_function": {"path": INITIALIZATION_COMMON, "name": "recover_original_store",
                              **context["original_function"]},
        "marker_projection_applied": True, "cleanup_projection_applied": True,
        "initialization_store_projection_applied": True, "source_interval_unchanged": True,
    }
