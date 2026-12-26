"""Source-bound native comparisons and separately labelled simulations."""
import json
from statistics import median
from replay import HERE, TRACES, inputs, validate, check
from schedule import grid, sensitivity


def peak(rows, sizes, begin, end):
    """Maximum byte charge over half-open time intervals."""
    return max(sum(size for row, size in zip(rows, sizes)
                   if row[begin] <= clock < row[end]) for clock in (x[begin] for x in rows))


def metrics(rows, sizes, w):
    spans = [sum(x[j+1]-x[j] for x in rows) for j in range(7)]
    total = rows[-1][7]
    source = spans[0]+spans[1]
    sink = sum(spans[3:])
    together = sum(max(0, min(a[2], b[7])-max(a[0], b[3])) for a in rows for b in rows)
    neither = total - source - sink + together
    check(0 <= together <= min(source, sink) and neither >= 0, "interval accounting")
    outstanding = peak(rows, sizes, 0, 7)
    check(outstanding <= max(sizes)*w, "payload charge")
    return dict(total_ns=total, source_ns=source, packet_ns=spans[0], encode_ns=spans[1],
                median_ready_wait_ns=median(x[3]-x[2] for x in rows),
                max_ready_wait_ns=max(x[3]-x[2] for x in rows),
                median_lifetime_ns=median(x[7]-x[0] for x in rows),
                consumer_ns=sink, decode_ns=spans[3], admit_ns=spans[4],
                activate_ns=spans[5], check_ns=spans[6], overlap_ns=together,
                neither_ns=neither, peak_outstanding_bytes=outstanding,
                peak_encoded_waiting_bytes=peak(rows, sizes, 2, 3),
                peak_encoded_through_decode_bytes=peak(rows, sizes, 2, 4),
                source_share_ppm=round(source*1_000_000/total),
                consumer_share_ppm=round(sink*1_000_000/total))


def per_case(data):
    n = data["batch"]
    sizes = data["sizes"]
    validate(data, n)
    by = {w: [] for w in (1, 2, 4)}
    control = []
    for _, w, trace, _ in data["trials"]:
        by[w].append(metrics(trace["rows"], sizes, w))
        if w == 1:
            control.append(trace["rows"])
    native = {}
    for w, runs in by.items():
        elapsed = [r["total_ns"] for r in runs]
        paired = [s["total_ns"]/t for s,t in zip(by[1], elapsed)]
        native[str(w)] = {
            "elapsed_ns": elapsed,
            "median_across_trials": {k: median(x[k] for x in runs) for k in runs[0]},
            "observed_maximum_bytes": {k: max(x[k] for x in runs)
                                       for k in runs[0] if k.startswith("peak_")},
            "median_paired_ratio": round(median(paired), 5),
            "paired_range": [round(min(paired),5), round(max(paired),5)],
            "faster_than_one": sum(p>1 for p in paired),
            "median_confirmed_per_wall_second": round(median(n*10*1e9/t for t in elapsed), 2)}
    stops = {}
    for w, first, second, _ in data["pauses"]:
        dropped = first["discard"]
        discarded = sum(sizes[7:7+len(dropped)])
        stops[str(w)] = {
            "discarded_packets": len(dropped), "discarded_packet_bytes": discarded,
            "discarded_source_ns": sum(t[2]-t[0] for t in dropped),
            "completed_encoding_by_cutoff": sum(t[2]<=first["rows"][-1][-1] for t in dropped),
            "total_encoded_with_refetch_bytes": sum(sizes) + discarded,
            "segment_active_ns": [first["rows"][-1][-1], second["rows"][-1][-1]]}
    return {"confirmed_per_run": 10*n, "encoded_per_complete_run": sum(sizes),
            "measured": native, "measured_stop": stops,
            "hypothetical_transport": sensitivity(control, sizes)}


def calculate():
    inputs()
    result = {"constant_schedule_checks": grid()}
    for n, path in zip((64,256), TRACES):
        data = json.loads(path.read_bytes())
        check(data["batch"] == n, "batch")
        result[str(n)] = per_case(data)
    return result


if __name__ == "__main__":
    check(calculate() == json.loads((HERE/"summary.json").read_bytes()), "summary")
    print("PASS: 36 uninterrupted runs, 6 stop/resume runs, finite model and source pins.")
