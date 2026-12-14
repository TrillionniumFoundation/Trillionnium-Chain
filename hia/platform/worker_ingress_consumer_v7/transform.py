"""Reversibly select fresh Ack lookup beside the seven retained Worker owners."""
from pathlib import Path

from hia.platform.worker_ingress_consumer_v6 import transform as previous

ROOT = Path(__file__).resolve().parents[3]
OWN = "hia/platform/worker_ingress_consumer_v7/"
WORKER, LIBRARY = previous.WORKER, previous.LIBRARY
MAIN = WORKER + "src/main.rs"
SCHEMA = "trnm.worker-private-ingress-replace-flush-lock-ack-log-lookup-source.v7"
PROFILE = previous.PROFILE
PROFILE_VALUE = previous.PROFILE_VALUE + "-ack-lookup-v2"
FEATURE = "worker-composed-native-v7-candidate"
BUILDER = WORKER + "composed_native_v7_build.rs"
LOOKUP_SOURCE = "hia/platform/worker_journal_ack_lookup_v2/"
BOUNDARY = LOOKUP_SOURCE + "rust_boundary.rs"
ADAPTER_TEMPLATE = LOOKUP_SOURCE + "worker_adapter.rs"
GENERATED_ADAPTER = WORKER + "src/native_ack_lookup_v2.rs"
GENERATED_ORIGINAL = WORKER + "src/ack_lookup_original_v7.rs"
# The actual formatted Rust pair must be frozen before any preview is admitted.
BOUNDARY_IDENTITY = {"bytes": 20866,
    "sha256": "6ffe6c8fd8dfff37d516f5528147c37a3cb6287e0ab385dc8904ca2e05a330a4"}
ADAPTER_IDENTITY = {"bytes": 20328,
    "sha256": "4f1599748d96807a7ceec6dd6056b53d611887dd59409e2c5a7cbaffe31ba8e8"}
BUILD_PREFIX = b"mod composed_native_v7_build;\n"
BUILD_CALL = b"    composed_native_v7_build::configure();\n"
ARTIFACT_ROOT = WORKER + "composed_native_v7/"
ARTIFACT_NAMES = tuple(ARTIFACT_ROOT + name for name in (
    "manifest.json", "binding.rs", "private.hex", "private.ld", "ingress.hex", "ingress.ld",
    "replace.hex", "replace.ld", "flush.hex", "flush.ld", "task_lock.hex", "task_lock.ld",
    "ack.hex", "ack.ld", "log.hex", "log.ld", "ack_lookup.hex", "ack_lookup.ld",
))
SOURCE_COUNT = 21
CHANGE_COUNT = SOURCE_COUNT + len(ARTIFACT_NAMES)
private = previous.private
ORIGINALS = previous.ORIGINALS
require, identity, read, once = previous.require, previous.identity, previous.read, previous.once
originals = previous.originals
REFERENCE_CFG = b"#[cfg(any(test, not(worker_ack_lookup_v2_hia)))]\n"
ORIGINAL_MODULE = REFERENCE_CFG + b"mod ack_lookup_original_v7;\n"
NATIVE_MODULE = b"#[cfg(worker_ack_lookup_v2_hia)]\nmod native_ack_lookup_v2;\n"
AUDIT_MARKER = b"#[cfg(test)]\npub(crate) use audit::{\n"
ORIGINAL_EXPORTS = (
    REFERENCE_CFG + b"pub(crate) use ack_lookup_original_v7::{\n"
    b"    is_task_acked as is_task_acked_original, load_acked as load_acked_original,\n"
    b"};\n"
)
LOAD_ACK_RECORDS = (
    b"fn load_ack_records(ack_log: &Path) -> Result<Vec<AckRecord>> {\n"
    b"    worker_journal::read(ack_log)\n}\n"
)
ORIGINAL_FUNCTIONS = {
    "load_acked": (
        b"pub(crate) fn load_acked(ack_log: &Path) -> Result<HashSet<u64>> {\n"
        b"    Ok(load_ack_records(ack_log)?\n"
        b"        .into_iter()\n"
        b"        .filter(|rec| rec.status == \"accepted\")\n"
        b"        .map(|rec| rec.task_id)\n"
        b"        .collect())\n}\n"
    ),
    "is_task_acked": (
        b"pub(crate) fn is_task_acked(ack_log: &Path, task_id: u64) -> Result<bool> {\n"
        b"    Ok(load_acked(ack_log)?.contains(&task_id))\n}\n"
    ),
}
WRAPPERS = {
    "load_acked": (
        b"pub(crate) fn load_acked(ack_log: &Path) -> Result<HashSet<u64>> {\n"
        b"    #[cfg(worker_ack_lookup_v2_hia)]\n"
        b"    {\n        native_ack_lookup_v2::load_acked(ack_log)\n    }\n"
        b"    #[cfg(not(worker_ack_lookup_v2_hia))]\n"
        b"    {\n        load_acked_original(ack_log)\n    }\n}\n"
    ),
    "is_task_acked": (
        b"pub(crate) fn is_task_acked(ack_log: &Path, task_id: u64) -> Result<bool> {\n"
        b"    #[cfg(worker_ack_lookup_v2_hia)]\n"
        b"    {\n        native_ack_lookup_v2::is_task_acked(ack_log, task_id)\n    }\n"
        b"    #[cfg(not(worker_ack_lookup_v2_hia))]\n"
        b"    {\n        is_task_acked_original(ack_log, task_id)\n    }\n}\n"
    ),
}


