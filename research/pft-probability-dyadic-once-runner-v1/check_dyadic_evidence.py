"""Read-only trace/capture reconciliation; never imports numerical target modules."""
import hashlib
import json
from pathlib import Path
import re

MAX_BYTES = 32 * 1024 * 1024
MAX_LINE = 1049088


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def read_limited(path):
    path = Path(path)
    require(not path.is_symlink() and path.is_file() and path.stat().st_size <= 1048576,
            "receipt type/byte limit")
    return path.read_bytes()


def read_small(path):
    return json.loads(read_limited(path))


def check_complete(output, expected):
    output = Path(output)
    state = read_small(output/"WORKER.json")
    require(state["status"] == "passed_fixed_suite", "worker has no complete success")
    require(state["source_unchanged"] is True and
            state["source_pre_identity"] == state["source_post_identity"], "source identity")
    trace = state["trace"]
    require(trace["normal_terminal_trace_complete"] is True, "trace terminal status")
    calls, captures, failures, init_ids, transcript = {}, {}, {}, [], []
    cases = {case["name"]: case for case in expected["cases"]}
    global_hash, total, sequence = hashlib.sha256(), 0, 0
    for segment in trace["segments"]:
        name = segment["path"]
        require(re.fullmatch(r"trace/[0-9]{6}\.jsonl", name) is not None, "trace path")
        digest, size = hashlib.sha256(), 0
        with (output/name).open("rb") as stream:
            while True:
                raw = stream.readline(MAX_LINE+1)
                if not raw:
                    break
                require(len(raw) <= MAX_LINE and raw.endswith(b"\n"), "partial/large trace line")
                row = json.loads(raw)
                sequence += 1
                require(type(row["trace_sequence"]) is int and
                        row["trace_sequence"] == sequence, "trace sequence")
                offset = size
                digest.update(raw); global_hash.update(raw)
                size += len(raw); total += len(raw)
                require(total <= MAX_BYTES, "trace byte budget")
                kind = row["record_type"]
                if kind == "capture":
                    capture = row["capture"]
                    encoded = json.dumps(capture, sort_keys=True, allow_nan=False,
                                         separators=(",", ":")).encode()
                    captures[sequence] = {"payload": capture, "stream": name, "offset": offset,
                        "bytes": len(raw), "global_trace_offset": total-len(raw),
                        "sha256": hashlib.sha256(raw).hexdigest(),
                        "payload_sha256": hashlib.sha256(encoded).hexdigest()}
                    continue
                require(kind == "event", "trace kind")
                event, event_kind = row["event"], row["event"]["kind"]
                identifier, case = event.get("call_id"), event.get("case")
                if event_kind == "unittest_output":
                    require(type(event["text"]) is str, "unittest transcript type")
                    transcript.append(event["text"])
                elif event_kind == "call_begin":
                    require(type(identifier) is int and identifier not in calls and
                            case in cases and event["api"] in
                            ("quantize_row", "to_record", "verify_row"), "call begin")
                    calls[identifier] = {"api": event["api"], "case": case,
                                         "arguments": False, "terminal": None,
                                         "terminal_capture": False}
                elif event_kind in ("call_arguments", "call_return", "call_exception"):
                    require(identifier in calls, "unmatched call evidence")
                    saved = calls[identifier]
                    location = event["capture"]
                    require(location["trace_sequence"] in captures, "capture must precede event")
                    capture = captures[location["trace_sequence"]]
                    for key in ("stream", "offset", "global_trace_offset", "bytes", "sha256", "payload_sha256"):
                        require(capture[key] == location[key], "capture locator mismatch")
                    payload = capture["payload"]
                    label = {"call_arguments": "arguments", "call_return": "return",
                             "call_exception": "exception"}[event_kind]
                    require(payload["call_id"] == identifier and payload["label"] == label,
                            "capture owner/label")
                    if event_kind == "call_arguments":
                        require(not saved["arguments"] and saved["terminal"] is None,
                                "argument capture order")
                        saved["arguments"] = True
                    else:
                        wanted = "return" if event_kind == "call_return" else "raise"
                        require(saved["terminal"] == wanted and not saved["terminal_capture"],
                                "terminal capture order")
                        saved["terminal_capture"] = True
                        if saved["api"] == "verify_row" and wanted == "return":
                            require(payload["value"]["status"] == saved["status"],
                                    "verification status capture")
                elif event_kind in ("original_return", "original_raise"):
                    require(identifier in calls and calls[identifier]["arguments"] and
                            calls[identifier]["terminal"] is None, "original terminal order")
                    require(event["api"] == calls[identifier]["api"], "terminal API identity")
                    calls[identifier]["terminal"] = "return" if event_kind == "original_return" else "raise"
                    calls[identifier]["status"] = event.get("status")
                elif event_kind == "budget_init":
                    init_ids.append(event["budget_id"])
                elif event_kind == "budget_fail_begin":
                    key = (event["budget_id"], identifier)
                    require(key not in failures and identifier in calls, "budget failure owner")
                    failures[key] = {"case": case, "category": event["category"],
                                     "code": event["code"], "raised": False}
                elif event_kind == "budget_fail_raise":
                    key = (event["budget_id"], identifier)
                    require(key in failures and not failures[key]["raised"], "budget failure terminal")
                    location = event["capture"]
                    capture = captures[location["trace_sequence"]]
                    for item in ("stream", "offset", "bytes", "sha256", "payload_sha256"):
                        require(capture[item] == location[item], "budget capture locator")
                    payload = capture["payload"]
                    require(payload["call_id"] == identifier and payload["label"] ==
                            "budget_exception:"+str(event["budget_id"]), "budget capture owner")
                    error = payload["value"]["attributes"]
                    require(error["category"] == failures[key]["category"] and
                            error["code"] == failures[key]["code"], "budget original exception")
                    failures[key]["raised"] = True
                elif event_kind in ("budget_fail_return", "budget_init_raise", "budget_tick_raise"):
                    raise ValueError("unexpected budget original terminal")
        require(size == segment["bytes"] and digest.hexdigest() == segment["sha256"],
                "segment identity")
    transcript_raw = "".join(transcript).encode("utf-8")
    require(read_limited(output/"TEST_OUTPUT.txt") == transcript_raw, "original unittest transcript")
    require(len(calls) == 90 and set(calls) == set(range(1, 91)), "public call population")
    require(all(row["arguments"] and row["terminal_capture"] for row in calls.values()),
            "incomplete public call")
    require(len(captures) == 229, "complete normal capture population")
    require(len(failures) == 49 and all(row["raised"] for row in failures.values()),
            "original budget failures")
    require(init_ids == list(range(1, 104)), "budget constructor population")
    for name, case in cases.items():
        for api in ("quantize_row", "to_record", "verify_row"):
            rows = [row for row in calls.values() if row["case"] == name and row["api"] == api]
            observed = {"attempts": len(rows),
                        "returns": sum(row["terminal"] == "return" for row in rows),
                        "raises": sum(row["terminal"] == "raise" for row in rows)}
            require(observed == case[api], "per-case original API counts")
        statuses = {key: sum(row["case"] == name and row["api"] == "verify_row" and
                             row["status"] == key for row in calls.values())
                    for key in ("verified", "refused", "budget_exhausted")}
        require(statuses == case["verification_status"], "per-case verification statuses")
        events = [row for row in failures.values() if row["case"] == name]
        require({"attempts": len(events), "budget_rejections": sum(
                    row["category"] == "budget" for row in events)} == case["budget_fail"],
                "per-case budget rejection counts")
    audit = state["audit"]
    require(audit["counter_balanced"] and not audit["faults"] and not audit["active_calls"],
            "worker audit counters")
    for api in ("quantize_row", "to_record", "verify_row"):
        wanted, recorded = expected["totals"][api], audit["api_counts"][api]
        require(recorded["attempts"] == recorded["original_invocations"] == wanted["attempts"]
                and recorded["original_returns"] == recorded["wrapper_returns"] == wanted["returns"]
                and recorded["original_raises"] == recorded["wrapper_raises"] == wanted["raises"]
                and recorded["blocked_before_original"] == recorded["evidence_failures"] == 0,
                "public receipt/trace reconciliation")
    budget = audit["budget_observation"]
    for method, population in (("init", 103), ("fail", 49)):
        row = budget["method_counts"][method]
        require(row["attempts"] == row["original_invocations"] == population and
                row["blocked_before_original"] == 0 and
                row["returns"] == (population if method == "init" else 0) and
                row["raises"] == (population if method == "fail" else 0),
                "budget method/trace reconciliation")
    ticks = budget["method_counts"]["tick"]
    require(ticks["attempts"] == ticks["original_invocations"] == ticks["returns"] and
            ticks["raises"] == ticks["blocked_before_original"] == 0, "normal tick terminals")
    require(budget["counter_balanced"] and budget["all_tick_states_agree"] and
            budget["evidence_failures"] == 0, "budget observation status")
    require(sum(budget["category_invocations"].values()) ==
            budget["method_counts"]["tick"]["original_invocations"], "global tick categories")
    require(len(budget["budgets"]) == 103 and all(row["tick_state_agrees"]
            and row["categories"] == row["target_state"]["categories"]
            and row["tick"]["original_invocations"] == row["target_state"]["operations"]
            for row in budget["budgets"]), "per-budget original state")
    checkpoint = trace["last_successful_checkpoint"]
    require(re.fullmatch(r"checkpoints/[0-9]{6}\.json", checkpoint["marker_path"])
            is not None, "checkpoint path")
    marker_raw = read_limited(output/checkpoint["marker_path"])
    require(hashlib.sha256(marker_raw).hexdigest() == checkpoint["marker_sha256"],
            "checkpoint marker identity")
    marker = json.loads(marker_raw)
    require(sequence == checkpoint["trace_sequence"] == marker["trace_sequence"] and
            total == checkpoint["trace_bytes"] == marker["trace_bytes"] and
            global_hash.hexdigest() == checkpoint["trace_prefix_sha256"] ==
            marker["trace_prefix_sha256"], "complete checkpoint prefix")
    return {"status": "verified_complete_normal_trace", "public_calls": len(calls),
            "captures": len(captures), "budget_failures": len(failures),
            "original_budget_rejections": 7, "budget_constructors": len(init_ids),
            "actual_budget_tick_categories": budget["category_invocations"],
            "trace_records": sequence, "trace_bytes": total,
            "trace_sha256": global_hash.hexdigest(),
            "unittest_transcript_bytes": len(transcript_raw),
            "unittest_transcript_sha256": hashlib.sha256(transcript_raw).hexdigest(),
            "method": "independent event/capture/count reconciliation; no numerical replay",
            "reward_or_cpu_units_assigned": False}
