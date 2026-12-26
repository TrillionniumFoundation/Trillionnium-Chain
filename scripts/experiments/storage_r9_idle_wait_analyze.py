#!/usr/bin/env python3
"""Read-only arithmetic for the new, fixed Q1 L/S/P ordinary storage cohort.

No benchmark or old qualification entry point is called. A partial cohort never
receives a performance result. Source helpers are the exact retained root audit
arithmetic; their old main functions and old frozen identities are not used.
"""
import argparse
import collections
import hashlib
import itertools
import json
from pathlib import Path
import statistics
import sys

if not __debug__:
    raise RuntimeError("audit arithmetic requires Python assertions enabled")
sys.dont_write_bytecode = True
SUPPORT = Path(__file__).with_name("storage_r9_idle_wait_analysis")
HELPERS = {
    "continuation_r8_independent.py": "b2fa3d1200bb719079130c7b88756589c77a5f05e0fec67903fa25511891def9",
    "independent_r7_recompute.py": "916ae3635c210fa4fd60f04c1013fb4028489c3828609d9818b67154a807f77e",
}
for _name, _sha in HELPERS.items():
    if hashlib.sha256((SUPPORT / _name).read_bytes()).hexdigest() != _sha:
        raise RuntimeError("retained ordinary arithmetic helper identity mismatch: " + _name)
sys.path.insert(0, str(SUPPORT))
from continuation_r8_independent import (  # noqa: E402
    aggregate_latency, integer, native_receipts, scheduling,
    source_continuity, source_fingerprint,
)
from independent_r7_recompute import aggregate_phase, identity, key  # noqa: E402

PAYLOADS = (8 << 20, 32 << 20)
MODES = ("window_w64", "parallel_1_w64", "parallel_2_w64")
PRIMARY = (32 << 20, "parallel_2_w64", True)
ARMS = {"L": "legacy", "S": "bounded-sleep", "P": "socket-readiness"}
KINDS = {"L": "legacy-fixed-sleep-1ms", "S": "bounded-sleep-1ms-v1",
         "P": "socket-readiness-1ms-with-cooldown-v1"}
BLOCKS = (
    ("main_phase", "M1", ("L", "S", "P", "P", "S", "L")),
    ("main_phase", "M2", ("S", "P", "L", "L", "P", "S")),
    ("main_phase", "M3", ("P", "L", "S", "S", "L", "P")),
    ("observer_sensitivity_phase", "S1", ("L", "S", "P", "P", "S", "L")),
)
COUNTS = (
    "idle_wait_calls", "sleep_calls", "guard_sleep_calls", "poll_calls",
    "poll_ready_returns", "poll_early_ready_returns", "poll_timeout_returns",
    "poll_interrupted_returns", "poll_other_errors", "peer_deadline_due_skips",
    "ready_fd_events", "error_fd_events", "hangup_fd_events", "invalid_fd_events",
    "cpu_clock_failures",
)
CONDITIONS = tuple(itertools.product(PAYLOADS, MODES, (False, True)))


def expected_runs(binary):
    values = []
    for phase, block, arms in BLOCKS:
        for slot, arm in enumerate(arms, 1):
            argv = [binary, "--matched-io-v2", "--idle-wait-v1", ARMS[arm]]
            if phase == "main_phase":
                argv.append("--normal-batch-phase-v1")
            values.append({"id": f"{block}-{slot:02d}-{arm}", "phase": phase,
                           "block": block, "slot": slot, "arm": arm, "argv": argv})
    return values


def cases():
    return [(MODES[(shift + repeat) % 3], (arm + shift + repeat) % 2 != 0, repeat)
            for repeat in range(3) for shift in range(3) for arm in range(2)]


def expected_events():
    result = []
    for payload in PAYLOADS:
        result.append(("preregistered_limits", payload))
        result.extend(("observation", payload, mode, budget, repeat)
                      for mode, budget, repeat in cases())
        result.extend(("source_final", payload, peer) for peer in range(2))
    return result


