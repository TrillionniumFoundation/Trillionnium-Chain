"""Select complete Ack-v2 ownership with five retained ordinary Worker owners."""
from pathlib import Path

from hia.platform.worker_ingress_consumer_v4 import transform as task_lock

ROOT = Path(__file__).resolve().parents[3]
OWN = "hia/platform/worker_ingress_consumer_v5/"
WORKER, LIBRARY = task_lock.WORKER, task_lock.LIBRARY
SCHEMA = "trnm.worker-private-ingress-replace-flush-lock-ack-source.v5"
PROFILE = task_lock.PROFILE
PROFILE_VALUE = "private-v6-ingress-v3-replace-v2-flush-v1-lock-v1-ack-v2"
FEATURE = "worker-composed-native-v5-candidate"
BUILDER = WORKER + "composed_native_v5_build.rs"
ADAPTER = WORKER + "src/flush_submission.rs"
ADAPTER_IDENTITY = {"bytes": 25973,
                    "sha256": "e1b9368369be4db59dc688bcc56f6af6bf4db78550aaf810d2725bfbe51c005c"}
GENERATED_ADAPTER = WORKER + "src/native_ack_append_v2.rs"
ACK_SOURCE = "hia/platform/worker_journal_ack_append_v2/"
ADAPTER_TEMPLATE = ACK_SOURCE + "worker_adapter.rs"
GENERATED_ADAPTER_IDENTITY = {"bytes": 20164,
    "sha256": "17c4864d18bccb3845a6547c97843147e195fa5f55f46e1057a81c1d5e46f387"}
ORIGINAL_ACK_ADAPTER = WORKER + "src/native_ack_append.rs"
ORIGINAL_ACK_IDENTITY = {"bytes": 13541,
    "sha256": "da1ef207cffcbe2e24e6a089df7a87f51f73fc3efc3cb5c6f1df44af91a7ada1"}
BOUNDARY = ACK_SOURCE + "rust_boundary.rs"
OLD_SELECTION = b'#[path = "native_ack_append.rs"]\n'
NEW_SELECTION = b'#[path = "native_ack_append_v2.rs"]\n'
BUILD_PREFIX = b"mod composed_native_v5_build;\n"
BUILD_CALL = b"    composed_native_v5_build::configure();\n"
ARTIFACT_ROOT = WORKER + "composed_native_v5/"
ARTIFACT_NAMES = tuple(ARTIFACT_ROOT + name for name in (
    "manifest.json", "binding.rs", "private.hex", "private.ld", "ingress.hex", "ingress.ld",
    "replace.hex", "replace.ld", "flush.hex", "flush.ld", "task_lock.hex", "task_lock.ld",
    "ack.hex", "ack.ld",
))
private = task_lock.private
ORIGINALS = (*task_lock.ORIGINALS, ADAPTER)
require, identity, read, once = (task_lock.require, task_lock.identity,
                                task_lock.read, task_lock.once)


def originals(root):
    result = task_lock.originals(root)
    raw = read(root, ADAPTER)
    require(identity(raw) == ADAPTER_IDENTITY, "Original flush consumer differs")
    return {**result, ADAPTER: raw}


def library_suffix():
    return b"\n" + private._relative_module(LIBRARY, BOUNDARY, "ack_append_boundary")


def ack_adapter(root):
    original = read(root, ORIGINAL_ACK_ADAPTER)
    require(identity(original) == ORIGINAL_ACK_IDENTITY, "Frozen original Ack adapter differs")
    selected = read(root, ADAPTER_TEMPLATE)
    require(identity(selected) == GENERATED_ADAPTER_IDENTITY, "Reviewed Ack-v2 adapter differs")
    marker = b"#[cfg(test)]\nmod error_tests {"
    require(original.count(marker) == 1, "Retained Ack test boundary differs")
    retained = original[original.index(marker):]
    require(selected.count(retained) == 1, "An original Ack consumer test body changed")
    return selected


