"""Reversibly select the native flush mutation with private/read/CAS owners."""
from pathlib import Path

from hia.platform.worker_ingress_consumer_v2 import transform as cas

ROOT = Path(__file__).resolve().parents[3]
OWN = "hia/platform/worker_ingress_consumer_v3/"
WORKER, LIBRARY = cas.WORKER, cas.LIBRARY
SCHEMA = "trnm.worker-private-ingress-replace-flush-source.v3"
PROFILE = cas.PROFILE
PROFILE_VALUE = "private-v6-ingress-v3-replace-v2-flush-v1"
FEATURE = "worker-composed-native-v3-candidate"
BUILDER = WORKER + "composed_native_v3_build.rs"
ADAPTER = WORKER + "src/native_ingress_flush_update.rs"
BOUNDARY = "trillionnium/crates/trnm-worker-task-state-boundary/src/ingress_flush_update.rs"
ADAPTER_IDENTITY = {"bytes": 19716,
                    "sha256": "45c2545e3a07cc72351e515f3735b047ba84bc5fc9f867de0f2399c3576ce03f"}
OLD_IMPORT = b"use trnm_worker_task_state_boundary::ingress_flush_update::{self, UpdateError};\n"
NEW_IMPORT = (b"use trnm_worker_private_submission_v6::flush_boundary::{\n"
              b"    self as ingress_flush_update, UpdateError,\n};\n")
BUILD_PREFIX = b"mod composed_native_v3_build;\n"
BUILD_CALL = b"    composed_native_v3_build::configure();\n"
ARTIFACT_ROOT = WORKER + "composed_native_v3/"
ARTIFACT_NAMES = tuple(ARTIFACT_ROOT + name for name in (
    "manifest.json", "binding.rs", "private.hex", "private.ld", "ingress.hex", "ingress.ld",
    "replace.hex", "replace.ld", "flush.hex", "flush.ld",
))
private = cas.private
ORIGINALS = (*private.ORIGINALS, ADAPTER)
require, identity, read, once = cas.require, cas.identity, cas.read, cas.once


def originals(root):
    result = private._admit_originals(root)
    raw = read(root, ADAPTER)
    require(identity(raw) == ADAPTER_IDENTITY, "Original flush adapter differs")
    return {**result, ADAPTER: raw}


def library_suffix():
    return b"\n" + private._relative_module(LIBRARY, BOUNDARY, "flush_boundary")


def preview(root=ROOT):
    root = Path(root).resolve(strict=True)
    original = originals(root)
    result = cas.preview(root)
    build = once(result[WORKER + "build.rs"], cas.BUILD_PREFIX, BUILD_PREFIX)
    result[WORKER + "build.rs"] = once(build, cas.BUILD_CALL, BUILD_CALL)
    result[WORKER + "Cargo.toml"] = once(result[WORKER + "Cargo.toml"],
        (cas.FEATURE + " = []\n").encode(), (FEATURE + " = []\n").encode())
    result[LIBRARY] += library_suffix()
    del result[cas.BUILDER]
    result[BUILDER] = read(root, OWN + "build.rs")
    result[ADAPTER] = once(original[ADAPTER], OLD_IMPORT, NEW_IMPORT)
    require(len(result) == 14 and inverse(result) == original,
            "Flush composition did not retain all five exact original files")
    return dict(sorted(result.items()))


def inverse(candidate):
    restored = dict(candidate)
    adapter = once(restored.pop(ADAPTER), NEW_IMPORT, OLD_IMPORT)
    require(identity(adapter) == ADAPTER_IDENTITY, "Flush adapter inverse differs")
    build = once(restored[WORKER + "build.rs"], BUILD_PREFIX, cas.BUILD_PREFIX)
    restored[WORKER + "build.rs"] = once(build, BUILD_CALL, cas.BUILD_CALL)
    restored[WORKER + "Cargo.toml"] = once(restored[WORKER + "Cargo.toml"],
        (FEATURE + " = []\n").encode(), (cas.FEATURE + " = []\n").encode())
    suffix = library_suffix()
    require(restored[LIBRARY].endswith(suffix), "Flush boundary selection changed")
    restored[LIBRARY] = restored[LIBRARY][:-len(suffix)]
    restored[cas.BUILDER] = restored.pop(BUILDER)
    return {**cas.inverse(restored), ADAPTER: adapter}


def source_names(root=ROOT):
    root = Path(root)
    names = set(cas.source_names(root)) | {ADAPTER, BOUNDARY}
    for component in (OWN, "hia/platform/worker_ingress_flush_update_static_v1/"):
        names.update(path.relative_to(root).as_posix() for path in (root / component).rglob("*")
                     if path.is_file() and "__pycache__" not in path.parts)
    return sorted(names)


def sources(root=ROOT):
    return {name: identity(read(root, name)) for name in source_names(root)}


def materialize(reference, candidate, artifacts):
    reference, candidate, artifacts = (Path(path).resolve(strict=True)
                                       for path in (reference, candidate, artifacts))
    require(reference != candidate, "Use a distinct real flush candidate checkout")
    originals(candidate)
    before = sources(reference)
    require(sources(candidate) == before, "Flush candidate construction inputs differ")
    effective = preview(reference)
    for name in effective:
        if name not in ORIGINALS:
            require(not (candidate / name).exists(), "Generated source already exists: " + name)
    for name in ARTIFACT_NAMES:
        require(not (candidate / name).exists(), "Generated artifact already exists: " + name)
    for name, raw in effective.items():
        path = candidate / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    for name in ARTIFACT_NAMES:
        path = candidate / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(read(artifacts, Path(name).name))
    require({name: read(candidate, name) for name in effective} == effective,
            "Flush effective source readback differs")
    require(sources(reference) == before, "Flush producer changed during materialization")
    return {"schema": SCHEMA,
            "candidate_sources": {name: identity(raw) for name, raw in effective.items()},
            "artifacts": {name: identity(read(candidate, name)) for name in ARTIFACT_NAMES},
            "inverse": {name: identity(raw) for name, raw in inverse(effective).items()},
            "original_worker_files_changed": False, "runtime_acceptance_by_materialization": False}


def admit(reference, candidate):
    expected = preview(reference)
    actual = {name: read(candidate, name) for name in expected}
    require(actual == expected, "Flush candidate differs from its complete transform")
    require(inverse(actual) == originals(reference), "Complete flush original inverse differs")
    return {name: identity(raw) for name, raw in actual.items()}
