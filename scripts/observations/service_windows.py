"""Finite and periodic single-server budgets from fixed, successful local histories."""
import argparse
import json
from pathlib import Path


def require(ok, why):
    if not ok:
        raise ValueError(why)


def natural(x):
    return type(x) is int and x >= 0


def ceil(a, b):
    return -((-a) // b)


def simulate(jobs, arrivals, deadline):
    """An ordered, work-conserving server. All instants and durations use integer ticks."""
    require(len(jobs) == len(arrivals) and arrivals == sorted(arrivals), "arrival order")
    free = None
    latencies = []
    for (observed, occupied), arrival in zip(jobs, arrivals):
        require(natural(observed) and natural(occupied) and occupied >= observed, "service")
        wait = 0 if free is None else max(0, free - arrival)
        latencies.append(wait + observed)
        free = arrival + wait + occupied
    return {"latencies": latencies, "on_time": sum(t < deadline for t in latencies)}


def budget(jobs, deadline, jitter=0, repeat=False):
    """Exact minimum period for this ordered trace under bounded release jitter."""
    require(natural(deadline) and deadline and natural(jitter), "integer limits")
    n = len(jobs)
    require(0 < n <= 2048, "Trace size (quadratic calculation)")
    for a, u in jobs:
        require(natural(a) and natural(u) and a <= u, "service")
    impossible = [i for i, (a, _) in enumerate(jobs) if a >= deadline]
    if impossible:
        return {"minimum_gap": None, "alone_too_late": impossible}
    gap = 2 * jitter
    reason = {"limit": "order"}
    if repeat:
        util = ceil(sum(u for _, u in jobs), n)
        if util > gap:
            gap = util
            reason = {"limit": "period_work"}
    for j, (observed, _) in enumerate(jobs):
        work = 0
        for k in range(1, n + 1 if repeat else j + 1):
            work += jobs[(j - k) % n][1]
            bound = ceil(work + observed + 2 * jitter - (deadline - 1), k)
            if bound > gap:
                gap = bound
                reason = {"limit": "response", "end": j, "predecessors": k,
                          "work": work, "observation": observed}
    return {"minimum_gap": gap, "binding": reason}


def summarize(records, deadline, jitter):
    """Preserve the measured start, epoch, observation and end for each local job."""
    epoch, release, whole = [], [], []
    for row in records:
        a, b, c, d = row
        require(all(natural(t) for t in row) and a <= b <= c <= d, "clock order")
        epoch.append((c - b, c - b))
        release.append((c - b, d - b))
        whole.append((c - a, d - a))
    out = {}
    for name, series in (("epoch_only", epoch), ("epoch_to_exit", release),
                         ("process_to_exit", whole)):
        out[name] = {
            "isolated": [x for x, _ in series],
            "finite": budget(series, deadline, jitter),
            "periodic": budget(series, deadline, jitter, repeat=True),
        }
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    args = p.parse_args()
    data = json.loads(args.input.read_bytes())
    print(json.dumps(summarize(data["rows"], data["deadline"], data["jitter"]), sort_keys=True))


if __name__ == "__main__":
    main()
