"""Select Log-v2 calls beside the six retained ordinary Worker owners."""
from pathlib import Path

from hia.platform.worker_ingress_consumer_v5 import transform as ack

ROOT = Path(__file__).resolve().parents[3]
OWN = "hia/platform/worker_ingress_consumer_v6/"
WORKER, LIBRARY = ack.WORKER, ack.LIBRARY
SCHEMA = "trnm.worker-private-ingress-replace-flush-lock-ack-log-source.v6"
PROFILE = ack.PROFILE
PROFILE_VALUE = ack.PROFILE_VALUE + "-log-v2"
FEATURE = "worker-composed-native-v6-candidate"
BUILDER = WORKER + "composed_native_v6_build.rs"
ADAPTER, ADAPTER_IDENTITY = ack.ADAPTER, ack.ADAPTER_IDENTITY
GENERATED_ADAPTER = WORKER + "src/native_log_append_v2.rs"
GENERATED_ACK_BOUNDARY = WORKER + "src/ack_append_composed_v2.rs"
LOG_SOURCE = "hia/platform/worker_journal_log_append_v2/"
ADAPTER_TEMPLATE = LOG_SOURCE + "worker_adapter.rs"
BOUNDARY = LOG_SOURCE + "rust_boundary.rs"
GENERATED_ADAPTER_IDENTITY = {"bytes": 28693,
    "sha256": "7c572be8424895b37cb5b240ce809273c42df225a1549d5ee38280fca3f40228"}
ORIGINAL_LOG_ADAPTER = WORKER + "src/native_log_append.rs"
ORIGINAL_LOG_IDENTITY = {"bytes": 19794,
    "sha256": "24ba3bf06d7b7db85aeac85a4d8aa8fed803073143398f319d6cfcaedd20ff34"}
ACK_BOUNDARY_IDENTITY = {"bytes": 20414,
    "sha256": "0ebc98a993bcf8dc828153f4eab0b036ec1d2127112b9fd324c674c677f96f56"}
OLD_SELECTION = b'#[path = "native_log_append.rs"]\n'
NEW_SELECTION = b'#[path = "native_log_append_v2.rs"]\n'
BUILD_PREFIX = b"mod composed_native_v6_build;\n"
BUILD_CALL = b"    composed_native_v6_build::configure();\n"
ARTIFACT_ROOT = WORKER + "composed_native_v6/"
ARTIFACT_NAMES = tuple(ARTIFACT_ROOT + name for name in (
    "manifest.json", "binding.rs", "private.hex", "private.ld", "ingress.hex", "ingress.ld",
    "replace.hex", "replace.ld", "flush.hex", "flush.ld", "task_lock.hex", "task_lock.ld",
    "ack.hex", "ack.ld", "log.hex", "log.ld",
))
private = ack.private
ORIGINALS = ack.ORIGINALS
require, identity, read, once = ack.require, ack.identity, ack.read, ack.once
originals = ack.originals


def library_suffix():
    return b"\n" + private._relative_module(LIBRARY, GENERATED_ACK_BOUNDARY, "ack_append_boundary")


def ack_boundary_suffix():
    return b"\n" + private._relative_module(GENERATED_ACK_BOUNDARY, BOUNDARY, "log_append")


def ack_wrapper(root):
    original = read(root, ack.BOUNDARY)
    require(identity(original) == ACK_BOUNDARY_IDENTITY, "Frozen Ack-v2 boundary differs")
    return original + ack_boundary_suffix()


def log_adapter(root):
    original = read(root, ORIGINAL_LOG_ADAPTER)
    require(identity(original) == ORIGINAL_LOG_IDENTITY, "Frozen original Log adapter differs")
    selected = read(root, ADAPTER_TEMPLATE)
    require(identity(selected) == GENERATED_ADAPTER_IDENTITY, "Reviewed Log-v2 adapter differs")
    marker = b"#[cfg(all(test, worker_log_consumer_tests))]\nmod consumer_tests {"
    require(original.count(marker) == 1, "Retained Log test boundary differs")
    retained = original[original.index(marker):]
    require(selected.count(retained) == 1, "An original Log consumer test body changed")
    return selected


