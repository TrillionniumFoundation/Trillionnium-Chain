"""Explicit composition of the frozen private v6 and ingress v3 Worker owners.

The reference files remain unchanged. The candidate is a real separately
committed checkout. Complete inverse recovery of the four original files is
required before any candidate can be qualified.
"""
from __future__ import annotations

from pathlib import Path
import json

from hia.platform.worker_private_consumer_v3 import transform as private

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
WORKER = private.WORKER
SCHEMA = "trnm.worker-private-v6-ingress-v3-source.v1"
PROFILE = "TRNM_WORKER_COMPOSED_NATIVE_PROFILE"
PROFILE_VALUE = "private-v6-ingress-v1"
FEATURE = "worker-composed-native-candidate"
MODULE = b"#[cfg(worker_ingress_snapshot_v1_hia)]\nmod ingress_snapshot_consumer_v1;\n"
MARKER = b"pub(crate) fn load_ingress_snapshot(path: &Path) -> Result<IngressSnapshot> {\n"
SELECTION = (b"#[cfg(worker_ingress_snapshot_v1_hia)]\n"
             b"pub(crate) use ingress_snapshot_consumer_v1::load as load_ingress_snapshot;\n\n"
             b"#[cfg(not(worker_ingress_snapshot_v1_hia))]\n")
BUILD_PREFIX = b"mod composed_native_v1_build;\n"
BUILD_CALL = b"    composed_native_v1_build::configure();\n"
LIBRARY = WORKER + "src/private_submission_v6.rs"
DISPATCH = WORKER + "src/ingress_snapshot_consumer_v1.rs"
BUILDER = WORKER + "composed_native_v1_build.rs"
BOUNDARIES = {
    "rust_boundary": "hia/platform/worker_journal_ingress_snapshot_v3/rust_boundary.rs",
    "serde_error": "hia/platform/worker_journal_ingress_snapshot_v2/serde_error.rs",
    "utf8_error": "hia/platform/worker_journal_ingress_snapshot_v3/utf8_error.rs",
}
OWN = "hia/platform/worker_ingress_consumer_v1/"
ARTIFACT_ROOT = WORKER + "composed_native_v1/"
ARTIFACT_NAMES = tuple(ARTIFACT_ROOT + name for name in (
    "manifest.json", "binding.rs", "private.hex", "private.ld", "ingress.hex", "ingress.ld",
))
require, identity, read, once = private.require, private.identity, private.read, private.once


def library_suffix():
    return b"\n" + b"".join(private._relative_module(LIBRARY, source, name)
                           for name, source in BOUNDARIES.items())


def dispatch_source():
    source = (b"//! Explicit ordinary Worker ingress selection.\n"
              b"use trnm_worker_private_submission_v6::{rust_boundary, serde_error, utf8_error};\n")
    source += private._relative_module(DISPATCH, OWN + "adapter.rs", "adapter")
    source += b"pub(crate) use adapter::load;\n"
    source += b"#[cfg(test)]\n" + private._relative_module(
        DISPATCH, OWN + "regression_tests.rs", "regression_tests")
    return source


def preview(root=ROOT):
    """Return exact effective sources without rewriting any retained owner."""
    root = Path(root).resolve(strict=True)
    original = private._admit_originals(root)
    result = private.preview(root)
    main = once(result[WORKER + "src/main.rs"], private.MAIN_MARKER,
                private.MAIN_MARKER + MODULE)
    result[WORKER + "src/main.rs"] = once(main, MARKER, SELECTION + MARKER)
    build = once(result[WORKER + "build.rs"], b"fn main() {\n",
                 b"fn main() {\n" + BUILD_CALL)
    result[WORKER + "build.rs"] = BUILD_PREFIX + build
    result[WORKER + "Cargo.toml"] = once(result[WORKER + "Cargo.toml"], b"[features]\n",
        b"[features]\nworker-composed-native-candidate = []\n")
    result[LIBRARY] += library_suffix()
    result[DISPATCH] = dispatch_source()
    result[BUILDER] = read(root, OWN + "build.rs")
    require(inverse(result) == original, "Composed inverse did not recover every original byte")
    return dict(sorted(result.items()))


def inverse(candidate):
    """Undo only documented splices, then use the unchanged private inverse."""
    restored = dict(candidate)
    main = once(restored[WORKER + "src/main.rs"], private.MAIN_MARKER + MODULE,
                private.MAIN_MARKER)
    restored[WORKER + "src/main.rs"] = once(main, SELECTION + MARKER, MARKER)
    build = restored[WORKER + "build.rs"]
    require(build.startswith(BUILD_PREFIX), "Composed build prefix differs")
    restored[WORKER + "build.rs"] = once(build[len(BUILD_PREFIX):],
        b"fn main() {\n" + BUILD_CALL, b"fn main() {\n")
    restored[WORKER + "Cargo.toml"] = once(restored[WORKER + "Cargo.toml"],
        b"[features]\nworker-composed-native-candidate = []\n", b"[features]\n")
    suffix = library_suffix()
    require(restored[LIBRARY].endswith(suffix), "Composed library boundary modules differ")
    restored[LIBRARY] = restored[LIBRARY][:-len(suffix)]
    require(restored[DISPATCH] == dispatch_source(), "Composed binary module differs")
    return private.inverse(restored)


def source_names(root=ROOT):
    root = Path(root)
    names = set(private.source_names()) | set(BOUNDARIES.values())
    for component in (OWN, "hia/platform/worker_journal_ingress_snapshot_static_v1/"):
        names.update(p.relative_to(root).as_posix() for p in (root / component).rglob("*")
                     if p.is_file() and "__pycache__" not in p.parts)
    return sorted(names)


def sources(root=ROOT):
    return {name: identity(read(root, name)) for name in source_names(root)}


def materialize(reference, candidate, artifacts):
    reference, candidate, artifacts = (Path(path).resolve(strict=True)
                                       for path in (reference, candidate, artifacts))
    require(reference != candidate, "Use a separate real candidate checkout")
    private._admit_originals(candidate)
    before = sources(reference)
    require(sources(candidate) == before, "Candidate source inputs differ from producer")
    effective = preview(reference)
    for name in effective:
        if name not in private.ORIGINALS:
            require(not (candidate / name).exists(), "Generated candidate source already exists: " + name)
    for name in ARTIFACT_NAMES:
        require(not (candidate / name).exists(), "Composed native artifact already exists: " + name)
    for name, raw in effective.items():
        path = candidate / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    for name in ARTIFACT_NAMES:
        path = candidate / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(read(artifacts, Path(name).name))
    require({name: read(candidate, name) for name in effective} == effective,
            "Effective candidate readback differs")
    require(sources(reference) == before, "Producer sources changed during materialization")
    return {"schema": SCHEMA, "candidate_sources": {name: identity(raw) for name, raw in effective.items()},
            "artifacts": {name: identity(read(candidate, name)) for name in ARTIFACT_NAMES},
            "inverse": {name: identity(raw) for name, raw in inverse(effective).items()},
            "original_worker_files_changed": False, "runtime_acceptance_by_materialization": False}


def admit(reference, candidate):
    expected = preview(reference)
    actual = {name: read(candidate, name) for name in expected}
    require(actual == expected, "Candidate differs from the exact composed source transform")
    require(inverse(actual) == private._admit_originals(reference), "Composed inverse differs")
    return {name: identity(raw) for name, raw in actual.items()}
