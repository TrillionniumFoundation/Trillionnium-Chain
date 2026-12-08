#!/usr/bin/env python3
"""Verify the frozen matched-I/O native log; report local observations only."""
import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import statistics


SCHEMA = "trnm-bep52-matched-io-throughput-owned-v1"
SCHEMA_V2 = "trnm-bep52-matched-io-throughput-owned-v2"
SIZES = (8 << 20, 32 << 20)
MODES = ("window_w64", "parallel_1_w64", "parallel_2_w64")
NETWORK_FIELDS = (
    "connections", "received_bytes", "sent_bytes", "received_messages",
    "sent_messages", "refused_connections",
)
WORK_FIELDS = (
    "chunk_loads", "reserved_logical_read_bytes", "reserved_chunk_hash_bytes",
    "cpu_time_ns", "cpu_scopes", "cpu_clock_fault", "refusal_latched",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def policy(size, peer):
    connections = (9, 3)[peer]
    loads = 2 * (size // (4 << 20)) * connections
    return {
        "max_connections_per_arm": connections,
        "max_received_bytes_per_arm": connections * size + (16 << 20),
        "max_sent_bytes_per_arm": connections * size + (16 << 20),
        "max_messages_per_arm": connections * (2 * (size // 16384) + 32) + 512,
        "source_budget_on": {
            "max_chunk_loads": loads,
            "max_reserved_logical_read_bytes": loads * 2 * (4 << 20),
            "max_reserved_chunk_hash_bytes": loads * (32 << 20) + (1 << 20),
            "max_thread_cpu_ns": 10_000_000_000,
        },
        "never_replenished_between_connections": True,
    }


def analyze(raw, receipt, source_root, expected_schema=SCHEMA):
    require(expected_schema in (SCHEMA, SCHEMA_V2), "unsupported frozen source schema")
    operation_base = 224 if expected_schema == SCHEMA else 228
    require(receipt["exit_code"] == 0, "native process did not complete successfully")
    require(digest(raw) == receipt["raw_log_sha256"], "raw native log hash mismatch")
    records = [json.loads(line) for line in raw.splitlines()]
    registrations, seen, final_seen = {}, set(), set()
    network, work, operations, observations = {}, {}, {}, []
    last_elapsed = {}
    for record in records:
        require(record["schema"] == expected_schema, "mixed observation schema")
        event = record["event"]
        if event == "preregistered_limits":
            size = record["payload_bytes"]
            require(size in SIZES and size not in registrations, "unexpected registration")
            require(record["modes"] == list(MODES), "modes differ from frozen matrix")
            require(record["repetitions_per_arm_mode"] == 3, "repetition count changed")
            require(record["source_work_arms"] == ["off", "on"], "accounting arms changed")
            require(record["original_deadline_after_experiment_start_ns"] == 500_000_000_000,
                    "original deadline changed")
            require(record["request_timeout_ns"] == 5_000_000_000, "request timeout changed")
            if expected_schema == SCHEMA_V2:
                require(record["parallel_setup"] == "Unix nonblocking connect, handshake and metadata interleaved with the data phase",
                        "Unix setup observation expected; non-Unix remains a separate qualification")
            expected_policies = [policy(size, peer) for peer in range(2)]
            require(record["per_peer_limits"] == expected_policies, "frozen source cap changed")
            aggregate = record["aggregate_limits_per_arm"]
            require(aggregate["logical_sources"] == 2, "source count changed")
            for field in ("connections", "received_bytes", "sent_bytes", "messages"):
                require(aggregate["max_" + field] == sum(
                    p["max_" + field + "_per_arm"] for p in expected_policies),
                    "aggregate network cap mismatch")
            for field in expected_policies[0]["source_budget_on"]:
                require(aggregate["source_budget_on"][field] == sum(
                    p["source_budget_on"][field] for p in expected_policies),
                    "aggregate work cap mismatch")
            base = source_root / "trillionnium/crates/trnm-data-availability/examples"
            for label, path in {
                "observer": base / "parallel_throughput_observer.rs",
                "fixture": base / "parallel_throughput_observer/fixture.rs",
                "sources": base / "parallel_throughput_observer/sources.rs",
            }.items():
                require(record["source_sha256"][label] == digest(path.read_bytes()),
                        "compiled observer source does not match supplied checkout")
            require(record["complete_fixture_and_tensor_validated"] is True,
                    "fixture validation not reported")
            require(record["qualification"] == "HOLD_NO_GO"
                    and record["production_activation"] is False, "qualification drift")
            registrations[size] = record
        elif event == "observation":
            row = record["observation"]
            size, mode, on, repeat = (row[k] for k in (
                "payload_bytes", "mode", "source_budget_on", "repeat"))
            key = (size, mode, on, repeat)
            require(key not in seen and size in registrations, "duplicate or unregistered row")
            require(key in set(itertools.product(SIZES, MODES, (False, True), range(3))),
                    "unexpected tuple")
            require((size, 0) not in final_seen, "observation occurs after source finalization")
            seen.add(key)
            registration = registrations[size]
            for field in ("payload_sha256", "manifest_id"):
                require(record[field] == registration[field], "payload identity changed")
            require(record["qualification"] == "HOLD_NO_GO"
                    and record["production_activation"] is False, "qualification drift")
            require(record["proxy_one_way_delay_ns"] == 10_000_000
                    and record["proxy_segment_bytes"] == 16384
                    and record["proxy_queue_segments"] == 64, "proxy configuration changed")
            require(record["physical_io_and_peak_rss_measured"] is False,
                    "unsupported measurement claim")
            require(row["status"] == "PASS_LOCAL_OBSERVATION"
                    and row["complete_payload_verified"] is True
                    and row["wire_counts_agree_at_client_proxy_source"] is True,
                    "incomplete native transfer")
            require(not row["proxy_errors"] and not row["source_receipt_errors"]
                    and row["client_error"] is None, "native transfer reported errors")
            wall = row["complete_transfer_wall_ns"]
            require(wall >= row["client_fetch_wall_ns"] > 0, "invalid timing interval")
            expected_goodput = size / 1048576 / (wall / 1e9)
            require(math.isclose(row["verified_goodput_mib_s"], expected_goodput,
                                 rel_tol=1e-14), "incorrect goodput arithmetic")
            elapsed = row["experiment_elapsed_before_ns"]
            remaining = row["original_deadline_remaining_before_ns"]
            require(elapsed >= last_elapsed.get(size, 0) and remaining > 0
                    and elapsed + remaining <= 500_000_000_000,
                    "deadline changed or time order invalid")
            last_elapsed[size] = elapsed
            peer_count = 2 if mode == "parallel_2_w64" else 1
            require(len(row["sources"]) == peer_count
                    and row["active_peers"] == row["supplying_peers"] == peer_count,
                    "expected supplier count not observed")
            require(row["original_payload_staging_bound_or_observed_peak"]
                    <= peer_count * (4 << 20), "staging cap exceeded")
            totals = {k: 0 for k in NETWORK_FIELDS}
            for source in row["sources"]:
                peer = source["logical_source_peer"]
                require(peer in range(peer_count), "unexpected logical peer")
                owner = (size, peer, on)
                require(source["budget_on"] == on
                        and source["original_deadline_preserved"] is True
                        and source["error"] is None, "source owner mismatch or failure")
                expected_operation = bytes([operation_base + peer + (2 if on else 0)]) * 32
                require(source["operation_id"] == expected_operation.hex(), "owner id drift")
                operations[owner] = source["operation_id"]
                before, after = source["network_before"], source["network_after"]
                require(set(before) == set(after) == set(NETWORK_FIELDS), "counter schema drift")
                require(before == network.get(owner, dict.fromkeys(NETWORK_FIELDS, 0)),
                        "network counter history discontinuity")
                require(after["connections"] == before["connections"] + 1,
                        "connection not charged exactly once")
                cap = policy(size, peer)
                for field in NETWORK_FIELDS:
                    require(after[field] >= before[field], "network owner refunded")
                    totals[field] += after[field] - before[field]
                for field in ("connections", "received_bytes", "sent_bytes"):
                    require(after[field] <= cap["max_" + field + "_per_arm"],
                            "network allowance exceeded")
                require(after["received_messages"] + after["sent_messages"]
                        <= cap["max_messages_per_arm"] and after["refused_connections"] == 0,
                        "message allowance exceeded or source refused")
                network[owner] = after
                if on:
                    wb, wa = source["source_work_before"], source["source_work_after"]
                    require(set(wb) == set(wa) == set(WORK_FIELDS), "work schema drift")
                    require(wb == work.get(owner, dict.fromkeys(WORK_FIELDS, 0)),
                            "work counter history discontinuity")
                    mapping = (
                        ("chunk_loads", "max_chunk_loads", "source_chunk_load_delta"),
                        ("reserved_logical_read_bytes", "max_reserved_logical_read_bytes",
                         "source_read_credit_delta"),
                        ("reserved_chunk_hash_bytes", "max_reserved_chunk_hash_bytes",
                         "source_chunk_hash_credit_delta"),
                        ("cpu_time_ns", "max_thread_cpu_ns", "source_work_cpu_delta_ns"),
                    )
                    for field, limit, delta in mapping:
                        require(wb[field] <= wa[field] <= cap["source_budget_on"][limit]
                                and source[delta] == wa[field] - wb[field],
                                "work allowance exceeded, refunded, or delta inconsistent")
                    require(wa["cpu_scopes"] == wb["cpu_scopes"] + 1
                            and wa["cpu_clock_fault"] is False
                            and wa["refusal_latched"] is False, "source CPU scope failure")
                    work[owner] = wa
                else:
                    require(source["source_work_before"] is None
                            and source["source_work_after"] is None, "unmetered arm drift")
            client = row["client_network"]
            require(client["connections"] == peer_count and client["refused_connections"] == 0,
                    "client connection mismatch")
            require(client["sent_bytes"] == totals["received_bytes"]
                    and client["received_bytes"] == totals["sent_bytes"],
                    "source/client wire counts do not agree")
            observations.append(row)
        elif event == "source_final":
            size, peer = record["payload_bytes"], record["logical_source_peer"]
            require(record["error"] is None and (size, peer) not in final_seen,
                    "source final failure or duplicate")
            final_seen.add((size, peer))
            state = record["state"]
            require(state["logical_source_peer"] == peer and state["policy"] == policy(size, peer),
                    "final owner policy mismatch")
            for on, arm in ((False, "off"), (True, "on")):
                owner = (size, peer, on)
                require(state[f"budget_{arm}_network"] == network[owner]
                        and state[f"budget_{arm}_operation"] == operations[owner],
                        "final network owner differs from history")
                require(network[owner]["connections"] == (9, 3)[peer],
                        "final connection count differs from frozen matrix")
            require(state["budget_on_source_work"] == work[(size, peer, True)],
                    "final work owner differs from history")
        else:
            raise ValueError("unknown event " + event)
    expected = set(itertools.product(SIZES, MODES, (False, True), range(3)))
    require(seen == expected and len(observations) == 36, "incomplete frozen matrix")
    require(set(registrations) == set(SIZES)
            and final_seen == set(itertools.product(SIZES, range(2))), "missing final owner")
    summary = []
    for size, on, mode in itertools.product(SIZES, (False, True), MODES):
        rows = [r for r in observations if (r["payload_bytes"], r["source_budget_on"], r["mode"])
                == (size, on, mode)]
        goodput = [r["verified_goodput_mib_s"] for r in rows]
        summary.append({
            "payload_bytes": size, "source_budget_on": on, "mode": mode, "n": len(rows),
            "goodput_mib_s_median": statistics.median(goodput),
            "goodput_mib_s_min": min(goodput), "goodput_mib_s_max": max(goodput),
            "client_thread_cpu_ms_median": statistics.median(
                r["client_fetch_thread_cpu_ns"] / 1e6 for r in rows),
            "process_cpu_ms_median": statistics.median(
                r["complete_transfer_process_cpu_ns"] / 1e6 for r in rows),
            "source_thread_cpu_ms_median": statistics.median(sum(
                s["source_thread_cpu_ns"] for s in r["sources"]) / 1e6 for r in rows),
        })
    return {
        "schema": "trnm-bep52-matched-io-analysis-v2", "status": "PASS_LOCAL_EVIDENCE_CHECKS",
        "observation_schema": expected_schema, "source_operation_base": operation_base,
        "raw_log_sha256": digest(raw), "observations": len(observations),
        "registrations": len(registrations), "source_finals": len(final_seen),
        "summary": summary, "qualification": "HOLD_NO_GO",
        "scope": "same-host full replicas; synthetic 8/32 MiB member; 20 ms configured RTT",
        "limits": ["three repetitions are descriptive, not significance or tail bounds",
                   "process CPU includes co-located client, proxies and sources",
                   "self-recorded counters, not independent OS or remote attestation",
                   "no WAN loss/bandwidth, independent custody, physical I/O or peak RSS measurement"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("raw", type=Path)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--schema", default=SCHEMA, choices=(SCHEMA, SCHEMA_V2))
    parser.add_argument("--identity", type=Path)
    parser.add_argument("--source-manifest", type=Path)
    args = parser.parse_args()
    receipt = json.loads(args.receipt.read_text())
    require(bool(args.identity) == bool(args.source_manifest), "both identity and source manifest required")
    if args.identity:
        identity_raw = args.identity.read_bytes()
        identity = json.loads(identity_raw)
        manifest_raw = args.source_manifest.read_bytes()
        require(digest(identity_raw) == receipt["identity_sha256"], "run identity hash mismatch")
        require(digest(manifest_raw) == identity["source_manifest_sha256"], "source manifest hash mismatch")
        for entry in json.loads(manifest_raw)["files"]:
            require(digest((args.source_root / entry["path"]).read_bytes()) == entry["sha256"],
                    "changed source snapshot mismatch: " + entry["path"])
        require(digest((args.source_root / "trillionnium/Cargo.lock").read_bytes())
                == identity["cargo_lock_sha256"], "lockfile differs from executable receipt")
    result = analyze(args.raw.read_bytes(), receipt, args.source_root, args.schema)
    result["source_manifest_checked"] = bool(args.source_manifest)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))
