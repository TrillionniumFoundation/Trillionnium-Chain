#!/usr/bin/env python3
"""Recheck retained evidence only; never import or execute the scientific sources."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import time
import zipfile

PIN = {"receipt":"88d7ef7e04478f44c09e2f5be3eebd7217a7ab86ee3bdb6e6589a9c80f33457f",
       "archive":"26d3f200adc11c0c8b04c37bfea32b9b880b41c7e63d345887678ef6f9e4feb4",
       "members":57,"source_files":30,
       "freeze":"35534583eb379dee9f720ed2010aca5ea449b33b84b09241ee0360878c31063e"}
COLD_PROGRAM = "9bf56f5dbfd545079a7a950828204a7d81eee4d3760b0e57fccccf01d582db6f"

COUNT_KEYS = ("attempts", "original_invocations", "original_returns", "original_raises",
              "wrapper_returns", "blocked_before_original", "evidence_failures")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value, name):
    if not value:
        raise ValueError(name)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def archive_check(receipt, data, pin):
    require(digest(data) == pin["archive"] == receipt["archive"]["sha256"], "archive identity")
    require(len(data) == receipt["archive"]["bytes"], "archive byte length")
    z = zipfile.ZipFile(__import__("io").BytesIO(data))
    names = z.namelist()
    require(len(names) == len(set(names)) == pin["members"], "unique archive members")
    require(z.testzip() is None, "ZIP CRC")
    roster = receipt["archive"]["files"]
    require(set(names) == {x["path"] for x in roster}, "archive roster")
    for row in roster:
        raw = z.read(row["path"])
        require(len(raw) == row["bytes"] and digest(raw) == row["sha256"], "member " + row["path"])
    source = receipt["source_files"]
    require(len(source) == pin["source_files"], "source roster size")
    for row in source:
        raw = z.read("source/" + row["path"])
        require(len(raw) == row["bytes"] and digest(raw) == row["sha256"], "source " + row["path"])
    require(receipt["returncode"] == 0 and receipt["scientific_launches"] == 1, "one successful launch")
    require(receipt["additional_consensus_credit"] == 0 and not receipt["native_adoption"], "scope")
    return z


def balanced(counts):
    for name, c in counts.items():
        require(c["attempts"] == c["original_invocations"], "no blocked original " + name)
        require(c["original_invocations"] == c["original_returns"] + c["original_raises"], "balanced " + name)
        require(c["wrapper_returns"] == c["original_returns"], "return correspondence " + name)
        require(c["blocked_before_original"] == c["evidence_failures"] == 0, "observer fault " + name)
    return {key: sum(c[key] for c in counts.values()) for key in COUNT_KEYS}


def check_stage_trace(z, prefix, audit):
    storage = audit["trace_storage"]
    raw_segments = {s["path"]: z.read(prefix + s["path"]) for s in storage["segments"]}
    all_raw = b"".join(raw_segments.values())
    records, positions, events, captures = [], {}, [], {}
    global_offset = 0
    for path, raw in raw_segments.items():
        offset = 0
        for line in raw.splitlines(keepends=True):
            require(line.endswith(b"\n"), "complete JSONL record")
            r = json.loads(line)
            require(r["trace_sequence"] == len(records) + 1, "ordered trace sequence")
            positions[r["trace_sequence"]] = (path, offset, global_offset, line)
            records.append(r)
            if r["record_type"] == "event":
                events.append(r["event"])
            else:
                require(r["record_type"] == "capture", "known record kind")
                c = r["capture"]
                key = (c["call_id"], c["function"], c["suffix"])
                require(key not in captures, "unique capture")
                captures[key] = (r["trace_sequence"], c)
            offset += len(line)
            global_offset += len(line)
    require(len(records) == storage["records_accepted"], "record count")
    require(len(events) == storage["events_accepted"] and len(captures) == storage["captures_accepted"], "record partition")
    require(len(all_raw) == storage["trace_bytes_written"], "trace bytes")
    staged, calls, returns, raises = set(), {}, Counter(), Counter()
    beginnings, terminals = Counter(), {}
    for e in events:
        kind = e["kind"]
        if kind == "value_staged":
            key = (e["call_id"], e["function"], e["suffix"])
            require(key in captures and key not in staged, "capture staging")
            sequence, c = captures[key]
            payload = canonical(c)
            loc = e["locator"]
            path, offset, whole_offset, line = positions[sequence]
            require(loc["trace_sequence"] == sequence and loc["stream"] == path, "capture address")
            require(loc["offset"] == offset and loc["global_trace_offset"] == whole_offset, "capture offset")
            require(loc["bytes"] == len(line) and loc["sha256"] == digest(line), "capture record identity")
            require(e["bytes"] == len(payload) and e["payload_sha256"] == loc["payload_sha256"] == digest(payload), "capture payload identity")
            staged.add(key)
        elif kind == "call_begin":
            cid = e["call_id"]
            require(cid not in calls, "unique full call")
            calls[cid] = e["function"]
            beginnings[e["function"]] += 1
        elif kind in ("original_returned", "original_raised"):
            cid = e["call_id"]
            require(cid in calls and cid not in terminals and calls[cid] == e["function"], "full completion")
            terminals[cid] = kind
            (returns if kind == "original_returned" else raises)[e["function"]] += 1
    require(staged == set(captures), "all captures staged")
    require(set(calls) == set(terminals), "all full calls completed")
    for cid, name in calls.items():
        require((cid, name, "arguments") in captures, "full input evidence")
        suffix = "return" if terminals[cid] == "original_returned" else "exception"
        require((cid, name, suffix) in captures, "full output evidence")
    for name, c in audit["counts"].items():
        if c["mode"] == "full":
            require((beginnings[name], returns[name], raises[name]) ==
                    (c["attempts"], c["original_returns"], c["original_raises"]), "full count " + name)
    markers = sorted(n for n in z.namelist() if n.startswith(prefix + "checkpoints/") and n.endswith(".json"))
    require(len(markers) == storage["checkpoint_returns"] == storage["checkpoint_attempts"], "checkpoint count")
    last = None
    for index, path in enumerate(markers, 1):
        marker = json.loads(z.read(path))
        require(marker["checkpoint_index"] == index, "checkpoint order")
        parts = []
        for s in marker["segments"]:
            raw = raw_segments[s["path"]][:s["bytes"]]
            require(len(raw) == s["bytes"] and digest(raw) == s["sha256"], "checkpoint segment prefix")
            parts.append(raw)
        raw = b"".join(parts)
        require(len(raw) == marker["trace_bytes"] and digest(raw) == marker["trace_prefix_sha256"], "checkpoint prefix")
        require(raw.count(b"\n") == marker["trace_sequence"], "checkpoint record boundary")
        last_event = records[marker["trace_sequence"] - 1]["event"]
        require(last_event["kind"] == "checkpoint_requested" and last_event["state"] == marker["state_at_checkpoint"], "checkpoint state")
        last = marker
    require(last["trace_sequence"] == len(records) and last["trace_bytes"] == len(all_raw), "terminal coverage")
    require(last["state_at_checkpoint"]["counts"] == audit["counts"], "terminal counts")
    require(not audit["audit_faults"] and not audit["incomplete_calls"], "no retained incomplete calls")
    require(not last["state_at_checkpoint"]["active_calls"], "empty terminal active set")
    require(storage["all_accepted_records_checkpointed"] and storage["normal_terminal_trace_complete"], "normal complete checkpoint")
    require(not storage["partial_append_possible"] and storage["records_after_last_successful_checkpoint"] == 0, "no trace suffix")
    require(storage["terminal_readback"]["sha256"] == digest(all_raw), "terminal trace digest")
    return {"totals": balanced(audit["counts"]), "full_calls": len(calls), "records": len(records),
            "events": len(events), "captures": len(captures), "checkpoint_prefixes": len(markers),
            "trace_bytes": len(all_raw), "trace_sha256": digest(all_raw),
            "aggregate_calls_individually_reconstructed": False}


def nll(z, receipt):
    freeze_raw = z.read("source/runner/RUNNER_SOURCE_FREEZE.json")
    require(digest(freeze_raw) == PIN["freeze"] == receipt["runner_freeze_sha256"], "runner freeze")
    freeze = json.loads(freeze_raw)
    expected = {}
    for row in freeze["files"]:
        path = row["root"] + "/" + row["path"]
        raw = z.read("source/" + path)
        require(len(raw) == row["bytes"] and digest(raw) == row["sha256"], "frozen source " + path)
        expected[path] = row["sha256"]
    require(len(expected) == 29, "all source identities")
    require(digest(z.read("source/source/SOURCE_FREEZE.json")) ==
            freeze["nll_freeze_sha256"], "NLL science freeze")
    worker_raw = z.read("output/WORKER_RESULT.json")
    supervisor_raw = z.read("output/SUPERVISOR_RESULT.json")
    worker, supervisor = json.loads(worker_raw), json.loads(supervisor_raw)
    require(worker == receipt["worker"] == supervisor["worker"], "all worker copies")
    require(supervisor == receipt["supervisor"], "outer supervisor copy")
    require(digest(worker_raw) == receipt["worker_file_sha256"] ==
            supervisor["worker_result_sha256"], "worker identity")
    require(digest(supervisor_raw) == receipt["supervisor_file_sha256"], "supervisor identity")
    require(supervisor["status"] == worker["status"] == "passed", "successful status")
    require(supervisor["source_verification"] == worker["source_before"] ==
            worker["source_after"] == expected and worker["source_unchanged"], "unchanged loaded sources")
    require(worker["science_retries"] == 0 and not worker["original_fixture_changed"], "no retry or changed fixture")
    test = worker["unittest"]
    require(test["tests_run"] == 6 and not any(test[k] for k in
            ("errors", "failures", "skipped", "unexpected_successes", "expected_failures")),
            "six original groups")
    trace = check_stage_trace(z, "output/", worker["audit"])
    counts = worker["audit"]["counts"]
    require(counts["stage1.execute_task"]["attempts"] == 9, "nine planned producers")
    accept = counts["nll.accept_conditional_nll"]
    require((accept["attempts"], accept["original_returns"], accept["original_raises"]) ==
            (13, 12, 1), "planned main acceptance invocations")
    require(counts["external.original_cold_subprocess"]["attempts"] == 1, "one cold invocation")
    records = [json.loads(line) for line in z.read("output/trace/000001.jsonl").splitlines()]
    tests = [r["event"]["test_id"].split(".")[-1] for r in records
             if r["record_type"] == "event" and r["event"]["kind"] == "test_begin"]
    require(tests == freeze["tests"], "original test names and order")
    captures = [r["capture"] for r in records if r["record_type"] == "capture"]
    terminal = [c for c in captures if c["function"] == "nll.accept_conditional_nll"
                and c["suffix"] in ("return", "exception")]
    expected_outcomes = ["certified", "certified", "certified", "not-applicable",
                         "not-applicable", "refused", "refused", "refused",
                         "TypeError", "inconclusive", "inconclusive", "refused", "refused"]
    outcomes = [c["value"].get("acceptance", c["value"].get("type")) for c in terminal]
    require(outcomes == expected_outcomes, "actual retained acceptance outcomes")
    summaries = []
    for c in terminal:
        value = c["value"]
        if c["suffix"] == "return":
            effects = value["effects"]
            require(effects["additional_consensus_credit"] == 0 and
                    not effects["authorizes_native_adoption"] and
                    not effects["authorizes_native_payment"] and
                    not effects["authorizes_consensus_weight"], "no economic activation")
            require(not value["ideal_gaussian_exp_interval_proof"] and
                    not value["same_bsde_after_output_normalization_claim"], "reference scope")
        summaries.append({"call_id": c["call_id"], "kind": c["suffix"],
                          "acceptance": value.get("acceptance"), "reason": value.get("reason"),
                          "strict_improvement": value.get("strict_reference_improvement_certified"),
                          "exception_type": value.get("type")})
    require(sum(bool(c["value"].get("strict_reference_improvement_certified"))
                for c in terminal) == 2, "two strict main successes")
    program = z.read("output/cold/ORIGINAL_PROGRAM.py")
    launch = json.loads(z.read("output/cold/LAUNCH.json"))
    command = launch["original_command"]
    require(digest(program) == launch["original_program_sha256"] == COLD_PROGRAM and
            len(program) == 942, "unmodified cold program")
    require(len(command) == 10 and command[1:4] == ["-I", "-B", "-c"] and
            command[4].encode() == program and command[9] == freeze["nll_freeze_sha256"],
            "unmodified cold command")
    require(launch["kwargs"] == {"capture_output": True, "check": True,
            "text": True, "timeout": 30} and not launch["wrapper_added_inside_cold_process"],
            "unmodified cold behavior")
    for name, row in launch["retained_inputs"].items():
        raw = z.read("output/cold/" + name)
        require(len(raw) == row["bytes"] and digest(raw) == row["sha256"], "cold input " + name)
    cold_raw = z.read("output/cold/ACCEPTANCE_STDOUT.json")
    cold = json.loads(cold_raw)
    observed = json.loads(z.read("output/cold/OBSERVATION.json"))
    require(worker["cold_observations"] == [observed], "cold observation copy")
    require(observed["completed"] and observed["original_subprocess_returned"] and
            observed["returncode"] == 0 and observed["timeout_seconds"] == 30, "cold completion")
    require(digest(cold_raw) == observed["retained_report_sha256"], "cold result identity")
    require(cold["acceptance"] == observed["acceptance"] == "certified", "cold acceptance")
    require(cold["operation_observation"] == observed["source_reported_operation_observation"],
            "cold self-report retained")
    require(observed["cold_inner_counts_are_source_reported_not_individually_traced"],
            "cold observation boundary")
    require(worker["frozen_plan_observed"], "declared plan observation")
    return {"main": trace, "original_test_groups": 6, "source_files": 30,
            "main_acceptance_outcomes": summaries, "cold_completed": True,
            "cold_internal_calls_individually_traced": False,
            "cold_source_reported_counts_verified_as_reports_only": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("receipt", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    started = time.perf_counter_ns(), time.process_time_ns()
    raw, data = args.receipt.read_bytes(), args.archive.read_bytes()
    require(digest(raw) == PIN["receipt"], "receipt identity")
    receipt = json.loads(raw)
    archive = archive_check(receipt, data, PIN)
    details = nll(archive, receipt)
    result = {"schema": "pft.retained-nll-evidence-independent-check.v1",
              "status": "verified", "scientific_functions_executed": 0,
              "scientific_source_imports": 0, "numerical_results_independently_recomputed": False,
              "scope": "retained-byte identity, source pins, trace/capture consistency, original outcomes, checkpoint coverage and counters",
              "receipt_sha256": digest(raw), "archive_sha256": digest(data), "details": details,
              "checker_sha256": digest(Path(__file__).read_bytes()),
              "checker_cost_before_final_encoding": {"wall_ns": time.perf_counter_ns()-started[0],
                                                      "cpu_ns": time.process_time_ns()-started[1]}}
    with args.output.open("x") as stream:
        json.dump(result, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()

