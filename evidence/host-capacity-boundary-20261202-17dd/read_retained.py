#!/usr/bin/env python3
"""Read one exact retained CI ZIP; never execute a service or change a gate."""

import argparse
import hashlib
import json
from pathlib import Path
import zipfile


ARTIFACT_SHA256 = "29cd4e31039292255993ffd589b910b2bc07eb753fbeb10d1b0e1eb75a1d5af1"
REPORT_SHA256 = "c4ae81920bd6d5daae8880c3da6772a85406a664e63b8c9e86ff7bcbc9349389"
SOURCE = "477aa1c7964903dfd47d4effb2270b64f6f57884"
TREE = "6c0201f1de7ee297ae078212fa526ed8674ba834"
REPORT = "from-zero-native/confirmation/report.json"
MANIFEST = "from-zero-native/manifest.json"
HOST = "from-zero-native-host/inside-before.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def natural(value):
    require(type(value) is int and value >= 0, "unknown/invalid integer")
    return value


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def bounded_member(archive, name):
    info = archive.getinfo(name)
    require(info.file_size <= 32 * 1024 * 1024, "oversized original member")
    return archive.read(name)


def complete_calls(calls, deadline):
    return [row for row in calls
            if type(row.get("started_ns")) is int
            and type(row.get("ended_ns")) is int
            and 0 <= row["started_ns"] <= row["ended_ns"] <= deadline]


def call_cost(calls):
    return {
        "count": len(calls),
        "calling_thread_cpu_ns": sum(natural(row["client_thread_cpu_ns"]) for row in calls),
        "selected_rows_sha256": digest(encoded(calls)),
    }


def page_cost(page, deadline, cpu_sample_closed_by_ns):
    observation = page["native_import_observation"]
    packets = observation["packets"]
    require(len(packets) == 1, "this retained page must contain one packet")
    work = next(row for row in packets[0]["phases"] if row["phase"] == "work")
    host = next(row["calls"] for row in observation["host_checkpoint_attribution"]["buckets"]
                if row["owner_phase"] == "work")
    kernel = next(row for row in observation["kernel_cpu_observation"]["records"]
                  if row["phase"] == "work")
    selected = {name: page[name] for name in (
        "replay_started_ns", "replay_ended_ns", "replay_wall_ns", "replay_thread_cpu_ns",
        "replay_accepted", "replay_error", "history_call_index")}
    selected.update({
        # The source saves replay_ended_ns before finishing the CPU sample.
        # A later same-thread call start is the retained upper witness instead.
        "cpu_sample_closed_by_later_call_ns": cpu_sample_closed_by_ns,
        "entire_page_inside_original_window": cpu_sample_closed_by_ns is not None
        and page["replay_started_ns"] <= cpu_sample_closed_by_ns <= deadline,
        "nested_work": {name: work[name] for name in ("thread_cpu_ns", "wall_ns", "accepted")},
        "nested_host_work_checks": {name: host[name] for name in (
            "calls_started", "calls_completed", "cpu_clock_unknown_calls", "thread_cpu_ns")},
        "whole_parent_work_delta_not_owner_cost": kernel["whole_parent_delta"],
        "page_native_attribution": observation["native_attribution"]["page"],
        "intervals_are_nested_not_additive": True,
    })
    return selected


