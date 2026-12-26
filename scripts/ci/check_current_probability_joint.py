#!/usr/bin/env python3
"""Independently retain original research checks and exact current source observations.

Never advance old fixed or joint declarations; the original tests and CLI run
against exact historical source bytes in a temporary root, not a modified
checkout. Current checks use the original fixed arithmetic and joint
development-claim reader on an explicitly reviewed separate source map.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
FORMAL = "formal/pon-nakamoto-v1/"
MANIFEST = "config/pon/current-fixed-probability-joint-source-continuation-20261226.json"
CONTINUATION_SHA256 = "961d68a7e6bd02e28b563c7c5791554b61118b6595ce73474b91b393594b178c"
SUPPORT_CONTINUATION = "config/pon/current-fixed-probability-joint-support-continuation-v2-20261226.json"
SUPPORT_CONTINUATION_SHA256 = "ac4a1e7e473b65000367a13e400ed63f64eac9927e00f1e00b156b60154bdb9a"
SUPPORT_PATH = FORMAL + "bounded_process.py"
CURRENT_SUPPORT_PATH = "scripts/ci/bounded_process_current.py"
sys.path.insert(0, str(ROOT / FORMAL))
import fixed_probability_contract as fixed
import joint_consensus_qualification as joint

COMMANDS = {
    "fixed-tests": ("-m", "unittest", "discover", "-s", FORMAL.rstrip("/"),
                    "-p", "test_fixed_probability_contract.py", "-v"),
    "fixed-check": (FORMAL + "fixed_probability_contract.py",),
    "joint-check": (FORMAL + "joint_consensus_qualification.py", "--check"),
    "joint-tests": (FORMAL + "test_joint_consensus_qualification.py",),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value, reason):
    if not value:
        raise ValueError(reason)


def source(root, path):
    return joint.read_source(root, path)


def git_blob(raw):
    return hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()


def support_inputs(root, continuation_raw, data):
    raw = source(root, SUPPORT_CONTINUATION)
    require(sha(raw) == SUPPORT_CONTINUATION_SHA256, "CURRENT_SUPPORT_CONTINUATION_DIGEST")
    support = joint.strict_json(raw)
    require(set(support) == {
        "schema", "prior_continuation_sha256", "historical_support_advancements",
        "qualification", "current_security_probability_calibrated",
        "current_native_execution_performed", "production_activation",
    }, "SUPPORT_CONTINUATION_FIELDS")
    require(support["schema"] == "trnm-current-fixed-probability-joint-support-continuation-v2"
            and support["prior_continuation_sha256"] == sha(continuation_raw)
            and support["qualification"] == "HOLD_NO_GO"
            and support["current_security_probability_calibrated"] is False
            and support["current_native_execution_performed"] is False
            and support["production_activation"] is False, "SUPPORT_CONTINUATION_HOLD")
    advances = support["historical_support_advancements"]
    require(type(advances) is dict and set(advances) == {SUPPORT_PATH}
            and SUPPORT_PATH in data["historical_support_sha256"]
            and SUPPORT_PATH not in data["current_joint_source_sha256"],
            "SUPPORT_ADVANCEMENT_ROSTER")
    row = advances[SUPPORT_PATH]
    require(type(row) is dict and set(row) == {
        "historical_blob", "historical_sha256", "current_path", "current_blob", "current_sha256",
    } and row["historical_sha256"] == data["historical_support_sha256"][SUPPORT_PATH]
        and row["current_path"] == CURRENT_SUPPORT_PATH
        and row["current_sha256"] != row["historical_sha256"],
        "SUPPORT_ADVANCEMENT_IDENTITY")
    historical = source(root, SUPPORT_PATH)
    require(sha(historical) == row["historical_sha256"]
            and git_blob(historical) == row["historical_blob"],
            "HISTORICAL_SUPPORT_DIGEST:" + SUPPORT_PATH)
    current = source(root, CURRENT_SUPPORT_PATH)
    require(sha(current) == row["current_sha256"] and git_blob(current) == row["current_blob"],
            "CURRENT_SUPPORT_DIGEST:" + CURRENT_SUPPORT_PATH)
    return raw, advances


def inputs(root):
    raw = source(root, MANIFEST)
    require(sha(raw) == CONTINUATION_SHA256, "CURRENT_CONTINUATION_DIGEST")
    data = joint.strict_json(raw)
    require(set(data) == {
        "schema", "prior_fixed_contract_sha256", "prior_joint_manifest_sha256",
        "historical_joint_map_sha256", "source_advancements", "current_joint_source_sha256",
        "current_fixed_source_sha256", "historical_support_sha256", "qualification",
        "current_security_probability_calibrated", "current_native_execution_performed",
        "production_activation",
    }, "CONTINUATION_FIELDS")
    require(data["schema"] == "trnm-current-fixed-probability-joint-source-continuation-v1"
            and data["qualification"] == "HOLD_NO_GO"
            and data["current_security_probability_calibrated"] is False
            and data["current_native_execution_performed"] is False
            and data["production_activation"] is False, "CURRENT_HOLD")
    old_fixed_raw = source(root, joint.COST_CONTRACT)
    old_joint_raw = source(root, joint.MANIFEST)
    require(sha(old_fixed_raw) == data["prior_fixed_contract_sha256"]
            and sha(old_joint_raw) == data["prior_joint_manifest_sha256"], "HISTORICAL_CONTRACT_DIGEST")
    old_fixed, old_joint = joint.strict_json(old_fixed_raw), joint.strict_json(old_joint_raw)
    old_map = old_joint["source_sha256"]
    require(sha(joint.canonical(old_map).encode()) == data["historical_joint_map_sha256"]
            == joint.REVIEWED_SOURCE_MAP_SHA256, "HISTORICAL_JOINT_MAP")
    current = data["current_joint_source_sha256"]
    require(set(current) == set(old_map) == set(joint.SOURCE_PATHS), "CURRENT_JOINT_ROSTER")
    changes = data["source_advancements"]
    require(set(changes) == {p for p in current if current[p] != old_map[p]},
            "CURRENT_EXACT_ADVANCEMENTS")
    for p, row in changes.items():
        require(set(row) == {"historical_blob", "historical_sha256", "current_sha256"}
                and row["historical_sha256"] == old_map[p]
                and row["current_sha256"] == current[p], "CURRENT_ADVANCEMENT:" + p)
    require(set(data["current_fixed_source_sha256"]) == set(fixed.SOURCE_PATHS)
            == set(old_fixed["source_sha256"])
            and all(data["current_fixed_source_sha256"][p] == current[p]
                    and old_fixed["source_sha256"][p] == old_map[p] for p in fixed.SOURCE_PATHS),
            "FIXED_JOINT_SCOPE")
    support = data["historical_support_sha256"]
    expected_support = {p for p, _ in joint.OBLIGATIONS.values()} | {
        joint.MANIFEST, FORMAL + "joint_consensus_qualification.py",
        FORMAL + "test_joint_consensus_qualification.py",
        FORMAL + "test_fixed_probability_contract.py", FORMAL + "bounded_process.py",
        "scripts/ci/pq_source_reader.py", "config/pon/ledger-v1.json",
        "config/pon/model-family-v1.json", "config/pon/evaluation-round-v1.json",
    }
    require(set(support) == expected_support, "HISTORICAL_SUPPORT_ROSTER")
    _, support_advances = support_inputs(root, raw, data)
    for p, digest in support.items():
        require(sha(source(root, p)) == digest, "HISTORICAL_SUPPORT_DIGEST:" + p)
    return raw, data, old_fixed, old_joint


def current_check(root):
    raw, data, old_fixed, old_joint = inputs(root)
    support_raw, support_advances = support_inputs(root, raw, data)
    current = data["current_joint_source_sha256"]
    blobs = {p: source(root, p) for p in current}
    for p, b in blobs.items():
        require(sha(b) == current[p], "CURRENT_SOURCE_DIGEST:" + p)
    # Original development configuration and original exact devnet parameters.
    joint.check_development_claims(blobs)
    dev = joint.strict_json(blobs[joint.DEVNET])
    joint.same({k: dev.get(k) for k in joint.PARAMETERS}, joint.PARAMETERS,
               "CURRENT_ACTUAL_PARAMETERS")
    # Reuse original fixed proof/cost semantics and original eight scales, all
    # unknown. Only the separately fixed current source digests differ.
    current_fixed = deepcopy(old_fixed)
    current_fixed["source_sha256"] = data["current_fixed_source_sha256"]
    cost = fixed.audit_contract(current_fixed, root=root)
    require(cost["qualification"] == "HOLD_NO_GO" and len(cost["unknown_cost_points"]) == 16
            and cost["production_activation"] is False, "CURRENT_COST_HOLD")
    for p, b in blobs.items():
        require(source(root, p) == b, "CURRENT_SOURCE_CHANGED:" + p)
    require(source(root, MANIFEST) == raw, "CURRENT_MANIFEST_CHANGED")
    # Re-read the separately reviewed support identity after the current checks.
    require(support_inputs(root, raw, data) == (support_raw, support_advances),
            "CURRENT_SUPPORT_CONTINUATION_CHANGED")
    return {"schema": data["schema"], "qualification": "HOLD_NO_GO",
            "current_source_map_sha256": sha(joint.canonical(current).encode()),
            "current_support_continuation_sha256": sha(support_raw),
            "current_support_source_sha256": {row["current_path"]: row["current_sha256"]
                                              for row in support_advances.values()},
            "source_files_checked": len(current),
            "current_fixed_source_count": len(current_fixed["source_sha256"]),
            "current_cost": cost, "original_historical_manifest_sha256": data["prior_joint_manifest_sha256"],
            "current_native_execution_performed": False, "current_native_semantics_formally_verified": False,
            "current_security_probability_calibrated": False, "actual_lifetime_failure_bound": None,
            "common_prefix_failure_bound": None, "chain_growth_failure_bound": None,
            "chain_quality_failure_bound": None, "six_confirmations_failure_bound": None,
            "production_activation": False, "execution_authority": False,
            "qualification_scope": "exact-current-listed-source-observation-only"}


def historical_root(root, out):
    raw, data, _, old_joint = inputs(root)
    _, support_advances = support_inputs(root, raw, data)
    old_map = old_joint["source_sha256"]
    all_pins = {**data["historical_support_sha256"], **old_map}
    for p, digest in all_pins.items():
        if p in data["source_advancements"]:
            row = data["source_advancements"][p]
            b = subprocess.check_output(["git", "-C", str(root), "cat-file", "blob",
                                         row["historical_blob"]])
        elif p in support_advances:
            row = support_advances[p]
            try:
                b = subprocess.check_output(
                    ["git", "-C", str(root), "cat-file", "blob", row["historical_blob"]],
                    env=dict(os.environ, GIT_NO_LAZY_FETCH="1"), stderr=subprocess.PIPE)
            except (OSError, subprocess.CalledProcessError) as error:
                raise ValueError("HISTORICAL_SUPPORT_BLOB_UNAVAILABLE:" + p) from error
            require(git_blob(b) == row["historical_blob"] and sha(b) == row["historical_sha256"],
                    "HISTORICAL_SOURCE_DIGEST:" + p)
        else:
            b = source(root, p)
        require(sha(b) == digest, "HISTORICAL_SOURCE_DIGEST:" + p)
        q = out / p
        q.parent.mkdir(parents=True, exist_ok=True)
        q.write_bytes(b)
    return all_pins


def run(kind, root=ROOT):
    result = current_check(root)
    with tempfile.TemporaryDirectory(prefix="trnm-fixed-joint-original-") as tmp:
        out = Path(tmp)
        historical_root(root, out)
        # Original commands, exact original script/test bytes, no mock,
        # no ignored/counter reset and no source mutation of the checkout.
        subprocess.run([sys.executable, *COMMANDS[kind]], cwd=out, check=True)
    print(json.dumps({"original_command": list(COMMANDS[kind]), "original_exit": 0,
                      "original_source_scope": "exact-historical-listed-source-bytes",
                      "current_source_observation": result}, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=tuple(COMMANDS))
    args = parser.parse_args()
    run(args.kind)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
