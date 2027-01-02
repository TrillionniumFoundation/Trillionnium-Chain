"""Verify retained Stage1 v1 evidence without importing scientific targets."""
import collections
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys
import zipfile

RECEIPT_SHA = "f95529d6593cf60860f87923830447e6278d3c2678ade0390b39ed181e039a0b"
ARCHIVE_SHA = "cd2f00a63f410b5befeb07d74867602fbe44e9574a494f07c125025dda7e2e7e"
RUNNER_SHA = "bb2ef61daa298fe0212c991f2aaeebd5787d0ad464c906b63941322d0749dbd4"
STAGE1_SHA = "31fe9af106d1d12edf76982af190e3f7dafb5e3767408163f1be23c29f9bf491"
SOURCE_ZIP_SHA = "3aaa5e898ddad57741719f765cfe8195f90397e106a4fb56f701ba51472b6e37"

def digest(data):
    return hashlib.sha256(data).hexdigest()

def journal(z, path):
    raw = z.read(path)
    assert raw.endswith(b"\n")
    events = [json.loads(line) for line in raw.splitlines()]
    assert all(events[i]["monotonic_ns"] <= events[i+1]["monotonic_ns"]
               for i in range(len(events)-1))
    kinds = collections.Counter(e["kind"] for e in events)
    begun, complete, persisted, serial = {}, {}, set(), {}
    counts = collections.defaultdict(collections.Counter)
    last_checkpoint = None
    for i, event in enumerate(events):
        kind = event["kind"]
        if kind == "call_begin":
            cid = event["call_id"]
            assert isinstance(cid, int) and cid > 0 and cid not in begun
            parent = event["parent_id"]
            assert parent is None or isinstance(parent, int) and 0 < parent < cid
            begun[cid] = event
            counts[event["function"]]["begins"] += 1
        if kind in ("original_returned", "original_raised"):
            cid = event["call_id"]
            assert cid in begun and cid not in complete
            assert event["function"] == begun[cid]["function"]
            assert all(v >= 0 for v in event["timing"].values())
            complete[cid] = event
            counts[event["function"]][kind] += 1
        if kind == "value_serialized":
            key = (event["call_id"], event["suffix"])
            assert key not in serial
            serial[key] = event
        if kind == "value_persisted":
            key = (event["call_id"], event["suffix"])
            assert key in serial and key not in persisted
            name = str(PurePosixPath(path).parent / event["path"])
            body = z.read(name)
            assert len(body) == event["bytes"] == serial[key]["bytes"]
            assert digest(body) == event["sha256"] == serial[key]["sha256"]
            persisted.add(key)
        if event.get("aggregate_checkpoint") is not None:
            agg = event["aggregate_checkpoint"]
            for value in agg.values():
                assert value["attempts"] >= value["original_invocations"]
                assert value["original_invocations"] >= (
                    value["original_returns"] + value["original_raises"])
                assert all(v >= 0 for k, v in value.items() if k != "mode")
            keys = ("attempts", "original_invocations", "original_returns",
                    "original_raises", "wrapper_returns",
                    "blocked_before_original", "evidence_failures")
            last_checkpoint = {
                "sequence_index": i, "event_call_id": event["call_id"],
                "function": event["function"],
                "monotonic_ns": event["monotonic_ns"],
                "totals": {k: sum(v[k] for v in agg.values()) for k in keys},
                "not_a_final_process_total": True,
            }
    return {
        "bytes": len(raw), "sha256": digest(raw), "event_count": len(events),
        "event_kinds": dict(kinds), "per_function_full_events": dict(counts),
        "capture_files_matched": len(persisted),
        "serialized_without_persisted": [list(k) for k in serial if k not in persisted],
        "begun_without_original_completion": [
            {"call_id": cid, "function": event["function"],
             "completion_after_last_record": "unknown"}
            for cid, event in begun.items() if cid not in complete],
        "last_aggregate_checkpoint": last_checkpoint,
        "process_complete": False,
    }, events

