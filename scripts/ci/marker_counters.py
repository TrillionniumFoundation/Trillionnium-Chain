"""Bound changes of shared Linux counters between two monotonic markers."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import time

FIELDS = ("usage_usec", "nr_periods", "nr_throttled", "throttled_usec", "process_cpu_ns")
SCHEMA = "monotonic-counter-series-v1"


def require(ok, label):
    if not ok:
        raise ValueError(label)


def capture(read_stat, process_cpu=None, clock=time.monotonic_ns):
    """Take one bracket, with parsing outside the timed reads.

    Supply a callable reading cpu.stat from the fixed cgroup, and optionally
    the process clock of this instrumented workload. No polling or file lookup.
    """
    lo = clock()
    text = read_stat()
    cpu = None if process_cpu is None else process_cpu()
    hi = clock()
    if isinstance(text, bytes):
        text = text.decode("ascii")
    values = {}
    for line in text.splitlines():
        key, value = line.split()
        if key in FIELDS[:-1]:
            values[key] = int(value)
    if cpu is not None:
        values["process_cpu_ns"] = cpu
    return [lo, hi, values]


def ratio(numerator, denominator, scale=1):
    """Conservative interval from separate nonnegative bounds. No clipping."""
    if numerator is None or denominator is None or denominator[0] == 0:
        return None
    return [str(Fraction(scale*n, d)) for n, d in zip(numerator, reversed(denominator))]


def single(rows, key, start, end):
    values = [(lo, hi, fields[key]) for lo, hi, fields in rows if key in fields]
    if not values:
        return {"status": "absent", "delta": None}
    if any(a[2] > b[2] for a, b in zip(values, values[1:])):
        return {"status": "discontinuous", "delta": None}
    left = [p for p in values if p[1] < start]
    right = [p for p in values if p[0] > end]
    if not left or not right:
        return {"status": "unbracketed", "delta": None}
    a, d = left[-1], right[0]
    inside = [p for p in values if start < p[0] and p[1] < end]
    wall = end-start
    outer = [d[0]-a[1], d[1]-a[0]]
    result = dict(status="outer_only", delta=[0, d[2]-a[2]], outer_span_ns=outer,
                  outer_extra_ns=[t-wall for t in outer], inner_span_ns=None, inner_shortfall_ns=None)
    if len(inside) >= 2:
        b, c = inside[0], inside[-1]
        inner = [c[0]-b[1], c[1]-b[0]]
        result.update(status="bracketed", delta=[c[2]-b[2], d[2]-a[2]],
                      inner_span_ns=inner, inner_shortfall_ns=[wall-t for t in reversed(inner)])
    return result


def interval(series, first, last):
    """One series must have one monotonic origin and continuous counter owners."""
    require(series["schema"] == SCHEMA, "counter series version")
    markers = series["markers"]
    rows = series["samples"]
    previous = None
    for lo, hi, values in rows:
        require(type(lo) is int and type(hi) is int and
                (previous is None or previous <= lo) and lo <= hi, "ordered clock reads")
        require(set(values) <= set(FIELDS) and
                all(type(v) is int and v >= 0 for v in values.values()), "nonnegative readings")
        previous = hi
    start, end = markers.get(first), markers.get(last)
    out = dict(first=first, last=last, diagnostic_only=True, attributable_wait_ns=None,
               elapsed_ns=None, deltas=None, ratios=None)
    if start is None or end is None:
        return dict(out, status="missing_marker")
    require(type(start) is int and type(end) is int and start <= end, "ordered markers")
    if start == end:
        return dict(out, status="unresolved_clock_tick", elapsed_ns=0)
    bounds = {k:single(rows, k, start, end) for k in FIELDS}
    wall = end-start
    delta = {k:v["delta"] for k, v in bounds.items()}
    ratios = dict(parent_displayed_cores=ratio(delta["usage_usec"], [wall, wall], 1000),
                  process_displayed_cores=ratio(delta["process_cpu_ns"], [wall, wall]),
                  throttle_count_per_period=ratio(delta["nr_throttled"], delta["nr_periods"]))
    return dict(out, status="timed", elapsed_ns=wall, deltas=bounds, ratios=ratios)


def from_projection(data, phase, sidecar=None):
    """Map a seven-page reader clock projection to real markers, never to new counters."""
    require(data["schema"] == "native-confirmation-reader-clock-v1", "reader projection")
    require(type(phase) is int and 0 <= phase < len(data["phases"]), "window index")
    record = data["phases"][phase]
    require(record["window"] == 4_000_000_000, "original window")
    if sidecar is not None:
        require(sidecar["schema"] == SCHEMA and sidecar["report_sha256"] == data["report_sha256"]
                and sidecar["phase"] == phase and type(sidecar["epoch_ns"]) is int, "paired collection")
        epoch = sidecar["epoch_ns"]
    else:
        epoch = 0
    marks = dict(window_start=epoch, submit_7=epoch+record["last_submit"])
    for i, page in enumerate(record["pages"], 1):
        replay = page.get("replay")
        if replay is None or not replay[4]:
            break
        marks["page_"+str(i)] = epoch+replay[1]
    if record["final"] is not None:
        marks["confirmation_return"] = epoch+record["final"][1]
        marks["confirmation_marker"] = epoch+record["final"][4]
    require(list(marks.values()) == sorted(marks.values()), "marker order")
    return dict(schema=SCHEMA, markers=marks, samples=[] if sidecar is None else sidecar["samples"])


def example():
    # Synthetic ticks and counters, no machine identifiers or host measurements.
    def row(t, u, n, r, w, p):
        values = [10000*u, n, r, 10000*w, 10000*p]
        return [40000*t, 40000*(t+10), dict(zip(FIELDS, values))]
    return dict(schema=SCHEMA, markers={"a": 4_000_000, "b": 404_000_000}, samples=[
        row(50, 100, 7, 2, 1, 3000), row(120, 101, 7, 2, 1, 3100),
        row(10060, 107, 10, 4, 22, 7300), row(10110, 108, 11, 4, 23, 7400)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--series", type=Path, help="generic series or optional projection sidecar")
    parser.add_argument("--projection", type=Path, help="numeric native reader projection")
    parser.add_argument("--phase", type=int)
    parser.add_argument("--example", action="store_true")
    parser.add_argument("first")
    parser.add_argument("last")
    args = parser.parse_args()
    if args.example:
        require(args.series is None and args.projection is None and args.phase is None, "standalone example")
        data = example()
    else:
        data = None if args.series is None else json.loads(args.series.read_bytes())
        if args.projection:
            projection = json.loads(args.projection.read_bytes())
            data = from_projection(projection, args.phase, data)
        else:
            require(data is not None and args.phase is None, "choose a series or projection")
    out = interval(data, args.first, args.last)
    if args.projection:
        out.update(report_sha256=projection["report_sha256"], phase=args.phase)
    print(json.dumps(out, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