def preview(root=ROOT):
    root = Path(root).resolve(strict=True)
    original = originals(root)
    result = ack.preview(root)
    build = once(result[WORKER + "build.rs"], ack.BUILD_PREFIX, BUILD_PREFIX)
    result[WORKER + "build.rs"] = once(build, ack.BUILD_CALL, BUILD_CALL)
    result[WORKER + "Cargo.toml"] = once(result[WORKER + "Cargo.toml"],
        (ack.FEATURE + " = []\n").encode(), (FEATURE + " = []\n").encode())
    result[LIBRARY] = once(result[LIBRARY], ack.library_suffix(), library_suffix())
    del result[ack.BUILDER]
    result[BUILDER] = read(root, OWN + "build.rs")
    result[ADAPTER] = once(result[ADAPTER], OLD_SELECTION, NEW_SELECTION)
    result[GENERATED_ADAPTER] = log_adapter(root)
    result[GENERATED_ACK_BOUNDARY] = ack_wrapper(root)
    require(len(result) == 19 and inverse(result) == original,
            "Log composition did not retain all seven exact original files")
    return dict(sorted(result.items()))


def inverse(candidate):
    restored = dict(candidate)
    restored[ADAPTER] = once(restored[ADAPTER], NEW_SELECTION, OLD_SELECTION)
    require(identity(restored.pop(GENERATED_ADAPTER)) == GENERATED_ADAPTER_IDENTITY,
            "Generated Log adapter inverse differs")
    wrapper = restored.pop(GENERATED_ACK_BOUNDARY)
    suffix = ack_boundary_suffix()
    require(wrapper.endswith(suffix) and identity(wrapper[:-len(suffix)]) == ACK_BOUNDARY_IDENTITY,
            "Composed Ack boundary did not preserve its exact original bytes")
    build = once(restored[WORKER + "build.rs"], BUILD_PREFIX, ack.BUILD_PREFIX)
    restored[WORKER + "build.rs"] = once(build, BUILD_CALL, ack.BUILD_CALL)
    restored[WORKER + "Cargo.toml"] = once(restored[WORKER + "Cargo.toml"],
        (FEATURE + " = []\n").encode(), (ack.FEATURE + " = []\n").encode())
    restored[LIBRARY] = once(restored[LIBRARY], library_suffix(), ack.library_suffix())
    restored[ack.BUILDER] = restored.pop(BUILDER)
    return ack.inverse(restored)


def source_names(root=ROOT):
    root = Path(root)
    names = set(ack.source_names(root)) | {BOUNDARY, ORIGINAL_LOG_ADAPTER}
    for component in (OWN, LOG_SOURCE, "hia/platform/worker_journal_log_append_static_v2/"):
        names.update(path.relative_to(root).as_posix() for path in (root / component).rglob("*")
                     if path.is_file() and "__pycache__" not in path.parts)
    return sorted(names)


def sources(root=ROOT):
    return {name: identity(read(root, name)) for name in source_names(root)}


def materialize(reference, candidate, artifacts):
    reference, candidate, artifacts = (Path(path).resolve(strict=True)
                                       for path in (reference, candidate, artifacts))
    require(reference != candidate, "Use a distinct real Log-v2 candidate checkout")
    originals(candidate)
    before = sources(reference)
    require(sources(candidate) == before, "Log-v2 candidate construction inputs differ")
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
            "Log-v2 effective source readback differs")
    require(sources(reference) == before, "Log-v2 producer changed during materialization")
    return {"schema": SCHEMA,
            "candidate_sources": {name: identity(raw) for name, raw in effective.items()},
            "artifacts": {name: identity(read(candidate, name)) for name in ARTIFACT_NAMES},
            "inverse": {name: identity(raw) for name, raw in inverse(effective).items()},
            "original_worker_files_changed": False, "runtime_acceptance_by_materialization": False}


def admit(reference, candidate):
    expected = preview(reference)
    actual = {name: read(candidate, name) for name in expected}
    require(actual == expected, "Log-v2 candidate differs from its complete transform")
    require(inverse(actual) == originals(reference), "Complete Log-v2 original inverse differs")
    return {name: identity(raw) for name, raw in actual.items()}
