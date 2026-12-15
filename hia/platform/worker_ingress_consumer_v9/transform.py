"""Reversibly select measured HIA persisted values in the ordinary Worker."""
from pathlib import Path
import hashlib
import re

from hia.platform.worker_ingress_consumer_v8 import transform as previous

ROOT = Path(__file__).resolve().parents[3]
OWN = "hia/platform/worker_ingress_consumer_v9/"
VALUES = "hia/platform/worker_persisted_ack_values_v2/"
SCHEMA = "trnm.worker-private-ingress-replace-flush-lock-ack-log-lookup-persisted-values-source.v9"
CFG = "worker_persisted_ack_values_v2_hia"
WORKER, LIBRARY, MAIN = previous.WORKER, previous.LIBRARY, previous.MAIN
PROFILE = previous.PROFILE
PROFILE_VALUE = previous.PROFILE_VALUE + "-persisted-values-v2"
FEATURE = "worker-composed-native-v9-candidate"
BUILDER = WORKER + "composed_native_v9_build.rs"
BUILD_PREFIX = b"mod composed_native_v9_build;\n"
BUILD_CALL = b"    composed_native_v9_build::configure();\n"
ARTIFACT_ROOT = WORKER + "composed_native_v9/"
ARTIFACT_NAMES = tuple(name.replace(previous.ARTIFACT_ROOT, ARTIFACT_ROOT)
                       for name in previous.ARTIFACT_NAMES) + (
    ARTIFACT_ROOT + "persisted.hex", ARTIFACT_ROOT + "persisted.ld")
GENERATED_BOUNDARY = previous.GENERATED_BOUNDARY
GENERATED_ADAPTER = previous.GENERATED_ADAPTER
GENERATED_RECORDS = WORKER + "src/ack_records_values_v9.rs"
BOUNDARY = OWN + "rust_boundary.rs"
ADAPTER = OWN + "worker_adapter.rs"
RECORDS_EXTENSION = OWN + "records_extension.rs"
SOURCE_COUNT = previous.SOURCE_COUNT + 1
CHANGE_COUNT = SOURCE_COUNT + len(ARTIFACT_NAMES)
private, ORIGINALS = previous.private, previous.ORIGINALS
originals = previous.originals
require, identity, read, once = previous.require, previous.identity, previous.read, previous.once
NORMALIZER_SHA256 = "2abdabbc59aff11e06b8cca3642b153dfb5e759f7d5b0d6ee89bdc9413d2c459"
ORACLE_CFG = b"#[cfg(any(test, not(worker_persisted_ack_values_v2_hia)))]\n"
PERSISTED_ROUTED = (
    b"#[cfg(not(worker_persisted_ack_values_v2_hia))]\n" + previous.PERSISTED_ORIGINAL
    + b"\n#[cfg(worker_persisted_ack_values_v2_hia)]\n"
    b"pub(crate) fn persisted_ack_hashes_for_task(\n"
    b"    ack_log: &Path,\n    task_id: u64,\n) -> Result<PersistedAckHashes> {\n"
    b"    native_ack_lookup_v2::persisted::persisted_ack_hashes_for_task(ack_log, task_id)\n}\n"
)
GUARDS = (
    b"#[cfg(all(worker_ack_records_v1_hia, not(worker_persisted_ack_values_v2_hia)))]\n"
    b'compile_error!("v9 requires the measured persisted-Ack HIA artifact package");\n'
    b"#[cfg(all(worker_persisted_ack_values_v2_hia, not(worker_ack_records_v1_hia)))]\n"
    b'compile_error!("persisted-Ack HIA selection requires the complete typed Ack owner");\n'
)
SYMBOLS = {
    "measure": "trnm_worker_persisted_ack_measure_hia_v2",
    "select": "trnm_worker_persisted_ack_select_hia_v2",
}
HIA_SOURCES = {
    role: "hia/src/worker_agent/persisted_ack_" + role + "_v2.hepta"
    for role in SYMBOLS
}


def normalizer(main):
    matches = re.findall(rb"(?ms)^fn normalize_persisted_tx_hash\(.*?^\}\n", main)
    require(len(matches) == 1, "The original persisted value normalizer is ambiguous")
    require(hashlib.sha256(matches[0]).hexdigest() == NORMALIZER_SHA256,
            "The original persisted value normalizer changed")
    return matches[0]


def records_source(root):
    return read(root, previous.BOUNDARY) + b"\n" + read(root, RECORDS_EXTENSION)


def boundary_source(root):
    records = b"\n" + private._relative_module(GENERATED_BOUNDARY, GENERATED_RECORDS, "records")
    selected = once(previous.lookup_boundary(root), previous.boundary_suffix(), records)
    return selected + b"\n" + private._relative_module(GENERATED_BOUNDARY, BOUNDARY, "persisted")


def adapter_source(root):
    records = previous.adapter_suffix()
    selected = once(previous.lookup_adapter(root), records, b"\n" + ORACLE_CFG + records[1:])
    return selected + b"\n" + private._relative_module(
        GENERATED_ADAPTER, ADAPTER, "persisted")


