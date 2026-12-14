"""Reversibly add complete ingress CAS to the qualified private/read selection."""
from pathlib import Path

from hia.platform.worker_ingress_consumer_v1 import transform as read_consumer

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
WORKER = read_consumer.WORKER
OWN = "hia/platform/worker_ingress_consumer_v2/"
SCHEMA = "trnm.worker-private-ingress-replace-source.v2"
PROFILE = read_consumer.PROFILE
PROFILE_VALUE = "private-v6-ingress-v3-replace-v2"
FEATURE = "worker-composed-native-v2-candidate"
private = read_consumer.private
require, identity, read, once = (read_consumer.require, read_consumer.identity,
                                read_consumer.read, read_consumer.once)
LIBRARY = read_consumer.LIBRARY
DISPATCH = WORKER + "src/ingress_replace_consumer_v2.rs"
BUILDER = WORKER + "composed_native_v2_build.rs"
BOUNDARY = "hia/platform/worker_journal_replace_v2/rust_boundary.rs"
JOURNAL_ORIGINAL = WORKER + "src/worker_journal.rs"
JOURNAL_SELECTED = WORKER + "src/worker_journal_cas_v2.rs"
JOURNAL_IDENTITY = {"bytes": 11258,
                    "sha256": "7a9cb50d12fdfbffcf990cb8cbd896e4c1888d60226a64f9c0681bca47193d08"}
JOURNAL_MODULE = b"mod worker_journal;\n"
JOURNAL_SELECTION = (b"#[cfg(not(worker_ingress_replace_v2_hia))]\nmod worker_journal;\n"
                     b"#[cfg(worker_ingress_replace_v2_hia)]\n"
                     b"#[path = \"worker_journal_cas_v2.rs\"]\nmod worker_journal;\n")
JOURNAL_REFERENCE_CFG = b"#[cfg(any(test, not(worker_ingress_replace_v2_hia)))]\n"
JOURNAL_IMPORT = b"use serde::{de::DeserializeOwned, Serialize};\n"
JOURNAL_SELECTED_IMPORT = (b"use serde::de::DeserializeOwned;\n" + JOURNAL_REFERENCE_CFG
                           + b"use serde::Serialize;\n")
JOURNAL_FUNCTIONS = (b"fn encode<T: Serialize>(records: &[T]) -> Result<Vec<u8>> {\n",
                     b"pub(crate) fn replace<T: Serialize>(\n")
MODULE = b"#[cfg(worker_ingress_replace_v2_hia)]\nmod ingress_replace_consumer_v2;\n"
MARKER = b"pub(crate) fn save_ingress_snapshot(path: &Path, snapshot: &IngressSnapshot) -> Result<()> {\n"
SELECTION = (b"#[cfg(worker_ingress_replace_v2_hia)]\n"
             b"pub(crate) use ingress_replace_consumer_v2::save as save_ingress_snapshot;\n\n"
             b"#[cfg(not(worker_ingress_replace_v2_hia))]\n")
BUILD_PREFIX = b"mod composed_native_v2_build;\n"
BUILD_CALL = b"    composed_native_v2_build::configure();\n"
ARTIFACT_ROOT = WORKER + "composed_native_v2/"
ARTIFACT_NAMES = tuple(ARTIFACT_ROOT + name for name in (
    "manifest.json", "binding.rs", "private.hex", "private.ld",
    "ingress.hex", "ingress.ld", "replace.hex", "replace.ld",
))


def library_suffix():
    return b"\n" + private._relative_module(LIBRARY, BOUNDARY, "replace_boundary")


def journal_source(original):
    require(identity(original) == JOURNAL_IDENTITY, "The actual original journal source changed")
    result = once(original, JOURNAL_IMPORT, JOURNAL_SELECTED_IMPORT)
    for marker in JOURNAL_FUNCTIONS:
        result = once(result, marker, JOURNAL_REFERENCE_CFG + marker)
    return result


def journal_inverse(selected):
    original = once(selected, JOURNAL_SELECTED_IMPORT, JOURNAL_IMPORT)
    for marker in JOURNAL_FUNCTIONS:
        original = once(original, JOURNAL_REFERENCE_CFG + marker, marker)
    require(identity(original) == JOURNAL_IDENTITY and journal_source(original) == selected,
            "The derived journal does not recover its exact original body and test visibility")
    return original


def dispatch_source():
    raw = (b"//! Explicit ordinary Worker raw-journal CAS selection.\n"
           b"use trnm_worker_private_submission_v6::replace_boundary;\n")
    raw += private._relative_module(DISPATCH, OWN + "adapter.rs", "adapter")
    raw += b"pub(crate) use adapter::save;\n"
    raw += b"#[cfg(test)]\n" + private._relative_module(
        DISPATCH, OWN + "regression_tests.rs", "regression_tests")
    return raw