def preview(root=ROOT):
    root = Path(root).resolve(strict=True)
    original = originals(root)
    result = task_lock.preview(root)
    build = once(result[WORKER + "build.rs"], task_lock.BUILD_PREFIX, BUILD_PREFIX)
    result[WORKER + "build.rs"] = once(build, task_lock.BUILD_CALL, BUILD_CALL)
    result[WORKER + "Cargo.toml"] = once(result[WORKER + "Cargo.toml"],
        (task_lock.FEATURE + " = []\n").encode(), (FEATURE + " = []\n").encode())
    result[LIBRARY] += library_suffix()
    del result[task_lock.BUILDER]
    result[BUILDER] = read(root, OWN + "build.rs")
    result[ADAPTER] = once(original[ADAPTER], OLD_SELECTION, NEW_SELECTION)
    result[GENERATED_ADAPTER] = ack_adapter(root)
    require(len(result) == 17 and inverse(result) == original,
            "Ack composition did not retain all seven exact original files")
    return dict(sorted(result.items()))


def inverse(candidate):
    restored = dict(candidate)
    adapter = once(restored.pop(ADAPTER), NEW_SELECTION, OLD_SELECTION)
    require(identity(adapter) == ADAPTER_IDENTITY, "Flush Ack-selection inverse differs")
    generated = restored.pop(GENERATED_ADAPTER)
    require(identity(generated) == GENERATED_ADAPTER_IDENTITY, "Generated Ack adapter inverse differs")
    build = once(restored[WORKER + "build.rs"], BUILD_PREFIX, task_lock.BUILD_PREFIX)
    restored[WORKER + "build.rs"] = once(build, BUILD_CALL, task_lock.BUILD_CALL)
    restored[WORKER + "Cargo.toml"] = once(restored[WORKER + "Cargo.toml"],
        (FEATURE + " = []\n").encode(), (task_lock.FEATURE + " = []\n").encode())
    suffix = library_suffix()
    require(restored[LIBRARY].endswith(suffix), "Ack owner boundary selection changed")
    restored[LIBRARY] = restored[LIBRARY][:-len(suffix)]
    restored[task_lock.BUILDER] = restored.pop(BUILDER)
    return {**task_lock.inverse(restored), ADAPTER: adapter}


def source_names(root=ROOT):
    root = Path(root)
    names = set(task_lock.source_names(root)) | {ADAPTER, BOUNDARY, ORIGINAL_ACK_ADAPTER}
    for component in (OWN, ACK_SOURCE, "hia/platform/worker_journal_append_v2/",
                      "hia/platform/worker_journal_ack_append_static_v2/"):
        names.update(path.relative_to(root).as_posix() for path in (root / component).rglob("*")
                     if path.is_file() and "__pycache__" not in path.parts)
    return sorted(names)


def sources(root=ROOT):
    return {name: identity(read(root, name)) for name in source_names(root)}


def materialize(reference, candidate, artifacts):
    reference, candidate, artifacts = (Path(path).resolve(strict=True)
                                       for path in (reference, candidate, artifacts))
    require(reference != candidate, "Use a distinct real Ack-v2 candidate checkout")
    originals(candidate)
    before = sources(reference)
    require(sources(candidate) == before, "Ack-v2 candidate construction inputs differ")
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
            "Ack-v2 effective source readback differs")
    require(sources(reference) == before, "Ack-v2 producer changed during materialization")
    return {"schema": SCHEMA,
            "candidate_sources": {name: identity(raw) for name, raw in effective.items()},
            "artifacts": {name: identity(read(candidate, name)) for name in ARTIFACT_NAMES},
            "inverse": {name: identity(raw) for name, raw in inverse(effective).items()},
            "original_worker_files_changed": False, "runtime_acceptance_by_materialization": False}


def admit(reference, candidate):
    expected = preview(reference)
    actual = {name: read(candidate, name) for name in expected}
    require(actual == expected, "Ack-v2 candidate differs from its complete transform")
    require(inverse(actual) == originals(reference), "Complete Ack-v2 original inverse differs")
    return {name: identity(raw) for name, raw in actual.items()}
