#!/usr/bin/env python3
"""Actual guarded process controls for the explicit unique-maximum contract."""
from pathlib import Path
import hashlib
import json
import os
import resource
import sqlite3
import sys
import time

SOURCE = Path("/home/qq/work/chain-owner-paired-7846-20261208/source")
BASE = SOURCE.parent / "semantic-unique-01"
OUT = BASE / "actual-01"
INPUTS = BASE / "synthetic-inputs"
BINARY = BASE / "runtime-01/hepta_head_owned_target"
PIN = "8ca7455f866b9b2a0c83e9af2044e6f0a0e74cd5ce787a8717aaa9d8d911fd3d"

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def wire(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()

def output_spec(profile):
    domain = b"output"
    return list(hashlib.sha256(b"trnm-hepta-head-local-target-v1\0"
        + len(domain).to_bytes(8, "big") + domain
        + len(profile).to_bytes(8, "big") + profile).digest())

def main():
    wall_start, cpu_start = time.monotonic_ns(), time.process_time_ns()
    OUT.mkdir(exist_ok=False)
    assert sha(BINARY) == PIN
    build = json.loads((BASE / "gates-01/NATIVE_BUILD_IDENTITY.json").read_bytes())
    assert build["sha256"] == PIN
    for item in build["source_files"]:
        assert sha(SOURCE / item["path"]) == item["sha256"], item["path"]
    sys.path.insert(0, str(SOURCE / "scripts/ci"))
    from ci_observation import run
    commands = []
    def call(name, argv):
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt = run([str(BINARY), *map(str, argv)], OUT / (name + ".log"),
                      timeout=90, env=dict(os.environ), cwd=SOURCE)
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt.update(children_user_seconds=after.ru_utime - before.ru_utime,
                       children_system_seconds=after.ru_stime - before.ru_stime,
                       binary_sha256=PIN)
        (OUT / (name + "-receipt.json")).write_text(json.dumps(receipt, indent=2) + "\n")
        commands.append({"name": name, **receipt})
        print(json.dumps({"name": name, "exit_code": receipt["exit_code"],
                          "wall_ns": receipt["elapsed_ns"]}), flush=True)
        return receipt, (OUT / (name + ".log")).read_text()
    root = OUT / "owned-target"
    rec, text = call("prepare", ["prepare", root, INPUTS])
    assert rec["exit_code"] == 0, text
    prepared = json.loads(text)
    assert prepared["status"] == "PREPARED_DEVELOPMENT_TARGET"
    probe = json.loads((root / "PROBE.json").read_bytes())
    actual_spec = probe["terms"]["output_spec"]
    assert actual_spec == output_spec(b"trnm-hepta-head-unique-maximum-panel-prediction-v1")
    assert actual_spec != output_spec(b"trnm-hepta-head-panel-prediction-v1")
    with sqlite3.connect("file:" + str(root / "target/target.sqlite") + "?mode=ro", uri=True) as db:
        config = json.loads(db.execute("SELECT configuration FROM head_target_meta").fetchone()[0])
    assert config["profile"] == "trnm-hepta-head-unique-maximum-local-target-v1"
    rec, text = call("known-overlap-refusal",
                     ["panel-prepare", root, INPUTS / "labels.json", INPUTS / "exposure.json"])
    assert rec["exit_code"] != 0 and "DENSE_EVAL_KNOWN_FUTURE_INPUT" in text, text
    assert not (root / "PANEL.json").exists() and not (root / "retained-panel").exists()
    rec, text = call("raw-owned-compute", ["run", root, "finish"])
    assert rec["exit_code"] == 0, text
    fresh = json.loads(text)
    assert fresh["status"] == "FRESH_UNQUALIFIED_COMPUTATION"
    assert fresh["m12_unsettled"] and fresh["declared_label_grade"] is None
    prediction = fresh["prediction"]
    assert prediction["profile"] == "trnm-hepta-head-unique-maximum-panel-prediction-v1"
    assert prediction["action_rule"] == "cell-head-action-unique-maximum-or-uncertainty-abstain-v1"
    expected = [None, "patch:A", "patch:B", "patch:C", "patch:D", None, "patch:B"]
    labels = json.loads((INPUTS / "labels.json").read_bytes())
    assert len(prediction["rows"]) == len(labels["rows"]) == 7
    counts = {"gain": 0, "NoGain": 0, "negative": 0}
    rows = []
    for index, (observed, label) in enumerate(zip(prediction["rows"], labels["rows"])):
        assert observed["request_id"] == label["request_id"]
        assert observed["input_digest"] == label["input_digest"]
        assert observed["candidate_action_id"] == expected[index]
        assert observed["parent_action_id"] == (None if index == 5 else "patch:A")
        before = observed["parent_action_id"] == label["expected_action_id"]
        after = observed["candidate_action_id"] == label["expected_action_id"]
        category = "gain" if after and not before else "negative" if before and not after else "NoGain"
        counts[category] += 1
        rows.append({**observed, "expected_action_id": label["expected_action_id"],
                     "parent_correct": before, "candidate_correct": after,
                     "category": category, "artificial_exposed_control": True})
    assert counts == {"gain": 4, "NoGain": 2, "negative": 1}, counts
    rec, text = call("cold-replay", ["run", root, "finish"])
    assert rec["exit_code"] == 0 and json.loads(text)["status"] == "HISTORICAL_ONLY"
    pair = json.loads((INPUTS / "pair.json").read_bytes())
    worker = json.loads((INPUTS / "worker.json").read_bytes())
    duplicate = OUT / "duplicate-inputs"
    duplicate.mkdir()
    pair["rows"][-1]["input_q24"] = pair["rows"][0]["input_q24"]
    raw_pair = wire(pair)
    worker["pair_contract_sha256"] = list(hashlib.sha256(raw_pair).digest())
    for name in ("parent.json", "candidate.json"):
        (duplicate / name).write_bytes((INPUTS / name).read_bytes())
    (duplicate / "pair.json").write_bytes(raw_pair)
    (duplicate / "worker.json").write_bytes(wire(worker))
    rec, text = call("duplicate-effective-input",
                     ["prepare", OUT / "duplicate-target", duplicate])
    assert rec["exit_code"] != 0 and "DENSE_EVAL_REPEATED_EFFECTIVE_INPUT" in text
    assert not (OUT / "duplicate-target").exists()
    oversized = OUT / "oversized-inputs"
    oversized.mkdir()
    pair = json.loads((INPUTS / "pair.json").read_bytes())
    pair["rows"] = []
    for index in range(64):
        vector = [1 << 24] * 3072
        vector[-1] += index
        pair["rows"].append({"request_id": "oversize:" + str(index), "input_q24": vector})
    raw_pair = wire(pair)
    assert len(raw_pair) > 1_048_576
    worker["pair_contract_sha256"] = list(hashlib.sha256(raw_pair).digest())
    worker["panels"][0]["request_ids"] = [r["request_id"] for r in pair["rows"][:32]]
    worker["panels"][1]["request_ids"] = [r["request_id"] for r in pair["rows"][32:]]
    for name in ("parent.json", "candidate.json"):
        (oversized / name).write_bytes((INPUTS / name).read_bytes())
    (oversized / "pair.json").write_bytes(raw_pair)
    (oversized / "worker.json").write_bytes(wire(worker))
    rec, text = call("oversized-input-refusal", ["prepare", OUT / "oversized-target", oversized])
    assert rec["exit_code"] != 0 and "HEAD_PROBE_FILE" in text, text
    assert not (OUT / "oversized-target").exists()
    rec, text = call("final-inspect", ["inspect", root])
    assert rec["exit_code"] == 0 and json.loads(text)["phase"] == "complete"
    for item in build["source_files"]:
        assert sha(SOURCE / item["path"]) == item["sha256"], item["path"]
    report = {
        "profile": "actual-unique-maximum-fixed-owner-interface-control-v1",
        "native_build_identity": build, "target_configuration": config,
        "actual_tsc1_output_spec": actual_spec, "binary_sha256": PIN,
        "rows": rows, "counts": counts, "all_seven_artificial_and_exposed": True,
        "known_overlap_refused_before_panel": True, "duplicate_effective_input_refused": True,
        "oversized_pair_bytes": len(raw_pair), "oversized_input_refused_before_target": True,
        "cold_replay": "HISTORICAL_ONLY", "observed_process_cost": fresh["observed_process_cost"],
        "commands": commands, "harness_wall_ns": time.monotonic_ns() - wall_start,
        "harness_own_cpu_ns": time.process_time_ns() - cpu_start,
        "m12_unsettled": True, "evaluation_source_permission": False,
        "independent_future_holdout": False, "training_occurred": False,
        "teacher_data": False, "episode_utility_measured": False,
        "full_end_to_end_cost_complete": False, "consensus_qualification": "HOLD_NO_GO",
        "scope": "Artificial numerical and real native protocol controls; no semantic learning or independent episode outcome."
    }
    (OUT / "RESULT.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({k: report[k] for k in ["profile", "binary_sha256", "counts",
        "cold_replay", "known_overlap_refused_before_panel", "oversized_pair_bytes",
        "training_occurred", "episode_utility_measured", "m12_unsettled"]}), flush=True)

if __name__ == "__main__":
    main()
