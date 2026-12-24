"""Arithmetic and local pipe accounting for the frozen deletion benchmark."""
from dataclasses import asdict, dataclass, fields
from fractions import Fraction
from math import comb
import random
import statistics


N = 109
SAMPLE = 27
SEEDS = (20261224, 20261225, 20261226)
METHODS = ("rebuild", "subtract", "share")
PLAN = "5b4adf3408363afd6675b78e48db125aa409cf2e"
PROTOCOL = "9bce9d2c9b7e2ecca95f0d988da07a2928adb8f344acd0601217833c00d2729e"


def check(condition, message):
    if not condition:
        raise ValueError(message)


@dataclass(frozen=True)
class Meter:
    analyst_ns: int = 0
    children_us: int = 0
    wall_ns: int = 0
    stdin_bytes: int = 0
    stdout_bytes: int = 0
    stat_calls: int = 0
    stat_rows: int = 0
    replay_calls: int = 0
    replay_rows: int = 0

    def __post_init__(self):
        for f in fields(self):
            value = getattr(self, f.name)
            check(type(value) is int and value >= 0, "negative or non-integer counter")

    def __add__(self, other):
        return Meter(*(getattr(self, f.name) + getattr(other, f.name) for f in fields(self)))

    def __sub__(self, other):
        return Meter(*(getattr(self, f.name) - getattr(other, f.name) for f in fields(self)))

    @property
    def cpu_ns(self):
        return self.analyst_ns + 1000*self.children_us

    @property
    def pipe_bytes(self):
        return self.stdin_bytes + self.stdout_bytes


def quarter_prefix(prefixes, baseline, extra=Meter()):
    """Both limits. A positive prefix includes any fixed charges in extra."""
    check(baseline.cpu_ns > 0 and baseline.pipe_bytes > 0, "zero rebuild cost")
    previous, count = Meter(), 0
    for p in prefixes:
        p - previous  # Fail if any cumulative counter moved backwards.
        previous = p
        debit = p + extra
        if 4*debit.cpu_ns <= baseline.cpu_ns and 4*debit.pipe_bytes <= baseline.pipe_bytes:
            count += 1
    return count


def miss_probability(population, sampled, fixed_errors):
    check(all(type(n) is int for n in (population, sampled, fixed_errors))
          and 0 < population and 0 <= sampled <= population and 0 <= fixed_errors <= population,
          "bad sample design")
    return Fraction(comb(population-fixed_errors, sampled), comb(population, sampled))


def order(seed):
    ids = list(range(N))
    random.Random(seed).shuffle(ids)
    return ids


def matches(reference, observed, sample):
    check(len(reference) == len(observed) == N and len(set(sample)) == len(sample) > 0
          and all(type(i) is int and 0 <= i < N for i in sample), "bad local comparison")
    return all(reference[i] == observed[i] for i in sample)


def controls(reference, permutation):
    # A single flipped byte of one transient selected prediction stream.
    check(sorted(permutation) == list(range(N)), "incomplete challenge")
    for index, missed in ((0, False), (SAMPLE, True)):
        changed = list(reference)
        i = permutation[index]
        old = changed[i]
        changed[i] = bytes([old[0] ^ 1]) + old[1:]
        check(matches(reference, changed, permutation[:SAMPLE]) == missed
              and not matches(reference, changed, permutation), "fault control")
    return dict(checked_error_detected=True, skipped_error_missed=True, both_detected_by_census=True)


def replay_plan(test, head):
    """One representative for each distinct applicable input, with an inverse map."""
    side = {"reference": None, "after_user": 0, "after_tool": 1}[head]
    rows, index, active, take = [], {}, [], []
    for i, row in enumerate(test):
        if side is not None and row.x[0] != side:
            continue
        if row.x not in index:
            index[row.x] = len(rows)
            rows.append(row)
        active.append(i)
        take.append(index[row.x])
    check(rows, "no active test rows")
    return rows, active, take


def costs(prefixes, rebuild, cold=Meter()):
    check(len(prefixes) == N, "incomplete census")
    return dict(first_27=asdict(prefixes[SAMPLE-1]), all_109=asdict(prefixes[-1]),
                warm_prefix=quarter_prefix(prefixes, rebuild),
                cold_prefix=quarter_prefix(prefixes, rebuild, cold))


def summary(rounds):
    """A cache is charged once per cold path. Common panel preparation is separate."""
    check([r["seed"] for r in rounds] == list(SEEDS), "missing round")

    def band(values):
        return dict(median=statistics.median(values), low=min(values), high=max(values))

    def rates(totals):
        return {k: band([getattr(m, k) for m in totals]) for k in ("cpu_ns", "wall_ns", "pipe_bytes")}

    result = {k: rates([Meter(**r[k]) for r in rounds]) for k in ("prepare", "build_cache")}
    for method in METHODS:
        values = [r["methods"][method] for r in rounds]
        for scenario in (("cold",) if method == "rebuild" else ("cold", "warm")):
            fixed = [Meter(**r["build_cache"]) if scenario == "cold" and method != "rebuild"
                     else Meter() for r in rounds]
            key = method + "_" + scenario
            result[key] = {"quarter_prefix": band([v[scenario+"_prefix"] for v in values])}
            for size in ("first_27", "all_109"):
                result[key][size] = rates([cost + Meter(**v[size])
                                           for cost, v in zip(fixed, values, strict=True)])
    return result