def preview(root=ROOT):
    root = Path(root).resolve(strict=True)
    original = private._admit_originals(root)
    result = read_consumer.preview(root)
    main = once(result[WORKER + "src/main.rs"], read_consumer.MODULE,
                MODULE + read_consumer.MODULE)
    main = once(main, JOURNAL_MODULE, JOURNAL_SELECTION)
    result[WORKER + "src/main.rs"] = once(main, MARKER, SELECTION + MARKER)
    build = once(result[WORKER + "build.rs"], read_consumer.BUILD_PREFIX, BUILD_PREFIX)
    result[WORKER + "build.rs"] = once(build, read_consumer.BUILD_CALL, BUILD_CALL)
    result[WORKER + "Cargo.toml"] = once(result[WORKER + "Cargo.toml"],
        (read_consumer.FEATURE + " = []\n").encode(), (FEATURE + " = []\n").encode())
    result[LIBRARY] += library_suffix()
    del result[read_consumer.BUILDER]
    result[BUILDER] = read(root, OWN + "build.rs")
    result[DISPATCH] = dispatch_source()
    result[JOURNAL_SELECTED] = journal_source(read(root, JOURNAL_ORIGINAL))
    require(len(result) == 13 and inverse(result) == original,
            "CAS transform did not retain the complete four-file original inverse")
    return dict(sorted(result.items()))


def inverse(candidate):
    restored = dict(candidate)
    main = once(restored[WORKER + "src/main.rs"], MODULE + read_consumer.MODULE,
                read_consumer.MODULE)
    main = once(main, JOURNAL_SELECTION, JOURNAL_MODULE)
    restored[WORKER + "src/main.rs"] = once(main, SELECTION + MARKER, MARKER)
    build = once(restored[WORKER + "build.rs"], BUILD_PREFIX, read_consumer.BUILD_PREFIX)
    restored[WORKER + "build.rs"] = once(build, BUILD_CALL, read_consumer.BUILD_CALL)
    restored[WORKER + "Cargo.toml"] = once(restored[WORKER + "Cargo.toml"],
        (FEATURE + " = []\n").encode(), (read_consumer.FEATURE + " = []\n").encode())
    suffix = library_suffix()
    require(restored[LIBRARY].endswith(suffix), "CAS library owner changed")
    restored[LIBRARY] = restored[LIBRARY][:-len(suffix)]
    require(restored[DISPATCH] == dispatch_source(), "CAS binary dispatch changed")
    restored[read_consumer.BUILDER] = restored.pop(BUILDER)
    del restored[DISPATCH]
    journal_inverse(restored.pop(JOURNAL_SELECTED))
    return read_consumer.inverse(restored)


def source_names(root=ROOT):
    root = Path(root)
    names = set(read_consumer.source_names(root)) | {BOUNDARY, JOURNAL_ORIGINAL}
    for component in (OWN, "hia/platform/worker_journal_replace_v2/",
                      "hia/platform/worker_journal_replace_static_v2/"):
        names.update(path.relative_to(root).as_posix()
                     for path in (root / component).rglob("*")
                     if path.is_file() and "__pycache__" not in path.parts)
    return sorted(names)


def sources(root=ROOT):
    return {name: identity(read(root, name)) for name in source_names(root)}


def materialize(reference, candidate, artifacts):
    reference, candidate, artifacts = (Path(path).resolve(strict=True)
                                       for path in (reference, candidate, artifacts))
    require(reference != candidate, "Use a distinct real CAS candidate checkout")
    private._admit_originals(candidate)
    before = sources(reference)
    require(sources(candidate) == before, "CAS candidate source inputs differ")
    effective = preview(reference)
    for name in effective:
        if name not in private.ORIGINALS:
            require(not (candidate / name).exists(), "CAS generated source already exists: " + name)
    for name in ARTIFACT_NAMES:
        require(not (candidate / name).exists(), "CAS generated artifact already exists: " + name)
    for name, raw in effective.items():
        path = candidate / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    for name in ARTIFACT_NAMES:
        path = candidate / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(read(artifacts, Path(name).name))
    require({name: read(candidate, name) for name in effective} == effective,
            "CAS effective source readback differs")
    require(sources(reference) == before, "CAS producer changed during materialization")
    return {"schema": SCHEMA,
            "candidate_sources": {name: identity(raw) for name, raw in effective.items()},
            "artifacts": {name: identity(read(candidate, name)) for name in ARTIFACT_NAMES},
            "inverse": {name: identity(raw) for name, raw in inverse(effective).items()},
            "original_worker_files_changed": False, "runtime_acceptance_by_materialization": False}


def admit(reference, candidate):
    expected = preview(reference)
    actual = {name: read(candidate, name) for name in expected}
    require(actual == expected, "CAS candidate differs from the complete source transform")
    require(inverse(actual) == private._admit_originals(reference), "CAS original inverse differs")
    return {name: identity(raw) for name, raw in actual.items()}
