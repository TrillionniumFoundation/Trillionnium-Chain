#!/usr/bin/env python3
"""Validate all rows of the finite, normal, complete-release observation."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import statistics


BASE = "c7d2fe849d0b37bc3ad95239efc2b9b5f7e1f685"
MODES = ("cold-sqlite", "warm-live", "warm-reopened")
WINDOWS = (1, 16, 64)
SCHEMAS = {
    "trnm-bep52-complete-release-observation-v1",
    "trnm-bep52-complete-release-observation-v2",
}


def summarize(values):
    assert len(values) == 3
    return {"n": 3, "min": min(values), "median": statistics.median(values), "max": max(values)}


def read_rows(raw: bytes):
    rows = []
    decoder = json.JSONDecoder()
    for line in raw.decode("utf-8", errors="strict").splitlines():
        start = line.find("{")
        if start < 0:
            continue
        try:
            value, end = decoder.raw_decode(line[start:])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict) and value.get("schema") in SCHEMAS:
            assert not line[start + end:].strip(), "unconsumed observation suffix"
            rows.append(value)
    assert len(rows) == 27, f"expected 27 observations, received {len(rows)}"
    assert len({r["schema"] for r in rows}) == 1, "do not mix revisions"
    expected = {(repeat, window, mode) for repeat in range(3) for window in WINDOWS for mode in MODES}
    assert {(r["repeat"], r["window"], r["mode"]) for r in rows} == expected
    assert len({r["operation"] for r in rows}) == 9
    assert len({r["version"] for r in rows}) == 1, "fixture version changed between samples"
    assert len({r["release_plan"] for r in rows}) == 1, "release plan changed between samples"
    for repeat in range(3):
        for window in WINDOWS:
            group = [r for r in rows if (r["repeat"], r["window"]) == (repeat, window)]
            assert len({r["operation"] for r in group}) == 1
            for field in ("payload_bytes", "unique_chunk_bytes", "logical_cache_bytes", "source_chunk_loads", "source_reserved_read_bytes", "source_reserved_hash_bytes", "source_thread_cpu_ns"):
                assert len({r[field] for r in group}) == 1, f"case inconsistency: {field}"
    for row in rows:
        cold = row["mode"] == MODES[0]
        ordinal = MODES.index(row["mode"]) + 1
        assert row["base_commit"] == BASE
        assert row["members"] == 9 and row["chunks"] == 14
        assert row["payload_bytes"] == row["unique_chunk_bytes"] > 0
        assert row["logical_cache_bytes"] > row["unique_chunk_bytes"]
        assert row["downloaded_bytes"] == (row["unique_chunk_bytes"] if cold else 0)
        assert row["cached_chunks"] == (0 if cold else row["chunks"])
        assert row["connection_attempts"] == (9 if cold else 0)
        assert row["cumulative_completed_members"] == 9 * ordinal
        assert row["cumulative_complete_readbacks"] == ordinal
        assert row["cumulative_readback_bytes"] == row["payload_bytes"] * ordinal
        assert row["source_cpu_scopes"] == 9 and row["deadline_seconds"] == 30
        assert row["whole_release_bytes_verified"] is True
        for field in ("wan_qualified", "production_activation", "independent_domains_qualified", "tensor_execution_or_quality_qualified", "os_page_cache_controlled"):
            assert row[field] is False
        for field in ("fetch_ns", "complete_readback_ns"):
            assert isinstance(row[field], int) and row[field] > 0
        if cold:
            assert row["received_bytes"] > row["downloaded_bytes"]
            assert row["sent_bytes"] > 0
        else:
            assert row["received_bytes"] == row["sent_bytes"] == 0
        if row["schema"].endswith("-v2"):
            assert row["logical_cache_bytes"] == row["unique_chunk_bytes"] + row["manifest_wire_bytes"] + row["cas_key_charge_bytes"]
            assert row["cas_key_charge_bytes"] == 32 * (row["members"] + row["chunks"])
            assert row["cache_files_apparent_bytes"] == sum(f["length_bytes"] for f in row["cache_files"])
            assert row["cache_files_allocated_bytes"] == sum(f["allocated_bytes"] for f in row["cache_files"])
            assert row["physical_disk_write_bytes"] is None
            assert row["source_work_is_cold_case_total"] is True
            measured_parts = sum(row[f] for f in ("reopen_ns", "fetch_ns", "complete_readback_ns", "independent_compare_ns", "source_join_wait_ns", "cache_file_snapshot_ns"))
            assert row["consumer_phase_ns"] >= measured_parts
            assert row["case_cumulative_ns"] > row["consumer_phase_ns"]
    return rows


def analyze(raw: bytes, rows):
    groups = []
    for window in WINDOWS:
        for mode in MODES:
            samples = [r for r in rows if r["window"] == window and r["mode"] == mode]
            latency = [(r["fetch_ns"] + r["complete_readback_ns"]) / 1e9 for r in samples]
            rates = [r["payload_bytes"] / (1 << 20) / elapsed for r, elapsed in zip(samples, latency)]
            record = {"window": window, "mode": mode, "sample_count": len(samples), "payload_bytes": samples[0]["payload_bytes"], "unique_bytes": samples[0]["unique_chunk_bytes"], "logical_cache_bytes": samples[0]["logical_cache_bytes"], "fetch_plus_readback_seconds": summarize(latency), "payload_MiB_per_second_fetch_plus_readback": summarize(rates)}
            for field in ("fetch_ns", "complete_readback_ns", "reopen_ns", "received_bytes", "sent_bytes", "peak_active_peers", "peak_staged_payload_bytes"):
                record[field] = summarize([r[field] for r in samples])
            if mode == "cold-sqlite":
                for field in ("source_chunk_loads", "source_reserved_read_bytes", "source_reserved_hash_bytes", "source_thread_cpu_ns"):
                    record[field] = summarize([r[field] for r in samples])
            if rows[0]["schema"].endswith("-v2"):
                for field in ("manifest_wire_bytes", "cas_key_charge_bytes", "cache_files_apparent_bytes", "cache_files_allocated_bytes", "consumer_phase_ns", "independent_compare_ns", "source_join_wait_ns", "cache_file_snapshot_ns", "case_fixture_ns", "case_mapping_ns", "case_setup_ns", "case_cumulative_ns"):
                    record[field] = summarize([r[field] for r in samples])
            groups.append(record)
    return {
        "schema": "trnm-bep52-complete-release-independent-summary-v1",
        "base_commit": BASE,
        "raw_stdout": {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()},
        "source_observation_schema": rows[0]["schema"],
        "observation_rows": len(rows),
        "cases": 9,
        "member_fetch_calls": 243,
        "complete_readbacks": 27,
        "tcp_connections": sum(r["connection_attempts"] for r in rows),
        "groups": groups,
        "timing_scope": "fetch_plus_readback is the sum of nine public member calls and verify_complete; excludes fixture/mapping/setup, reopen, independent comparison, source join, file snapshot and logging. V2 records additional stages and consumer_phase_ns separately. Case setup overlaps source worker execution.",
        "billing_scope": "CAS logical charge includes unique bytes, 32-byte keys and manifest wire bytes; file apparent length/stat allocation snapshots are not physical write counters.",
        "source_work_scope": "source work counters are cumulative cold-case totals; warm rows repeat the same source observation, not new source work.",
        "qualification": {"synthetic_fixture": True, "loopback": True, "full_llm_recovery": False, "wan": False, "independent_domains": False, "model_execution_or_quality": False, "os_page_cache_controlled": False, "production_activation": False},
        "statistics_scope": "All three samples per group are retained. Median/min/max are descriptive only; no p95, significance or population throughput claim.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw_stdout", type=Path)
    parser.add_argument("output_directory", type=Path)
    parser.add_argument("--expected-sha256", required=True)
    args = parser.parse_args()
    raw = args.raw_stdout.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == args.expected_sha256, "raw stdout hash mismatch"
    rows = read_rows(raw)
    result = analyze(raw, rows)
    args.output_directory.mkdir(parents=True, exist_ok=False)
    (args.output_directory / "observations.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))
    (args.output_directory / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
