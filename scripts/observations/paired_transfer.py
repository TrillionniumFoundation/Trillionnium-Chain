"""Two local processes in one Linux monotonic clock domain. All times are ns.

A point is [monotonic_before, process_cpu, caller_thread_cpu, monotonic_after].
Do not compare endpoints from different hosts or different clock origins.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def require(ok, field):
    if not ok:
        raise ValueError(field)


def interval(first, last):
    for p in (first, last):
        require(len(p) == 4 and all(type(x) is int and x >= 0 for x in p), "point")
        require(p[0] <= p[3], "clock bracket")
    lo = last[0] - first[3]
    hi = last[3] - first[0]
    wall = last[3] - first[3]
    process = last[1] - first[1]
    thread = last[2] - first[2]
    require(min(lo, process, thread) >= 0 and lo <= wall <= hi, "sample order")
    return {
        "wall": wall,
        "process": process,
        "thread": thread,
        "wall_less_process": wall - process,
        "residual_bracket": [lo - process, hi - process],
    }


def split(record):
    """Partition the observed client interval, clipping to its original deadline.

    A reply prepared after the caller stopped waiting earns no additional time.
    Process CPU here describes whole sampled intervals, never a prorated prefix.
    """
    require(record["client_origin"] == record["server_origin"], "one clock origin")
    begin, send, read, done = record["client"]
    arrive, respond = record["server"]
    client = interval(begin, done)
    waiting = interval(send, read)
    service = interval(arrive, respond)
    a, b, e, f = (p[3] for p in (begin, send, read, done))
    c, d = arrive[3], respond[3]
    require(a <= b <= e <= f and b <= c <= d, "event order")
    if record["complete_reply"]:
        require(d <= e, "reply order")
    deadline = record["deadline"]
    require(type(deadline) is int and deadline >= 0, "deadline")
    labels = ("prepare", "send_to_dispatch", "service", "dispatch_to_read", "parse")
    edges = [a, b, min(e, c), min(e, d), e, f]
    charges = {}
    for label, left, right in zip(labels, edges, edges[1:]):
        charges[label] = min(deadline, right) - min(deadline, left)
    duration = min(f, deadline) - min(a, deadline)
    require(min(charges.values()) >= 0 and sum(charges.values()) == duration, "partition")
    return {
        "within_request": charges,
        "charged": duration,
        "client_all": client,
        "client_send_through_read": waiting,
        "server_dispatch_through_prepared": service,
        "whole_client_after_deadline": client["wall"] - duration,
        "server_after_deadline": max(0, d - max(deadline, c)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="JSON array of ordinary paired clock records")
    rows = json.loads(parser.parse_args().input.read_text(encoding="utf-8"))
    out = [{"id": row["id"], **split(row)} for row in rows]
    print(json.dumps(out, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
