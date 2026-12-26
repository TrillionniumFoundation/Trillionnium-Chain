#!/usr/bin/env python3
"""Independent arithmetic for the explicitly scheduled R8 normal-storage cohort.

This consumes native JSONL; it never runs the benchmark, edits its inputs, or
relabels failure rows. Reuses the root auditor's earlier phase arithmetic only.
It does not import the implementation or its original qualification checkers.
Performance acceptance must be decided against the separately frozen protocol.
"""
import argparse
import collections
import itertools
import json
import math
from pathlib import Path
import statistics

from independent_r7_recompute import aggregate_phase, identity, key, validate

SCHEMA = "trnm-bep52-ready-scheduled-batch-phase-throughput-owned-v1"
PAYLOADS = (8 << 20, 32 << 20)
MODES = ("window_w64", "parallel_1_w64", "parallel_2_w64")
BOUNDS = (1_000, 10_000, 100_000, 1_000_000, 10_000_000,
          100_000_000, 1_000_000_000)
PRIMARY = (32 << 20, "parallel_2_w64", True)
FROZEN_PREREGISTRATION_SHA256 = "b00de0232c554f26bc71e88fab262f5e507a2604b6954638bed48dd4ccbacf91"
FROZEN_BINARY_SHA256 = "90ab92acd0921d4fbf047bfd83c1346349954d0e76386d635ac0bdc0890d76b0"
FROZEN_SOURCE_COMMIT = "1ab63b0a50e50c9690b5dd2e92a51447332e99db"


def integer(value, label):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{label}: expected a nonnegative integer, got {value!r}")
    return value


def latency(value, count):
    assert value["complete"] is True
    n = integer(value["samples"], "latency samples")
    total = integer(value["total_ns"], "latency total")
    maximum = integer(value["maximum_ns"], "latency maximum")
    bins = [integer(v, "latency bucket") for v in value["bucket_counts"]]
    assert n == count and len(bins) == 8 and sum(bins) == n
    if n == 0:
        assert total == maximum == 0
        return
    assert maximum <= total <= maximum * n
    lower = 0
    minimum_sum = maximum_sum = 0
    for index, number in enumerate(bins):
        upper = BOUNDS[index] if index < 7 else maximum
        if number:
            assert lower <= maximum
            minimum_sum += number * lower
            maximum_sum += number * min(upper, maximum)
        lower = upper + 1
    assert minimum_sum <= total <= maximum_sum
    maximum_bucket = next((i for i, bound in enumerate(BOUNDS) if maximum <= bound), 7)
    assert bins[maximum_bucket] > 0
    assert sum(bins[maximum_bucket + 1:]) == 0


def percentile_interval(bins, maximum, numerator, denominator=100):
    """Nearest-rank interval; raw individual latencies were not recorded."""
    n = sum(bins)
    if not n:
        return None
    rank = (numerator * n + denominator - 1) // denominator
    cumulative = 0
    for index, number in enumerate(bins):
        cumulative += number
        if cumulative >= rank:
            lower = 0 if index == 0 else BOUNDS[index - 1] + 1
            upper = min(maximum, BOUNDS[index]) if index < 7 else maximum
            return {"rank": rank, "samples": n,
                    "lower_inclusive_ns": lower, "upper_inclusive_ns": upper,
                    "exact_percentile_identified": lower == upper}
    raise AssertionError("quantile rank not reached")


def unphased(o, quantum):
    assert o["status"] == "PASS_LOCAL_OBSERVATION"
    assert o["complete_payload_verified"] is True
    assert o["client_error"] is None
    assert o["source_receipt_errors"] == [] and o["proxy_errors"] == []
    assert o["wire_counts_agree_at_client_proxy_source"] is True
    wall = integer(o["complete_transfer_wall_ns"], "wall")
    assert wall > 0
    goodput = o["payload_bytes"] * 1e9 / ((1 << 20) * wall)
    assert math.isclose(goodput, o["verified_goodput_mib_s"], rel_tol=1e-12, abs_tol=1e-12)
    o["_independent_goodput_mib_s"] = goodput
    assert "normal_batch_phase" not in o
    if o["mode"] == "window_w64":
        return
    b = o["ready_batch_publication"]
    n, k, largest, peers = b["published_chunks"], b["successful_batches"], b["largest_batch"], o["active_peers"]
    assert math.ceil(n / peers) <= k <= n and 1 <= largest <= peers
    assert largest + k - 1 <= n <= largest * k
    s = o["service_quantum"]
    r, c, largest = s["peer_service_rounds"], s["step_calls"], s["largest_peer_service_calls"]
    assert s["complete"] and s["maximum_steps_per_peer_round"] == quantum
    assert r <= c <= r * quantum and 1 <= largest <= quantum
    assert largest + r - 1 <= c <= largest * r


