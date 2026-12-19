"""Select native task-lock ownership with the four retained Worker owners."""
from pathlib import Path

from hia.platform.worker_ingress_consumer_v3 import transform as flush

ROOT = Path(__file__).resolve().parents[3]
OWN = "hia/platform/worker_ingress_consumer_v4/"
WORKER, LIBRARY = flush.WORKER, flush.LIBRARY
SCHEMA = "trnm.worker-private-ingress-replace-flush-lock-source.v4"
PROFILE = flush.PROFILE
PROFILE_VALUE = "private-v6-ingress-v3-replace-v2-flush-v1-lock-v1"
FEATURE = "worker-composed-native-v4-candidate"
BUILDER = WORKER + "composed_native_v4_build.rs"
ADAPTER = WORKER + "src/native_task_lock.rs"
BOUNDARY = "trillionnium/crates/trnm-worker-task-state-boundary/src/task_lock.rs"
ADAPTER_IDENTITY = {"bytes": 9329,
                    "sha256": "aba202847c76a46212124c2a98a29d00e3deb6518a7a2b2453764b7382829938"}
OLD_IMPORT = b"use trnm_worker_task_state_boundary::task_lock::{self, Error, TaskLock};\n"
NEW_IMPORT = (b"use trnm_worker_private_submission_v6::task_lock_boundary::"
              b"{self as task_lock, Error, TaskLock};\n")
BUILD_PREFIX = b"mod composed_native_v4_build;\n"
BUILD_CALL = b"    composed_native_v4_build::configure();\n"
ARTIFACT_ROOT = WORKER + "composed_native_v4/"
ARTIFACT_NAMES = tuple(ARTIFACT_ROOT + name for name in (
    "manifest.json", "binding.rs", "private.hex", "private.ld", "ingress.hex", "ingress.ld",
    "replace.hex", "replace.ld", "flush.hex", "flush.ld", "task_lock.hex", "task_lock.ld",
))
private = flush.private
ORIGINALS = (*flush.ORIGINALS, ADAPTER)
require, identity, read, once = flush.require, flush.identity, flush.read, flush.once


def originals(root):
    result = flush.originals(root)
    raw = read(root, ADAPTER)
    require(identity(raw) == ADAPTER_IDENTITY, "Original task-lock adapter differs")
    return {**result, ADAPTER: raw}


def library_suffix():
    return b"\n" + private._relative_module(LIBRARY, BOUNDARY, "task_lock_boundary")


def preview(root=ROOT):
    root = Path(root).resolve(strict=True)
    original = originals(root)
    result = flush.preview(root)
    build = once(result[WORKER + "build.rs"], flush.BUILD_PREFIX, BUILD_PREFIX)
    result[WORKER + "build.rs"] = once(build, flush.BUILD_CALL, BUILD_CALL)
    result[WORKER + "Cargo.toml"] = once(result[WORKER + "Cargo.toml"],
        (flush.FEATURE + " = []\n").encode(), (FEATURE + " = []\n").encode())
    result[LIBRARY] += library_suffix()
    del result[flush.BUILDER]
    result[BUILDER] = read(root, OWN + "build.rs")
    result[ADAPTER] = once(original[ADAPTER], OLD_IMPORT, NEW_IMPORT)
    require(len(result) == 15 and inverse(result) == original,
            "Task-lock composition did not retain all six exact original files")
    return dict(sorted(result.items()))


def inverse(candidate):
    restored = dict(candidate)
    adapter = once(restored.pop(ADAPTER), NEW_IMPORT, OLD_IMPORT)
    require(identity(adapter) == ADAPTER_IDENTITY, "Task-lock adapter inverse differs")
    build = once(restored[WORKER + "build.rs"], BUILD_PREFIX, flush.BUILD_PREFIX)
    restored[WORKER + "build.rs"] = once(build, BUILD_CALL, flush.BUILD_CALL)
    restored[WORKER + "Cargo.toml"] = once(restored[WORKER + "Cargo.toml"],
        (FEATURE + " = []\n").encode(), (flush.FEATURE + " = []\n").encode())
    suffix = library_suffix()
    require(restored[LIBRARY].endswith(suffix), "Task-lock boundary selection changed")
    restored[LIBRARY] = restored[LIBRARY][:-len(suffix)]
    restored[flush.BUILDER] = restored.pop(BUILDER)
    return {**flush.inverse(restored), ADAPTER: adapter}


def source_names(root=ROOT):
    root = Path(root)
    names = set(flush.source_names(root)) | {ADAPTER, BOUNDARY}
    for component in (OWN, "hia/platform/worker_task_lock_static_v2/"):
        names.update(path.relative_to(root).as_posix() for path in (root / component).rglob("*")
                     if path.is_file() and "__pycache__" not in path.parts)
    return sorted(names)


def sources(root=ROOT):
    return {name: identity(read(root, name)) for name in source_names(root)}


def materialize(reference, candidate, artifacts):
    reference, candidate, artifacts = (Path(path).resolve(strict=True)
                                       for path in (reference, candidate, artifacts))
    require(reference != candidate, "Use a distinct real task-lock candidate checkout")
    originals(candidate)
    before = sources(reference)
    require(sources(candidate) == before, "Task-lock candidate construction inputs differ")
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
            "Task-lock effective source readback differs")
    require(sources(reference) == before, "Task-lock producer changed during materialization")
    return {"schema": SCHEMA,
            "candidate_sources": {name: identity(raw) for name, raw in effective.items()},
            "artifacts": {name: identity(read(candidate, name)) for name in ARTIFACT_NAMES},
            "inverse": {name: identity(raw) for name, raw in inverse(effective).items()},
            "original_worker_files_changed": False, "runtime_acceptance_by_materialization": False}


def admit(reference, candidate):
    expected = preview(reference)
    actual = {name: read(candidate, name) for name in expected}
    require(actual == expected, "Task-lock candidate differs from its complete transform")
    require(inverse(actual) == originals(reference), "Complete task-lock original inverse differs")
    return {name: identity(raw) for name, raw in actual.items()}