def event_key(record):
    event = record["event"]
    if event == "observation":
        o = record["observation"]
        return (event, *key(o), o["repeat"])
    if event == "source_final":
        return (event, record["payload_bytes"], record["logical_source_peer"])
    return (event, record["payload_bytes"])


def original_policy(payload, peer):
    connections = 9 if peer == 0 else 3
    chunks, blocks = payload // (4 << 20), payload // (16 << 10)
    loads = 2 * chunks * connections
    return {
        "max_connections_per_arm": connections,
        "max_received_bytes_per_arm": connections * payload + (16 << 20),
        "max_sent_bytes_per_arm": connections * payload + (16 << 20),
        "max_messages_per_arm": connections * (2 * blocks + 32) + 512,
        "source_budget_on": {
            "max_chunk_loads": loads,
            "max_reserved_logical_read_bytes": loads * (8 << 20),
            "max_reserved_chunk_hash_bytes": loads * (32 << 20) + (1 << 20),
            "max_thread_cpu_ns": 10_000_000_000,
        },
        "never_replenished_between_connections": True,
    }


def check_wait(o, arm, phase):
    value = o["idle_wait_comparison"]
    applicable = o["mode"] != "window_w64"
    legacy = applicable and arm == "L"
    assert value["schema"] == "trnm-bep52-idle-wait-arm-observation-v1"
    assert value["arm"] == arm and value["requested_wait_kind"] == KINDS[arm]
    assert value["applicable"] is applicable
    assert value["legacy_no_progress_sleep_applicable"] is legacy
    assert value["legacy_sleep_measurement_present"] is (legacy and phase == "main")
    assert value["serialization_after_complete_transfer"] is True
    assert value["readiness_is_progress_or_received_bytes"] is False
    assert value["complete_declared_scope"] is True
    if not applicable or legacy:
        assert value["report"] is None
        return
    report = value["report"]
    assert report["schema"] == "trnm-bep52-idle-wait-observation-v1"
    assert report["wait_kind"] == KINDS[arm]
    assert report["complete"] is True
    assert report["legacy_no_progress_sleep_applicable"] is False
    assert report["measurement_cost_subtracted"] is False
    assert report["maximum_requested_wait_ns"] == 1_000_000
    assert set(report["counts"]) == set(COUNTS)
    c = {name: integer(report["counts"][name], name) for name in COUNTS}
    wall = integer(report["wall_ns"], "idle helper wall")
    cpu = integer(report["thread_cpu_ns"], "idle helper thread CPU")
    fds = integer(report["maximum_fds"], "maximum idle descriptors")
    assert fds <= (2 if o["mode"] == "parallel_2_w64" else 1)
    assert c["cpu_clock_failures"] == 0
    assert c["idle_wait_calls"] == c["sleep_calls"] + c["poll_calls"] + c["peer_deadline_due_skips"]
    assert c["poll_calls"] == sum(c[k] for k in (
        "poll_ready_returns", "poll_timeout_returns", "poll_interrupted_returns", "poll_other_errors"))
    assert c["poll_early_ready_returns"] <= c["poll_ready_returns"]
    assert c["guard_sleep_calls"] <= c["sleep_calls"]
    assert c["guard_sleep_calls"] <= c["poll_ready_returns"] + c["poll_interrupted_returns"]
    assert c["poll_ready_returns"] <= c["ready_fd_events"] <= fds * c["poll_ready_returns"]
    assert all(c[name] <= c["ready_fd_events"] for name in
               ("error_fd_events", "hangup_fd_events", "invalid_fd_events"))
    assert c["poll_other_errors"] == 0  # Such an Err propagates out of the normal fetch.
    if arm == "S":
        assert c["poll_calls"] == c["guard_sleep_calls"] == 0
    else:
        assert c["sleep_calls"] == c["guard_sleep_calls"]
    if c["idle_wait_calls"]:
        assert fds >= 1
    else:
        assert fds == wall == cpu == 0
    # These scopes are sequential subsets of the same client-thread fetch.
    assert wall <= integer(o["client_fetch_wall_ns"], "client fetch wall")
    assert cpu <= integer(o["client_fetch_thread_cpu_ns"], "client fetch CPU")
    if phase == "main":
        old = o["normal_batch_phase"]["client"]["phases"]["consumer_no_progress_sleep"]
        assert integer(old["calls"], "old sleep calls on new path") == 0


