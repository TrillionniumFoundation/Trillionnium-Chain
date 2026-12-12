#!/usr/bin/env python3
"""Recheck this recorded fixed-base object read; never run a provider or model."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

READER = "scripts/ci/check_pq_source_provider_candidate_v3.py"
READER_SHA256 = "b797c42470f39188f2a3d671c01aef9cc78e692b705e08966111a14c471d5078"
BASE = "948770dc3cc30e242afe8981d6940780ee961784"
TREE = "320ee2bc1aa9806e132313943be7848a879c8ce2"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def need(value, message):
    if not value:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    manifest = json.loads((here / "FILES.json").read_bytes())
    for path, expected in manifest["files"].items():
        name = Path(path)
        need(not name.is_absolute() and ".." not in name.parts, "non-relative evidence path")
        data = (here / name).read_bytes()
        need(len(data) == expected["bytes"] and sha(data) == expected["sha256"],
             "retained evidence identity differs: " + path)
    reader = args.repo.resolve() / READER
    need(sha(reader.read_bytes()) == READER_SHA256, "reader version differs from recorded read")
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("trnm_fixed_base_reader", reader)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    original = module.json_value((here / "FIXED_BASE_COMPLETE_READ.json").read_bytes())
    identities = module.json_value(gzip.decompress(
        (here / "FIXED_BASE_CONTENT_IDENTITIES.json.gz").read_bytes()))
    base = module.GitSource(args.repo, BASE)
    need(base.commit == BASE and base.tree == TREE, "actual fixed Git snapshot differs")
    pins = module.previous_map(base)
    scope = set(pins) | set(module.PRESERVED)
    need(scope == set(identities), "retained complete path scope differs")
    base.read_many(sorted(scope))
    actual = {path: base.identity(path) for path in sorted(scope)}
    need(actual == identities, "actual Git content differs from complete recorded identities")
    need(all(base.entries[path]["git_blob"] == oid for path, oid in pins.items()),
         "actual fixed tree differs from preserved V2 map")
    coverage = module.check_coverage(base.entries, set(pins))
    declared = {path: actual[path] for path in sorted(pins)}
    unique = {row["git_blob"]: row["bytes"] for row in actual.values()}
    declared_unique = {row["git_blob"]: row["bytes"] for row in declared.values()}
    counts = {
        "declared_paths": len(declared), "declared_unique_blobs": len(declared_unique),
        "declared_path_bytes": sum(row["bytes"] for row in declared.values()),
        "declared_unique_bytes": sum(declared_unique.values()),
        "union_with_preserved_input_paths": len(actual), "union_unique_blobs": len(unique),
        "union_path_bytes": sum(row["bytes"] for row in actual.values()),
        "union_unique_bytes": sum(unique.values()), "largest_blob_bytes": max(unique.values()),
        "per_blob_cap": module.MAX_BLOB, "per_batch_cap": module.MAX_BATCH,
        "baseline_content_map_sha256": module.digest(module.canonical(declared)),
        "pq_coverage_paths": coverage,
    }
    need(all(original[key] == value for key, value in counts.items()), "original observation differs")
    need(original["qualification"] == module.QUALIFICATION, "recorded qualification changed")
    need(original["full_v3_provider_gate_executed"] is False, "scope was promoted")
    preserved = module.json_value((here / "PRESERVED_INPUTS.json").read_bytes())
    need(preserved["inputs"] == {path: actual[path] for path in module.PRESERVED},
         "preserved V1/V2 input identity differs")
    base.unchanged_head()
    print(json.dumps({
        "schema": "trnm-provider-v3-fixed-base-package-readback-v1", "result": "PASS",
        "fixed_source_commit": base.commit, "fixed_source_tree": base.tree,
        "carrier_head_observed_only": base.observed_head, "reader_sha256": READER_SHA256,
        "counts": counts, "full_v3_provider_gate_executed": False,
        "qualification": module.QUALIFICATION,
        "scope": "recorded historical Git bytes and coverage; no native/ancestry/attestation claim",
    }, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"result": "FAIL", "error": str(exc)}), file=sys.stderr)
        raise SystemExit(1)
