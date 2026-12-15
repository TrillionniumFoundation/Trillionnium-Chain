"""Reversibly route complete Ack records through the existing typed HIA owner."""
from pathlib import Path

from hia.platform.worker_ingress_consumer_v7 import transform as previous

ROOT = Path(__file__).resolve().parents[3]
OWN = "hia/platform/worker_ingress_consumer_v8/"
RECORDS = "hia/platform/worker_journal_ack_records_v1/"
WORKER, LIBRARY, MAIN = previous.WORKER, previous.LIBRARY, previous.MAIN
SCHEMA = "trnm.worker-private-ingress-replace-flush-lock-ack-log-lookup-source.v8"
PROFILE = previous.PROFILE
PROFILE_VALUE = previous.PROFILE_VALUE + "-records-v1"
FEATURE = "worker-composed-native-v8-candidate"
BUILDER = WORKER + "composed_native_v8_build.rs"
GENERATED_ADAPTER = previous.GENERATED_ADAPTER
GENERATED_BOUNDARY = WORKER + "src/ack_lookup_composed_v2.rs"
GENERATED_ORIGINAL = WORKER + "src/ack_lookup_original_v8.rs"
BOUNDARY = RECORDS + "rust_boundary.rs"
ADAPTER_TEMPLATE = RECORDS + "worker_adapter.rs"
BUILD_PREFIX = b"mod composed_native_v8_build;\n"
BUILD_CALL = b"    composed_native_v8_build::configure();\n"
ARTIFACT_ROOT = WORKER + "composed_native_v8/"
ARTIFACT_NAMES = tuple(name.replace(previous.ARTIFACT_ROOT, ARTIFACT_ROOT)
                       for name in previous.ARTIFACT_NAMES)
SOURCE_COUNT = previous.SOURCE_COUNT + 1
CHANGE_COUNT = SOURCE_COUNT + len(ARTIFACT_NAMES)
private, ORIGINALS = previous.private, previous.ORIGINALS
require, identity, read, once = previous.require, previous.identity, previous.read, previous.once
originals = previous.originals
LOAD_ACK_RECORDS = previous.LOAD_ACK_RECORDS
REFERENCE_CFG = previous.REFERENCE_CFG
ORIGINAL_MODULE = REFERENCE_CFG + b"mod ack_lookup_original_v8;\n"
ORIGINAL_EXPORTS = (
    b"#[cfg(test)]\npub(crate) use ack_lookup_original_v8::"
    b"persisted_ack_hashes_for_task as persisted_ack_hashes_for_task_original;\n"
    + REFERENCE_CFG + b"pub(crate) use ack_lookup_original_v8::{\n"
    b"    is_task_acked as is_task_acked_original, load_ack_records_original,\n"
    b"    load_acked as load_acked_original,\n};\n"
)
LOAD_WRAPPER = (
    b"fn load_ack_records(ack_log: &Path) -> Result<Vec<AckRecord>> {\n"
    b"    #[cfg(worker_ack_records_v1_hia)]\n"
    b"    {\n        native_ack_lookup_v2::records::load_ack_records(ack_log)\n    }\n"
    b"    #[cfg(not(worker_ack_records_v1_hia))]\n"
    b"    {\n        load_ack_records_original(ack_log)\n    }\n}\n"
)
# The exact original resolver is a test-only oracle. Its local record function
# is the unchanged original below, never the selected main/native wrapper.
PERSISTED_ORIGINAL = b'pub(crate) fn persisted_ack_hashes_for_task(\n    ack_log: &Path,\n    task_id: u64,\n) -> Result<PersistedAckHashes> {\n    let mut hashes = PersistedAckHashes {\n        commit_tx_hash: None,\n        reveal_tx_hash: None,\n    };\n\n    for ack in load_ack_records(ack_log)?.into_iter().rev() {\n        if ack.task_id != task_id {\n            continue;\n        }\n        if hashes.commit_tx_hash.is_none() {\n            hashes.commit_tx_hash = normalize_persisted_tx_hash(ack.commit_tx_hash);\n        }\n        if hashes.reveal_tx_hash.is_none() {\n            hashes.reveal_tx_hash = normalize_persisted_tx_hash(ack.reveal_tx_hash);\n        }\n        if hashes.commit_tx_hash.is_some() && hashes.reveal_tx_hash.is_some() {\n            break;\n        }\n    }\n\n    Ok(hashes)\n}\n'


def library_suffix():
    return b"\n" + private._relative_module(LIBRARY, GENERATED_BOUNDARY, "ack_lookup_boundary")


def boundary_suffix():
    return b"\n" + private._relative_module(GENERATED_BOUNDARY, BOUNDARY, "records")


def adapter_suffix():
    return b"\n" + private._relative_module(GENERATED_ADAPTER, ADAPTER_TEMPLATE, "records")


def lookup_boundary(root):
    raw = read(root, previous.BOUNDARY)
    require(identity(raw) == previous.BOUNDARY_IDENTITY, "Frozen Ack lookup boundary changed")
    return raw + boundary_suffix()


def lookup_adapter(root):
    return previous.lookup_adapter(root) + adapter_suffix()


def records_adapter(root):
    return read(root, ADAPTER_TEMPLATE)


def reference_source():
    return (b"//! Exact original complete Ack read, projection and recovery oracle.\n"
            b"#[cfg(test)]\nuse super::{normalize_persisted_tx_hash, PersistedAckHashes};\n"
            b"use super::{worker_journal, AckRecord, HashSet, Path, Result};\n\n"
            + LOAD_ACK_RECORDS + b"\n"
            + b"pub(crate) fn load_ack_records_original(ack_log: &Path) -> Result<Vec<AckRecord>> {\n"
              b"    load_ack_records(ack_log)\n}\n\n"
            + previous.ORIGINAL_FUNCTIONS["load_acked"] + b"\n"
            + previous.ORIGINAL_FUNCTIONS["is_task_acked"] + b"\n"
            + b"#[cfg(test)]\n" + PERSISTED_ORIGINAL)