def library_suffix():
    return b"\n" + private._relative_module(LIBRARY, BOUNDARY, "ack_lookup_boundary")


def reference_source():
    """Keep both actual function bodies in the same independent lexical scope."""
    return (b"//! Exact original Ack projection and fresh membership oracle.\n"
            b"use super::{load_ack_records, HashSet, Path, Result};\n\n"
            + ORIGINAL_FUNCTIONS["load_acked"] + b"\n"
            + ORIGINAL_FUNCTIONS["is_task_acked"])


def lookup_adapter(root):
    require(isinstance(BOUNDARY_IDENTITY, dict) and isinstance(ADAPTER_IDENTITY, dict),
            "Reviewed Ack lookup Rust source identities have not been frozen")
    require(identity(read(root, BOUNDARY)) == BOUNDARY_IDENTITY,
            "Reviewed Ack lookup safe boundary changed")
    raw = read(root, ADAPTER_TEMPLATE)
    require(identity(raw) == ADAPTER_IDENTITY, "Reviewed Ack lookup Worker adapter changed")
    return raw


def preview(root=ROOT):
    root = Path(root).resolve(strict=True)
    original = originals(root)
    require(original[MAIN].count(LOAD_ACK_RECORDS) == 1,
            "The original persisted Ack-record read path changed")
    result = previous.preview(root)
    before_count = len(result)
    main = once(result[MAIN], b"mod assigned;\n", ORIGINAL_MODULE + b"mod assigned;\n")
    main = once(main, private.MAIN_MODULES, NATIVE_MODULE + private.MAIN_MODULES)
    main = once(main, AUDIT_MARKER, ORIGINAL_EXPORTS + AUDIT_MARKER)
    for name, raw in ORIGINAL_FUNCTIONS.items():
        main = once(main, raw, WRAPPERS[name])
    result[MAIN] = main
    build = once(result[WORKER + "build.rs"], previous.BUILD_PREFIX, BUILD_PREFIX)
    result[WORKER + "build.rs"] = once(build, previous.BUILD_CALL, BUILD_CALL)
    result[WORKER + "Cargo.toml"] = once(result[WORKER + "Cargo.toml"],
        (previous.FEATURE + " = []\n").encode(), (FEATURE + " = []\n").encode())
    result[LIBRARY] += library_suffix()
    del result[previous.BUILDER]
    result[BUILDER] = read(root, OWN + "build.rs")
    result[GENERATED_ADAPTER] = lookup_adapter(root)
    result[GENERATED_ORIGINAL] = reference_source()
    require(len(result) == before_count + 2 == SOURCE_COUNT and inverse(result) == original,
            "Ack lookup composition did not retain all seven exact original files")
    require(result[MAIN].count(LOAD_ACK_RECORDS) == 1,
            "Selected Ack lookup changed the persisted Ack-record read path")
    return dict(sorted(result.items()))


