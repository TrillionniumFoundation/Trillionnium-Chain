"""Explicit reversible source transform for the complete Worker v6 consumer.

Published ordinary sources and historical source manifests are never changed.
preview returns the exact separately-versioned candidate bytes. A materialized
candidate is a real checkout with its own commit, not a reference-source overlay.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WORKER = "trillionnium/crates/trnm-worker-agent/"
SCHEMA = "trnm.worker-private-consumer-source.v3"
PROFILE = "worker_private_submission_v6_hia"
ORIGINALS = {
    WORKER + "src/main.rs": (70819, "479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d"),
    WORKER + "src/commit_salt.rs": (8679, "843b1139818ba54085c8fb8b775f05ba3a74722344f36d93b877a1f342b75b08"),
    WORKER + "build.rs": (8444, "75c9282cdff3712a68a62eaa9414e9b7ee25499a9e7cf5553c45644cac535a40"),
    WORKER + "Cargo.toml": (913, "59117dcaff39ed550f163603337efee31609af7d9cf17dc0f50b6401a70592a4"),
}
LOCK = (42397, "6d4625b498d1233b3ee65b8788b51bbf09ccd3cb2e40fb8609ad05ca5534c72f")
INPUTS = {
    "custody": "hia/platform/worker_private_resource_custody_v3/rust_boundary.rs",
    "automatic": "hia/platform/worker_private_automatic_continuation_v3/rust_boundary.rs",
    "automatic_v5": "hia/platform/worker_private_automatic_continuation_v5/rust_boundary.rs",
    "manual": "hia/platform/worker_private_manual_continuation_v4/rust_boundary.rs",
    "private_owner": "trillionnium/crates/trnm-worker-task-state-boundary/src/private_owner.rs",
    "pending_error_bridge": "hia/platform/worker_private_pending_error_bridge/adapter.rs",
    "manual_pending_error_bridge": "hia/platform/worker_private_manual_pending_error_bridge/adapter.rs",
    "automatic_poison_error_bridge": "hia/platform/worker_private_automatic_poison_error_bridge/adapter.rs",
    "private_submission_facade": "hia/platform/worker_private_submission_facade_v6/entry.rs",
}
MAIN_MARKER = b"mod flush_submission;\n"
MAIN_MODULES = b"""#[cfg(all(test, unix))]
#[path = "private_submission_consumer_tests.rs"]
mod private_submission_consumer_tests;
#[cfg(worker_private_submission_v6_hia)]
mod private_submission_dispatch;
"""
TYPED_MARKER = b"pub(crate) fn append_submission(\n"
TYPED_SELECTION = b"""#[cfg(worker_private_submission_v6_hia)]
pub(crate) use private_submission_dispatch::append_submission;

"""
COMMIT_SELECTION = b"""
#[cfg(worker_private_submission_v6_hia)]
pub(crate) use crate::private_submission_dispatch::{
    append_private_manual_submission, journal_automatic_submission,
};
"""
CARGO_SUFFIX = b"""
# This new library target is compiled by the ordinary Worker. Its dedicated
# component observer harnesses remain in their original qualification gates;
# every original Worker binary test stays enabled.
[lib]
name = "trnm_worker_private_submission_v6"
path = "src/private_submission_v6.rs"
test = false
doctest = false