def preview(root=ROOT):
    root = Path(root).resolve(strict=True)
    original = originals(root)
    require(original[MAIN].count(PERSISTED_ORIGINAL) == 1,
            "The original persisted Ack resolver changed")
    result = previous.preview(root)
    main = once(result[MAIN], previous.ORIGINAL_MODULE, ORIGINAL_MODULE)
    main = once(main, previous.ORIGINAL_EXPORTS, ORIGINAL_EXPORTS)
    main = once(main, LOAD_ACK_RECORDS, LOAD_WRAPPER)
    require(main.count(PERSISTED_ORIGINAL) == 1,
            "Complete record selection changed persisted normalization or resolution")
    result[MAIN] = main
    build = once(result[WORKER + "build.rs"], previous.BUILD_PREFIX, BUILD_PREFIX)
    result[WORKER + "build.rs"] = once(build, previous.BUILD_CALL, BUILD_CALL)
    result[WORKER + "Cargo.toml"] = once(result[WORKER + "Cargo.toml"],
        (previous.FEATURE + " = []\n").encode(), (FEATURE + " = []\n").encode())
    result[LIBRARY] = once(result[LIBRARY], previous.library_suffix(), library_suffix())
    del result[previous.BUILDER]
    result[BUILDER] = read(root, OWN + "build.rs")
    result[GENERATED_ADAPTER] = lookup_adapter(root)
    result[GENERATED_BOUNDARY] = lookup_boundary(root)
    del result[previous.GENERATED_ORIGINAL]
    result[GENERATED_ORIGINAL] = reference_source()
    require(len(result) == SOURCE_COUNT and inverse(result) == original,
            "Complete Ack record composition did not recover all seven original files")
    require(b"use super::{load_ack_records," not in result[GENERATED_ORIGINAL]
            and result[GENERATED_ORIGINAL].count(LOAD_ACK_RECORDS) == 1,
            "The complete original Ack oracle must not call the selected native read")
    return dict(sorted(result.items()))


def inverse(candidate):
    restored = dict(candidate)
    main = once(restored[MAIN], ORIGINAL_MODULE, previous.ORIGINAL_MODULE)
    main = once(main, ORIGINAL_EXPORTS, previous.ORIGINAL_EXPORTS)
    restored[MAIN] = once(main, LOAD_WRAPPER, LOAD_ACK_RECORDS)
    require(restored.pop(GENERATED_ORIGINAL) == reference_source(),
            "The independent original complete Ack functions changed")
    restored[previous.GENERATED_ORIGINAL] = previous.reference_source()
    adapter = restored[GENERATED_ADAPTER]
    suffix = adapter_suffix()
    require(adapter.endswith(suffix)
            and identity(adapter[:-len(suffix)]) == previous.ADAPTER_IDENTITY,
            "Complete Ack record adapter changed the frozen lookup prefix")
    restored[GENERATED_ADAPTER] = adapter[:-len(suffix)]
    boundary = restored.pop(GENERATED_BOUNDARY)
    suffix = boundary_suffix()
    require(boundary.endswith(suffix)
            and identity(boundary[:-len(suffix)]) == previous.BOUNDARY_IDENTITY,
            "Complete Ack record owner changed the frozen lookup boundary prefix")
    build = once(restored[WORKER + "build.rs"], BUILD_PREFIX, previous.BUILD_PREFIX)
    restored[WORKER + "build.rs"] = once(build, BUILD_CALL, previous.BUILD_CALL)
    restored[WORKER + "Cargo.toml"] = once(restored[WORKER + "Cargo.toml"],
        (FEATURE + " = []\n").encode(), (previous.FEATURE + " = []\n").encode())
    restored[LIBRARY] = once(restored[LIBRARY], library_suffix(), previous.library_suffix())
    restored[previous.BUILDER] = restored.pop(BUILDER)
    return previous.inverse(restored)


def source_names(root=ROOT):
    root = Path(root)
    names = set(previous.source_names(root))
    for component in (OWN, RECORDS):
        names.update(path.relative_to(root).as_posix() for path in (root / component).rglob("*")
                     if path.is_file() and "__pycache__" not in path.parts)
    return sorted(names)


def sources(root=ROOT):
    return {name: identity(read(root, name)) for name in source_names(root)}


def materialize(reference, candidate, artifacts):
    reference, candidate, artifacts = (Path(path).resolve(strict=True)
                                       for path in (reference, candidate, artifacts))
    require(reference != candidate, "Use distinct real complete-Ack reference and candidate checkouts")
    originals(candidate)
    before = sources(reference)
    require(sources(candidate) == before, "Complete Ack composition inputs differ")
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
            "Complete Ack effective source readback differs")
    require(sources(reference) == before, "Complete Ack producer changed during materialization")
    return {"schema": SCHEMA,
            "candidate_sources": {name: identity(raw) for name, raw in effective.items()},
            "artifacts": {name: identity(read(candidate, name)) for name in ARTIFACT_NAMES},
            "inverse": {name: identity(raw) for name, raw in inverse(effective).items()},
            "original_worker_files_changed": False, "runtime_acceptance_by_materialization": False}


def admit(reference, candidate):
    expected = preview(reference)
    actual = {name: read(candidate, name) for name in expected}
    require(actual == expected, "Complete Ack candidate differs from its exact transform")
    require(inverse(actual) == originals(reference), "Complete Ack original inverse differs")
    return {name: identity(raw) for name, raw in actual.items()}