def check_registration(r, run, frozen):
    payload = r["payload_bytes"]
    assert r["qualification"] == "HOLD_NO_GO" and r["production_activation"] is False
    assert r["repetitions_per_arm_mode"] == 3
    assert tuple(r["modes"]) == MODES and r["source_work_arms"] == ["off", "on"]
    assert r["original_deadline_after_experiment_start_ns"] == 500_000_000_000
    assert r["request_timeout_ns"] == 5_000_000_000
    assert r["complete_fixture_and_tensor_validated"] is True
    policies = [original_policy(payload, p) for p in range(2)]
    assert r["per_peer_limits"] == policies
    aggregate = {"logical_sources": 2}
    for field in ("connections", "received_bytes", "sent_bytes", "messages"):
        aggregate["max_" + field] = sum(p["max_" + field + "_per_arm"] for p in policies)
    aggregate["source_budget_on"] = {
        field: sum(p["source_budget_on"][field] for p in policies)
        for field in policies[0]["source_budget_on"]}
    assert r["aggregate_limits_per_arm"] == aggregate
    assert r["service_schedule"]["schedule"] == "per_peer_burst"
    assert r["service_schedule"]["maximum_steps_per_peer_round"] == 1
    assert r["service_quantum"]["maximum_steps_per_peer_round"] == 1
    source_fingerprint(r, frozen)
    wait = r["idle_wait_comparison"]
    arm = run["arm"]
    assert wait["schema"] == "trnm-bep52-idle-wait-selection-v1"
    assert wait["arm"] == arm and wait["wait_kind"] == KINDS[arm]
    assert wait["fixed_schedule"] == "per_peer_burst" and wait["maximum_steps_per_peer_round"] == 1
    assert wait["source_owners_limits_and_original_readback_unchanged"] is True
    assert wait["default_or_core_source_changed"] is False
    assert wait["new_helper_measurement_enabled"] is (arm != "L")
    assert wait["legacy_sleep_measurement_enabled"] is (arm == "L" and run["phase"] == "main_phase")
    files = {f["path"]: f["sha256"] for f in frozen["source_files"]}
    prefix = "trillionnium/crates/trnm-data-availability/"
    assert wait["source_sha256"] == {
        "observer_waiting": files[prefix + "examples/parallel_throughput_observer/waiting.rs"],
        "core_idle_wait": files[prefix + "src/cell/bep52_storage/peer/parallel/idle_wait.rs"],
    }
    if run["phase"] == "main_phase":
        paths = {
            "macros": "src/lib.rs", "collector": "src/normal_phase_observer.rs",
            "shared_parts": "src/normal_phase_observer/publication_subphases.rs",
            "batch_bank": "src/normal_phase_observer/batch_publication.rs",
            "store": "src/cell/store.rs", "parallel": "src/cell/bep52_storage/peer/parallel.rs",
            "phase": "examples/parallel_throughput_observer/phase.rs",
        }
        assert r["normal_batch_phase"]["source_sha256"] == {
            name: files[prefix + path] for name, path in paths.items()}
    else:
        assert "normal_batch_phase" not in r
    return {k: r[k] for k in ("payload_sha256", "manifest_id", "mapping_id",
                              "release_plan_commitment", "tensor_contract")}


