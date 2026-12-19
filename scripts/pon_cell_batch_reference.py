#!/usr/bin/env python3
"""Exact finite arithmetic for a conditional Cell batch-efficiency objective.

This program imports no project or ML code, uses no network, and does not
calibrate real costs, utility gains, interactions, or execution deadlines.
"""
from __future__ import annotations

import argparse
from fractions import Fraction as F
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import resource
import sys
import time


def positive_cap(g: F, b: F, maximum: int) -> int:
    assert g > 0 and b >= 0 and maximum >= 1
    if b == 0:
        return maximum
    ratio = 2 * g / b
    ceiling = -(-ratio.numerator // ratio.denominator)
    return min(maximum, ceiling)


def utility(m: int, g: F, b: F) -> F:
    return m * g - b * m * (m - 1) / 2


def cost(m: int, c0: F, c1: F, c2: F) -> F:
    return c0 + c1 * m + c2 * m * m


def adjacent_numerator(m: int, g: F, b: F, c0: F, c1: F, c2: F) -> F:
    a, d = g + b / 2, b / 2
    q = a * c2 + d * c1
    return g * c0 - b * c0 * m - q * m * (m + 1)


def choose_batch(g: F, b: F, c0: F, c1: F, c2: F, maximum: int) -> tuple[int, int]:
    assert g > 0 and b >= 0 and c0 > 0 and c1 >= 0 and c2 >= 0
    cap = positive_cap(g, b, maximum)
    if cap == 1:
        return 1, 0
    calls = 1
    if adjacent_numerator(cap - 1, g, b, c0, c1, c2) > 0:
        return cap, calls
    lo, hi = 1, cap - 1
    while lo < hi:
        middle = (lo + hi) // 2
        calls += 1
        if adjacent_numerator(middle, g, b, c0, c1, c2) <= 0:
            hi = middle
        else:
            lo = middle + 1
    return lo, calls


def text_fraction(value: F) -> str:
    return f"{value.numerator}/{value.denominator}"


def run(output: Path) -> dict:
    start = time.monotonic_ns()
    gains = (F(1, 16), F(1, 4), F(1), F(4))
    interactions = (F(0), F(1, 64), F(1, 4), F(2))
    fixed = (F(1, 4), F(1), F(16))
    linear = (F(0), F(1, 4), F(4))
    quadratic = (F(0), F(1, 16), F(1))
    maxima = (1, 2, 3, 8, 32, 128)
    stats = dict(cases=0, feasible_integer_batches=0, adjacent_identities=0,
                 selection_mismatches=0, positive_cap_mismatches=0,
                 adjacent_identity_mismatches=0, nonmaximal_selected_batches=0,
                 tied_optimum_cases=0, max_adjacent_search_evaluations=0)
    rows = bytearray()
    examples = {}
    for case_id, parameters in enumerate(itertools.product(
            gains, interactions, fixed, linear, quadratic, maxima)):
        g, b, c0, c1, c2, maximum = parameters
        cap = positive_cap(g, b, maximum)
        legal = [m for m in range(1, maximum + 1) if utility(m, g, b) > 0]
        if legal != list(range(1, cap + 1)):
            stats["positive_cap_mismatches"] += 1
        scores = [(m, utility(m, g, b) / cost(m, c0, c1, c2)) for m in legal]
        optimum = max(value for _, value in scores)
        maximizers = [m for m, value in scores if value == optimum]
        selected, calls = choose_batch(g, b, c0, c1, c2, maximum)
        if selected != min(maximizers):
            stats["selection_mismatches"] += 1
        for m in range(1, cap):
            direct = utility(m + 1, g, b) * cost(m, c0, c1, c2)
            direct -= utility(m, g, b) * cost(m + 1, c0, c1, c2)
            if direct != adjacent_numerator(m, g, b, c0, c1, c2):
                stats["adjacent_identity_mismatches"] += 1
            stats["adjacent_identities"] += 1
        stats["cases"] += 1
        stats["feasible_integer_batches"] += cap
        stats["nonmaximal_selected_batches"] += selected < cap
        stats["tied_optimum_cases"] += len(maximizers) > 1
        stats["max_adjacent_search_evaluations"] = max(
            stats["max_adjacent_search_evaluations"], calls)
        row = [case_id, *[text_fraction(v) for v in parameters[:-1]], maximum,
               cap, selected, maximizers, text_fraction(utility(selected, g, b)),
               text_fraction(cost(selected, c0, c1, c2)), text_fraction(optimum), calls]
        rows.extend((json.dumps(row, separators=(",", ":")) + "\n").encode())
        if selected < cap and b > 0 and "bounded_interaction" not in examples:
            examples["bounded_interaction"] = row
        if selected < cap and b == 0 and "quadratic_cost_only" not in examples:
            examples["quadratic_cost_only"] = row
        if len(maximizers) > 1 and "smallest_batch_tie" not in examples:
            examples["smallest_batch_tie"] = row
    assert stats["cases"] == 2592
    assert all(stats[key] == 0 for key in (
        "selection_mismatches", "positive_cap_mismatches", "adjacent_identity_mismatches"))
    output.mkdir(parents=True, exist_ok=False)
    packed = gzip.compress(bytes(rows), compresslevel=9, mtime=0)
    (output / "ALL_CASES_V1.jsonl.gz").write_bytes(packed)
    result = {
        "schema": "trnm.research.conditional-cell-batch-exact-arithmetic.v1",
        "status": "PASS_FINITE_EXACT_RATIONAL_DOMAIN",
        "domain": {
            "g": list(map(text_fraction, gains)),
            "b": list(map(text_fraction, interactions)),
            "c0": list(map(text_fraction, fixed)),
            "c1": list(map(text_fraction, linear)),
            "c2": list(map(text_fraction, quadratic)), "M": list(maxima)},
        "stats": stats, "examples": examples,
        "canonical_rows": {"bytes": len(rows), "sha256": hashlib.sha256(rows).hexdigest(),
                           "framing": "compact JSON LF; case_id,g,b,c0,c1,c2,M,positive_cap,selected,maximizers,lower_utility,cost,ratio,search_calls; fractions numerator/denominator"},
        "gzip": {"file": "ALL_CASES_V1.jsonl.gz", "bytes": len(packed),
                 "sha256": hashlib.sha256(packed).hexdigest()},
        "observation": {"elapsed_ns": time.monotonic_ns() - start,
                        "ru_maxrss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                        "platform": sys.platform, "python": sys.version.split()[0]},
        "limitations": ["Hypothetical rational coefficients; no real Cell calibration",
                        "Optimizes a conservative finite scalar objective, not actual global NDU or network throughput",
                        "No project code, ML, protocol execution, or security qualification"]}
    (output / "RESULT_V1.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.out), sort_keys=True))
