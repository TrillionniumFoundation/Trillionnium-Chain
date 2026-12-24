#!/usr/bin/env python3
"""Strict current correspondence for the immutable, unqualified V3 root register."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import pq_root_dependency_register as frozen
import pq_root_dependency_register_current_v5 as predecessor
from pq_source_reader import SourceReadError, read_regular

SCHEMA = "trnm-pq-root-register-current-result-v6"
MAP_SCHEMA = "trnm-pq-root-source-correspondence-current-v6"
DEFAULT_MAP = "config/pon/pq-root-source-correspondence-current-v6.json"
EXPECTED_MAP_SHA256 = "251b22d6e801005c804e78cd41614b19dcfda94c1fa34953c795e15c933294cc"
EXPECTED_CURRENT_FILES_SHA256 = "f4a56306dfebe7e051fd96ab0e01d09dc311c7163ea53bd3e84c6b7897bcf1c0"
FROZEN_MANIFEST_SHA256 = "f7d5acafefc33571663b483c0fbd17b55d33be98fcc1df4336de5aa4c2c2ac9a"
CHANGED = frozenset(('trillionnium/Cargo.lock', 'trillionnium/Cargo.toml', 'trillionnium/crates/trnm-crypto-primitives/Cargo.toml', 'trillionnium/crates/trnm-crypto-primitives/src/lib.rs', 'trillionnium/crates/trnm-pon-node/Cargo.toml'))
QUALIFICATION = {'actual_lifetime_failure_bound': None, 'whole_chain_pq_qualified': False, 'production_activation': False, 'pq_128_qualified': False, 'composition_coverage_proved': False, 'theorem_applicability_verified': False}
FROZEN_IDENTITY = {'path': 'config/pon/pq-root-dependency-register-v3.json', 'sha256': 'f7d5acafefc33571663b483c0fbd17b55d33be98fcc1df4336de5aa4c2c2ac9a', 'declared_snapshot_sha256': '7858f121ad6fda2a4c242739fa4a1f9ecc8d86cbf21fcc1eba297f4a98cd8cad', 'review_base_revision': '822b973426c3c40d6aab11c74ef7ee69f60257c3'}
MAX_BYTES = frozen.MAX_BYTES


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def identity(raw):
    return {"bytes": len(raw), "sha256": sha(raw),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def inspect(root):
    root = Path(root)
    try:
        map_raw = read_regular(root, DEFAULT_MAP, MAX_BYTES)
        frozen.require(sha(map_raw) == EXPECTED_MAP_SHA256, "current root map differs from reviewed bytes")
        mapping = frozen.strict_json(map_raw)
        frozen.fields(mapping, ("schema", "status", "frozen_register", "previous_correspondence", "current_source_files_sha256",
                                "current_source_snapshot_sha256", "reviewed_transition", "qualification"), "current root map")
        frozen.require(mapping["schema"] == MAP_SCHEMA and mapping["status"] == "HOLD", "wrong current root namespace")
        frozen.exact(mapping["frozen_register"], FROZEN_IDENTITY, "frozen root identity")
        frozen.exact(mapping["qualification"], QUALIFICATION, "qualification")
        old_raw = read_regular(root, frozen.DEFAULT_MANIFEST, MAX_BYTES)
        frozen.require(sha(old_raw) == FROZEN_MANIFEST_SHA256, "frozen root manifest differs from reviewed bytes")
        old = frozen.strict_json(old_raw)
        result = frozen.validate_manifest(old)
        previous_raw = read_regular(root, predecessor.DEFAULT_MAP, MAX_BYTES)
        frozen.require(sha(previous_raw) == predecessor.EXPECTED_MAP_SHA256, "prior immutable root V5 correspondence differs")
        prior = frozen.strict_json(previous_raw)
        frozen.exact(prior["frozen_register"], FROZEN_IDENTITY, "prior root V5 frozen identity")
        frozen.exact(prior["qualification"], QUALIFICATION, "prior root V5 qualification")
        frozen.require(prior["schema"] == predecessor.MAP_SCHEMA and prior["status"] == "HOLD"
                       and prior["current_source_snapshot_sha256"] == predecessor.EXPECTED_CURRENT_FILES_SHA256
                       and sha(canonical(prior["current_source_files_sha256"])) == predecessor.EXPECTED_CURRENT_FILES_SHA256,
                       "prior root V5 historical snapshot differs")
        frozen.exact(mapping["previous_correspondence"], {"path": predecessor.DEFAULT_MAP, "sha256": predecessor.EXPECTED_MAP_SHA256,
                     "source_snapshot_sha256": predecessor.EXPECTED_CURRENT_FILES_SHA256}, "prior correspondence identity")
        older_raw = read_regular(root, predecessor.predecessor.DEFAULT_MAP, MAX_BYTES)
        older_reader = predecessor.predecessor
        frozen.require(sha(older_raw) == older_reader.EXPECTED_MAP_SHA256, "prior immutable root V4 correspondence differs")
        older = frozen.strict_json(older_raw)
        frozen.exact(older["frozen_register"], FROZEN_IDENTITY, "prior root V4 frozen identity")
        frozen.exact(older["qualification"], QUALIFICATION, "prior root V4 qualification")
        frozen.require(older["schema"] == older_reader.MAP_SCHEMA and older["status"] == "HOLD"
                       and older["current_source_snapshot_sha256"] == older_reader.EXPECTED_CURRENT_FILES_SHA256
                       and sha(canonical(older["current_source_files_sha256"])) == older_reader.EXPECTED_CURRENT_FILES_SHA256,
                       "prior root V4 historical snapshot differs")
        frozen.exact(prior["previous_correspondence"], {"path": older_reader.DEFAULT_MAP, "sha256": older_reader.EXPECTED_MAP_SHA256,
                     "source_snapshot_sha256": older_reader.EXPECTED_CURRENT_FILES_SHA256}, "older correspondence identity")
        expected, previous = mapping["current_source_files_sha256"], prior["current_source_files_sha256"]
        frozen.require(type(expected) is dict and set(expected) == set(previous) == set(frozen.SOURCE_PATHS),
                       "current root declared path roster changed")
        frozen.require(sha(canonical(expected)) == mapping["current_source_snapshot_sha256"] == EXPECTED_CURRENT_FILES_SHA256,
                       "current root snapshot differs from reviewed bytes")
        changes = {p for p in expected if expected[p] != previous[p]}
        transition = mapping["reviewed_transition"]
        frozen.fields(transition, ("changed_paths", "unchanged_path_count", "prior_source_records_are_current_acceptance", "source_revision_bound"), "root transition")
        frozen.require(changes == CHANGED == set(transition["changed_paths"])
                       and type(transition["unchanged_path_count"]) is int and transition["unchanged_path_count"] == 41
                       and transition["prior_source_records_are_current_acceptance"] is False
                       and transition["source_revision_bound"] is False, "root current transition scope changed")
        observed = {}
        for path in sorted(expected):
            raw = read_regular(root, path, MAX_BYTES)
            observed[path] = sha(raw)
            frozen.require(observed[path] == expected[path], "current root source hash mismatch: " + path)
            if path in changes:
                pair = transition["changed_paths"][path]
                frozen.fields(pair, ("previous", "current"), "root transition pair")
                frozen.require(pair["previous"]["sha256"] == previous[path], "root prior source pin changed: " + path)
                frozen.exact(identity(raw), pair["current"], "root current source identity: " + path)
        for path, raw in ((DEFAULT_MAP, map_raw), (frozen.DEFAULT_MANIFEST, old_raw), (predecessor.DEFAULT_MAP, previous_raw), (predecessor.predecessor.DEFAULT_MAP, older_raw)):
            frozen.require(read_regular(root, path, MAX_BYTES) == raw, "root metadata changed during inspection: " + path)
        result.update({"schema": SCHEMA, "manifest_sha256": FROZEN_MANIFEST_SHA256, "source_files_checked": True,
                       "source_binding_scope": "declared-root-component-files-only",
                       "frozen_register": FROZEN_IDENTITY, "source_files_sha256": observed,
                       "current_source_correspondence": {"schema": MAP_SCHEMA, "map_sha256": EXPECTED_MAP_SHA256,
                           "source_snapshot_sha256": EXPECTED_CURRENT_FILES_SHA256, "reviewed_changed_paths": sorted(changes),
                           "source_files_checked": True, "source_revision_bound": False},
                       "note": "Current declared bytes only; frozen review scope and historical snapshot retained separately. No security, theorem, deployment or Git revision qualification."})
        return result
    except (SourceReadError, frozen.BudgetError, KeyError, TypeError) as error:
        raise frozen.RegisterError(str(error)) from error


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    try:
        value = inspect(args.root)
    except (frozen.RegisterError, OSError, ValueError) as error:
        print(json.dumps({"schema": SCHEMA, "status": "REFUSE", "reason": str(error)}, sort_keys=True), file=sys.stderr)
        return 2
    print(json.dumps(value, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