def scheduling(o, schedule, quantum, phase):
    (validate if phase == "main" else unphased)(o, quantum)
    for field in ("complete_transfer_process_cpu_ns", "client_fetch_thread_cpu_ns"):
        integer(o[field], field)
    if o["mode"] == "window_w64":
        assert o["service_schedule_applicable"] is False
        assert o["service_schedule"] is None
        return
    assert o["service_schedule_applicable"] is True
    s = o["service_schedule"]
    assert s["schema"] == "trnm-bep52-ready-scheduling-service-v1"
    assert s["schedule"] == schedule and s["complete"] is True
    assert s["exact_percentiles_measured"] is False
    assert s["exclusive_commit_or_fsync_measured"] is False
    assert s["last_bucket_above_all_bounds"] is True
    assert tuple(s["latency_bucket_upper_bounds_ns"]) == BOUNDS
    rounds = integer(s["outer_rounds"], "outer rounds")
    no_progress = integer(s["rounds_without_network_progress"], "outer no progress")
    sweeps = integer(s["round_robin_sweeps"], "sweeps")
    empty_sweeps = integer(s["round_robin_sweeps_without_network_progress"], "empty sweeps")
    largest = integer(s["largest_round_step_calls"], "largest round step calls")
    largest_empty = integer(s["largest_round_step_calls_without_network_progress"],
                            "largest no-progress round calls")
    peers = integer(o["active_peers"], "active peers")
    assert 1 <= peers <= 8 and rounds > 0
    assert no_progress <= rounds
    assert 1 <= largest <= peers * quantum
    assert largest_empty <= peers
    assert o["service_quantum"]["step_calls"] <= rounds * peers * quantum
    assert o["service_quantum"]["peer_service_rounds"] <= rounds * peers
    if schedule == "per_peer_burst":
        assert sweeps == empty_sweeps == 0
    else:
        assert 1 <= sweeps <= rounds * quantum
        assert empty_sweeps <= min(sweeps, rounds)
    chunks = o["ready_batch_publication"]["published_chunks"]
    start, returned = s["ready_to_store_start"], s["ready_to_store_return"]
    latency(start, chunks)
    latency(returned, chunks)
    assert start["total_ns"] <= returned["total_ns"]
    assert start["maximum_ns"] <= returned["maximum_ns"]
    # Every recorded completion follows the same chunk's store-start. This
    # implies a CDF inequality even without access to individual timestamps.
    a = b = 0
    for left, right in zip(start["bucket_counts"], returned["bucket_counts"]):
        a += left
        b += right
        assert b <= a


def aggregate_latency(rows, field):
    values = [o["service_schedule"][field] for o in rows]
    samples = sum(v["samples"] for v in values)
    total = sum(v["total_ns"] for v in values)
    maximum = max((v["maximum_ns"] for v in values), default=0)
    bins = [sum(v["bucket_counts"][i] for v in values) for i in range(8)]
    return {"samples": samples, "total_ns": total, "maximum_ns": maximum,
            "mean_ns": total / samples if samples else None,
            "bucket_counts": bins,
            "p95_interval": percentile_interval(bins, maximum, 95),
            "p99_interval": percentile_interval(bins, maximum, 99)}


