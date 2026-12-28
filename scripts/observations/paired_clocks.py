#!/usr/bin/env python3
"""Read ordinary two-window CI clocks offline. Never submits, verifies or imports a packet."""
import argparse
import gzip
import json
from pathlib import Path

WINDOW = 4_000_000_000


def require(value, field):
    if not value:
        raise ValueError(field)


def work_row(entry):
    """Support an original full report entry or a prior timing-only archive entry."""
    packets = entry["packets"]
    require(entry["measurement_failures"] == 0 and len(packets) == 1, "page scope")
    packet = packets[0]
    bucket = None
    if "phases" in packet:
        matches = [p for p in packet["phases"] if p["phase"] == "work" and p["started"]]
        require(len(matches) == 1, "one work interval")
        phase = matches[0]
        begin, end, cpu, done, ok = (
            phase[k] for k in ("started_ns", "ended_ns", "thread_cpu_ns", "completed", "accepted")
        )
        attr = entry.get("host_checkpoint_attribution")
        if attr and attr.get("all_checkpoint_calls_attributed"):
            require(attr["schema"] == "pon-local-history-host-phase-attribution-v1", "scope")
            require(attr["has_consensus_authority"] is False, "diagnostic only")
            matches = [p["calls"] for p in attr["buckets"] if p["owner_phase"] == "work"]
            require(len(matches) == 1, "owner phase")
            h = matches[0]
            if h["calls_started"] == h["calls_completed"] and not (
                h["wall_clock_unknown_calls"] or h["cpu_clock_unknown_calls"]
            ):
                bucket = {k: h[k] for k in ("calls_completed", "wall_ns", "thread_cpu_ns")}
    else:
        begin, end, cpu, done, ok = packet["work"]
    require(done and ok and 0 <= begin <= end, "complete positive marker")
    return {
        "wall_ns": end - begin,
        "calling_thread_ns": cpu,
        "residual_ns": None if cpu is None else end - begin - cpu,
        "nested_host_work_calls": bucket,
    }


def paired(doc):
    full = "phases" in doc
    phases = doc["phases"] if full else doc["events"]
    require(len(phases) == 2, "two windows")
    rows = []
    for i, phase in enumerate(phases):
        require(phase["requested_window_ns"] == WINDOW, "four seconds")
        replays = phase["independent_history_page_replay"] if full else phase["replays"]
        calls = phase["honest_history"] if full else phase["history"]
        pages = []
        for j, replay in enumerate(replays):
            if not replay["replay_accepted"] or replay["replay_ended_ns"] >= WINDOW:
                break
            response = calls[replay["history_call_index"]]
            require(response["status"] == "ok", "ordinary history request")
            if full:
                payload = response["response"]["value"]
                require(payload["packets"] == [doc["signed_honest_packets"][j]], "packet order")
                require(payload["after"] == replay["prior_after"], "prior")
                require(payload["next"] == replay["next_after"], "next")
                observation = replay["native_import_observation"]
            else:
                require(response["response"]["heights"] == [j + 1], "height")
                require(replay["prior_number"] == j and replay["next_number"] == j + 1, "cursor")
                observation = doc["read_observations"][i][j]
            pages.append(work_row(observation))
        rows.append(pages)
    count = min(map(len, rows))
    result = {"accepted_prefix_counts": list(map(len, rows)), "matched": count, "ns": rows}
    for key in ("wall_ns", "calling_thread_ns", "residual_ns"):
        earlier, later = [[p[key] for p in window[:count]] for window in rows]
        result["matched_delta_" + key] = (
            None if count == 0 or None in earlier + later else sum(later) - sum(earlier)
        )
    return result


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("input", type=Path, help="local normal CI report.json[.gz] or clock projection")
    path = args.parse_args().input
    with (gzip.open if path.suffix == ".gz" else open)(path, "rt", encoding="utf-8") as f:
        doc = json.load(f)
    out = {k: paired(v) for k, v in doc["cases"].items()} if "cases" in doc else paired(doc)
    print(json.dumps(out, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