[build-dependencies]
hex = "0.4"
sha2 = "0.10"
"""
CFG_ORIGINAL = b"#[cfg(not(worker_private_submission_v6_hia))]\n"
BUILD_PREFIX = b"mod private_submission_v6_build;\n"
BUILD_CALL = b"    private_submission_v6_build::configure();\n"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def read(root, name):
    path = Path(root) / name
    require(path.is_file() and path.stat().st_nlink == 1
            and not any(part.is_symlink() for part in (path, *path.parents)),
            "Missing or aliased consumer source: " + name)
    return path.read_bytes()


def once(raw, old, new):
    require(raw.count(old) == 1, "Consumer splice is missing or ambiguous: " + repr(old))
    return raw.replace(old, new, 1)


def _admit_originals(root):
    result = {}
    for name, (size, digest) in ORIGINALS.items():
        raw = read(root, name)
        require(identity(raw) == {"bytes": size, "sha256": digest},
                "Original Worker source changed: " + name)
        result[name] = raw
    require(identity(read(root, "trillionnium/Cargo.lock"))
            == {"bytes": LOCK[0], "sha256": LOCK[1]}, "Original Cargo lock changed")
    return result


def source_names():
    names = set(ORIGINALS) | set(INPUTS.values()) | {"trillionnium/Cargo.lock"}
    names.update(path.relative_to(ROOT).as_posix() for path in HERE.rglob("*")
                 if path.is_file() and "__pycache__" not in path.parts)
    test = "hia/tests/test_worker_private_consumer_v3.py"
    if (ROOT / test).is_file():
        names.add(test)
    return sorted(names)


def sources(root=ROOT):
    return {name: identity(read(root, name)) for name in source_names()}


def _relative_module(target, source, name):
    relative = os.path.relpath(source, Path(target).parent).replace(os.sep, "/")
    return f'#[path = {json.dumps(relative)}]\npub mod {name};\n'.encode()


def preview(root=ROOT):
    root = Path(root).resolve(strict=True)
    original = _admit_originals(root)
    result = dict(original)
    main = once(original[WORKER + "src/main.rs"], MAIN_MARKER, MAIN_MARKER + MAIN_MODULES)
    main = once(main, TYPED_MARKER, TYPED_SELECTION + CFG_ORIGINAL + TYPED_MARKER)
    result[WORKER + "src/main.rs"] = main
    commit = original[WORKER + "src/commit_salt.rs"]
    # Every original top-level item remains complete, at its original path.
    pattern = rb"(?m)^(?=(?:use |const |static |pub\(crate\) fn ))"
    count = len(re.findall(pattern, commit))
    require(count == 12, "Unexpected original private journal item roster")
    result[WORKER + "src/commit_salt.rs"] = re.sub(pattern, CFG_ORIGINAL, commit) + COMMIT_SELECTION
    build = once(original[WORKER + "build.rs"], b"fn main() {\n", b"fn main() {\n" + BUILD_CALL)
    result[WORKER + "build.rs"] = BUILD_PREFIX + build
    cargo = once(original[WORKER + "Cargo.toml"], b"[features]\n",
                 b"[features]\nworker-private-submission-candidate = []\n")
    result[WORKER + "Cargo.toml"] = cargo + CARGO_SUFFIX
    result[WORKER + "src/private_submission_dispatch.rs"] = read(root, "hia/platform/worker_private_consumer_v3/dispatch.rs")
    result[WORKER + "src/private_submission_consumer_tests.rs"] = read(root, "hia/platform/worker_private_consumer_v3/consumer_tests.rs")
    result[WORKER + "private_submission_v6_build.rs"] = read(root, "hia/platform/worker_private_consumer_v3/build.rs")
    library_path = WORKER + "src/private_submission_v6.rs"
    library = (b"//! Explicit complete private-submission v6 library for the ordinary Worker.\n"
               b"#![cfg(all(worker_private_submission_v6_hia, not(test)))]\n"
               b"#![deny(unsafe_op_in_unsafe_fn)]\n"
               b"extern crate self as trnm_worker_task_state_boundary;\n")
    custody_path = WORKER + "src/private_native_v6/custody.rs"
    module_sources = {name: INPUTS[name] for name in (
        "private_owner", "pending_error_bridge", "manual_pending_error_bridge",
        "automatic_poison_error_bridge", "private_submission_facade")}
    module_sources["custody_boundary"] = custody_path
    for name, source in sorted(module_sources.items()):
        library += _relative_module(library_path, source, name)
    library += (b"pub use custody_boundary::automatic_v5 as private_automatic_continuation;\n"
                b"pub use custody_boundary::manual as private_manual_continuation;\n")
    result[library_path] = library
    custody = read(root, INPUTS["custody"])
    require(sha256(custody).hexdigest() == "6e496908b049623aa542688f26289a5dda5f53858c7b685b55ca1e0c49dce6ab",
            "Frozen real custodian changed")
    for name in ("automatic", "manual", "automatic_v5"):
        custody += b"\n" + _relative_module(custody_path, INPUTS[name], name)
    result[custody_path] = custody
    recovered = inverse(result)
    require(recovered == original, "Consumer inverse did not recover complete originals")
    return dict(sorted(result.items()))


def inverse(candidate):
    """Admit only the documented four ordinary-source changes, never arbitrary edits."""
    result = {}
    main = candidate[WORKER + "src/main.rs"]
    main = once(main, MAIN_MARKER + MAIN_MODULES, MAIN_MARKER)
    main = once(main, TYPED_SELECTION + CFG_ORIGINAL + TYPED_MARKER, TYPED_MARKER)
    result[WORKER + "src/main.rs"] = main
    commit = candidate[WORKER + "src/commit_salt.rs"]
    require(commit.endswith(COMMIT_SELECTION), "Private journal dispatch suffix differs")
    commit = commit[:-len(COMMIT_SELECTION)]
    require(commit.count(CFG_ORIGINAL) == 12, "Private journal original item selection differs")
    result[WORKER + "src/commit_salt.rs"] = commit.replace(CFG_ORIGINAL, b"")
    build = candidate[WORKER + "build.rs"]
    require(build.startswith(BUILD_PREFIX), "Private consumer build prefix differs")
    build = once(build[len(BUILD_PREFIX):], b"fn main() {\n" + BUILD_CALL, b"fn main() {\n")
    result[WORKER + "build.rs"] = build
    cargo = candidate[WORKER + "Cargo.toml"]
    require(cargo.endswith(CARGO_SUFFIX), "Private consumer Cargo suffix differs")
    cargo = once(cargo[:-len(CARGO_SUFFIX)], b"[features]\nworker-private-submission-candidate = []\n", b"[features]\n")
    result[WORKER + "Cargo.toml"] = cargo
    for name, raw in result.items():
        expected = ORIGINALS[name]
        require(identity(raw) == {"bytes": expected[0], "sha256": expected[1]},
                "Candidate inverse does not recover the exact original: " + name)
    return result


def materialize(root, candidate):
    """Apply to a separate existing checkout; no source files are removed."""
    root, candidate = Path(root).resolve(strict=True), Path(candidate).resolve(strict=True)
    require(root != candidate, "Use a separate candidate checkout")
    _admit_originals(candidate)
    output = preview(root)
    for name in output:
        if name not in ORIGINALS:
            require(not (candidate / name).exists(), "Candidate generated path already exists: " + name)
    before = sources(root)
    require(sources(candidate) == before,
            "Candidate checkout does not contain the complete identical consumer inputs")
    for name, raw in output.items():
        path = candidate / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    effective = {name: identity(read(candidate, name)) for name in output}
    require(effective == {name: identity(raw) for name, raw in output.items()}, "Candidate write readback differs")
    require(sources(root) == before, "Original source changed while materializing candidate")
    return {"schema": SCHEMA, "ordinary_paths": list(ORIGINALS), "source_inputs": before,
            "candidate_sources": effective, "inverse": {name: identity(raw) for name, raw in inverse(output).items()},
            "original_sources_changed": False, "production_activation": False,
            "runtime_qualification_by_materialization": False}


def admit(root, candidate):
    """Validate the whole new source domain, including all generated adapters."""
    expected = preview(root)
    actual = {name: read(candidate, name) for name in expected}
    require(actual == expected, "Effective candidate source differs from the reviewed transform")
    restored = inverse(actual)
    return {"schema": SCHEMA,
            "candidate_sources": {name: identity(raw) for name, raw in actual.items()},
            "inverse": {name: identity(raw) for name, raw in restored.items()},
            "ordinary_paths": list(ORIGINALS)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--receipt", required=True)
    args = parser.parse_args()
    receipt = materialize(ROOT, args.candidate)
    Path(args.receipt).write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"schema": SCHEMA, "ordinary_paths": len(ORIGINALS),
                      "generated_paths": len(receipt["candidate_sources"]) - len(ORIGINALS)}))
