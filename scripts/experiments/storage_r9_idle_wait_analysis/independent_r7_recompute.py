#!/usr/bin/env python3
"""Independent R7 raw arithmetic; original inputs/checkers are never modified."""
import argparse
import collections
import hashlib
import itertools
import json
import math
from pathlib import Path
import statistics

PARTS = ("input_batch_full_validation", "writer_permit", "prewrite_file_checks",
         "pager_policy", "wal_checkpoint_wrapper", "begin_immediate",
         "sqlite_operation", "commit", "postwrite_sidecars")
SCHEMA = "trnm-bep52-ready-quantum-batch-phase-throughput-owned-v1"

def load_rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]

def identity(path):
    b = path.read_bytes()
    return {"name": path.name, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}

def key(o):
    return (o["payload_bytes"], o["mode"], o["source_budget_on"])

def validate(o, quantum):
    assert o["status"] == "PASS_LOCAL_OBSERVATION"
    assert o["complete_payload_verified"] is True
    assert o["client_error"] is None
    assert o["source_receipt_errors"] == []
    assert o["proxy_errors"] == []
    assert o["wire_counts_agree_at_client_proxy_source"] is True
    wall = o["complete_transfer_wall_ns"]
    assert wall > 0
    gp = (o["payload_bytes"] / (1 << 20)) * 1e9 / wall
    assert math.isclose(gp, o["verified_goodput_mib_s"], rel_tol=1e-12, abs_tol=1e-12)
    o["_independent_goodput_mib_s"] = gp
    if o["mode"] == "window_w64":
        assert not o["normal_batch_phase_applicable"]
        return
    assert o["normal_batch_phase_applicable"] and o["ready_batch_applicable"]
    b = o["ready_batch_publication"]
    n, k, largest, peers = b["published_chunks"], b["successful_batches"], b["largest_batch"], o["active_peers"]
    assert math.ceil(n / peers) <= k <= n
    assert 1 <= largest <= peers
    assert largest + k - 1 <= n <= largest * k
    if peers == 1:
        assert k == n and largest == 1
    s = o["service_quantum"]
    r, c, l = s["peer_service_rounds"], s["step_calls"], s["largest_peer_service_calls"]
    assert s["complete"] and s["maximum_steps_per_peer_round"] == quantum
    assert r <= c <= r * quantum
    assert 1 <= l <= quantum and l + r - 1 <= c <= l * r
    if quantum == 1:
        assert c == r and l == 1
    phases = o["normal_batch_phase"]
    for f in ["all_batch_parents_returned_ok", "batch_and_member_counts_match_original_report",
              "complete_declared_scope", "fetch_returned_ok", "fresh_phase_counts_match",
              "wire_byte_counters_match"]:
        assert phases[f] is True
    client = phases["client"]
    assert client["complete"] and client["open_spans"] == 0
    p = client["batch_publication_subphases"]
    assert tuple(p["part_names"]) == PARTS
    assert p["measurement_complete"] and not p["scope_fault"] and not p["overflow"]
    for f in ["parents_started", "parents_finished", "parents_within_wall_and_cpu_bounds",
              "returned_ok", "measured_prefix_parents"]:
        assert p[f] == k
    for f in ["members_started", "members_returned_ok"]:
        assert p[f] == n
    assert p["largest_batch_members"] == largest
    for f in ["returned_err", "abandoned", "members_returned_err", "members_abandoned",
              "open_spans", "parent_cpu_clock_failures", "parent_wall_clock_failures"]:
        assert p[f] == 0
    for part in PARTS:
        q = p["parts"][part]
        assert q["calls"] == k
        assert q["cpu_clock_failures"] == q["wall_clock_failures"] == 0 and not q["overflow"]
    for t, parent, subtotal in [("wall_ns", "parent_wall_ns", "subphase_wall_ns"),
                                ("thread_cpu_ns", "parent_thread_cpu_ns", "subphase_thread_cpu_ns")]:
        total = sum(p["parts"][part][t] for part in PARTS)
        assert total == p[subtotal] <= p[parent]
        assert total + p["parent_residual"][t] == p[parent]
    f = client["phases"]
    assert f["receiver_startup_inventory"]["calls"] == 1
    assert f["receiver_chunk_validation"]["calls"] == n
    assert f["receiver_chunk_publish"]["calls"] == 0
    assert f["receiver_complete_readback"]["calls"] == 1
    assert f["socket_read_call"]["bytes"] == o["client_network"]["received_bytes"]
    assert f["socket_write_call"]["bytes"] == o["client_network"]["sent_bytes"]

