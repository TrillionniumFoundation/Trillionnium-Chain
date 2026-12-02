#!/usr/bin/env python3
"""Reproduce the exact bounded component inputs without compiling a Node.

Verify extracted function/test bytes against the pinned repository source and
all resolved dependency identities against the repository's original lockfile.
The retained legacy frame is immutable evidence, not reconstructed phase data.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re
import tomllib
import zipfile


SOURCE = "trillionnium/crates/trnm-pon-node/src/store/pq_rollback_witness/combined_tests/failure_observation.rs"
SOURCE_SHA256 = "0dd1b76f37e62a786eb45d1d96e81a7be752bd713732ae4bfb6c27707da72e06"
INPUT_SHA256 = "073fc0caef732a8be5ec1981b46ebe747e4386e52e528ba01d89d706443e8fe9"
FILES = {
    "Cargo.lock": "COMPONENT_CARGO_LOCK.toml",
    "Cargo.toml": "COMPONENT_CARGO_MANIFEST.toml",
    "component.rs": "component.rs",
    "ORIGINAL_FAILURE_FRAME.txt": "ORIGINAL_FAILURE_FRAME.txt",
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def item(text, start):
    # The pinned, rustfmt-formatted items have column-zero closing braces.
    index = text.index(start)
    return text[index:text.index("\n}\n", index) + 3]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--original-zip", type=Path)
    args = parser.parse_args()
    evidence = Path(__file__).resolve().parent
    input_bytes = (evidence / "COMPONENT_INPUT.json").read_bytes()
    if digest(input_bytes) != INPUT_SHA256:
        raise ValueError("retained component input identity changed")
    inputs = json.loads(input_bytes)
    source_bytes = (args.source_root / SOURCE).read_bytes()
    if digest(source_bytes) != SOURCE_SHA256:
        raise ValueError("production diagnostic source identity changed")
    if inputs["production_source"] != SOURCE or inputs["production_source_sha256"] != SOURCE_SHA256:
        raise ValueError("component source binding changed")
    source = source_bytes.decode()
    raw_files = {name: (evidence / saved_name).read_bytes() for name, saved_name in FILES.items()}
    if set(inputs["files"]) != set(raw_files):
        raise ValueError("component file roster changed")
    for name, raw in raw_files.items():
        expected = inputs["files"][name]
        if len(raw) != expected["bytes"] or digest(raw) != expected["sha256"]:
            raise ValueError("component file identity changed: " + name)
    component = raw_files["component.rs"].decode()
    for name in inputs["extracted_functions"]:
        if item(source, "fn " + name + "(") != item(component, "fn " + name + "("):
            raise ValueError("component function differs from actual source: " + name)
    for name in inputs["original_file_tests"]:
        marker = "#[test]\nfn " + name + "("
        if item(source, marker) != item(component, marker):
            raise ValueError("component test differs from actual source: " + name)
    enum = "#[derive(Clone, Copy)]\nenum CasSide {"
    if item(source, enum) != item(component, enum):
        raise ValueError("side selector differs from actual source")
    for name in ("PREFIX", "PHASE_PREFIX", "MAX_LINE_BYTES", "MAX_FAILURE_LOG_BYTES"):
        pattern = r"^const " + name + r":.*;$"
        if re.search(pattern, source, re.M).group() != re.search(pattern, component, re.M).group():
            raise ValueError("component constant differs from actual source: " + name)
    original_packages = tomllib.loads((args.source_root / "trillionnium/Cargo.lock").read_text())["package"]
    original = {(row["name"], row["version"]): row for row in original_packages}
    resolved = tomllib.loads(raw_files["Cargo.lock"].decode())["package"]
    for row in resolved:
        if row["name"] == "trnm-pq-failure-phase-component":
            continue
        expected = original.get((row["name"], row["version"]))
        if expected is None or any(row.get(field) != expected.get(field) for field in ("source", "checksum")):
            raise ValueError("resolved dependency differs from original workspace lock")
    original_zip_verified = False
    if args.original_zip is not None:
        raw = args.original_zip.read_bytes()
        if digest(raw) != inputs["original_artifact_sha256"]:
            raise ValueError("original runtime ZIP identity changed")
        with zipfile.ZipFile(args.original_zip) as archive:
            log = archive.read(inputs["original_member"])
        if digest(log) != inputs["original_member_sha256"]:
            raise ValueError("original runtime log identity changed")
        lines = [line for line in log.splitlines(keepends=True)
                 if line.startswith(b"TRNM_PQ_FIXTURE_FAILURE_V1 ")]
        if lines != [raw_files["ORIGINAL_FAILURE_FRAME.txt"]]:
            raise ValueError("retained frame is not the exact single original frame")
        original_zip_verified = True
    args.output.mkdir(parents=True, exist_ok=False)
    for name, raw in raw_files.items():
        (args.output / name).write_bytes(raw)
    (args.output / "INPUT.json").write_bytes(input_bytes)
    print(json.dumps({"schema": "trnm-pq-phase-component-reproduction-v1",
                      "output": str(args.output), "source_sha256": SOURCE_SHA256,
                      "input_sha256": INPUT_SHA256,
                      "exact_source_functions": len(inputs["extracted_functions"]),
                      "exact_source_tests": len(inputs["original_file_tests"]),
                      "resolved_registry_packages": len(resolved) - 1,
                      "original_zip_reverified": original_zip_verified,
                      "native_node_or_cas_qualification": False}))


if __name__ == "__main__":
    main()
