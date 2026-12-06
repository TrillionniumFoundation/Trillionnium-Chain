#!/usr/bin/env python3
"""Read the original failed x64 artifact; never run or qualify a native test.

The input digest binds the complete downloaded GitHub artifact.  Selected JSON
members are independently pinned below.  Output is descriptive: nested CPU
intervals are not summed, and whole-suite kernel counters are not apportioned
to a four-second phase.  No model, consensus, reward or performance authority.
"""
import argparse
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import zipfile


ARTIFACT_SHA256 = "84ec49c1810177f7c7f2d96102a43a0116918ef4f26a9977975404e8f8d0e7c4"
MEMBERS = {
    "from-zero-native/confirmation/report.json":
        "8431147ae5fa7142492265391fc2548c2f3acb4ab143729ca875113471852ecf",
    "from-zero-native-host/inside-before.json":
        "a0ed699e087dba45bd587d099e35e43e4d7c78b015a7f83d42515984f91a1cdc",
    "from-zero-native-host/inside-after.json":
        "13d7d9af99bebab6f61ac3f4629d05d4d0725176a9518f4bd3df5ad8990fa02a",
}
SOURCE_COMMIT = "59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88"


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def selected(row, names):
    return {name: row[name] for name in names}


def phase_rows(rows):
    return {
        row["phase"]: selected(row, (
            "started", "completed", "accepted", "wall_ns", "thread_cpu_ns",
            "error_code",
        ))
        for row in rows if row["started"]
    }


def read_page(page):
    native = page["native_import_observation"]
    return {
        **selected(page, (
            "history_call_index", "replay_started_ns", "replay_ended_ns",
            "replay_wall_ns", "replay_thread_cpu_ns", "replay_accepted",
            "replay_error",
        )),
        "host_checks": native["host_checks"],
        "host_checkpoint_buckets": [
            row for row in native["host_checkpoint_attribution"]["buckets"]
            if row["calls"]["calls_started"]
        ],
        "page_phases": phase_rows(native["phases"]),
        "packet_phases": [phase_rows(row["phases"]) for row in native["packets"]],
        "measurement_failures": native["measurement_failures"],
        "intervals_are_nested_not_additive": True,
    }


def read_phase(phase):
    calls = lambda rows: [selected(row, (
        "started_ns", "ended_ns", "status", "returned_after_window",
    )) for row in rows]
    metric_names = (
        "accepted_connections", "completed_submit", "completed_read",
        "executor_refusals", "queue_backpressure_events",
        "mutation_cpu_charged_ns", "mutation_full_work_cpu_ns",
        "mutation_dispatch_excluding_work_cpu_ns", "mutation_body_decode_cpu_ns",
        "mutation_response_cpu_ns", "mutation_cpu_refusals",
        "mutation_cpu_clock_failures", "mutation_cpu_debt_ns_after_shutdown",
        "mutation_cpu_credit_ns_after_shutdown", "mutation_cpu_reservations",
        "work_failed", "work_started", "work_finished",
    )
    return {
        **selected(phase, (
            "mode", "workers", "requested_window_ns", "business_started_ns",
            "confirmation_ended_ns", "client_confirmation_latency_ns",
            "client_confirmed_transactions", "finite_business_target_met",
            "invariant_target_met", "no_attack_accepted", "accounting_closed",
            "attacker_workers_cpu_ns", "attacker_workers_cpu_scope",
            "independent_replay_and_confirmation_cpu_ns",
            "independent_replay_and_confirmation_wall_ns", "reader_cpu_ns",
            "verification_errors",
        )),
        "honest_submissions": calls(phase["honest_submissions"]),
        "honest_history_calls": calls(phase["honest_history"]),
        "independent_history_pages": [
            read_page(row) for row in phase["independent_history_page_replay"]
        ],
        "receiver_metrics": selected(phase["service"]["metrics"], metric_names),
        "receiver_error": phase["service"]["error"],
        "final_meter": phase["final_meter"],
        "cpu_total_does_not_establish_an_in_window_lower_bound": True,
    }


def cpu_stat(raw):
    result = {}
    for line in raw.splitlines():
        key, value = line.split()
        if key in result:
            raise ValueError("duplicate cpu.stat key")
        result[key] = int(value)
    return result


def build(artifact):
    raw = artifact.read_bytes()
    if sha256(raw) != ARTIFACT_SHA256:
        raise ValueError("not the complete pinned original x64 artifact")
    values = {}
    with zipfile.ZipFile(artifact) as archive:
        if len(archive.namelist()) != len(set(archive.namelist())):
            raise ValueError("duplicate artifact member")
        for name, digest in MEMBERS.items():
            member = archive.read(name)
            if sha256(member) != digest:
                raise ValueError("changed original member: " + name)
            values[name] = json.loads(member)
    report, before, after = (values[name] for name in MEMBERS)
    if (report["finite_target_met"] is not False
            or report["invariant_target_met"] is not True
            or report["same_packet_sequence_in_both_runs"] is not True):
        raise ValueError("original target/invariant/packet denominator changed")
    if before["limits"] != after["limits"] or before["parent"] != after["parent"]:
        raise ValueError("original Host identity/limits differ")
    a, b = (cpu_stat(row["counters"]["cpu.stat"]) for row in (before, after))
    keys = ("usage_usec", "nr_periods", "nr_throttled", "throttled_usec")
    delta = {key: b[key] - a[key] for key in keys}
    if min(delta.values()) < 0:
        raise ValueError("original counter rewind")
    elapsed = (
        datetime.fromisoformat(after["observed_utc"])
        - datetime.fromisoformat(before["observed_utc"])
    )
    return {
        "schema": "trnm-original-main-pressure-audit-20261205-v1",
        "source_commit": SOURCE_COMMIT,
        "source_tree": "4c554367bbbff5a8a7183b30eb37a7e321a561cb",
        "run_id": 43729710156,
        "job_id": 132859243670,
        "artifact_id": 14167774072,
        "artifact_bytes": len(raw),
        "artifact_sha256": ARTIFACT_SHA256,
        "member_sha256": MEMBERS,
        "original_confirmation_target_passed": False,
        "original_invariants_passed": True,
        "same_packet_sequence": True,
        "native_execution_performed_by_this_reader": False,
        "new_native_speedup_established": False,
        "future_runtime_lower_bound_established": False,
        "decentralized_training_qualified": False,
        "useful_learning_reward_qualified": False,
        "phases": [read_phase(phase) for phase in report["phases"]],
        "whole_native_suite_host_observation": {
            "limits": before["limits"],
            "thread_cgroup": before["thread_cgroup"],
            "parent": before["parent"],
            "cpu_stat_delta": delta,
            "observer_wall_microseconds": elapsed // timedelta(microseconds=1),
            "covers_all_native_calls_not_only_confirmation": True,
            "not_apportioned_to_a_single_phase": True,
            "throttled_time_is_not_additive_to_thread_cpu": True,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = build(args.artifact)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print("Original x64 failure read back; no native execution or speedup claim.")


if __name__ == "__main__":
    main()