def source_continuity(records):
    """Recompute persistent source-owner chains from native reported counters."""
    registrations = {r["payload_bytes"]: r for r in records if r["event"] == "preregistered_limits"}
    finals = {(r["payload_bytes"], r["logical_source_peer"]): r
              for r in records if r["event"] == "source_final"}
    assert len(finals) == 4
    networks, work, connections = {}, {}, collections.Counter()
    source_receipts = 0
    for record in records:
        if record["event"] != "observation":
            continue
        o = record["observation"]
        expected_peers = 2 if o["mode"] == "parallel_2_w64" else 1
        assert {s["logical_source_peer"] for s in o["sources"]} == set(range(expected_peers))
        assert len(o["sources"]) == expected_peers
        sent_delta = received_delta = 0
        for source in o["sources"]:
            source_receipts += 1
            peer, budget = source["logical_source_peer"], source["budget_on"]
            owner = (o["payload_bytes"], peer, budget)
            assert budget is o["source_budget_on"]
            assert source["error"] is None and source["original_deadline_preserved"] is True
            final = finals[owner[:2]]["state"]
            arm = "budget_on" if budget else "budget_off"
            assert source["operation_id"] == final[arm + "_operation"]
            before, after = source["network_before"], source["network_after"]
            assert set(before) == set(after)
            if owner in networks:
                assert before == networks[owner]
            else:
                assert all(v == 0 for v in before.values())
            assert all(integer(after[k], k) >= integer(before[k], k) for k in before)
            assert after["connections"] - before["connections"] == 1
            assert after["refused_connections"] == 0
            networks[owner] = after
            connections[owner] += 1
            sent_delta += after["sent_bytes"] - before["sent_bytes"]
            received_delta += after["received_bytes"] - before["received_bytes"]
            if budget:
                wb, wa = source["source_work_before"], source["source_work_after"]
                assert wb == work[owner] if owner in work else all(v in (0, False) for v in wb.values())
                assert wa["cpu_clock_fault"] is False and wa["refusal_latched"] is False
                for field in ("chunk_loads", "cpu_scopes", "cpu_time_ns",
                              "reserved_chunk_hash_bytes", "reserved_logical_read_bytes"):
                    assert integer(wa[field], field) >= integer(wb[field], field)
                for field, delta in (("chunk_loads", "source_chunk_load_delta"),
                                     ("cpu_time_ns", "source_work_cpu_delta_ns"),
                                     ("reserved_chunk_hash_bytes", "source_chunk_hash_credit_delta"),
                                     ("reserved_logical_read_bytes", "source_read_credit_delta")):
                    assert wa[field] - wb[field] == source[delta]
                assert wa["cpu_scopes"] - wb["cpu_scopes"] == 1
                work[owner] = wa
            else:
                assert source["source_work_before"] is None and source["source_work_after"] is None
        assert sent_delta == o["client_network"]["received_bytes"]
        assert received_delta == o["client_network"]["sent_bytes"]
    assert len(networks) == 8 and len(work) == 4
    for (payload, peer), record in finals.items():
        assert record["error"] is None
        final = record["state"]
        policy = registrations[payload]["per_peer_limits"][peer]
        assert final["policy"] == policy and policy["never_replenished_between_connections"] is True
        for budget, arm in ((False, "budget_off"), (True, "budget_on")):
            owner = (payload, peer, budget)
            n = networks[owner]
            assert n == final[arm + "_network"]
            assert n["connections"] == connections[owner] == (9 if peer == 0 else 3)
            assert n["connections"] <= policy["max_connections_per_arm"]
            assert n["sent_bytes"] <= policy["max_sent_bytes_per_arm"]
            assert n["received_bytes"] <= policy["max_received_bytes_per_arm"]
            assert n["sent_messages"] <= policy["max_messages_per_arm"]
            assert n["received_messages"] <= policy["max_messages_per_arm"]
            if budget:
                w = work[owner]
                assert w == final["budget_on_source_work"]
                caps = policy["source_budget_on"]
                for field, cap in (("chunk_loads", "max_chunk_loads"),
                                   ("cpu_time_ns", "max_thread_cpu_ns"),
                                   ("reserved_chunk_hash_bytes", "max_reserved_chunk_hash_bytes"),
                                   ("reserved_logical_read_bytes", "max_reserved_logical_read_bytes")):
                    assert w[field] <= caps[cap]
                assert w["cpu_scopes"] == connections[owner]
    return {"source_receipts": source_receipts, "persistent_network_owners": len(networks),
            "persistent_source_work_owners": len(work), "final_records": len(finals),
            "counter_chains_and_final_limits_match": True,
            "client_source_byte_totals_recomputed": True,
            "independent_packet_capture": False}


