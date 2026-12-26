#!/usr/bin/env python3
"""Inspect optional admission spans without changing any native/cost gate.

Input digest equality is mandatory. Source/host execution identity is reviewed
outside this data parser. Missing spans remain unknown; no timing observation
grants CPU credit, a successful transaction, durability or confirmation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

if not __debug__:
    raise RuntimeError("audit requires normal Python; optimized mode is unsupported")

SCHEMA = "pon-local-history-import-observation-v1"
NATIVE_SCHEMA = "pon-local-history-import-native-attribution-v1"
SPAN_SCHEMA = "pon-local-history-admission-persistence-attribution-v1"
NAMES = ("begin_immediate", "transaction_body_readback",
         "native_completion", "sqlite_commit")
PHASES = ("decode", "context_owner_wait", "context", "work",
          "admission_owner_wait", "admission", "submit_result",
          "admission_prepare", "execution", "commit_owner_wait", "commit",
          "cpu_wait", "body_decode", "response_encoding", "history_epoch_open",
          "history_epoch_close", "history_import", "cpu_settle", "root_commitment")
MAX_BYTES = 256 * 1024 * 1024
CLOCK_LIMITATION = (
    "Span.start samples wall before CPU; Span.end samples wall before CPU finish. "
    "The CPU end-sampling tail has no measured bound. No invented tolerance or "
    "clock resolution can qualify a CPU>wall relation."
)


def need(value, message):
    if not value:
        raise ValueError(message)


def uint(value, name):
    need(type(value) is int and 0 <= value < 1 << 64, name + ": expected u64")
    return value


def maybe_uint(value, name):
    return None if value is None else uint(value, name)


def boolean(value, name):
    need(type(value) is bool, name + ": expected boolean")
    return value


def maybe_hash(value, name):
    need(value is None or (type(value) is list and len(value) == 32
         and all(type(n) is int and 0 <= n <= 255 for n in value)), name + ": hash")
    return value


def duplicate_free(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate JSON key: " + key)
        result[key] = value
    return result


def parse_json(raw):
    def bad_constant(value):
        raise ValueError("non-finite JSON constant: " + value)
    return json.loads(raw, object_pairs_hook=duplicate_free, parse_constant=bad_constant)


def read_bound(path, expected):
    need(re.fullmatch("[0-9a-f]{64}", expected) is not None, "expected SHA256 required")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= MAX_BYTES,
             "input must be a bounded regular file")
        chunks, remaining = [], before.st_size
        while remaining:
            chunk = os.read(fd, min(remaining, 1024 * 1024))
            need(chunk, "input shortened during read")
            chunks.append(chunk)
            remaining -= len(chunk)
        need(os.read(fd, 1) == b"", "input grew during read")
        after = os.fstat(fd)
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        need(all(getattr(before, k) == getattr(after, k) for k in fields),
             "input changed during read")
    finally:
        os.close(fd)
    raw = b"".join(chunks)
    actual = hashlib.sha256(raw).hexdigest()
    need(actual == expected, "input digest mismatch")
    return raw, actual


def phase_rows(rows, location):
    need(type(rows) is list and len(rows) == 19, location + ": original 19 phases required")
    need(all(type(r) is dict for r in rows), location + ": phase object required")
    need(tuple(r.get("phase") for r in rows) == PHASES, location + ": phase roster/order")
    return {r["phase"]: r for r in rows}


def interval(row, location, *, native=False):
    need(type(row) is dict, location + ": interval object required")
    keys = ("started_ns", "ended_ns", "wall_ns", "thread_cpu_ns",
            "completed", "accepted", "error_code")
    need(all(k in row for k in keys), location + ": interval fields required")
    times = {k: maybe_uint(row[k], location + "." + k) for k in keys[:4]}
    completed = boolean(row["completed"], location + ".completed")
    accepted = row["accepted"]
    need(accepted is None or type(accepted) is bool, location + ": accepted type")
    need(completed == (accepted is not None), location + ": completion/outcome mismatch")
    code = row["error_code"]
    need(code is None or (type(code) is str and
         re.fullmatch("[A-Z][A-Z0-9_]*", code) is not None and accepted is False),
         location + ": native error code")
    start, end, wall, cpu = (times[k] for k in keys[:4])
    if start is not None and end is not None:
        need(start <= end and wall == end - start, location + ": reverse/inconsistent wall interval")
    if native:
        unwound = boolean(row.get("unwound"), location + ".unwound")
        need(not (completed and unwound), location + ": returned interval cannot be unwound")
        if unwound:
            need(not completed, location + ": unwind outcome")
    return times


def span(row, location):
    need(type(row) is dict, location + ": substep object required")
    need(set(row) == {"substep", "entered", "returned", "error_source",
                      "sqlite_extended_error_code", "span"}, location + ": substep field set")
    name = row["substep"]
    need(name in NAMES, location + ": unknown substep")
    need(row["entered"] is True, location + ": stored slot must have entered")
    returned = boolean(row["returned"], location + ".returned")
    raw = row["span"]
    need(type(raw) is dict and set(raw) == {
         "started_ns", "ended_ns", "wall_ns", "thread_cpu_ns",
         "completed", "accepted", "error_code", "unwound"}, location + ": span field set")
    times = interval(raw, location + ".span", native=True)
    need(returned == raw["completed"], location + ": returned/completed mismatch")
    error_source = row["error_source"]
    need(error_source in (None, "native", "sqlite"), location + ": error source")
    extended = row["sqlite_extended_error_code"]
    need(extended is None or (type(extended) is int and 0 <= extended < 1 << 31),
         location + ": SQLite extended code")
    if raw["accepted"] is False:
        need(error_source is not None, location + ": failed result source missing")
    else:
        need(error_source is None and extended is None, location + ": non-error has error metadata")
    if error_source != "sqlite":
        need(extended is None, location + ": non-SQLite extended code")
    else:
        need(raw["error_code"] is None, location + ": SQLite invented native code")
    if returned:
        state = "RETURNED_ACCEPTED" if raw["accepted"] else "RETURNED_ERROR"
    else:
        state = "ENDED_WITHOUT_RETURNED_RESULT" if raw["unwound"] else "ENTERED_RESULT_UNKNOWN"
    cpu, wall = times["thread_cpu_ns"], times["wall_ns"]
    relation = ("UNKNOWN" if cpu is None or wall is None else
                "CPU_WALL_RELATION_UNQUALIFIED" if cpu > wall else "OBSERVED_CPU_NOT_ABOVE_WALL")
    return {"substep": name, "state": state, "entered": True, "returned": returned,
            "accepted": raw["accepted"], "error_source": error_source,
            "native_error_code": raw["error_code"], "sqlite_extended_error_code": extended,
            **times, "cpu_wall_relation": relation}


def inspect_snapshot(value, location):
    need(value.get("schema") == SCHEMA, location + ": snapshot schema")
    need(type(value.get("packet_capacity")) is int and value["packet_capacity"] == 16,
         location + ": packet capacity")
    need(value.get("observation_has_consensus_authority") is False,
         location + ": observation authority claim")
    failures = uint(value.get("measurement_failures"), location + ".measurement_failures")
    need(all(k in value for k in ("tip", "after", "supplied_packets")), location + ": page identity fields")
    tip, after = maybe_hash(value.get("tip"), location + ".tip"), maybe_hash(value.get("after"), location + ".after")
    supplied = maybe_uint(value.get("supplied_packets"), location + ".supplied_packets")
    top_phases = phase_rows(value.get("phases"), location + ".phases")
    native_interval = interval(top_phases["history_import"], location + ".history_import")
    packets = value.get("packets")
    need(type(packets) is list and len(packets) <= 16, location + ": packet list")
    packet_map = {}
    prior = -1
    for packet in packets:
        need(type(packet) is dict and set(packet) == {"packet_index", "packet_id", "phases"},
             location + ": packet object/identity fields")
        index = uint(packet.get("packet_index"), location + ".packet_index")
        need(prior < index < 16, location + ": packet ordering/identity")
        prior = index
        packet_map[index] = packet
        maybe_hash(packet.get("packet_id"), location + ".packet_id")
        phase_rows(packet.get("phases"), location + ".packet.phases")
    envelope = value.get("native_attribution")
    result = {"report_location": location, "report_location_format": "RFC6901 JSON Pointer",
              "tip": tip, "after": after,
              "supplied_packets": supplied, "measurement_failures": failures,
              "packets": [], "page_cost_summary": None,
              "source_execution_authenticated_by_this_parser": False,
              "has_service_or_consensus_authority": False}
    if envelope is None:
        result["status"] = "ADMISSION_ATTRIBUTION_NOT_OBSERVED"
        return result
    need(type(envelope) is dict and set(envelope) == {"schema", "page", "packets"}
         and envelope.get("schema") == NATIVE_SCHEMA,
         location + ": native envelope schema")
    page = envelope.get("page")
    need(page is None or type(page) is dict, location + ": page attribution")
    need(page is None or page.get("admission_persistence") is None,
         location + ": unexpected page-level admission span; requires a separate source review")
    rows = envelope.get("packets")
    need(type(rows) is list and len(rows) <= 16, location + ": attribution packet bound")
    previous = -1
    for index_in_array, packet in enumerate(rows):
        loc = location + ".native_attribution.packets[" + str(index_in_array) + "]"
        need(type(packet) is dict and set(packet) == {"packet_index", "packet_id", "attribution"},
             loc + ": packet attribution identity fields")
        index = uint(packet.get("packet_index"), loc + ".packet_index")
        need(previous < index < 16 and index in packet_map, loc + ": packet identity/order")
        previous = index
        need(packet.get("packet_id") == packet_map[index].get("packet_id"), loc + ": packet identity differs")
        attribution = packet.get("attribution")
        need(type(attribution) is dict and attribution.get("schema") ==
             "pon-local-history-native-attribution-v1", loc + ": attribution schema")
        need(attribution.get("observation_has_consensus_authority") is False
             and attribution.get("intervals_are_nested_not_additive") is True, loc + ": scope")
        record = attribution.get("admission_persistence")
        summary = {"packet_index": index, "packet_id": packet.get("packet_id"),
                   "owner_mode": attribution.get("owner_mode"),
                   "cost_summary": None, "substeps": [], "not_observed_substeps": list(NAMES)}
        if record is None:
            summary["status"] = "ADMISSION_ATTRIBUTION_NOT_OBSERVED"
            result["packets"].append(summary)
            continue
        need(type(record) is dict and set(record) ==
             {"schema", "substeps", "substep_capacity", "observation_has_consensus_authority", "scope"},
             loc + ": admission shape")
        need(record["schema"] == SPAN_SCHEMA and type(record["substep_capacity"]) is int
             and record["substep_capacity"] == 4
             and record["observation_has_consensus_authority"] is False,
             loc + ": admission schema/capacity/scope")
        need(type(record["scope"]) is str and 0 < len(record["scope"]) <= 2048,
             loc + ": admission scope text")
        substeps = record["substeps"]
        need(type(substeps) is list and 0 < len(substeps) <= 4, loc + ": substep bound")
        parsed = [span(s, loc + "." + str(i)) for i, s in enumerate(substeps)]
        names = [s["substep"] for s in parsed]
        need(names == [name for name in NAMES if name in names], loc + ": duplicate/reordered substeps")
        commit = phase_rows(packet_map[index]["phases"], loc + ".phases")["commit"]
        ct = interval(commit, loc + ".commit")
        need(type(commit.get("started")) is bool, loc + ": Commit entered flag")
        need(commit["started"] or failures != 0, loc + ": admission outside entered Commit")
        previous_end = None
        for s in parsed:
            start, end = s["started_ns"], s["ended_ns"]
            if start is not None and previous_end is not None:
                need(previous_end <= start, loc + ": overlapping/reversed substeps")
            if end is not None:
                previous_end = end
            for bound in (ct, native_interval):
                for point in (start, end):
                    if point is not None and bound["started_ns"] is not None:
                        need(bound["started_ns"] <= point, loc + ": substep outside its page/Commit start")
                    if point is not None and bound["ended_ns"] is not None:
                        need(point <= bound["ended_ns"], loc + ": substep outside its page/Commit end")
        summary["substeps"] = parsed
        summary["not_observed_substeps"] = [name for name in NAMES if name not in names]
        summary["commit"] = {**ct, "completed": commit["completed"], "accepted": commit["accepted"],
                             "error_code": commit["error_code"]}
        statuses = []
        if failures:
            statuses.append("MEASUREMENT_FAILURES_RETAINED")
        if any(s["cpu_wall_relation"] == "CPU_WALL_RELATION_UNQUALIFIED" for s in parsed):
            statuses.append("CPU_WALL_RELATION_UNQUALIFIED")
        if any(s[k] is None for s in parsed for k in ("started_ns", "ended_ns", "wall_ns", "thread_cpu_ns")):
            statuses.append("CLOCK_OR_UNFINISHED_RESULT_UNKNOWN")
        if any(ct[k] is None for k in ("started_ns", "ended_ns", "wall_ns")):
            statuses.append("COMMIT_CLOCK_OR_COMPLETION_UNKNOWN")
        if not statuses:
            observed = sum(s["wall_ns"] for s in parsed)
            need(observed <= ct["wall_ns"], loc + ": observed wall exceeds Commit")
            gaps, cursor = [], ct["started_ns"]
            for s in parsed:
                gaps.append({"before": s["substep"], "started_ns": cursor,
                             "ended_ns": s["started_ns"], "wall_ns": s["started_ns"] - cursor})
                cursor = s["ended_ns"]
            gaps.append({"after": parsed[-1]["substep"], "started_ns": cursor,
                         "ended_ns": ct["ended_ns"], "wall_ns": ct["ended_ns"] - cursor})
            need(all(g["wall_ns"] >= 0 for g in gaps), loc + ": negative unclassified gap")
            summary["cost_summary"] = {
                "observed_nonoverlapping_span_wall_ns": observed,
                "observed_span_calling_thread_cpu_sum_ns": sum(s["thread_cpu_ns"] for s in parsed),
                "commit_wall_ns": ct["wall_ns"], "unclassified_commit_wall_ns": ct["wall_ns"] - observed,
                "unclassified_gaps": gaps,
                "scope": "Intervals use the same source-defined observer epoch. Gaps include setup, callbacks and diagnostics; no scheduler/fsync/durability inference. Missing steps are not zero. CPU sum is local calling-thread observation, not a shared-parent budget or whole-service cost."
            }
        summary["status"] = statuses or ["OBSERVED_SPANS_CONSISTENT"]
        result["packets"].append(summary)
    result["status"] = "DIAGNOSTIC_ONLY"
    return result


def inspect_report(value):
    stack, found, visited = [("", value, 0)], [], 0
    while stack:
        location, node, depth = stack.pop()
        visited += 1
        need(visited <= 2_000_000 and depth <= 96, "report traversal bound")
        if type(node) is dict:
            if node.get("schema") == SCHEMA:
                need(len(found) < 256, "too many import snapshots")
                found.append(inspect_snapshot(node, location))
                continue
            need(all(type(k) is str for k in node), "JSON object key type")
            stack.extend((location + "/" + k.replace("~", "~0").replace("/", "~1"), v, depth + 1)
                         for k, v in reversed(list(node.items())))
        elif type(node) is list:
            stack.extend((location + "/" + str(i), v, depth + 1)
                         for i, v in reversed(list(enumerate(node))))
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--expected-input-sha256", required=True)
    parser.add_argument("--source-identity", required=True,
                        help="reviewed source/capture identity label; this parser does not authenticate execution")
    args = parser.parse_args()
    need(0 < len(args.source_identity) <= 512, "bounded source identity label required")
    raw, digest = read_bound(args.input, args.expected_input_sha256)
    found = inspect_report(parse_json(raw))
    output = {"schema": "pon-admission-four-span-offline-inspection-v1",
              "input_sha256": digest, "input_bytes": len(raw),
              "reviewer_supplied_source_identity": args.source_identity,
              "snapshots": found, "snapshot_count": len(found),
              "status": "DIAGNOSTIC_ONLY" if found else "ADMISSION_ATTRIBUTION_NOT_OBSERVED",
              "clock_relation_limitation": CLOCK_LIMITATION,
              "unchanged_native_confirmation_gate_executed": False,
              "source_execution_authenticated_by_this_parser": False,
              "qualification_granted": False}
    print(json.dumps(output, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