def aggregate_phase(rows):
    ps = [o["normal_batch_phase"]["client"]["batch_publication_subphases"] for o in rows]
    total_wall = sum(o["complete_transfer_wall_ns"] for o in rows)
    parent_wall = sum(p["parent_wall_ns"] for p in ps)
    parent_cpu = sum(p["parent_thread_cpu_ns"] for p in ps)
    batches = sum(p["returned_ok"] for p in ps)
    n = sum(p["members_returned_ok"] for p in ps)
    mib = sum(o["payload_bytes"] for o in rows) / (1 << 20)
    return {
        "observations": len(rows), "chunks": n, "batches": batches,
        "complete_transfer_wall_ns_sum": total_wall,
        "parent_wall_ns_sum": parent_wall, "parent_thread_cpu_ns_sum": parent_cpu,
        "parent_wall_fraction_of_complete": parent_wall / total_wall,
        "parent_wall_ns_per_batch": parent_wall / batches,
        "parent_wall_ns_per_payload_mib": parent_wall / mib,
        "wall_coverage": sum(p["subphase_wall_ns"] for p in ps) / parent_wall,
        "cpu_coverage": sum(p["subphase_thread_cpu_ns"] for p in ps) / parent_cpu,
        "residual_wall_ns_sum": sum(p["parent_residual"]["wall_ns"] for p in ps),
        "residual_cpu_ns_sum": sum(p["parent_residual"]["thread_cpu_ns"] for p in ps),
        "parts": {
            part: {"calls_sum": sum(p["parts"][part]["calls"] for p in ps),
                   "wall_ns_sum": sum(p["parts"][part]["wall_ns"] for p in ps),
                   "thread_cpu_ns_sum": sum(p["parts"][part]["thread_cpu_ns"] for p in ps),
                   "wall_fraction_of_parent": sum(p["parts"][part]["wall_ns"] for p in ps) / parent_wall,
                   "wall_fraction_of_complete": sum(p["parts"][part]["wall_ns"] for p in ps) / total_wall}
            for part in PARTS},
        "generic_phases_wall_ns_sum": {
            name: sum(o["normal_batch_phase"]["client"]["phases"][name]["wall_ns"] for o in rows)
            for name in rows[0]["normal_batch_phase"]["client"]["phases"]}}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", type=Path)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    prereg_path = args.inputs / "r7-preregistration.json"
    pr = json.loads(prereg_path.read_text())
    assert pr["order"] == ["A1", "B1", "B2", "A2"]
    assert pr["warmups_or_automatic_repeats"] == 0
    assert pr["analysis"]["descriptive_only"] is True
    conditions = list(itertools.product(pr["payload_bytes"], pr["modes"], [False, True]))
    expected = set(itertools.product(conditions, range(pr["repetitions_per_condition"])))
    all_obs, events, ids = {}, {}, [identity(prereg_path)]
    for inv in pr["invocations"]:
        label, quantum = inv["id"], inv["quantum"]
        path = args.inputs / ("r7-" + label + "-native.stdout")
        ids.append(identity(path))
        records = load_rows(path)
        assert len(records) == inv["planned_rows"]
        assert all(r["schema"] == SCHEMA for r in records)
        counts = collections.Counter(r["event"] for r in records)
        assert counts == {"preregistered_limits": 2, "observation": 36, "source_final": 4}
        obs = [r["observation"] for r in records if r["event"] == "observation"]
        assert len(obs) == inv["planned_observations"]
        assert {(key(o), o["repeat"]) for o in obs} == expected
        assert len({(key(o), o["repeat"]) for o in obs}) == len(obs)
        for o in obs:
            validate(o, quantum)
        all_obs[label], events[label] = obs, dict(counts)
    assert sum(len(v) for v in all_obs.values()) == pr["planned_full_matrix_observations"]
    primary = tuple(pr["primary_condition"][x] for x in ("payload_bytes", "mode", "source_budget_on"))
    summaries = []
    for condition in conditions:
        series = {label: sorted((o for o in obs if key(o) == condition), key=lambda o: o["repeat"])
                  for label, obs in all_obs.items()}
        med = {label: statistics.median(o["_independent_goodput_mib_s"] for o in values)
               for label, values in series.items()}
        pairs = [(a,b) for a,b in pr["analysis"]["paired_order_comparisons"]]
        ratios = [series[b][j]["_independent_goodput_mib_s"] / series[a][j]["_independent_goodput_mib_s"]
                  for a,b in pairs for j in range(3)]
        summaries.append({"payload_bytes":condition[0], "mode":condition[1], "source_budget_on":condition[2],
                          "is_primary":condition == primary, "median_goodput_mib_s":med,
                          "order_median_ratios":{b+"/"+a:med[b]/med[a] for a,b in pairs},
                          "six_paired_ratios":ratios, "paired_ratio_geometric_mean":statistics.geometric_mean(ratios)})
    primaries = {label:[o for o in obs if key(o) == primary] for label,obs in all_obs.items()}
    result = {"schema":"independent-r7-descriptive-recomputation-v1",
              "method":"new stdlib parser; did not import original checkers; recomputed goodput from payload and total wall",
              "classification":"local arithmetic of original observations; no new benchmark; not cloud-provider validation",
              "raw_input_identities":ids, "event_counts":events, "observation_count":144,
              "warmups":0, "summary_rows_count":0, "parallel_phase_observations":96,
              "window_phase_not_applicable_observations":48,
              "aggregate_phase_count_checks_passed":True,
              "individual_parent_timestamps_checked":False,
              "all_12_conditions":summaries,
              "primary_rows":{label:[{
                  "repeat":o["repeat"],"goodput_mib_s":o["_independent_goodput_mib_s"],
                  "complete_transfer_wall_ns":o["complete_transfer_wall_ns"],
                  "batch":o["ready_batch_publication"],
                  "service":o["service_quantum"]} for o in obs] for label,obs in primaries.items()},
              "primary_phase_by_invocation":{label:aggregate_phase(obs) for label,obs in primaries.items()},
              "primary_phase_by_arm":{"A":aggregate_phase(primaries["A1"]+primaries["A2"]),
                                      "B":aggregate_phase(primaries["B1"]+primaries["B2"])},
              "limitations":["two independent invocations per arm; three repeats share owners",
                             "normal one-host delayed-loopback synthetic tensor transfer",
                             "no WAN, full model, physical I/O, power-loss durability or production activation qualification",
                             "phase costs are within instrumented cohort and not exclusive fsync or R6 causal attribution",
                             "source owner continuity and environment evidence require separate original checks"]}
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False)+"\n")
    print(json.dumps({"result":str(args.output),"primary":next(x for x in summaries if x["is_primary"]),
                      "primary_batches":{label:[o["ready_batch_publication"] for o in obs] for label,obs in primaries.items()},
                      "checks_passed":True}, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