def check_records(records, run, frozen):
    phase = "main" if run["phase"] == "main_phase" else "sensitivity"
    schema = ("trnm-bep52-idle-wait-batch-phase-throughput-owned-v1" if phase == "main"
              else "trnm-bep52-idle-wait-throughput-owned-v1")
    assert len(records) == 42 and all(r["schema"] == schema for r in records)
    assert [event_key(r) for r in records] == expected_events()
    registration, fingerprints, rows = {}, {}, []
    elapsed, remaining = {}, {}
    for r in records:
        if r["event"] == "preregistered_limits":
            payload = r["payload_bytes"]
            fingerprints[payload] = check_registration(r, run, frozen)
            registration[payload] = r
            continue
        if r["event"] != "observation":
            continue
        o = r["observation"]
        payload = o["payload_bytes"]
        assert r["production_activation"] is False and r["qualification"] == "HOLD_NO_GO"
        assert r["payload_sha256"] == registration[payload]["payload_sha256"]
        assert r["manifest_id"] == registration[payload]["manifest_id"]
        assert r["proxy_one_way_delay_ns"] == 10_000_000
        assert r["proxy_queue_segments"] == 64 and r["proxy_segment_bytes"] == 16 << 10
        scheduling(o, "per_peer_burst", 1, phase)
        check_wait(o, run["arm"], phase)
        peers = 2 if o["mode"] == "parallel_2_w64" else 1
        assert 1 <= integer(o["active_peers"], "active peers") <= peers
        assert integer(o["original_payload_staging_bound_or_observed_peak"], "staging") <= peers * (4 << 20)
        if o["mode"] != "window_w64":
            assert o["ready_batch_publication"]["published_chunks"] == payload // (4 << 20)
        n = o["client_network"]
        assert integer(n["connections"], "client connections") == peers
        assert n["refused_connections"] == 0
        for field in ("received_bytes", "sent_bytes"):
            assert integer(n[field], field) <= 64 << 20
        for field in ("received_messages", "sent_messages"):
            assert integer(n[field], field) <= 10_000
        e = integer(o["experiment_elapsed_before_ns"], "shared deadline elapsed")
        d = integer(o["original_deadline_remaining_before_ns"], "shared deadline remaining")
        assert 0 <= e < 500_000_000_000 and 0 < d <= 500_000_000_000
        assert e >= elapsed.get(payload, 0) and d <= remaining.get(payload, 500_000_000_000)
        elapsed[payload], remaining[payload] = e, d
        assert integer(o["complete_transfer_process_cpu_ns"], "process CPU") > 0
        rows.append(o)
    owners = source_continuity(records)
    assert owners["source_receipts"] == 48
    return rows, owners, fingerprints


def load_json(path):
    return json.loads(path.read_text())


def check_analysis_files(preregistration):
    files = preregistration["source_identity"]["analysis_files"]
    expected = {
        "scripts/experiments/storage_r9_idle_wait_analyze.py": Path(__file__),
        **{"scripts/experiments/storage_r9_idle_wait_analysis/" + name: SUPPORT / name
           for name in (*HELPERS, "test_r9_idle_wait_analyze.py")},
    }
    assert {row["path"] for row in files} == set(expected) and len(files) == len(expected)
    for row in files:
        actual = identity(expected[row["path"]])
        assert row["sha256"] == actual["sha256"] and row["bytes"] == actual["bytes"]


def check_plan(p):
    assert p["schema"] == "trnm-storage-r9-idle-wait-preregistration-v1"
    assert p["status"] == "FROZEN_BEFORE_FIRST_PERFORMANCE_INVOCATION"
    frozen = p["source_identity"]
    assert frozen["checkout_head"] == p["source_base"]["observer_source_commit"]
    assert frozen["binary"]["sha256"] == p["source_base"]["feature_binary_sha256"]
    assert p["source_base"]["commit"] == "e4f30e9dbdc6ad92d60bafd1371258fe95565d72"
    assert p["runs"] == expected_runs(frozen["binary"]["path"])
    assert {a: v["wait_flag"] for a, v in p["arms"].items()} == ARMS
    assert all(v["schedule"] == "burst" and v["quantum"] == 1 for v in p["arms"].values())
    assert p["full_matrix"]["payload_bytes"] == list(PAYLOADS)
    assert p["full_matrix"]["modes"] == list(MODES)
    assert p["full_matrix"]["source_budget_on"] == [False, True]
    assert p["full_matrix"]["repetitions_per_condition_per_invocation"] == 3
    assert p["execution"]["per_invocation_timeout_seconds"] == 240
    assert p["cohort_totals"]["expected_observations"] == 864
    check_analysis_files(p)


