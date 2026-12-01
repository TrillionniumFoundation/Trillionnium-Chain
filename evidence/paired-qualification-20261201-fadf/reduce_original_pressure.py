#!/usr/bin/env python3
"""Recompute diagnostic counts from the retained exact-head negative artifact.

This program never executes the native binary, changes a native verdict, or
estimates an optimization's speedup. Exit zero means the pinned bytes were read
and reconciled; the original confirmation qualification remains false.
"""

import collections
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path


ARTIFACT_SHA256 = "b93a8108f132c9fac302ded32ebf9b11e9f694615c49ac7ffbbd7f80b4055c31"
SOURCE = "ad2732aac49280915bf4745cf0b392c1682d77a6"
TREE = "8039b13098f3ae31446b95df487b328d466d63f1"
REPORT = "from-zero-native/confirmation/report.json"


def require(condition, code):
    if not condition:
        raise ValueError(code)


def selected(mapping, keys):
    return {key: mapping[key] for key in keys}


def known_total(rows, key):
    values = [row[key] for row in rows]
    require(all(type(value) is int and value >= 0 for value in values),
            "UNKNOWN_OR_INVALID_CPU:" + key)
    return sum(values)


def digest_text(value):
    require(isinstance(value, list) and len(value) == 32 and all(
        type(part) is int and 0 <= part <= 255 for part in value), "BODY_DIGEST")
    return bytes(value).hex()


def replay_summary(replay):
    native = replay["native_import_observation"]
    require(native["cpu_intervals_are_nested_not_additive"] is True and
            native["host_checks_are_nested_not_additive"] is True and
            native["phase_cpu_excludes_scoped_workers"] is True and
            native["host_cpu_includes_each_calling_thread"] is True and
            native["host_cpu_is_full_worker_cpu"] is False and
            native["observation_has_consensus_authority"] is False,
            "NATIVE_CPU_SCOPE")
    attribution = native["host_checkpoint_attribution"]
    require(attribution["all_checkpoint_calls_attributed"] is True,
            "HOST_ATTRIBUTION_INCOMPLETE")
    buckets = {row["owner_phase"]: row["calls"] for row in attribution["buckets"]}
    require(len(buckets) == len(attribution["buckets"]), "DUPLICATE_HOST_BUCKET")
    packet_phases = []
    for packet in native["packets"]:
        packet_phases.append([
            selected(phase, ("phase", "parent_phase", "accepted", "error_code",
                             "thread_cpu_ns", "wall_ns"))
            for phase in packet["phases"] if phase["started"]
        ])
    return {
        **selected(replay, ("history_call_index", "history_request_ended_ns",
                            "replay_started_ns", "replay_ended_ns", "replay_wall_ns",
                            "replay_thread_cpu_ns", "replay_accepted", "replay_error")),
        "native_measurement_failures": native["measurement_failures"],
        "packet_phase_intervals_nested_not_additive": packet_phases,
        "work_host_calls_all_invoking_threads": buckets["work"],
        "outer_cpu_wait": [phase for phase in native["phases"]
                           if phase["phase"] == "cpu_wait"],
        "kernel_cpu_intervals_qualified": native["kernel_cpu_observation"][
            "all_observed_intervals_qualified"],
        "cpu_scope": native["clock_scope"],
    }


