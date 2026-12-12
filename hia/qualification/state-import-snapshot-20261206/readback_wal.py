#!/usr/bin/env python3
"""Read real WAL timing, provider wires and full original/native rows; run nothing."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import struct

from readback import identity, original_rows, read, require


def verify(directory):
    directory = directory.absolute(); report_raw = read(directory / "report.json")
    report = json.loads(report_raw); worker = report["worker"]
    require(report["schema"] == "trnm.hia.snapshot-held-wal-qualification.v1"
            and report["status"] == "HELD_WAL_PASS" and worker["status"] == "HELD_WAL_PASS",
            "Held WAL execution did not pass")
    require(report["strict_qualification"]["status"] == "FAIL" and not report["full_snapshot_qualification"],
            "Scoped WAL observation was promoted")
    process = report["worker_process"]
    require(process["leader_exit_code"] == 0 and process["owned_group_absent"]
            and process["failure"] is None and process["stderr"]["bytes"] == 0,
            "Worker completion differs")
    root = directory / "worker"
    require(worker == json.loads(read(root / "report.json")), "Embedded worker report differs")
    require(worker["source_equal"] and not worker["reader_still_live"] and not worker["observer_errors"],
            "Worker source/lifecycle failed")
    queries = json.loads(read(directory / "observer-build/queries.json"))
    sqls = {name: bytes.fromhex(row["sql_hex"]) for name, row in queries.items()}
    require({name: len(value) for name, value in sqls.items()}
            == {"begin": 14, "metadata": 1338, "rows": 598, "commit": 6}, "Captured SQL extents differ")
    events_raw = read(root / "provider.jsonl"); events = [json.loads(x) for x in events_raw.splitlines()]
    pending = None; calls = 0; begin_stmt = meta_stmt = None
    begin_done = begin_finalized = meta_row = meta_done = meta_finalized = False
    pauses = resumes = 0; stream_files = {}
    for event in events:
        phase = event["phase"]
        if phase == "before":
            require(pending is None and event["index"] == calls, "Provider call order differs")
            path = root / ("provider-%04d.request.raw" % calls)
            request = read(path, event["request"]); stream_files[str(path)] = event["request"]
            require(len(request) == event["request_bytes"], "Provider request width differs")
            pending = (event, request)
        elif phase == "pause":
            require(pending is not None and event["provider_index"] == calls
                    and begin_done and begin_finalized and meta_row and meta_done and meta_finalized,
                    "Pause lacks actual successful BEGIN and held metadata")
            before, request = pending
            require(before["op"] == 5 and len(request) >= 16
                    and struct.unpack_from("<Q", request, 8)[0] == len(request) - 16
                    and request[16:] == sqls["rows"], "Pause is not before the exact row PREPARE")
            pauses += 1
        elif phase == "resume":
            require(pending is not None and event["provider_index"] == calls and pauses == 1,
                    "Resume lacks the held pending call")
            resumes += 1
        elif phase == "after":
            require(pending is not None and event["index"] == calls, "Unpaired provider response")
            before, request = pending; op = before["op"]
            require(event["op"] == op and event["request"] == before["request"]
                    and event["capacity"] == before["capacity"], "Observed provider arguments changed")
            path = root / ("provider-%04d.response.raw" % calls)
            response = read(path, event["response"]); stream_files[str(path)] = event["response"]
            require(len(response) == event["readable_bytes"] == event["required_return"]
                    and len(response) <= event["capacity"], "Actual provider response extent differs")
            status = struct.unpack_from("<Q", response)[0] if len(response) >= 24 else None
            if pauses == 0 and op == 5:
                require(len(request) >= 16 and struct.unpack_from("<Q", request, 8)[0] == len(request)-16,
                        "PREPARE input extent differs")
                sql = request[16:]
                if sql in (sqls["begin"], sqls["metadata"]):
                    require(len(response) == 24 and status == 0, "Required PREPARE failed")
                    statement = struct.unpack_from("<Q", response, 8)[0]
                    require(statement != 0, "Missing actual statement capability")
                    if sql == sqls["begin"]:
                        begin_stmt = statement
                    else:
                        require(begin_done and begin_finalized, "Metadata preceded completed BEGIN")
                        meta_stmt = statement
            elif pauses == 0 and op in (7, 9):
                require(len(request) == 8 and len(response) == 24, "Statement scalar width differs")
                statement = struct.unpack("<Q", request)[0]
                if statement == begin_stmt:
                    if op == 7:
                        require(status == 101, "Actual BEGIN STEP failed"); begin_done = True
                    else:
                        require(status == 0 and begin_done, "Actual BEGIN FINALIZE failed")
                        begin_finalized = True; begin_stmt = None
                elif statement == meta_stmt:
                    if op == 7 and not meta_row:
                        require(status == 100, "Actual metadata row missing"); meta_row = True
                    elif op == 7:
                        require(status == 101, "Metadata did not exhaust"); meta_done = True
                    else:
                        require(status == 0 and meta_row and meta_done, "Actual metadata FINALIZE failed")
                        meta_finalized = True; meta_stmt = None
            pending = None; calls += 1
        else:
            raise ValueError("Unknown provider observation phase")
    require(pending is None and pauses == resumes == 1 and calls == worker["actual_provider_calls"],
            "Incomplete real provider observation")
    originals = {}
    for row in worker["original_calls"]:
        name = row["name"]; require(Path(name).name == name and name not in originals, "Original name differs")
        require(row["exit_code"] == 0, "Actual original command failed")
        for suffix in ("stdout", "stderr"):
            path = root / (name + "." + suffix + ".raw")
            raw = read(path, row[suffix]); stream_files[str(path)] = row[suffix]
            if suffix == "stdout": originals[name] = (row, raw)
            else: require(not raw, "Actual original stderr is nonempty")
    writer = originals["actual-original-advance"][0]; pause = worker["pause"]
    require(pause["reached_ns"] < writer["started_ns"] < writer["completed_ns"]
            == worker["writer_completed_ns"] <= worker["release_ns"] <= pause["resumed_ns"],
            "Actual writer commit did not occur inside the held native read interval")
    before = originals["before"][1]; after = originals["after"][1]
    old_rows, new_rows = original_rows(before), original_rows(after)
    require(len(old_rows) == 6 and len(new_rows) == 5 and before[:240] != after[:240]
            and max(x[2] for x in old_rows) == 16777216
            and originals["after-digest"][1] == after[:240], "Original predecessor/successor differs")
    native_raw = read(root / "calls.json"); native = json.loads(native_raw)
    require(len(native) == worker["native_public_calls"], "Native public call count differs")
    active = None; checked = {"predecessor": 0, "successor": 0}; closes = 0
    for index, row in enumerate(native):
        require(row["index"] == index and row["driver"] == row["expected_driver"] == 0,
                "Native WAL public carrier failed")
        for suffix in ("input", "output"):
            path = root / ("call-%04d.%s.raw" % (index, suffix))
            raw = read(path, row[suffix]); stream_files[str(path)] = row[suffix]
        require(len(raw) == row["result_bytes"], "Native WAL response length differs")
        if raw[:8] == b"SNPR0001":
            op, status, size = struct.unpack_from("<3Q", raw, 8)
            require(status == 0 and size == len(raw)-32, "Native WAL snapshot response failed")
            if op == 1:
                require(raw[32:] in (before[:240], after[:240]), "Native WAL metadata differs")
                active = "predecessor" if raw[32:] == before[:240] else "successor"
            else:
                require(op == 3 and raw[32:] == bytes(8), "Native WAL cleanup count is nonzero")
                closes += 1
        else:
            require(active is not None and len(raw) >= 64 and raw[:8] == b"SVPR0001", "Native WAL row wire differs")
            op, sequence, status, result, size, owners, blocks = struct.unpack_from("<7Q", raw, 8)
            rows = old_rows if active == "predecessor" else new_rows
            require(op == 6 and sequence > 0 and status == 0 and result < len(rows)
                    and size == len(raw)-64 and (size, identity(raw[64:])["sha256"]) == rows[result][:2],
                    "A complete native WAL row mixes predecessor/successor bytes")
            checked[active] += 1
    require(checked == {"predecessor": 6, "successor": 5} and closes == 2, "Incomplete full WAL row/close evidence")
    for path, expected in stream_files.items(): read(Path(path), expected)
    require(read(root / "provider.jsonl") == events_raw and read(root / "calls.json") == native_raw
            and read(directory / "report.json") == report_raw, "WAL evidence changed during readback")
    return {"schema": "trnm.hia.snapshot-wal-independent-readback.v1", "status": "PASS",
            "qualification_report": identity(report_raw), "qualification_directory": str(directory),
            "actual_provider_calls": calls, "native_public_calls": len(native), "original_calls": len(originals),
            "rows_checked": checked, "zero_resource_close_responses": closes,
            "provider_stream_files_checked": len(stream_files), "real_begin_and_metadata_before_pause": True,
            "original_writer_completed_while_reader_held": True, "all_streams_unchanged_at_end": True,
            "native_execution_performed": False, "full_snapshot_qualification": False, "physical_qualified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qualification", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(); result = verify(args.qualification)
    with args.output.open("x") as out: out.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__": main()