def summarize(invocations, phase):
    runs = [r for r in invocations.values() if r["run"]["phase"] == phase]
    result = []
    for condition in CONDITIONS:
        selected = {r["run"]["id"]: [o for o in r["rows"] if key(o) == condition] for r in runs}
        per_run = {}
        for label, rows in selected.items():
            assert len(rows) == 3
            payload = sum(o["payload_bytes"] for o in rows)
            wall = sum(o["complete_transfer_wall_ns"] for o in rows)
            cpu = sum(o["complete_transfer_process_cpu_ns"] for o in rows)
            per_run[label] = {"shared_owner_repeats": 3,
                              "verified_bytes": payload, "wall_ns": wall, "process_cpu_ns": cpu,
                              "goodput_mib_s": payload * 1e9 / ((1 << 20) * wall),
                              "cpu_ns_per_byte": cpu / payload}
            if condition[1] != "window_w64":
                for field in ("ready_to_store_start", "ready_to_store_return"):
                    per_run[label][field] = aggregate_latency(rows, field)
                arm = next(r["run"]["arm"] for r in runs if r["run"]["id"] == label)
                if arm != "L":
                    reports = [o["idle_wait_comparison"]["report"] for o in rows]
                    per_run[label]["whole_helper"] = {
                        "wall_ns": sum(r["wall_ns"] for r in reports),
                        "thread_cpu_ns": sum(r["thread_cpu_ns"] for r in reports),
                        "counts": {k: sum(r["counts"][k] for r in reports) for k in COUNTS},
                        "exclusive_poll_or_guard_duration_measured": False,
                    }
                elif phase == "main_phase":
                    old = [o["normal_batch_phase"]["client"]["phases"]["consumer_no_progress_sleep"] for o in rows]
                    per_run[label]["legacy_sleep_span"] = {
                        "wall_ns": sum(r["wall_ns"] for r in old),
                        "calls": sum(r["calls"] for r in old),
                        "different_scope_from_new_helper": True,
                    }
        blocks = []
        for block_phase, block, order in BLOCKS:
            if block_phase != phase:
                continue
            groups = {arm: [f"{block}-{slot:02d}-{arm}" for slot, a in enumerate(order, 1) if a == arm]
                      for arm in ARMS}
            means = {a: {m: statistics.geometric_mean(per_run[label][m] for label in labels)
                         for m in ("goodput_mib_s", "cpu_ns_per_byte")}
                     for a, labels in groups.items()}
            ratios = {f"{a}/{b}": {m: means[a][m] / means[b][m]
                                   for m in ("goodput_mib_s", "cpu_ns_per_byte")}
                      for a, b in (("P", "L"), ("P", "S"), ("S", "L"))}
            blocks.append({"id": block, "groups": groups, "means": means, "ratios": ratios})
        combined = {ratio: {m: statistics.geometric_mean(b["ratios"][ratio][m] for b in blocks)
                            for m in ("goodput_mib_s", "cpu_ns_per_byte")}
                    for ratio in ("P/L", "P/S", "S/L")}
        tails = {}
        if condition[1] != "window_w64":
            for field in ("ready_to_store_start", "ready_to_store_return"):
                maxima = {a: max(per_run[r["run"]["id"]][field]["maximum_ns"]
                                 for r in runs if r["run"]["arm"] == a) for a in ARMS}
                tails[field] = {"maximum_ns_by_arm": maxima,
                                "limit_ns": 1.25 * max(maxima["L"], maxima["S"]) + 1_000_000,
                                "passed": 4 * maxima["P"] <= 5 * max(maxima["L"], maxima["S"]) + 4_000_000}
        result.append({"condition": list(condition), "primary": condition == PRIMARY,
                       "invocations": per_run, "blocks": blocks, "combined_ratios": combined,
                       "tail_limits": tails})
    return result