def preview(root=ROOT):
    root = Path(root).resolve(strict=True)
    original = previous.originals(root)
    result = previous.preview(root)
    body = normalizer(original[MAIN])
    main = once(result[MAIN], previous.PERSISTED_ORIGINAL, PERSISTED_ROUTED)
    main = once(main, body, ORACLE_CFG + body)
    main = once(main, previous.LOAD_WRAPPER, ORACLE_CFG + previous.LOAD_WRAPPER)
    result[MAIN] = once(main, b"mod assigned;\n", GUARDS + b"mod assigned;\n")
    result[GENERATED_RECORDS] = records_source(root)
    result[GENERATED_BOUNDARY] = boundary_source(root)
    result[GENERATED_ADAPTER] = adapter_source(root)
    build = once(result[WORKER + "build.rs"], previous.BUILD_PREFIX, BUILD_PREFIX)
    result[WORKER + "build.rs"] = once(build, previous.BUILD_CALL, BUILD_CALL)
    result[WORKER + "Cargo.toml"] = once(result[WORKER + "Cargo.toml"],
        (previous.FEATURE + " = []\n").encode(), (FEATURE + " = []\n").encode())
    del result[previous.BUILDER]
    result[BUILDER] = read(root, OWN + "build.rs")
    require(len(result) == SOURCE_COUNT and inverse(result, root) == original,
            "Persisted value source overlay did not recover all seven originals")
    require(result[previous.GENERATED_ORIGINAL] == previous.reference_source(),
            "The independent v8 original oracle changed")
    return dict(sorted(result.items()))


def inverse(candidate, root=ROOT):
    root = Path(root)
    restored = dict(candidate)
    body = normalizer(restored[MAIN])
    main = once(restored[MAIN], GUARDS + b"mod assigned;\n", b"mod assigned;\n")
    main = once(main, ORACLE_CFG + body, body)
    main = once(main, ORACLE_CFG + previous.LOAD_WRAPPER, previous.LOAD_WRAPPER)
    restored[MAIN] = once(main, PERSISTED_ROUTED, previous.PERSISTED_ORIGINAL)
    require(restored.pop(GENERATED_RECORDS) == records_source(root),
            "The borrowed records owner extension changed")
    require(restored[GENERATED_BOUNDARY] == boundary_source(root),
            "The persisted value boundary source changed")
    restored[GENERATED_BOUNDARY] = previous.lookup_boundary(root)
    require(restored[GENERATED_ADAPTER] == adapter_source(root),
            "The persisted value adapter source changed")
    restored[GENERATED_ADAPTER] = previous.lookup_adapter(root)
    build = once(restored[WORKER + "build.rs"], BUILD_PREFIX, previous.BUILD_PREFIX)
    restored[WORKER + "build.rs"] = once(build, BUILD_CALL, previous.BUILD_CALL)
    restored[WORKER + "Cargo.toml"] = once(restored[WORKER + "Cargo.toml"],
        (FEATURE + " = []\n").encode(), (previous.FEATURE + " = []\n").encode())
    restored[previous.BUILDER] = restored.pop(BUILDER)
    return previous.inverse(restored)


def source_names(root=ROOT):
    root = Path(root)
    names = set(previous.source_names(root))
    for component in (OWN, VALUES):
        names.update(path.relative_to(root).as_posix() for path in (root / component).rglob("*")
                     if path.is_file() and "__pycache__" not in path.parts)
    names.update(HIA_SOURCES.values())
    names.add("hia/src/worker_agent/persisted_ack_normalize_v2.hepta")
    names.update(("hia/tools/generate_worker_persisted_ack_values_v2.py",
                  "hia/tests/test_worker_persisted_ack_values_v2.py",
                  "hia/tests/test_worker_ingress_consumer_v9.py"))
    return sorted(names)


def sources(root=ROOT):
    return {name: identity(read(root, name)) for name in source_names(root)}


def materialize(reference, candidate, artifacts):
    reference, candidate, artifacts = (Path(path).resolve(strict=True)
                                       for path in (reference, candidate, artifacts))
    require(reference != candidate, "Use distinct real persisted-value reference and candidate checkouts")
    originals(candidate)
    before = sources(reference)
    require(sources(candidate) == before, "Persisted-value composition inputs differ")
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
            "Persisted-value effective source readback differs")
    require(sources(reference) == before, "Persisted-value producer changed during materialization")
    return {"schema": SCHEMA,
            "candidate_sources": {name: identity(raw) for name, raw in effective.items()},
            "artifacts": {name: identity(read(candidate, name)) for name in ARTIFACT_NAMES},
            "inverse": {name: identity(raw) for name, raw in inverse(effective, reference).items()},
            "original_worker_files_changed": False, "runtime_acceptance_by_materialization": False}


def admit(reference, candidate):
    expected = preview(reference)
    actual = {name: read(candidate, name) for name in expected}
    require(actual == expected, "Persisted-value candidate differs from its exact transform")
    require(inverse(actual, reference) == originals(reference), "Persisted-value original inverse differs")
    return {name: identity(raw) for name, raw in actual.items()}
