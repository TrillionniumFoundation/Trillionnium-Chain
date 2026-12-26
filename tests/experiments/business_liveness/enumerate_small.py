"""Independent small histories. No Rust, external modules or consensus changes."""
from itertools import product, combinations_with_replacement
from bounds import (advance, credit, depth_bound, guaranteed, high_only, need,
                    observation, require)

DEMAND = ((1, 1), (1, 3), (2, 2))
CAPS = ((0, 0), (1, 2), (2, 2), (2, 3), (3, 4), (4, 5))


def prefixes():
    for length in (1, 2, 3):
        yield from product(DEMAND, repeat=length)


def options(groups, cap):
    """All affordable endpoints, including voluntary deferral."""
    result = {}
    for begin in range(len(groups)+1):
        result[begin] = {end for end in range(begin, len(groups)+1)
                         if all(sum(g[i] for g in groups[begin:end]) <= cap[i]
                                for i in (0, 1))}
    return result


def arbitrary():
    checked = 0
    for groups in prefixes():
        fits = {cap: options(groups, cap) for cap in CAPS}
        for schedule in product(CAPS, repeat=3):
            possible = {0}
            end = 0
            for cap in schedule:
                possible = set.union(*(fits[cap][k] for k in possible))
                end = advance(groups, end, cap)
                require(end == max(possible), "better ordered schedule")
                checked += 1
    return checked


def windows():
    cases = schedules = improved = 0
    high = (3, 4)
    for groups in prefixes():
        fits = {cap: options(groups, cap) for cap in CAPS}
        for width in (1, 2, 3):
            # Even a single high per width advances at least one group.
            horizon = len(groups) * width
            all_patterns = list(product((0, 1), repeat=horizon))
            for quota in range(1, width+1):
                legal = [bits for bits in all_patterns if all(
                    sum(bits[i:i+width]) >= quota for i in range(horizon-width+1))]
                coarse = high_only(need(groups, high), width, quota)
                for low in CAPS[:4]:
                    latest = 0
                    for bits in legal:
                        k = 0
                        for h, bit in enumerate(bits, 1):
                            k = max(fits[(low, high)[bit]][k])
                            if k == len(groups):
                                break
                        require(k == len(groups), "missed window deadline")
                        latest = max(latest, h)
                    require(guaranteed(groups, low, high, width, quota) == latest,
                            "tight service window")
                    require(latest <= coarse, "high-only bound")
                    if low == (0, 0):
                        require(latest == coarse, "no-service tightness")
                    improved += int(latest < coarse)
                    cases += 1
                    schedules += len(legal)
    return {"cases": cases, "complete_patterns": schedules, "strict_improvements": improved}


def work():
    vectors = prefixes_checked = thresholds = 0
    for m, delta, width in product((1, 2), range(3), (1, 2, 3)):
        upper = m + delta
        for total in range(width*m, width*upper+1):
            # Six terms end on a window boundary for each width here.
            valid = [v for v in product(range(m, upper+1), repeat=6)
                     if all(sum(v[i:i+width]) >= total for i in range(7-width))]
            vectors += len(valid)
            floors = [min(sum(v[:d]) for v in valid) for d in range(7)]
            for d, floor in enumerate(floors):
                require(credit(d, m, upper, width, total) == floor, "credit bound")
                prefixes_checked += 1
            for k in (0, 2, 6):
                for amount in range(1, 6*m+1):
                    worst = max(next(d for d in range(k, 7) if sum(v[:d]) >= amount)
                                for v in valid)
                    require(depth_bound(k, 1, amount, m, upper, width, total) == worst,
                            "work threshold")
                    thresholds += 1
    return {"admissible_vectors": vectors, "minima": prefixes_checked, "thresholds": thresholds}


def receivers():
    count = cases = 0
    for h, step, x, y, path, skew in product((1, 2, 3), (1, 2), (1, 2), (1, 2),
                                            (0, 1), (0, 3)):
        latest = 0
        services = tuple(product(range(1, x+1), range(1, y+1),
                                 sorted({0, path}), sorted({0, skew})))
        for released in combinations_with_replacement(range(h*step+1), h):
            if any(t > step*i for i, t in enumerate(released, 1)):
                continue
            for parts in product(services, repeat=h):
                wire = active = 0
                for t, (tx, validate, latency, clock) in zip(released, parts):
                    wire = max(wire, t) + tx
                    active = max(active, wire + latency, t + clock) + validate
                latest = max(latest, active)
                count += 1
        require(latest == observation(h, 0, step, x, path, skew, y, 0), "receiver deadline")
        cases += 1
    return {"cases": cases, "service_and_release_vectors": count}


def run():
    return dict(arbitrary_prefix_checks=arbitrary(), service=windows(),
                work=work(), ordered_receiver=receivers())


if __name__ == "__main__":
    import json
    print(json.dumps(run(), sort_keys=True))