def numeric_gates(main, sensitivity, p):
    result = {}
    primary = next(r for r in main if r["primary"])
    sensitive = next(r for r in sensitivity if r["primary"])
    g = p["candidate_advance_gates"]
    for ratio, minimum in (("P/L", 1.10), ("P/S", 1.05)):
        suffix = ratio.replace("/", "_over_")
        assert g[f"primary_goodput_{suffix}_at_least"] == minimum
        assert g[f"primary_cpu_per_verified_byte_{suffix}_at_most"] == 1.15
        data = primary["combined_ratios"][ratio]
        result[f"primary-goodput-{ratio}"] = {"observed": data["goodput_mib_s"], "minimum": minimum,
                                               "passed": data["goodput_mib_s"] >= minimum}
        result[f"primary-cpu-{ratio}"] = {"observed": data["cpu_ns_per_byte"], "maximum": 1.15,
                                           "passed": data["cpu_ns_per_byte"] <= 1.15}
        value = sensitive["combined_ratios"][ratio]["goodput_mib_s"]
        result[f"sensitivity-direction-{ratio}"] = {"observed": value, "above_one_required": True,
                                                    "passed": value > 1}
    for row in main:
        if row["condition"][1] == "window_w64":
            continue
        label = json.dumps(row["condition"], separators=(",", ":"))
        for ratio in ("P/L", "P/S"):
            suffix = ratio.replace("/", "_over_")
            assert g[f"each_of_8_parallel_conditions_{suffix}_at_least"] == 0.95
            value = row["combined_ratios"][ratio]["goodput_mib_s"]
            result[f"parallel-{label}-{ratio}"] = {"observed": value, "minimum": 0.95,
                                                   "passed": value >= 0.95}
        for field, value in row["tail_limits"].items():
            result[f"{field}-{label}"] = value
    return result


