#!/usr/bin/env python3
"""Independently recompute attempt07 accounting; never edits its input evidence."""
import collections
import hashlib
import itertools
import json
import math
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parent
raw_path = ROOT / "bt-multi-attempt07-performance.stdout.jsonl"
receipt_path = ROOT / "bt-multi-attempt07-performance-receipt.json"
summary_path = ROOT / "bt-multi-attempt07-performance-summary.json"
receipt = json.loads(receipt_path.read_text())
summary = json.loads(summary_path.read_text())
raw = raw_path.read_bytes()
assert hashlib.sha256(raw).hexdigest() == receipt["stdout_sha256"]
assert len(raw) == receipt["stdout_bytes"]
assert receipt["exit_code"] == 0 and not receipt["timeout"]
assert receipt["source_unchanged"] and receipt["binary_unchanged"]
source_checks = []
for relative, expected in receipt["source"].items():
    local = ROOT / "bt-multi-native-v6-src" / relative
    actual = hashlib.sha256(local.read_bytes()).hexdigest()
    assert actual == expected, relative
    source_checks.append({"path": relative, "sha256": actual})
rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
counts = collections.Counter(row["event"] for row in rows)
assert counts == {"preregistered_limits": 2, "observation": 48, "source_final": 4}
limits = {row["payload_bytes"]: row for row in rows if row["event"] == "preregistered_limits"}
observations = [row["observation"] for row in rows if row["event"] == "observation"]
expected_cells = {
    (size, mode, arm == "on", repeat)
    for size, row in limits.items()
    for mode, arm, repeat in itertools.product(
        row["modes"], row["source_work_arms"], range(row["repetitions_per_arm_mode"])
    )
}
keys = [(o["payload_bytes"], o["mode"], o["source_budget_on"], o["repeat"]) for o in observations]
assert len(keys) == len(set(keys)) == 48
assert set(keys) == expected_cells
last_network = {}
last_work = {}
operation_ids = {}
groups = collections.defaultdict(list)
for envelope in rows:
    if envelope["event"] != "observation":
        continue
    o = envelope["observation"]
    size = o["payload_bytes"]
    policy = limits[size]
    assert envelope["qualification"] == "HOLD_NO_GO"
    assert envelope["production_activation"] is False
    assert envelope["physical_io_and_peak_rss_measured"] is False
    assert o["status"] == "PASS_LOCAL_OBSERVATION"
    assert o["complete_payload_verified"] and o["wire_counts_agree_at_client_proxy_source"]
    assert o["client_error"] is None and o["proxy_errors"] == [] and o["source_receipt_errors"] == []
    assert 0 < o["client_fetch_wall_ns"] <= o["complete_transfer_wall_ns"]
    assert o["complete_transfer_wall_ns"] < o["original_deadline_remaining_before_ns"]
    assert o["original_deadline_remaining_before_ns"] <= policy["original_deadline_after_experiment_start_ns"]
    assert o["active_peers"] == o["supplying_peers"] == len(o["sources"])
    computed = size / (1024 ** 2) / (o["complete_transfer_wall_ns"] / 1e9)
    assert math.isclose(computed, o["verified_goodput_mib_s"], rel_tol=1e-12)
    sent_delta = received_delta = 0
    for source in o["sources"]:
        key = (size, o["source_budget_on"], source["logical_source_peer"])
        assert source["error"] is None and source["original_deadline_preserved"]
        assert source["budget_on"] == o["source_budget_on"]
        if key in operation_ids:
            assert operation_ids[key] == source["operation_id"]
        operation_ids[key] = source["operation_id"]
        before, after = source["network_before"], source["network_after"]
        if key in last_network:
            assert before == last_network[key], (key, "network reset or omitted row")
        else:
            assert all(v == 0 for v in before.values())
        assert after["connections"] == before["connections"] + 1
        assert all(after[k] >= v for k, v in before.items())
        sent_delta += after["sent_bytes"] - before["sent_bytes"]
        received_delta += after["received_bytes"] - before["received_bytes"]
        last_network[key] = after
        if o["source_budget_on"]:
            before, after = source["source_work_before"], source["source_work_after"]
            if key in last_work:
                assert before == last_work[key], (key, "work reset or omitted row")
            else:
                assert all(v == 0 for v in before.values())
            for field, delta in [
                ("chunk_loads", "source_chunk_load_delta"),
                ("reserved_chunk_hash_bytes", "source_chunk_hash_credit_delta"),
                ("reserved_logical_read_bytes", "source_read_credit_delta"),
                ("cpu_time_ns", "source_work_cpu_delta_ns"),
            ]:
                assert after[field] - before[field] == source[delta] >= 0
            assert not after["cpu_clock_fault"] and not after["refusal_latched"]
            assert after["cpu_scopes"] == before["cpu_scopes"] + 1
            assert source["source_work_cpu_delta_ns"] <= source["source_thread_cpu_ns"]
            last_work[key] = after
        else:
            assert source["source_work_before"] is None and source["source_work_after"] is None
    assert sent_delta == o["client_network"]["received_bytes"]
    assert received_delta == o["client_network"]["sent_bytes"]
    groups[(size // (1024 ** 2), o["mode"], o["source_budget_on"])].append(o)
final_owners = [r for r in rows if r["event"] == "source_final"]
for row in final_owners:
    assert row["error"] is None
    size, peer, state = row["payload_bytes"], row["logical_source_peer"], row["state"]
    limit = limits[size]["per_peer_limits"][peer]
    for arm in (False, True):
        prefix = "budget_on" if arm else "budget_off"
        network = state[prefix + "_network"]
        assert network == last_network[(size, arm, peer)]
        assert state[prefix + "_operation"] == operation_ids[(size, arm, peer)]
        for field in ("connections", "received_bytes", "sent_bytes"):
            assert network[field] <= limit["max_" + field + "_per_arm"]
        assert network["received_messages"] <= limit["max_messages_per_arm"]
        assert network["sent_messages"] <= limit["max_messages_per_arm"]
    work = state["budget_on_source_work"]
    assert work == last_work[(size, True, peer)]
    for field, maximum in [
        ("chunk_loads", "max_chunk_loads"),
        ("reserved_chunk_hash_bytes", "max_reserved_chunk_hash_bytes"),
        ("reserved_logical_read_bytes", "max_reserved_logical_read_bytes"),
        ("cpu_time_ns", "max_thread_cpu_ns"),
    ]:
        assert work[field] <= limit["source_budget_on"][maximum]
derived = []
for group in summary["groups"]:
    key = (group["payload_mib"], group["mode"], group["source_budget_on"])
    observations_in_group = groups[key]
    assert len(observations_in_group) == group["repeats"] == 3
    computed_metrics = {
        "goodput_mib_s": [o["verified_goodput_mib_s"] for o in observations_in_group],
        "complete_wall_ms": [o["complete_transfer_wall_ns"] / 1e6 for o in observations_in_group],
        "client_thread_cpu_ms": [o["client_fetch_thread_cpu_ns"] / 1e6 for o in observations_in_group],
        "process_cpu_ms": [o["complete_transfer_process_cpu_ns"] / 1e6 for o in observations_in_group],
        "source_thread_cpu_sum_ms": [sum(s["source_thread_cpu_ns"] for s in o["sources"]) / 1e6 for o in observations_in_group],
    }
    stats = {}
    for metric, values in computed_metrics.items():
        stats[metric] = {"minimum": min(values), "median": statistics.median(values), "maximum": max(values)}
        assert all(math.isclose(value, group[metric][name], rel_tol=1e-12) for name, value in stats[metric].items())
    derived.append({"payload_mib": key[0], "mode": key[1], "source_budget_on": key[2], "n": 3, "metrics": stats})
assert len(derived) == len(groups) == 16
result = {
    "schema": "bt-attempt07-independent-recompute-v1",
    "status": "PASS_EVIDENCE_ARITHMETIC_AND_INTERNAL_ACCOUNTING_ONLY",
    "qualification": "HOLD_NO_GO",
    "production_activation": False,
    "raw_sha256": hashlib.sha256(raw).hexdigest(),
    "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "receipt_sha256": hashlib.sha256(receipt_path.read_bytes()).hexdigest(),
    "source_hashes_checked": source_checks,
    "expected_cells": 48,
    "observed_cells": 48,
    "observed_failure_cells": 0,
    "observed_unknown_cells_in_attempt07": 0,
    "other_attempts": "Not combined; attempt03 retains its unknown terminal outcome.",
    "checks": ["raw identity", "16 source identities", "unique complete preregistered matrix", "goodput arithmetic", "all 16 summary group statistics", "every source state transition and operation identity", "no budget replenishment across rows", "source/client wire byte equality", "final source snapshots and per-peer budget ceilings"],
    "limits": ["Receipt claims are checked, not independently re-executed.", "Only the supplied raw and receipts establish this local observation.", "No independent host, administrator, WAN, full model or default activation claim.", "No physical IO, peak RSS or explicitly recorded downloaded_chunks field.", "Final candidate commit and complete build graph remain separate acceptance gates."],
    "groups": derived,
}
output = ROOT / "bt-multi-attempt07-root-independent-recompute.json"
output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
print(json.dumps({"status": result["status"], "source_files": len(source_checks), "expected": 48, "observed": 48, "groups": len(derived), "output": str(output), "output_sha256": hashlib.sha256(output.read_bytes()).hexdigest()}))
