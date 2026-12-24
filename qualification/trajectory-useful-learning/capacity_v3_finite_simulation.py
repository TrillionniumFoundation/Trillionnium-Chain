"""Frozen V3F controls. Every prefix observation precedes the next disclosure."""
from fractions import Fraction
from itertools import combinations
import json
from math import sqrt

import numpy as np

import capacity_v3_finite as finite
from capacity_v3_finite_math import FIXED, RANDOM, Finite, PairedPrefix
from capacity_v3_math import BETS, per_comparison
import useful_learning_gate as gate


ALPHA = per_comparison(50_000, 1)
N = 1_000
PATHS = 512
LOOKS = (500, 900, 1_000)
LAWS = ((500_000, 500, False), (500_000, 500, True), (500_000, 550, False),
        (40_000, 575, False), (500_000, 550, True))


def round_number(group):
    return None if group is None else (group + 1) // 2


def run_fixed():
    n = 32_713
    results = {}
    for label, positive, following, last, retention in [
            ("drift", 40_000, -40_000, 0, 0),
            ("severe_negative", 40_000, -gate.SCALE, -gate.SCALE, 0),
            ("positive", 40_000, gate.SCALE, gate.SCALE, 0),
            ("failed_retention", 50_000, 50_000, 50_000, -60_000)]:
        process = PairedPrefix(n, ALPHA, FIXED)
        for i in range(n):
            gain = positive if i < 16_356 else (following if i < n - 1 else last)
            process.observe(gain, gain)
            process.observe(retention, retention)
            if i == 16_355:
                halfway = process.snapshot()
        results[label] = dict(at_16356=halfway, full=process.snapshot(),
                              first_decisive_round=round_number(process.first_decisive))
    return results


def exact_first(sequence):
    # Independent rational product. The pre-draw remaining mean upper bound is
    # (-prefix sum) / remaining for an N=16, floor-zero sign population.
    accounts = [Fraction(1)] * len(BETS)
    total = 0
    for i, sign in enumerate(sequence):
        r = len(sequence) - i
        m = Fraction(-total, r)
        if -1 < m < 1:
            accounts = [a * (1 + (sign - m) / (b * (1 + m)))
                        for b, a in zip(BETS, accounts, strict=True)]
        if ALPHA * sum(accounts) > len(BETS):
            return i + 1
        total += sign
    return None


def evaluate_order(sequence):
    process = Finite(len(sequence), 0, ALPHA, RANDOM)
    for x in sequence:
        process.observe(gate.SCALE * x)
    gate.require(process.evidence == exact_first(sequence), "rational path mismatch")
    gate.require(process.impossible is not None and process.certified is None,
                 "fixed null terminal mismatch")
    return process.evidence


def enumerate_null():
    counts = [0] * 17
    both = either = 0
    for positions in combinations(range(16), 8):
        plus = set(positions)
        sequence = [1 if i in plus else -1 for i in range(16)]
        first = evaluate_order(sequence)
        counts[first or 0] += 1
        reversed_first = evaluate_order([-x for x in sequence])
        both += int(bool(first and reversed_first))
        either += int(bool(first or reversed_first))
    orders = sum(counts)
    ever = orders - counts[0]
    return dict(orders=orders, never=counts[0], first_crossing_counts=counts[1:],
                probability=str(Fraction(ever, orders)), shared_both=ever, shared_either=ever,
                reversed_both=both, reversed_either=either,
                positives_first=evaluate_order([1] * 8 + [-1] * 8))


def interval(count):
    z = 1.959963984540054
    p = count / PATHS
    den = 1 + z**2 / PATHS
    center = (p + z**2 / (2 * PATHS)) / den
    half = z * sqrt((p * (1 - p) + z**2 / (4 * PATHS)) / PATHS) / den
    return dict(count=count, proportion=p,
                wilson95=[0. if not count else center - half, 1. if count == PATHS else center + half])


def evaluate_path(pairs):
    prefix = PairedPrefix(N, ALPHA, RANDOM)
    records = []
    for i, (one, two) in enumerate(pairs, 1):
        prefix.observe(one, two)
        prefix.observe(0, 0)
        if i in LOOKS:
            # The deterministic endpoints use every prefix regardless of mode.
            records.append(dict(rounds=i, ever_joint=prefix.first_joint is not None,
                                current=prefix.current, certified=prefix.current == "certified",
                                ever_gain_evidence=any(a.evidence for a in prefix.arms[:2])))
    return records, prefix.snapshot()


def scenario(index):
    support, positives, reverse = LAWS[index]
    first = [support] * positives + [-support] * (N - positives)
    pairs = list(zip(first, first[::-1] if reverse else first, strict=True))
    seed = 2026122500 + index
    generator = np.random.Generator(np.random.PCG64(seed))
    keys = ["ever_joint", "certified"]
    if positives == N // 2:
        keys.append("ever_gain_evidence")
    tallies = [{name: 0 for name in keys} for _ in LOOKS]
    for _ in range(PATHS):
        order = generator.permutation(N)
        records, _ = evaluate_path(pairs[pos] for pos in order)
        for look, tally in zip(records, tallies, strict=True):
            for name in keys:
                tally[name] += int(look[name])
    looks = [dict(rounds=n, **{key: interval(count) for key, count in tally.items()})
             for n, tally in zip(LOOKS, tallies, strict=True)]
    biased_records, biased_full = evaluate_path(pairs)
    return dict(support_ppm=support, positives=positives, reversed=reverse, seed=seed, looks=looks,
                invalid_parent_positives_first=dict(looks=biased_records, full=biased_full))


def run():
    return dict(schema=finite.NS + "/synthetic-results", protocol=finite.protocol(),
                alpha=str(ALPHA), numpy=np.__version__, paths=PATHS,
                fixed=run_fixed(), exhaustive=enumerate_null(),
                scenarios=[scenario(i) for i in range(len(LAWS))])


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
