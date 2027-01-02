#!/usr/bin/env python3
"""Recheck retained evidence only; never import or execute the scientific sources."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import time
import zipfile

PINS = {
    "stage1-v2": {
        "receipt": "b597a51dd7867723f2550066028ad821681b2b68b354f4def12080f091603bda",
        "archive": "8662e367d3a89df75c072493e7c39b53bee2c32ad087b72b78c7cc1899b72e9b",
        "members": 55,
        "source_files": 25,
        "freeze": "1ff9f0a405acf1a87e30751f18190acfb81bc94e73ad689e6a4a81e37d1b14db",
    },
    "gaussian-first": {
        "receipt": "dc4a0d5930ae9710de39dce9233a050c156feda6601d001a30005fcf81ed40ed",
        "archive": "049db8d675abe596a1f547630e3c443675d091720b5a4a6ca7fedfd167f8920b",
        "members": 12,
        "source_files": 7,
        "freeze": "6523590d827479d611a7a88af7e289413ae06f3d25bc084e859eab9077696cb3",
    },
}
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


def stage1(z, receipt, pin):
    freeze_raw = z.read("source/runner/RUNNER_SOURCE_FREEZE.json")
    require(digest(freeze_raw) == pin["freeze"] == receipt["runner_freeze_sha256"], "runner freeze")
    freeze = json.loads(freeze_raw)
    for row in freeze["files"]:
        require(digest(z.read("source/runner/" + row["path"])) == row["sha256"], "runner frozen source")
    original = z.read("source/stage1/research/pft-probability-field-task-stage1-v1/SOURCE_FREEZE.json")
    require(digest(original) == freeze["stage1_freeze_sha256"], "original science freeze")
    worker = json.loads(z.read("output/WORKER_RESULT.json"))
    cold = json.loads(z.read("output/cold_reader/COLD_RESULT.json"))
    require(worker == receipt["worker"], "outer worker equality")
    require(digest(z.read("output/WORKER_RESULT.json")) == receipt["worker_file_sha256"], "worker identity")
    require(digest(z.read("output/SUPERVISOR_RESULT.json")) == receipt["supervisor_file_sha256"], "supervisor identity")
    require(worker["status"] == cold["status"] == "passed", "reported outcomes")
    require(worker["unittest"]["tests_run"] == 6 and not any(worker["unittest"][k] for k in
            ("errors", "failures", "skipped", "unexpected_successes", "expected_failures")), "six original test groups")
    main = check_stage_trace(z, "output/", worker["audit"])
    child = check_stage_trace(z, "output/cold_reader/", cold["audit"])
    combined = worker["combined_call_observation"]["counts"]
    for name, c in combined.items():
        for key in COUNT_KEYS:
            expected = worker["audit"]["counts"].get(name, {}).get(key, 0) + cold["audit"]["counts"].get(name, {}).get(key, 0)
            require(c[key] == expected, "combined process count")
    require(worker["planned_invocations_observed"] and worker["cold_process_complete"], "planned and cold observations")
    return {"main": main, "cold": child, "combined_totals": balanced(combined),
            "original_test_groups": 6, "source_files": len(receipt["source_files"])}


def gaussian(z, receipt, pin):
    manifest_raw = z.read("source/runner/SOURCE_MANIFEST.json")
    require(digest(manifest_raw) == pin["freeze"] == receipt["runner_manifest_sha256"], "Gaussian freeze")
    final = json.loads(z.read("output/FINAL.json"))
    require(final == receipt["supervisor"] and final["worker"] == receipt["worker"], "Gaussian outer equality")
    require(digest(z.read("output/FINAL.json")) == receipt["supervisor_file_sha256"], "Gaussian final identity")
    require(final["source_unchanged"] and final["source_hashes_before"] == final["source_hashes_after"], "source unchanged")
    for name, sha in final["source_hashes_before"].items():
        prefix = "target/" if name in ("gaussian_dyadic_reference.py", "PFT_GAUSSIAN_DYADIC_REFERENCE_ZH.md") else "runner/"
        require(digest(z.read("source/" + prefix + name)) == sha, "source loaded " + name)
    worker, raw = final["worker"], z.read("output/CALLS.jsonl")
    require(worker["status"] == final["status"] == "passed_fixed_suite", "Gaussian status")
    records = [json.loads(line) for line in raw.splitlines()]
    audit = worker["audit"]
    require(len(raw) == audit["bytes"] and len(records) == audit["durable_event_id"], "Gaussian journal dimensions")
    calls, active, end, cases, budgets = {}, set(), {}, [], {}
    attempts, returns, raises = Counter(), Counter(), Counter()
    for index, e in enumerate(records, 1):
        require(e["event_id"] == index, "Gaussian event sequence")
        if e["kind"] == "api_attempt":
            cid, api = e["call_id"], e["api"]
            require(cid not in calls, "unique Gaussian call")
            require(e["parent_call_id"] is None or e["parent_call_id"] in active, "Gaussian parent active")
            calls[cid] = api
            active.add(cid)
            attempts[api] += 1
        elif e["kind"] in ("api_return", "api_raise"):
            cid = e["call_id"]
            require(cid in active and calls[cid] == e["api"], "Gaussian completion")
            active.remove(cid)
            end[cid] = e["kind"]
            (returns if e["kind"] == "api_return" else raises)[e["api"]] += 1
            for b in e["budgets_after"]["list"]:
                fields = b["fields"]
                require(sum(fields["categories"].values()) == fields["used"] <= fields["limit"], "budget balance")
                budgets[b["budget_id"]] = b
        elif e["kind"] == "case_end":
            require(e["status"] == "passed", "Gaussian case status")
            cases.append(e["name"])
    require(not active and set(calls) == set(end), "Gaussian calls complete")
    require(len(cases) == len(set(cases)) == final["expected_fixture_cases"] == 37, "Gaussian cases")
    require(cases == [c["name"] for c in worker["cases"]], "Gaussian case roster")
    for name, c in audit["api_counts"].items():
        require((attempts[name], returns[name], raises[name]) ==
                (c["attempts"], c["original_returns"], c["original_raises"]), "Gaussian API trace")
        expected = worker["expected_api_counts"][name]
        require((attempts[name], returns[name], raises[name]) ==
                (expected["attempts"], expected["returns"], expected["raises"]), "Gaussian frozen graph")
    saved_budgets = {b["budget_id"]: b for b in audit["unique_budgets"]["list"]}
    require(saved_budgets == budgets, "retained final budget states")
    work = sum(b["fields"]["used"] for b in budgets.values())
    require(work == audit["declared_work"] == 1970, "declared rational work")
    require(audit["counter_balanced"] and not audit["faults"], "Gaussian balanced audit")
    return {"totals": balanced(audit["api_counts"]), "cases": len(cases), "events": len(records),
            "journal_bytes": len(raw), "journal_sha256": digest(raw), "declared_work_units": work,
            "unique_budgets": len(budgets), "source_files": len(receipt["source_files"])}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=PINS)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    start = time.perf_counter_ns(), time.process_time_ns()
    raw, data = args.receipt.read_bytes(), args.archive.read_bytes()
    pin = PINS[args.kind]
    require(digest(raw) == pin["receipt"], "receipt identity")
    receipt = json.loads(raw)
    z = archive_check(receipt, data, pin)
    details = stage1(z, receipt, pin) if args.kind == "stage1-v2" else gaussian(z, receipt, pin)
    result = {"schema": "pft.retained-evidence-independent-check.v1", "kind": args.kind,
              "status": "verified", "scientific_functions_executed": 0,
              "numerical_results_independently_recomputed": False, "source_imports": 0,
              "scope": "retained-byte identity, source pins, trace/capture consistency, checkpoint coverage and counters",
              "receipt_sha256": digest(raw), "archive_sha256": digest(data), "details": details,
              "checker_sha256": digest(Path(__file__).read_bytes()),
              "checker_cost_before_final_encoding": {"wall_ns": time.perf_counter_ns() - start[0],
                                                      "cpu_ns": time.process_time_ns() - start[1]}}
    with args.output.open("x") as stream:
        json.dump(result, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