def main(root):
    receipt_bytes = (root/"PFT_CHAIN_PROBABILITY_STAGE1_TASK_RESULT_V1.json").read_bytes()
    archive_bytes = (root/"PFT_CHAIN_PROBABILITY_STAGE1_EVIDENCE_V1.zip").read_bytes()
    assert len(receipt_bytes) == 260031 and digest(receipt_bytes) == RECEIPT_SHA
    assert len(archive_bytes) == 1508086 and digest(archive_bytes) == ARCHIVE_SHA
    receipt = json.loads(receipt_bytes)
    assert receipt["source_archive_sha256"] == SOURCE_ZIP_SHA
    assert receipt["runner_freeze_sha256"] == RUNNER_SHA
    assert receipt["archive"]["sha256"] == ARCHIVE_SHA
    assert receipt["archive"]["bytes"] == len(archive_bytes)
    roster = receipt["archive"]["files"]
    assert len({r["path"] for r in roster}) == len(roster) == 1422
    with zipfile.ZipFile(root/"PFT_CHAIN_PROBABILITY_STAGE1_EVIDENCE_V1.zip") as z:
        assert z.testzip() is None
        assert len(z.infolist()) == 1422
        assert set(z.namelist()) == {r["path"] for r in roster}
        for item in roster:
            name = item["path"]
            parts = PurePosixPath(name)
            assert not parts.is_absolute() and ".." not in parts.parts
            raw = z.read(name)
            assert len(raw) == item["bytes"] and digest(raw) == item["sha256"]
        source = receipt["source_files"]
        assert len(source) == 23
        for item in source:
            raw = z.read("source/"+item["path"])
            assert len(raw) == item["bytes"] and digest(raw) == item["sha256"]
        freeze = z.read("source/runner/RUNNER_SOURCE_FREEZE.json")
        assert digest(freeze) == RUNNER_SHA
        for pin in json.loads(freeze)["files"]:
            raw = z.read("source/runner/"+pin["path"])
            assert len(raw) == pin["bytes"] and digest(raw) == pin["sha256"]
        sf_path = "source/stage1/research/pft-probability-field-task-stage1-v1/SOURCE_FREEZE.json"
        assert digest(z.read(sf_path)) == STAGE1_SHA
        stage_pins = json.loads(z.read(sf_path))["files"]
        checked_stage_pins, context_only = 0, []
        for pin in stage_pins:
            path = pin["archive_path"]
            if path.startswith("context/"):
                context_only.append(path)
                continue
            name = "source/"+path if path.startswith("dependencies/") else "source/stage1/"+path
            raw = z.read(name)
            assert len(raw) == pin["bytes"] and digest(raw) == pin["sha256"]
            checked_stage_pins += 1
        sup_raw = z.read("output/SUPERVISOR_RESULT.json")
        assert digest(sup_raw) == receipt["supervisor_file_sha256"]
        supervisor = json.loads(sup_raw)
        assert supervisor == receipt["supervisor"]
        assert supervisor["timed_out"] and supervisor["returncode"] == -9
        assert receipt["worker"]["status"] == "missing-or-incomplete"
        main_trace, _ = journal(z, "output/CALLS.jsonl")
        cold_trace, cold = journal(z, "output/cold_reader/CALLS.jsonl")
        parent = json.loads(z.read("output/cold_reader/PARENT_OBSERVATION.json"))
        assert parent["exception_type"] == "TimeoutExpired"
        decode = [e for e in cold if e.get("call_id") == 12]
        one = {e["kind"]: e for e in decode if e["kind"] in (
            "call_begin", "original_returned")}
        encoded = next(e for e in decode if e["kind"] == "value_serialized"
                       and e["suffix"] == "arguments")
        saved = next(e for e in decode if e["kind"] == "value_persisted"
                     and e["suffix"] == "arguments")
        log = z.read("output/UNITTEST.log").decode()
    result = {
        "schema": "trnm.pft.stage1-v1-retained-failure-evidence-check.v1",
        "identity_and_record_consistency": "pass",
        "scientific_suite": "incomplete-timeout",
        "scientific_targets_imported": 0, "scientific_reexecutions": 0,
        "receipt_sha256": RECEIPT_SHA, "archive_sha256": ARCHIVE_SHA,
        "archive_members_matched": 1422, "source_files_matched": 23,
        "runner_file_pins_matched": 7, "stage1_and_dependency_pins_matched": checked_stage_pins,
        "nonexecuted_context_not_in_execution_archive": context_only,
        "source_freezes_match_after_run": True,
        "complete_outer_child_wall_seconds": receipt["complete_supervisor_process_wall_seconds"],
        "outer_child_cpu_seconds": receipt["os_reaped_child_user_cpu_seconds"] + receipt["os_reaped_child_system_cpu_seconds"],
        "outer_child_peak_rss_kib": receipt["os_reaped_child_peak_rss_kib"],
        "cold_parent_observation": parent,
        "cold_decode_observed_intervals_ns": {
            "begin_to_arguments_encoded": encoded["monotonic_ns"]-one["call_begin"]["monotonic_ns"],
            "arguments_encoded_to_persisted": saved["monotonic_ns"]-encoded["monotonic_ns"],
            "actual_original_decode": one["original_returned"]["timing"]["wall_ns"]},
        "main_trace": main_trace, "cold_trace": cold_trace,
        "unittest_log": log,
        "unknown_unretained_suffix_is_not_zero": True,
        "native_adoption": False, "additional_consensus_credit": 0,
    }
    output = root/"PFT_CHAIN_PROBABILITY_STAGE1_V1_RETAINED_TRACE_CHECK.json"
    output.write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    print(json.dumps({k:v for k,v in result.items()
                      if k not in ("main_trace","cold_trace","cold_parent_observation","unittest_log")}))
    print(str(output))
    return result

if __name__ == "__main__":
    main(Path(sys.argv[1]))
