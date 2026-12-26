"""Offline cross-check of the fixed ten runs and paced observations. No network I/O."""
import csv
import hashlib
import json
import math
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CASE = "store::authenticated_replay_tests::authenticated_replay_signed_socket_whole_request_history_cost_observation"
SCHEMA = "pon-authenticated-replay-native-cost-observation-v1"
ORIGINAL_TEST = "a91e6c568a24d842ea755d9415519349961bd2b90aebe41b0636045ea42ad4b9"
ORIGINAL_LOG = "1300af44f64e00092724b2523354596d8a9ce7b63f9e43b8669cee6f890df8e9"
COMMIT = "660e56ddb933c9a30740599d86ea932d07dc6f5e"
CHECKPOINTS = (16, 64, 256)
COLUMNS = ["seq", "start_ns", "duration_ns", "before", "after", "height", "audit_rows", "status"]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def originals(rows):
    require(len(rows) == 10, "original run count")
    intervals = []
    checkpoints = {n: [] for n in CHECKPOINTS}
    for idx, row in enumerate(rows, 1):
        require(row["attempt"] == idx and row["case"] == CASE and
                row["binary_sha256"] == ORIGINAL_TEST, "original run identity")
        log = row["output"]
        require(log.count("running 1 test") == 1 and f"test {CASE} ..." in log, "exact test")
        records = [json.loads(line[line.index("{"):]) for line in log.splitlines() if SCHEMA in line]
        ns = [x["completed_requests"] for x in records]
        require(ns == list(CHECKPOINTS[:len(ns)]), "non-prefix checkpoints")
        for r in records:
            n = r["completed_requests"]
            require(r["schema"] == SCHEMA and not r["production_activation"] and
                    n == r["sample_count"] == r["retained_identity_rows"] and
                    r["retained_response_limit"] == 16 and
                    r["source_expected_recovery_checks_per_new_request"] == 2, "checkpoint contract")
            maximum = r["client_whole_request_max_ns"]
            require(0 < r["client_whole_request_p50_ns"] <= maximum and
                    0 < r["last_request_ns"] <= maximum, "invalid checkpoint timing")
            checkpoints[n].append((idx, r["client_whole_request_p50_ns"], maximum))
        attempt = {"attempt": idx, "last_checkpoint": ns[-1] if ns else 0,
                   "process_ms_rounded": round(1000 * row["seconds"])}
        if row["exit"] == 0:
            require(tuple(ns) == CHECKPOINTS and 'test result: ok. 1 passed; 0 failed; 0 ignored;' in log
                    and 'BUSY:Duplicate' not in log, "incomplete successful run")
            attempt.update(success_min=256, success_max=256, busy=0)
        else:
            require(row["exit"] == 101 and len(ns) < 3 and
                    log.count("REMOTE_RETRYABLE:BUSY:Duplicate") == 1 and
                    "authenticated_replay_tests.rs:215:13" in log and
                    "test result: FAILED. 0 passed; 1 failed; 0 ignored;" in log, "unknown stop")
            minimum = 0
            if records:
                latest = records[-1]
                # Of n samples, at least n/2 are >= sorted[n/2]. One of those is the max.
                minimum = ((ns[-1] // 2 - 1) * latest["client_whole_request_p50_ns"] +
                           latest["client_whole_request_max_ns"])
            # Includes process setup, every unreported success and teardown. A loose ceiling only.
            residual = (attempt["process_ms_rounded"] + 1) * 1_000_000 - minimum
            require(residual > 0, "impossible enclosing process time")
            attempt.update(success_min=attempt["last_checkpoint"],
                           success_max=CHECKPOINTS[len(ns)] - 1, busy=1,
                           known_success_floor_ns=minimum, residual_ceiling_ns=residual)
        intervals.append(attempt)
    passed = {r["attempt"] for r in intervals if not r["busy"]}
    cp = []
    for n in CHECKPOINTS:
        points = checkpoints[n]
        selected = [row for row in points if row[0] in passed]
        cp.append({
            "prefix": n, "eligible_runs": len(points), "fully_complete_runs": len(selected),
            "median_of_upper_medians_ns": statistics.median(p[1] for p in points),
            "complete_only_median_of_upper_medians_ns": statistics.median(p[1] for p in selected),
            "largest_call_ns_at_checkpoint": max(p[2] for p in points),
        })
    success = [sum(r[key] for r in intervals) for key in ("success_min", "success_max")]
    busy = sum(r["busy"] for r in intervals)
    issued = [n + busy for n in success]
    return {
        "runs": len(rows), "full_runs": sorted(passed), "busy_aborts": busy,
        "process_ms_rounded_sum": sum(r["process_ms_rounded"] for r in intervals),
        "aborted_process_ms_rounded_sum": sum(r["process_ms_rounded"] for r in intervals if r["busy"]),
        "conservative_log_only": {
            "planned_slots": len(rows)*256, "successful_calls_range": success,
            "issued_calls_range": issued,
            "never_issued_slots_range": [len(rows)*256 - n for n in reversed(issued)],
            "busy_fraction_pct_range": [round(100*busy/n, 6) for n in reversed(issued)],
            "all_busy_wall_ns_loose_ceiling": sum(r.get("residual_ceiling_ns", 0) for r in intervals),
            "busy_rpc_ns_directly_measured": None,
        },
        "checkpoints": cp, "intervals": intervals,
    }


def quantiles(samples):
    ordered = sorted(samples)
    return {"count": len(samples), "upper_median_ns": ordered[len(samples)//2],
            "p95_nearest_rank_ns": ordered[math.ceil(0.95*len(samples))-1],
            "p99_nearest_rank_ns": ordered[math.ceil(0.99*len(samples))-1],
            "max_ns": ordered[-1]}


def paced_run(rows, events, receipt, idx):
    require(receipt["attempt"] == idx and receipt["exit"] == 0, "paced verdict")
    require(len(rows) == 256 and len(events) == 5, "paced event or call count")
    durations, gaps = [], []
    previous = None
    for seq, row in enumerate(rows, 1):
        require(list(row) == COLUMNS and row['status'] == "ok", "unverified call")
        require([int(row[key]) for key in ('seq','before','after','height','audit_rows')] ==
                [seq, seq, seq + 1, 0, seq], "nonce or state mismatch")
        begin, duration = int(row["start_ns"]), int(row["duration_ns"])
        require(begin >= 0 and duration > 0, "invalid local call timing")
        if previous is not None:
            gap = begin - previous
            require(gap >= 160_000_000, "missing requested client gap")
            gaps.append(gap)
        previous = begin + duration
        durations.append(duration)
    directories = []
    for n, event in zip(CHECKPOINTS, events):
        samples = durations[:n]
        require(event["event"] == "checkpoint" and event["completed"] == n and
                event["upper_median_ns"] == sorted(samples)[n//2] and
                event["max_ns"] == max(samples) and event["last_ns"] == samples[-1] and
                event["directory_bytes"] > 0, "paced checkpoint mismatch")
        directories.append(event["directory_bytes"])
    joined, opened = events[-2:]
    require(joined["event"] == "joined" and
            previous <= joined["elapsed_ns"] <= receipt["process_wall_ns"], "wall-time order")
    counters = joined["metrics"]
    wanted = {"socket_connections", "authenticated_requests", "completed_requests"}
    require(wanted.union({"busy_requests","pending_busy_requests","replayed_responses",
                          "rejected_requests","malformed_requests","work_verifications"}) <= set(counters)
            and all(value == (256 if key in wanted else 0) for key, value in counters.items()),
            "server counters")
    require(opened["event"] == "reopened" and opened["height"] == 0 and
            opened["authenticated_sessions"] == 1 and opened["authenticated_pending"] == 0 and
            opened["authenticated_audit_rows"] == 256 and opened["retained_bodies"] == 16 and
            opened["production_activation"] is False, "reopen assertion")
    run = {
        "run": idx, "elapsed_loop_ns": joined["elapsed_ns"],
        "start_to_last_reply_ns": previous - int(rows[0]["start_ns"]),
        "sum_call_ns": sum(durations), "total_gap_ns": sum(gaps), "min_gap_ns": min(gaps),
        "process_wall_ns": receipt["process_wall_ns"],
        "process_cpu_us": receipt["process_system_us"] + receipt["process_user_us"],
        "directory_bytes_at_prefixes": directories, "call_latency": quantiles(durations),
        "disjoint_call_windows": [quantiles(durations[a:b]) for a,b in zip((0,16,64), CHECKPOINTS)],
    }
    require(run["sum_call_ns"] + run["total_gap_ns"] == run["start_to_last_reply_ns"],
            "window budget")
    return run, durations


def summary(path):
    log = ROOT / "unpaced-original.jsonl"
    require(sha(log) == ORIGINAL_LOG, "original log hash")
    original = originals(jsonl(log))
    attempts, samples = [], []
    builds = set()
    for idx in range(1,4):
        calls, events = path / f"calls-{idx}.csv", path / f"events-{idx}.jsonl"
        r = json.loads((path / f"receipt-{idx}.json").read_text())
        require(sha(calls) == r["calls_sha256"] and sha(events) == r["events_sha256"] and
                sha(ROOT / "paced.rs") == r["source_sha256"], "paced receipt hash")
        builds.add(r["binary_sha256"])
        run, durations = paced_run(list(csv.DictReader(calls.read_text().splitlines())), jsonl(events), r, idx)
        attempts.append(run)
        samples.extend(durations)
    require(len(builds) == 1, "paced binary changed")
    if path == ROOT / "paced":
        build = json.loads((ROOT / "build.json").read_text())
        require(build["binary_sha256"] in builds and build["source_sha256"] == sha(ROOT / "paced.rs"),
                "paced build identity")
    active = sum(x["start_to_last_reply_ns"] for x in attempts)
    return {"source_commit": COMMIT, "unpaced": original, "paced": {
        "runs": attempts, "configured_gap_ms": 160,
        "client_calls": len(samples), "authenticated": len(samples), "completed": len(samples),
        "busy": 0, "replayed_responses": 0, "work_verifications": 0,
        "pooled_latency": quantiles(samples),
        "total_first_to_last_ns": active, "scheduled_observed_calls_per_s": round(len(samples)*1e9/active, 4),
        "gap_sum_ns": active - sum(samples), "call_sum_ns": sum(samples),
    }}


def check_sql():
    build = json.loads((ROOT / "build.json").read_text())
    sql = json.loads((ROOT / "build-sql.json").read_text())
    require(sql["source_sha256"] == sha(ROOT / "count_prefix.rs") and
            sql["native_node_cargo_fingerprint_sha256"] == build["native_node_cargo_fingerprint_sha256"] and
            len(sql["library_sha256"]) == 1 and
            sql["library_sha256"].items() <= build["library_sha256"].items(), "SQL control identity")
    table = list(csv.DictReader((ROOT / "sql.csv").read_text().splitlines()))
    require(len(table) == 11, "SQL size points")
    last = 0
    for idx, row in enumerate(table):
        n = 1 << idx
        require(row["sqlite_version"] == "3.54.1" and int(row["requests"]) == n and
                int(row["count_queries"]) == 2*n and int(row["matched_rows_total"]) == n*(n-1),
                "SQL logical cardinality")
        this = int(row["cumulative_vm_steps"])
        require(this > last and this - last >= int(row["last_pair_vm_steps"]) > 0,
                "SQL step totals")
        last = this


if __name__ == "__main__":
    if len(sys.argv) == 2:
        print(json.dumps(summary(Path(sys.argv[1]).resolve()), indent=2))
    elif len(sys.argv) == 1:
        check_sql()
        result = summary(ROOT / "paced")
        require(result == json.loads((ROOT / "summary.json").read_text()), "stale summary")
        print("PASS. Original and paced series reconciled. SQL cardinalities and counter ordering checked.")
    else:
        raise SystemExit("verify.py [FRESH_PACED_RESULTS_DIRECTORY]")