def analyze(root, preregistration_path, expected_sha):
    p = load_json(preregistration_path)
    pid = identity(preregistration_path)
    assert pid["sha256"] == expected_sha
    check_plan(p)
    slots, invocations, failures, native, owners = [], {}, [], {}, {}
    fixture_fingerprints = collections.defaultdict(set)
    for run in p["runs"]:
        label = run["id"]
        directory = root / "evidence/native-r9-idle-wait-v1" / label
        slot = {"id": label, "artifact_directory_exists": directory.is_dir(), "complete": False}
        try:
            stdout = directory / "native.stdout.jsonl"
            raw = stdout.read_text().splitlines()
            slot["observed_stdout_lines"] = len(raw)
            records = [json.loads(line) for line in raw]
            slot["observed_jsonl_records"] = len(records)
            native[label] = native_receipts(stdout, label, p, pid)
            started = load_json(directory / "native-started.json")
            waited = load_json(directory / "native-wait4-resources.json")
            assert started["id"] == label and started["pid"] == waited["pid"]
            assert started["start_unix_ns"] == waited["start_unix_ns"]
            rows, owners[label], fingerprints = check_records(records, run, p["source_identity"])
            for payload, value in fingerprints.items():
                fixture_fingerprints[payload].add(json.dumps(value, sort_keys=True))
            invocations[label] = {"run": run, "rows": rows}
            slot["complete"] = True
        except (OSError, ValueError, KeyError, TypeError, AssertionError, StopIteration) as error:
            slot["error"] = type(error).__name__ + ": " + str(error)
            slot["native_started_receipt_observed"] = (directory / "native-started.json").is_file()
            slot["native_wait4_receipt_observed"] = (directory / "native-wait4-resources.json").is_file()
            failures.append({"slot": label, "error": slot["error"]})
        slots.append(slot)
    # The caller saves the actual authoritative runtime result separately. It
    # cannot be fabricated by the native runner from its own child exits.
    runtime = None
    try:
        runtime = load_json(root / "evidence/outer-runtime-terminal.json")
        launch = load_json(root / "evidence/outer-runtime-launch.json")
        assert runtime["host"] == p["execution"]["host"]
        status = runtime["status"]
        assert status["job_id"] == runtime["job_id"] == launch["job"]["id"]
        assert launch["job"]["host"] == runtime["host"]
        assert launch["job"]["executable"] == "/usr/bin/python3"
        assert launch["job"]["args"] == [
            str(root / "repo/scripts/experiments/storage_r9_idle_wait_native_runner.py"),
            "run-all", str(root)]
        assert launch["job"]["unit"] == "hepta-runtime-job-" + runtime["job_id"]
        assert status["state"] == "succeeded" and status["exit_code"] == 0
        assert status["cancelled"] is status["timed_out"] is False
        assert status["output_complete"] is status["output_durable"] is True
        for run in p["runs"]:
            if run["id"] not in invocations:
                continue
            directory = root / "evidence/native-r9-idle-wait-v1" / run["id"]
            for filename in ("environment-before.json", "environment-after.json"):
                environment = load_json(directory / filename)
                unit = Path(environment["cgroup"]["path"]).name
                assert unit == launch["job"]["unit"] + ".service"
    except (OSError, ValueError, KeyError, TypeError, AssertionError) as error:
        failures.append({"slot": "outer-runtime", "error": type(error).__name__ + ": " + str(error)})
    result = {"schema": "r9-idle-wait-independent-analysis-v1", "preregistration": pid,
              "scope": "new fixed-Q1 L/S/P cohort; separate processes and owners, no assumed shared-host statistical independence",
              "expected_slots": 24, "expected_observations": 864,
              "complete_slots": sum(s["complete"] for s in slots), "slots": slots,
              "failures": failures, "outer_runtime_receipt": runtime,
              "native_receipt_checks": native, "source_owner_checks": owners,
              "default_changed": False, "old_R8_observations_used": False,
              "qualified_for_default_or_production": False,
              "all_advance_gates_passed": False, "numerical_analysis": None}
    if failures:
        return result
    try:
        intervals = [native[r["id"]] for r in p["runs"]]
        assert all(a["end_unix_ns"] <= b["start_unix_ns"] for a, b in zip(intervals, intervals[1:]))
        assert set(fixture_fingerprints) == set(PAYLOADS)
        assert all(len(values) == 1 for values in fixture_fingerprints.values())
        main, sensitivity = summarize(invocations, "main_phase"), summarize(invocations, "observer_sensitivity_phase")
        gates = numeric_gates(main, sensitivity, p)
        result["numerical_analysis"] = {"main": main, "sensitivity": sensitivity, "gates": gates,
            "primary_publication_phases": {label: aggregate_phase([o for o in value["rows"] if key(o) == PRIMARY])
                for label, value in invocations.items() if value["run"]["phase"] == "main_phase"}}
        result["all_advance_gates_passed"] = all(gate["passed"] for gate in gates.values())
    except (ValueError, KeyError, TypeError, AssertionError, ZeroDivisionError) as error:
        result["failures"].append({"slot": "cross-slot-or-arithmetic", "error": type(error).__name__ + ": " + str(error)})
        result["numerical_analysis"] = None
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--preregistration", type=Path, required=True)
    parser.add_argument("--preregistration-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = analyze(args.root, args.preregistration, args.preregistration_sha256)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"output": str(args.output), "complete_slots": result["complete_slots"],
                      "failures": len(result["failures"]),
                      "all_advance_gates_passed": result["all_advance_gates_passed"],
                      "default_changed": False}), flush=True)


if __name__ == "__main__":
    main()
