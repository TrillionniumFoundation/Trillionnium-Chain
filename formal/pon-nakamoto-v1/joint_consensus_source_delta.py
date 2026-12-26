#!/usr/bin/env python3
"""Report every listed digest mismatch after the original V1 checker refuses.

Run this trusted script with --root pointing at the source tree to read.
The tree contributes data only. No pin, approval, activation or CI state changes.
A stable source tree is required. The bounded rereads are not an atomic snapshot.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import joint_consensus_qualification as contract


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _observe(root: Path) -> dict[str, str]:
    return {path: _digest(contract.read_source(root, path)) for path in contract.SOURCE_PATHS}


def report(root: Path) -> dict:
    """Preserve the original refusal and add diagnostics for mapped files only."""
    root = root.absolute()
    summary = {
        "schema": "trnm-joint-consensus-source-delta-v1",
        "scope": "listed-source-digests-only",
        "qualification": "HOLD_NO_GO",
        "production_activation": False,
        "reviewed_map_sha256": contract.REVIEWED_SOURCE_MAP_SHA256,
    }
    try:
        original = contract.inspect(root)
    except contract.QualificationError as error:
        reason = str(error)
        if not reason.startswith("SOURCE_DIGEST_MISMATCH:"):
            raise
    else:
        contract.require(original["qualification"] == "HOLD_NO_GO"
                         and original["production_activation"] is False
                         and original["contract_validation"] == "PASS", "UNEXPECTED_CONTRACT")
        return dict(summary, original_check_error=None,
                    checked=original["source_files_checked"], changes=[])

    raw = contract.read_source(root, contract.MANIFEST, contract.MAX_JSON_BYTES)
    pins = contract.strict_json(raw).get("source_sha256")
    contract.fields(pins, set(contract.SOURCE_PATHS), "SOURCE_ROSTER")
    contract.require(_digest(contract.canonical(pins).encode("utf-8"))
                     == contract.REVIEWED_SOURCE_MAP_SHA256, "REVIEWED_SOURCE_MAP")
    observed = _observe(root)
    changes = [
        {"path": path, "expected_sha256": pins[path], "observed_sha256": actual}
        for path, actual in observed.items() if actual != pins[path]
    ]
    contract.require(bool(changes) and reason == "SOURCE_DIGEST_MISMATCH:" + changes[0]["path"],
                     "FIRST_DIFFERENCE_CHANGED")
    contract.require(_observe(root) == observed, "SOURCE_CHANGED_DURING_DIAGNOSIS")
    contract.require(contract.read_source(root, contract.MANIFEST, contract.MAX_JSON_BYTES) == raw,
                     "MANIFEST_CHANGED_DURING_DIAGNOSIS")
    return dict(summary, original_check_error=reason, checked=len(observed), changes=changes)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=contract.ROOT)
    try:
        result = report(parser.parse_args(argv).root)
    except (contract.QualificationError, OSError) as error:
        print(json.dumps({"error": str(error), "qualification": "HOLD_NO_GO",
                          "production_activation": False}, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True, indent=2))
    return 2 if result["changes"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