def inverse(candidate):
    restored = dict(candidate)
    main = once(restored[MAIN], ORIGINAL_MODULE + b"mod assigned;\n", b"mod assigned;\n")
    main = once(main, NATIVE_MODULE + private.MAIN_MODULES, private.MAIN_MODULES)
    main = once(main, ORIGINAL_EXPORTS + AUDIT_MARKER, AUDIT_MARKER)
    for name, raw in ORIGINAL_FUNCTIONS.items():
        main = once(main, WRAPPERS[name], raw)
    restored[MAIN] = main
    require(identity(restored.pop(GENERATED_ADAPTER)) == ADAPTER_IDENTITY,
            "Generated Ack lookup adapter inverse differs")
    require(restored.pop(GENERATED_ORIGINAL) == reference_source(),
            "The independent original Ack function bodies changed")
    build = once(restored[WORKER + "build.rs"], BUILD_PREFIX, previous.BUILD_PREFIX)
    restored[WORKER + "build.rs"] = once(build, BUILD_CALL, previous.BUILD_CALL)
    restored[WORKER + "Cargo.toml"] = once(restored[WORKER + "Cargo.toml"],
        (FEATURE + " = []\n").encode(), (previous.FEATURE + " = []\n").encode())
    suffix = library_suffix()
    require(restored[LIBRARY].endswith(suffix), "Ack lookup library boundary module changed")
    restored[LIBRARY] = restored[LIBRARY][:-len(suffix)]
    restored[previous.BUILDER] = restored.pop(BUILDER)
    return previous.inverse(restored)


def source_names(root=ROOT):
    root = Path(root)
    names = set(previous.source_names(root)) | {BOUNDARY, ADAPTER_TEMPLATE}
    for component in (OWN, LOOKUP_SOURCE, "hia/platform/worker_journal_ack_lookup_static_v2/"):
        names.update(path.relative_to(root).as_posix() for path in (root / component).rglob("*")
                     if path.is_file() and "__pycache__" not in path.parts)
    return sorted(names)


def sources(root=ROOT):
    return {name: identity(read(root, name)) for name in source_names(root)}


def materialize(reference, candidate, artifacts):
    reference, candidate, artifacts = (Path(path).resolve(strict=True)
                                       for path in (reference, candidate, artifacts))
    require(reference != candidate, "Use a distinct real Ack lookup candidate checkout")
    originals(candidate)
    before = sources(reference)
    require(sources(candidate) == before, "Ack lookup construction inputs differ")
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
            "Ack lookup effective source readback differs")
    require(sources(reference) == before, "Ack lookup producer changed during materialization")
    return {"schema": SCHEMA,
            "candidate_sources": {name: identity(raw) for name, raw in effective.items()},
            "artifacts": {name: identity(read(candidate, name)) for name in ARTIFACT_NAMES},
            "inverse": {name: identity(raw) for name, raw in inverse(effective).items()},
            "original_worker_files_changed": False, "runtime_acceptance_by_materialization": False}


def admit(reference, candidate):
    expected = preview(reference)
    actual = {name: read(candidate, name) for name in expected}
    require(actual == expected, "Ack lookup candidate differs from its complete transform")
    require(inverse(actual) == originals(reference), "Complete Ack lookup original inverse differs")
    return {name: identity(raw) for name, raw in actual.items()}