def phase_summary(phase):
    observations = phase["observations"]
    records = observations["records"]
    require(observations["cpu_intervals_are_nested_not_additive"] is True and
            observations["submit_phase_cpu_excludes_scoped_workers"] is True and
            observations["observation_has_consensus_authority"] is False,
            "RECEIVER_CPU_SCOPE")
    require(observations["records_not_retained"] == 0 and
            observations["measurement_failures"] == 0 and
            observations["counter_overflow"] is False and
            observations["accepted_connections_seen"] == len(records),
            "INCOMPLETE_RECEIVER_CAPTURE")
    mutation = [row for row in records if row["operation"] == 1 and row["dispatch_started"]]
    groups = collections.defaultdict(list)
    for row in mutation:
        cache = row.get("work_rejection", {}).get("cache")
        if cache is None:
            group = "without_completed_cache_observation"
        elif cache["cached_rejection_returned"] is True:
            require(cache["exact_fact_found"] is True and
                    cache["native_verifier_started"] is False and
                    cache["full_replay_started"] is False and
                    row["dispatch_accepted"] is False, "CACHED_REFUSAL_CONTRADICTION")
            group = "exact_cached_refusal"
        else:
            require(cache["native_verifier_started"] is True, "UNKNOWN_WORK_ROUTE")
            group = "native_verifier_started"
        groups[group].append(row)
    group_summary = {}
    for name, rows in sorted(groups.items()):
        works = [row for row in rows if row["full_work_started"]]
        phase_cpu = collections.Counter()
        for row in rows:
            for span in row["submit_phases"]:
                if span["parent_phase"] is None and span["started"]:
                    require(type(span["thread_cpu_ns"]) is int, "UNKNOWN_PHASE_CPU")
                    phase_cpu[span["phase"]] += span["thread_cpu_ns"]
        group_summary[name] = {
            "requests": len(rows),
            "unique_request_body_digests": len({digest_text(row["body_digest"]) for row in rows}),
            "accepted_dispatches": sum(row["dispatch_accepted"] is True for row in rows),
            "dispatch_thread_cpu_ns": known_total(rows, "dispatch_thread_cpu_ns"),
            "full_work_started": len(works),
            "nested_full_work_thread_cpu_ns": known_total(works, "full_work_thread_cpu_ns"),
            "top_level_named_phase_thread_cpu_ns_do_not_add_to_dispatch": dict(sorted(phase_cpu.items())),
        }
    cache_counts = collections.Counter()
    for row in mutation:
        cache = row.get("work_rejection", {}).get("cache")
        if cache is not None:
            for key, value in cache.items():
                if type(value) is bool:
                    cache_counts[key] += value
            cache_counts["publication:" + cache["publication"]] += 1
    metrics = phase["service"]["metrics"]
    require(sum(group["requests"] for group in group_summary.values()) ==
            metrics["mutation_cpu_reservations"], "MUTATION_COUNT_RECONCILIATION")
    require(sum(group["dispatch_thread_cpu_ns"] for group in group_summary.values()) ==
            metrics["mutation_cpu_charged_ns"], "MUTATION_CPU_RECONCILIATION")
    require(sum(group["nested_full_work_thread_cpu_ns"] for group in group_summary.values()) ==
            metrics["mutation_full_work_cpu_ns"], "WORK_CPU_RECONCILIATION")
    replay = [replay_summary(row) for row in phase["independent_history_page_replay"]]
    failures = [row for row in replay if row["replay_accepted"] is False]
    return {
        **selected(phase, ("mode", "workers", "requested_window_ns", "business_started_ns",
                           "client_confirmed_transactions", "client_confirmation_latency_ns",
                           "finite_business_target_met", "invariant_target_met",
                           "no_attack_accepted", "receiver_matches_valid_honest_prefix",
                           "full_native_state_equal", "verification_errors")),
        "honest_submit_successes": sum(row["status"] == "ok" for row in phase["honest_submissions"]),
        "last_honest_submit_ended_ns": max(row["ended_ns"] for row in phase["honest_submissions"]),
        "history_network_calls": len(phase["honest_history"]),
        "history_network_successes": sum(row["status"] == "ok" for row in phase["honest_history"]),
        "replay_pages": replay,
        "first_refused_replay_page_index": failures[0]["history_call_index"] if failures else None,
        "receiver_cache_flags": dict(sorted(cache_counts.items())),
        "mutation_groups": group_summary,
        "receiver_totals": selected(metrics, (
            "accepted_connections", "issued_challenges", "body_bytes_received",
            "work_started", "work_finished", "work_failed", "mutation_cpu_reservations",
            "mutation_cpu_charged_ns", "mutation_full_work_cpu_ns",
            "queue_backpressure_events", "enqueued_after_backpressure")),
        "attacker_joined_threads_cpu_ns_not_additive_to_call_cpu": phase["attacker_workers_cpu_ns"],
        "independent_replay_and_confirmation_cpu_ns": phase["independent_replay_and_confirmation_cpu_ns"],
    }


def reduce_artifact(path):
    data = Path(path).read_bytes()
    require(hashlib.sha256(data).hexdigest() == ARTIFACT_SHA256, "PINNED_ARTIFACT_SHA256")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)), "DUPLICATE_ZIP_ENTRY")
        report_bytes = archive.read(REPORT)
        report = json.loads(report_bytes)
        manifest = json.loads(archive.read("from-zero-native/manifest.json"))
        child = json.loads(archive.read("from-zero-native-host/child-result.json"))
        controller = json.loads(archive.read("from-zero-native-host/controller-result.json"))
    for name in ("source_before", "source_after"):
        require(manifest[name]["commit"] == SOURCE and manifest[name]["tree"] == TREE,
                "ORIGINAL_SOURCE_IDENTITY")
        require(manifest[name]["tracked_source_identity"]["tracked_worktree_verified"] is True,
                "TRACKED_WORKTREE_NOT_VERIFIED")
    require(manifest["failures"] == ["CONFIRMATION_TARGET"] and
            manifest["passed"] is False and manifest["all_named_tests_passed"] is True,
            "ORIGINAL_FAILURE_CHANGED")
    require(child["host_errors"] == [] and child["native_child_exit"] == 1 and
            controller["final_host_errors"] == [] and controller["systemd_run_exit"] == 1,
            "ORIGINAL_HOST_OUTCOME_CHANGED")
    require(report["finite_target_met"] is False and report["production_activation"] is False,
            "ORIGINAL_QUALIFICATION_CHANGED")
    return {
        "schema": "trnm-pinned-original-pressure-diagnostic-v1",
        "artifact_id": 15454121615,
        "artifact_sha256": ARTIFACT_SHA256,
        "report_sha256": hashlib.sha256(report_bytes).hexdigest(),
        "source_commit": SOURCE,
        "source_tree": TREE,
        "job_id": 142400472018,
        "run_id": 46576584061,
        "artifact_reconciliation_complete": True,
        "new_native_execution": False,
        "original_confirmation_qualified": False,
        "production_activation": False,
        "failure": "CONFIRMATION_TARGET",
        "host_errors": child["host_errors"],
        "all_original_named_tests_passed": manifest["all_named_tests_passed"],
        "named_test_executions": [selected(run, ("name", "passed")) for run in manifest["runs"]],
        "cpu_scope": "Nested phase/Host/Work intervals are not added to containing intervals. "
                     "Host CPU sums its actual invoking threads; phase CPU excludes scoped workers. "
                     "Joined attacker thread CPU includes failed negotiations; call CPU is nested. "
                     "Counts do not establish causal savings, fairness, WAN acceptance or a speedup.",
        "phases": [phase_summary(phase) for phase in report["phases"]],
    }


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: reduce_original_pressure.py FROM_ZERO_X64_ad2732.zip")
    try:
        result = reduce_artifact(sys.argv[1])
    except (KeyError, OSError, ValueError, zipfile.BadZipFile) as error:
        print(json.dumps({"artifact_reconciliation_complete": False, "error": str(error)}),
              file=sys.stderr)
        raise SystemExit(1)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