def source_fingerprint(registration, frozen):
    files = {item["path"]: item["sha256"] for item in frozen["source_files"]}
    assert len(files) == len(frozen["source_files"])
    base = "trillionnium/crates/trnm-data-availability/"
    paths = {
        "observer": "examples/parallel_throughput_observer.rs",
        "fixture": "examples/parallel_throughput_observer/fixture.rs",
        "sources": "examples/parallel_throughput_observer/sources.rs",
        "selection": "examples/parallel_throughput_observer/selection.rs",
    }
    assert registration["source_sha256"] == {
        name: files[base + path] for name, path in paths.items()}
    assert registration["service_schedule"]["scheduler_source_sha256"] == files[
        base + "src/cell/bep52_storage/peer/parallel/round_robin.rs"]


def native_receipts(stdout, label, preregistration, preregistration_identity):
    directory = stdout.parent
    names = ("summary.json", "native-wait4-resources.json", "execution-input.json",
             "identity-before.json", "identity-after.json", "environment-before.json",
             "environment-after.json", "actual-tempfile-paths.json")
    values = {name: json.loads((directory / name).read_text()) for name in names}
    summary, usage = values["summary.json"], values["native-wait4-resources.json"]
    assert summary["id"] == label
    assert summary["native_exit_code"] == usage["exit_code"] == 0
    assert summary["timed_out"] is usage["timed_out"] is False
    assert summary["rows"] == 42 and summary["observations"] == summary["pass_observations"] == 36
    assert summary["source_final_records"] == 4 and summary["parse_errors"] == []
    assert summary["raw_stdout_sha256"] == identity(stdout)["sha256"]
    assert summary["raw_stderr_sha256"] == identity(directory / "native.stderr.txt")["sha256"]
    expected = preregistration["source_identity"]
    assert values["identity-before.json"] == values["identity-after.json"] == expected
    execution = values["execution-input.json"]
    run = next(v for v in preregistration["runs"] if v["id"] == label)
    assert all(execution[k] == v for k, v in run.items())
    assert execution["preregistration_sha256"] == preregistration_identity["sha256"]
    assert preregistration["frozen_unix_ns"] <= usage["start_unix_ns"] <= usage["end_unix_ns"]
    before, after = values["environment-before.json"], values["environment-after.json"]
    for environment in (before, after):
        cgroup = environment["cgroup"]
        quota, period = map(int, cgroup["cpu.max"].split())
        assert quota == 2 * period and int(cgroup["memory.max"]) == 4294967296
        assert len(environment["filesystem"]["filesystems"]) == 1
        assert environment["filesystem"]["filesystems"][0]["fstype"] == "ext4"
        assert environment["tmpdir_st_dev"] == preregistration["environment_identity"]["st_dev"]
    assert before["tmpdir_st_dev"] == after["tmpdir_st_dev"]
    paths = values["actual-tempfile-paths.json"]
    assert paths["complete"] and paths["source_observed"] and paths["destination_observed"]
    assert paths["errors"] == []
    assert all(p["st_dev"] == before["tmpdir_st_dev"] for p in paths["captures"])
    captured = {Path(p["actual_open_path"]).name for p in paths["captures"]}
    assert {"source.sqlite", "destination.sqlite"} <= captured
    return {"id": label, "exit_code": usage["exit_code"], "source_binary_runner_unchanged": True,
            "actual_two_cpu_quota_and_4gib_limit_observed": True,
            "source_and_destination_same_ext4_device_observed": True,
            "start_unix_ns": usage["start_unix_ns"], "end_unix_ns": usage["end_unix_ns"],
            "receipt_identities": [identity(directory / name) for name in names]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--preregistration", required=True, type=Path)
    parser.add_argument("--phase", choices=("main", "sensitivity"), default="main")
    parser.add_argument("--invocation", action="append", nargs=4, required=True,
                        metavar=("LABEL", "SCHEDULE", "QUANTUM", "STDOUT"))
    parser.add_argument("--compare", action="append", nargs=2, default=[],
                        metavar=("CANDIDATE", "BASELINE"))
    args = parser.parse_args()
    # Record the complete prespecified document without interpreting a pass
    # threshold that may apply only to a subset of the experiment's goals.
    preregistration = json.loads(args.preregistration.read_text())
    assert identity(args.preregistration)["sha256"] == FROZEN_PREREGISTRATION_SHA256
    assert preregistration["status"] == "FROZEN_BEFORE_FIRST_PERFORMANCE_INVOCATION"
    assert preregistration["source_identity"]["checkout_head"] == FROZEN_SOURCE_COMMIT
    assert preregistration["source_identity"]["binary"]["sha256"] == FROZEN_BINARY_SHA256
    phase_key = "main_phase" if args.phase == "main" else "observer_sensitivity_phase"
    planned = [r for r in preregistration["runs"] if r["phase"] == phase_key]
    assert [row[0] for row in args.invocation] == [r["id"] for r in planned]
    conditions = list(itertools.product(PAYLOADS, MODES, [False, True]))
    expected = set(itertools.product(conditions, range(3)))
    invocations, source_fingerprints = {}, set()
    identities = [identity(args.preregistration), identity(Path(__file__)),
                  identity(Path(__file__).with_name("independent_r7_recompute.py"))]
    event_counts, source_owner_results, execution_results = {}, {}, {}
    for label, schedule, quantum_text, stdout in args.invocation:
        assert label not in invocations
        assert schedule in ("per_peer_burst", "round_robin")
        quantum = int(quantum_text)
        assert quantum in (1, 64)
        path = Path(stdout)
        identities.append(identity(path))
        execution_results[label] = native_receipts(path, label, preregistration, identities[0])
        records = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        schema = SCHEMA if args.phase == "main" else "trnm-bep52-ready-scheduled-throughput-owned-v1"
        assert all(r["schema"] == schema for r in records)
        counts = collections.Counter(r["event"] for r in records)
        assert counts == {"preregistered_limits": 2, "observation": 36, "source_final": 4}
        event_counts[label] = dict(counts)
        registrations = [r for r in records if r["event"] == "preregistered_limits"]
        assert {r["payload_bytes"] for r in registrations} == set(PAYLOADS)
        for registration in registrations:
            assert registration["production_activation"] is False
            assert registration["qualification"] == "HOLD_NO_GO"
            assert registration["service_schedule"]["schedule"] == schedule
            assert registration["service_schedule"]["maximum_steps_per_peer_round"] == quantum
            source_fingerprint(registration, preregistration["source_identity"])
            fingerprint = {"shared_sources": registration["source_sha256"],
                           "scheduler": registration["service_schedule"]["scheduler_source_sha256"]}
            source_fingerprints.add(json.dumps(fingerprint, sort_keys=True))
        rows = [r["observation"] for r in records if r["event"] == "observation"]
        assert {(key(o), o["repeat"]) for o in rows} == expected
        assert len({(key(o), o["repeat"]) for o in rows}) == len(rows)
        for row in rows:
            scheduling(row, schedule, quantum, args.phase)
        source_owner_results[label] = source_continuity(records)
        invocations[label] = {"schedule": schedule, "quantum": quantum, "rows": rows}
    assert len(source_fingerprints) == 1
    intervals = [execution_results[r["id"]] for r in planned]
    assert all(left["end_unix_ns"] <= right["start_unix_ns"]
               for left, right in zip(intervals, intervals[1:]))
    block_labels = []
    cursor = 0
    for block in preregistration[phase_key]["blocks"]:
        labels = collections.defaultdict(list)
        for arm in block["order"]:
            label, schedule, quantum, _ = args.invocation[cursor]
            expected_arm = preregistration["arms"][arm]
            expected_schedule = {"burst": "per_peer_burst", "round-robin": "round_robin"}[expected_arm["schedule"]]
            assert (schedule, int(quantum)) == (expected_schedule, int(expected_arm["quantum"]))
            labels[arm].append(label)
            cursor += 1
        assert set(labels) == {"A", "B", "C"}
        assert all(len(v) == 2 for v in labels.values())
        block_labels.append({"id": block["id"], "labels": dict(labels)})
    assert cursor == len(args.invocation)
    all_conditions = []
    for condition in conditions:
        selected = {label: [o for o in v["rows"] if key(o) == condition]
                    for label, v in invocations.items()}
        summaries = {}
        for label, rows in selected.items():
            payload = sum(o["payload_bytes"] for o in rows)
            wall = sum(o["complete_transfer_wall_ns"] for o in rows)
            process_cpu = sum(o["complete_transfer_process_cpu_ns"] for o in rows)
            summaries[label] = {
                "repeat_count_sharing_owners": len(rows),
                "aggregate_goodput_mib_s": payload * 1e9 / ((1 << 20) * wall),
                "median_goodput_mib_s": statistics.median(o["_independent_goodput_mib_s"] for o in rows),
                "goodput_mib_s": [o["_independent_goodput_mib_s"] for o in rows],
                "verified_payload_bytes_sum": payload,
                "complete_wall_ns_sum": wall,
                "client_thread_cpu_ns_sum": sum(o["client_fetch_thread_cpu_ns"] for o in rows),
                "whole_process_cpu_ns_sum": process_cpu,
                "process_cpu_ns_per_verified_byte": process_cpu / payload,
            }
            if condition[1] != "window_w64":
                summaries[label]["batch_counts"] = [o["ready_batch_publication"]["successful_batches"] for o in rows]
                summaries[label]["ready_to_store_start"] = aggregate_latency(rows, "ready_to_store_start")
                summaries[label]["ready_to_store_return"] = aggregate_latency(rows, "ready_to_store_return")
        comparisons = []
        for candidate, baseline in args.compare:
            c, b = summaries[candidate], summaries[baseline]
            comparisons.append({
                "candidate": candidate, "baseline": baseline,
                "aggregate_goodput_ratio": c["aggregate_goodput_mib_s"] / b["aggregate_goodput_mib_s"],
                "median_goodput_ratio": c["median_goodput_mib_s"] / b["median_goodput_mib_s"],
                "client_thread_cpu_ratio": c["client_thread_cpu_ns_sum"] / b["client_thread_cpu_ns_sum"],
                "whole_process_cpu_ratio": c["whole_process_cpu_ns_sum"] / b["whole_process_cpu_ns_sum"],
                "descriptive_only": True,
            })
        blocks = []
        for block in block_labels:
            block_arms = {
                arm: {
                    "geometric_mean_invocation_aggregate_goodput_mib_s": statistics.geometric_mean(
                        summaries[label]["aggregate_goodput_mib_s"] for label in labels),
                    "geometric_mean_invocation_process_cpu_ns_per_byte": statistics.geometric_mean(
                        summaries[label]["process_cpu_ns_per_verified_byte"] for label in labels),
                } for arm, labels in block["labels"].items()}
            ratios = {}
            for baseline in ("A", "B"):
                ratios[f"C/{baseline}"] = {
                    "goodput": block_arms["C"]["geometric_mean_invocation_aggregate_goodput_mib_s"] /
                               block_arms[baseline]["geometric_mean_invocation_aggregate_goodput_mib_s"],
                    "process_cpu_per_byte": block_arms["C"]["geometric_mean_invocation_process_cpu_ns_per_byte"] /
                                            block_arms[baseline]["geometric_mean_invocation_process_cpu_ns_per_byte"],
                }
            blocks.append({"id": block["id"], "arms": block_arms, "ratios": ratios})
        combined = {comparison: {
            metric: statistics.geometric_mean(block["ratios"][comparison][metric] for block in blocks)
            for metric in ("goodput", "process_cpu_per_byte")}
            for comparison in ("C/A", "C/B")}
        tails = {}
        if condition[1] != "window_w64":
            for field in ("ready_to_store_start", "ready_to_store_return"):
                maxima = {arm: max(summaries[label][field]["maximum_ns"]
                                   for block in block_labels for label in block["labels"][arm])
                          for arm in ("A", "B", "C")}
                threshold = 1.25 * max(maxima["A"], maxima["B"]) + 1_000_000
                tails[field] = {"maximum_ns_by_arm": maxima,
                                "candidate_maximum_limit_ns": threshold,
                                "passes_preregistered_limit": maxima["C"] <= threshold}
        all_conditions.append({"payload_bytes": condition[0], "mode": condition[1],
                               "source_budget_on": condition[2], "is_primary": condition == PRIMARY,
                               "invocations": summaries, "comparisons": comparisons,
                               "preregistered_blocks": blocks,
                               "combined_block_geometric_ratios": combined,
                               "preregistered_tail_limits": tails})
    primary_rows = {label: [o for o in v["rows"] if key(o) == PRIMARY]
                    for label, v in invocations.items()}
    primary = next(v for v in all_conditions if v["is_primary"])
    gates = preregistration["candidate_advance_gates"]
    scalar_gates = {}
    for comparison in ("C/A", "C/B"):
        suffix = comparison.replace("/", "_over_")
        ratios = primary["combined_block_geometric_ratios"][comparison]
        goodput_limit = gates[f"primary_goodput_{suffix}_at_least"]
        cpu_limit = gates[f"primary_cpu_per_verified_byte_{suffix}_at_most"]
        scalar_gates[f"primary_goodput_{suffix}"] = {
            "observed": ratios["goodput"], "minimum": goodput_limit,
            "passed": ratios["goodput"] >= goodput_limit}
        scalar_gates[f"primary_cpu_{suffix}"] = {
            "observed": ratios["process_cpu_per_byte"], "maximum": cpu_limit,
            "passed": ratios["process_cpu_per_byte"] <= cpu_limit}
    for row in all_conditions:
        if row["mode"] == "window_w64":
            continue
        label = f"{row['payload_bytes']}/{row['mode']}/source={row['source_budget_on']}"
        value = row["combined_block_geometric_ratios"]["C/A"]["goodput"]
        bound = gates["each_parallel_condition_goodput_C_over_A_at_least"]
        scalar_gates[f"parallel_goodput/{label}"] = {
            "observed": value, "minimum": bound, "passed": value >= bound}
        for field, tail in row["preregistered_tail_limits"].items():
            scalar_gates[f"{field}/{label}"] = {
                "observed": tail["maximum_ns_by_arm"]["C"],
                "maximum": tail["candidate_maximum_limit_ns"],
                "passed": tail["passes_preregistered_limit"]}
    result = {
        "schema": "independent-r8-normal-storage-recomputation-v1",
        "method": "native raw goodput recomputation, bounded scheduling and histogram arithmetic; existing root-authored R7 phase checker reused",
        "class": "independent local arithmetic of new native observations, not a cloud run or product qualification",
        "phase": args.phase,
        "input_identities": identities,
        "preregistration_document": preregistration,
        "invocation_arguments_in_order": args.invocation,
        "event_counts": event_counts,
        "source_owner_counter_checks": source_owner_results,
        "native_process_receipt_checks": execution_results,
        "observations": sum(len(v["rows"]) for v in invocations.values()),
        "recorded_source_fingerprint": json.loads(next(iter(source_fingerprints))),
        "all_12_conditions": all_conditions,
        "main_phase_numeric_gates": scalar_gates if args.phase == "main" else None,
        "all_main_phase_numeric_gates_passed": all(v["passed"] for v in scalar_gates.values()) if args.phase == "main" else None,
        "sensitivity_primary_goodput_directions": {
            c: {"ratio": primary["combined_block_geometric_ratios"][c]["goodput"],
                "above_one": primary["combined_block_geometric_ratios"][c]["goodput"] > 1}
            for c in ("C/A", "C/B")} if args.phase == "sensitivity" else None,
        "primary_phase_by_invocation": {label: aggregate_phase(rows) for label, rows in primary_rows.items()} if args.phase == "main" else None,
        "arithmetic_and_record_coverage_passed": True,
        "performance_acceptance_decided_here": False,
        "source_owner_continuity_rechecked_here": True,
        "limitations": [
            "repeats within an invocation share source owners and are not independent deployments",
            "fixed histogram intervals do not recover exact p95 or p99",
            "native source/binary/resource identity and original owner gates require separate receipts",
            "normal synthetic tensor on one host is not full-model loading, WAN availability or power-loss durability",
            "no changed default, release activation or old R7 success is inferred",
        ],
    }
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"output": str(args.output), "observations": result["observations"],
                      "arithmetic_passed": True,
                      "main_numeric_gates_passed": result["all_main_phase_numeric_gates_passed"],
                      "primary_combined_ratios": primary["combined_block_geometric_ratios"],
                      "failed_numeric_gates": {k: v for k, v in scalar_gates.items() if not v["passed"]} if args.phase == "main" else None},
                     indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
