"""Exact finite timing sensitivity with the two measured service traces fixed."""
from itertools import product
import sys

from pair_engine import HERE, compact, check, q, vp
from verify_engine import proof, restore


def finish(availability, work):
    prefix, *release = availability
    end = []
    for start, service in zip(release, work, strict=True):
        prefix = max(prefix, start) + service
        end.append(prefix)
    return end


def expansion(availability, work):
    prefix, *release = availability
    return [max([prefix + sum(work[:j+1])] +
                [release[i] + sum(work[i:j+1]) for i in range(j+1)])
            for j in range(len(work))]


def limits(availability, service):
    lo = [min(t) for t in zip(*availability, strict=True)]
    hi = [max(t) for t in zip(*availability, strict=True)]
    return finish(lo, service), finish(hi, service)


def finite():
    # A prefix and three releases. Each component is independently pinned
    # to 0, pinned to 1, or left in [0,1]. Every corner must be enclosed.
    ranges = [(0, 0), (0, 1), (1, 1)]
    cases = traces = 0
    for bounds in product(ranges, repeat=4):
        axes = [set(t) for t in bounds]
        for work in product((1, 2), repeat=3):
            endpoints = list(zip(*bounds))
            lo, hi = limits(endpoints, work)
            all_times = []
            for point in product(*axes):
                end = finish(point, work)
                check(end == expansion(point, work), "cursor equals max of every suffix")
                all_times.append(end)
                traces += 1
            check(lo == list(map(min, zip(*all_times))) and hi == list(map(max, zip(*all_times))),
                  "exact attainable endpoint bounds")
            cases += 1
    return dict(boxes_and_service=cases, traces=traces)


def inputs(x):
    parts = q.reconcile.parts(x)
    arrival, prefix = parts["release_and_initial"]
    check(arrival == sorted(arrival), "producer order")
    services = [sum(z) for z in zip(parts["history"], parts["owner_residual"],
                                    parts["other_service"], strict=True)]
    availability = [prefix] + arrival
    check(finish(availability, services) == parts["end"], "all measured ends")
    return parts["due"], availability, services


def report():
    proof("dense")
    folder = HERE / "recheck/dense"
    data = {}
    for arm in ("base", "opt"):
        meta = vp.v.prior.packed(folder / f"{arm}-receipt.json")
        x = vp.case("dense_native", restore(folder, arm), meta)["joining"]
        data[arm] = inputs(x)
    due, a, u = data["base"]
    other, b, v = data["opt"]
    check(due == other and len(due) == 320, "same original schedule")
    intervals = {key: limits([a, b], service) for key, service in (("base", u), ("opt", v))}
    ids = [i for i in range(len(due)) if i % 16 < 10]
    check(len(ids) == 200, "all nonempty origin blocks")
    out = {}
    for s in (6, 8):
        rows = {}
        sets = {}
        for key, (early, late) in intervals.items():
            def arrivals(ends):
                return {i for i in ids if ends[i+6] <= due[i] + s * 10**9}
            high = arrivals(early)
            low = arrivals(late)
            check(low <= high, "timely for every bracketed release")
            rows[key] = dict(min_timely=len(low) * 256, max_timely=len(high) * 256,
                             earliest_duration_ns=early[-1]-due[0], latest_duration_ns=late[-1]-due[0])
            sets[key] = low, high
        low0, high0 = sets["base"]
        low1, high1 = sets["opt"]
        rows.update(guaranteed_gained=256*len(low1-high0), guaranteed_lost=256*len(low0-high1),
                    conservative_net_min=256*(len(low1)-len(high0)),
                    conservative_net_max=256*(len(high1)-len(low0)))
        out[f"{s}s"] = rows
    return dict(clocks="planned inclusion to depth-six completion", sensitivity=out, finite=finite())


if __name__ == "__main__":
    sys.stdout.buffer.write(compact(finite() if sys.argv[1:] == ["--finite"] else report()))
