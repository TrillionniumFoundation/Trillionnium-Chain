#!/usr/bin/env python3
"""Compare the reviewed V9 continuation and its separate V1 history.

Use --root with a V9 source tree. Run joint_consensus_source_delta.py separately
for the V1 baseline. Only source observations are compared here. Use the official
scripts/ci/check_current_probability_joint.py to replay the historical objects
and check the current contract. No code in a separately supplied tree is loaded.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import joint_consensus_qualification as joint

# Reviewed identifiers in check_current_probability_joint.py at 800125f7.
CONTINUATION = "config/pon/current-fixed-probability-joint-source-continuation-20261226.json"
CONTINUATION_SHA = "961d68a7e6bd02e28b563c7c5791554b61118b6595ce73474b91b393594b178c"
SUPPORT = "config/pon/current-fixed-probability-joint-support-continuation-v2-20261226.json"
SUPPORT_SHA = "ac4a1e7e473b65000367a13e400ed63f64eac9927e00f1e00b156b60154bdb9a"


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def pins(root: Path, path: str, expected: str) -> dict:
    raw = joint.read_source(root, path, joint.MAX_JSON_BYTES)
    joint.require(digest(raw) == expected, "UNREVIEWED_MANIFEST:" + path)
    data = joint.strict_json(raw)
    joint.require(data.get("qualification") == "HOLD_NO_GO"
                  and data.get("production_activation") is False, "UNSUPPORTED_PROMOTION")
    return data


def compare(old: dict, current: dict, observed: dict) -> tuple[list, list]:
    """Keep declared changes separate from unexpected bytes on either side."""
    joint.fields(current, set(old), "CURRENT_ROSTER")
    joint.fields(observed, set(old), "OBSERVED_ROSTER")
    advances, differences = [], []
    for path in sorted(old):
        if old[path] != current[path]:
            advances.append({"path": path, "historical_sha256": old[path],
                             "current_sha256": current[path]})
        if observed[path] != current[path]:
            differences.append({"path": path, "expected_sha256": current[path],
                                "observed_sha256": observed[path]})
    return advances, differences


def report(root: Path) -> dict:
    root = root.absolute()
    data = pins(root, CONTINUATION, CONTINUATION_SHA)
    support = pins(root, SUPPORT, SUPPORT_SHA)
    joint.require(support["prior_continuation_sha256"] == CONTINUATION_SHA, "SUPPORT_LINK")
    old = pins(root, joint.MANIFEST, data["prior_joint_manifest_sha256"])["source_sha256"]
    joint.fields(old, set(joint.SOURCE_PATHS), "HISTORICAL_ROSTER")
    joint.require(digest(joint.canonical(old).encode()) == joint.REVIEWED_SOURCE_MAP_SHA256
                  == data["historical_joint_map_sha256"], "HISTORICAL_MAP")
    current = data["current_joint_source_sha256"]
    auxiliary = dict(data["historical_support_sha256"])
    for row in support["historical_support_advancements"].values():
        auxiliary[row["current_path"]] = row["current_sha256"]

    def read_digests(paths):
        return {path: digest(joint.read_source(root, path)) for path in paths}

    observed = read_digests(old)
    extra = read_digests(auxiliary)
    advances, changes = compare(old, current, observed)
    joint.fields(data["source_advancements"], {row["path"] for row in advances},
                 "ADVANCEMENT_ROSTER")
    _, support_changes = compare(auxiliary, auxiliary, extra)
    joint.require(read_digests(old) == observed and read_digests(auxiliary) == extra,
                  "SOURCE_CHANGED_DURING_DIAGNOSIS")
    pins(root, CONTINUATION, CONTINUATION_SHA)
    pins(root, SUPPORT, SUPPORT_SHA)
    return {
        "schema": "trnm-joint-source-continuation-delta-v1",
        "scope": "V9 listed files only",
        "historical_map_sha256": joint.REVIEWED_SOURCE_MAP_SHA256,
        "current_map_sha256": digest(joint.canonical(current).encode()),
        "joint_files_checked": len(observed),
        "support_files_checked": len(extra),
        "declared_source_advancements": advances,
        "current_differences": changes,
        "support_differences": support_changes,
        "historical_tests_run": False,
        "official_check_run": False,
        "production_activation": False,
        "qualification": "HOLD_NO_GO",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=joint.ROOT)
    try:
        result = report(parser.parse_args(argv).root)
    except (joint.QualificationError, OSError) as error:
        print(json.dumps({"error": str(error), "qualification": "HOLD_NO_GO",
                          "production_activation": False}, sort_keys=True))
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 2 if result["current_differences"] or result["support_differences"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