def read(path):
    raw = path.read_bytes()
    require(digest(raw) == ARTIFACT_SHA256, "original artifact SHA256 mismatch")
    with zipfile.ZipFile(path) as archive:
        report_raw = bounded_member(archive, REPORT)
        manifest_raw = bounded_member(archive, MANIFEST)
        host_raw = bounded_member(archive, HOST)
    require(digest(report_raw) == REPORT_SHA256, "original report SHA256 mismatch")
    report, manifest, host = (json.loads(data) for data in (report_raw, manifest_raw, host_raw))
    require(manifest["source_before"]["commit"] == SOURCE, "source mismatch")
    require(manifest["source_before"]["tree"] == TREE, "tree mismatch")
    require(manifest["source_after"]["commit"] == SOURCE, "source changed during run")
    require(manifest["source_after"]["tree"] == TREE, "tree changed during run")
    baseline, pressure = report["phases"]
    require(baseline["mode"] == "attack-free-baseline", "baseline identity")
    require(pressure["mode"] == "from-zero-pressure" and pressure["workers"] == 16,
            "original pressure identity")
    deadline = natural(pressure["requested_window_ns"])
    require(deadline == 4_000_000_000, "original deadline changed")
    offset = natural(pressure["business_receive_clock"]["traffic_epoch_in_observer_ns"])
    observer_end = offset + deadline
    records = pressure["observations"]["records"]
    closed = [row for row in records
              if type(row["lifecycle"]["accepted_ns"]) is int
              and type(row["lifecycle"]["connection_closed_ns"]) is int
              and offset <= row["lifecycle"]["accepted_ns"]
              <= row["lifecycle"]["connection_closed_ns"] <= observer_end]
    dispatch = [row for row in closed if row["dispatch_started"]]
    # Connection closure alone does not bound a concurrently cancelling worker.
    # Verify both actual worker return and task closure before using its CPU.
    for row in dispatch:
        life, cancellation = row["lifecycle"], row["cancellation"]
        require(offset <= natural(cancellation["worker_entered_ns"])
                <= natural(cancellation["worker_returned_ns"]) <= observer_end,
                "worker interval escapes the original window")
        require(offset <= natural(life["task_closed_ns"]) <= observer_end,
                "task closure escapes the original window")
        natural(row["dispatch_thread_cpu_ns"])
    require(all(not row["observation_failed"] and not row["reactor_io"]["observation_failed"]
                for row in closed), "receiver observation failed")
    frames = [frame for row in closed for frame in row["reactor_io"]["frames"]]
    require(all(frame["thread_cpu_unknown_calls"] == 0 for frame in frames),
            "unknown reactor sample cannot become zero")
    require(all(row["dispatch_thread_cpu_ns"] is None for row in closed
                if not row["dispatch_started"]), "unexpected non-dispatch sample")
    attackers = complete_calls([row for worker in pressure["attacks"] for row in worker["calls"]], deadline)
    heads = complete_calls(pressure["honest_heads"], deadline)
    submits = complete_calls(pressure["honest_submissions"], deadline)
    history = complete_calls(pressure["honest_history"], deadline)
    pieces = {
        "attacker_client_calls": call_cost(attackers),
        "receiver_dispatch": {
            "closed_connection_count": len(closed), "started_dispatch_count": len(dispatch),
            "calling_thread_cpu_ns": sum(natural(row["dispatch_thread_cpu_ns"]) for row in dispatch),
            "selected_rows_sha256": digest(encoded(closed)),
        },
        "receiver_reactor_frame_io": {
            "closed_connection_count": len(closed),
            "calling_thread_cpu_ns": sum(natural(frame["thread_cpu_ns_known_sum"]) for frame in frames),
            "unknown_cpu_calls": 0,
        },
        "head_client_calls": call_cost(heads),
        "business_submit_client_calls": call_cost(submits),
    }
    retained_subset = sum(row["calling_thread_cpu_ns"] for row in pieces.values())
    pages = []
    for page in pressure["independent_history_page_replay"]:
        next_call = page["history_call_index"] + 1
        closed_by = (pressure["honest_history"][next_call]["started_ns"]
                     if next_call < len(pressure["honest_history"]) else None)
        pages.append(page_cost(page, deadline, closed_by))
    full_window_pages = sum(natural(page["replay_thread_cpu_ns"]) for page in pages
                            if page["entire_page_inside_original_window"])
    history_cost = call_cost(history)
    replay_baseline = natural(baseline["independent_replay_and_confirmation_cpu_ns"])
    quota, period = (int(value) for value in host["limits"]["cpu.max"].split())
    require((quota, period) == (25_000, 100_000), "original parent quota changed")
    require(host["limits"]["cpu.max.burst"] == "0", "original burst changed")
    require(host["read_errors"] == {}, "original Host read errors")
    return {
        "schema": "trnm-host-capacity-retained-evidence-v1",
        "authority": "DENY_ALL", "native_execution_started": False,
        "service_qualification": False, "four_second_target": "OPEN",
        "reader_sha256": digest(Path(__file__).read_bytes()),
        "artifact": {"run_id": 46812428103, "job_id": 143225726513, "artifact_id": 15577467726,
                     "bytes": len(raw), "sha256": ARTIFACT_SHA256, "source": SOURCE, "tree": TREE,
                     "members": {REPORT: REPORT_SHA256, MANIFEST: digest(manifest_raw), HOST: digest(host_raw)}},
        "original_parent": {"limits": host["limits"], "parent": host["parent"],
                            "thread_cgroup": host["thread_cgroup"], "observed_utc": host["observed_utc"]},
        "original_target": {
            "requested_window_ns": deadline, "pressure_workers": pressure["workers"],
            "baseline_confirmed": baseline["client_confirmed_transactions"],
            "baseline_confirmation_latency_ns": baseline["client_confirmation_latency_ns"],
            "pressure_confirmed": pressure["client_confirmed_transactions"],
            "pressure_target_met": pressure["finite_business_target_met"],
            "pressure_business_started_ns": pressure["business_started_ns"],
        },
        "selection": {"observer_offset_ns": offset, "observer_window_end_ns": observer_end,
                      "closed_connection_count": len(closed), "all_connection_count": len(records),
                      "dispatch_worker_return_and_task_closure_checked": True,
                      "non_dispatched_connections_with_no_dispatch_sample": len(closed) - len(dispatch),
                      "selected_receiver_unknown_cpu_samples": 0,
                      "observed_subset_is_not_a_complete_physical_cpu_total": True},
        "pressure_window_disjoint_pieces": pieces,
        "pressure_window_retained_subset_cpu_ns": retained_subset,
        "pressure_window_history_client_calls": history_cost,
        "pressure_window_complete_page_cpu_ns": full_window_pages,
        "pressure_window_expanded_known_subset_cpu_ns": retained_subset + full_window_pages + history_cost["calling_thread_cpu_ns"],
        "baseline_independent_replay_and_confirmation_cpu_ns": replay_baseline,
        "baseline_seven_page_cpu_ns": sum(natural(page["replay_thread_cpu_ns"])
                                            for page in baseline["independent_history_page_replay"]),
        "conditional_baseline_replacement_cpu_ns": retained_subset + replay_baseline,
        "conditional_replacement_is_not_a_lower_bound_on_other_schedules_or_implementations": True,
        "pressure_joined_actor_totals_not_window_bounds": {
            name: pressure[name] for name in ("attacker_workers_cpu_ns", "reader_cpu_ns",
                                              "independent_replay_and_confirmation_cpu_ns")},
        "pressure_pages": pages,
        "receiver_logical_account": {"initial": pressure["initial_meter"], "final": pressure["final_meter"]},
        "ideal_period_model_only": {
            "nominal_cpu_ns": deadline * quota // period,
            "maximum_intersected_periods": (deadline + period * 1000 - 1) // (period * 1000) + 1,
            "ideal_arbitrary_window_upper_cpu_ns": (((deadline + period * 1000 - 1)
                                                      // (period * 1000)) + 1) * quota * 1000,
            "linux_cpu_local_carry_and_accounting_bound_verified": False,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original_zip", type=Path)
    args = parser.parse_args()
    print(json.dumps(read(args.original_zip), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
