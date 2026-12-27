#!/usr/bin/env python3
"""Reproduce the independent oracle integer differential review.

This executes a Python transcription against Python's unbounded integer ratio.
It does not compile Rust, run a crate, or certify Rust compiler behavior.
Large integer parameters are decimal strings to avoid JSON consumer precision loss.
"""
import argparse
import hashlib
import json
import platform
import random
from pathlib import Path


def run(parameters):
    cap = parameters["cap_bps"]
    width = parameters["integer_width_bits"]
    unsigned_max = (1 << width) - 1
    signed_min = -(1 << (width - 1))
    signed_max = (1 << (width - 1)) - 1
    stats = {
        "cases": 0,
        "overflow_fallback_cases": 0,
        "max_fallback_comparisons": 0,
        "mismatches": 0,
        "case_groups": {}
    }

    def implementation(value, baseline):
        if value == baseline:
            return 0
        if baseline == 0:
            return cap
        difference, denominator = abs(value - baseline), abs(baseline)
        if difference >= denominator:
            return cap
        product = difference * cap
        if product <= unsigned_max:
            answer = product // denominator
            assert 0 <= answer < cap
            return answer

        stats["overflow_fallback_cases"] += 1
        whole, remainder = divmod(denominator, cap)
        lower, upper, comparisons = 0, cap - 1, 0
        while lower < upper:
            candidate = lower + (upper - lower + 1) // 2
            first, residual = whole * candidate, remainder * candidate
            assert 0 < candidate < cap
            assert first <= denominator and residual < cap * cap
            threshold = first + (residual + cap - 1) // cap
            assert threshold <= denominator <= (1 << (width - 1))
            assert first <= unsigned_max and residual <= unsigned_max
            assert threshold <= unsigned_max
            if difference >= threshold:
                lower = candidate
            else:
                upper = candidate - 1
            comparisons += 1
            assert comparisons <= 14
        stats["max_fallback_comparisons"] = max(
            stats["max_fallback_comparisons"], comparisons
        )
        return lower

    def verify(value, baseline):
        assert signed_min <= value <= signed_max
        assert signed_min <= baseline <= signed_max
        if value == baseline:
            expected = 0
        elif baseline == 0:
            expected = cap
        else:
            # Independent reference: calculate the full unlimited-precision
            # product, divide, then cap. No decomposed products or binary search.
            expected = min(cap, abs(value - baseline) * cap // abs(baseline))
        actual = implementation(value, baseline)
        if actual != expected:
            stats["mismatches"] += 1
            raise AssertionError((value, baseline, actual, expected))
        stats["cases"] += 1

    values = [int(value) for value in parameters["special_values_decimal"]]
    for value in values:
        for baseline in values:
            verify(value, baseline)
    stats["case_groups"]["special_values"] = stats["cases"]

    before = stats["cases"]
    small = parameters["exhaustive_small_range"]
    for value in range(small["minimum"], small["maximum"] + 1):
        for baseline in range(small["minimum"], small["maximum"] + 1):
            verify(value, baseline)
    stats["case_groups"]["small_exhaustive"] = stats["cases"] - before

    before = stats["cases"]
    bps_range = parameters["basis_point_range"]
    for raw_denominator in parameters["boundary_denominators_decimal"]:
        denominator = int(raw_denominator)
        for bps in range(bps_range["minimum"], bps_range["maximum"] + 1):
            threshold = (denominator * bps + cap - 1) // cap
            for neighbor in parameters["threshold_neighbor_offsets"]:
                difference = threshold + neighbor
                if difference < 0:
                    continue
                for baseline_sign in parameters["baseline_signs"]:
                    baseline = baseline_sign * denominator
                    for difference_sign in parameters["value_difference_signs"]:
                        value = baseline + difference_sign * difference
                        if signed_min <= baseline <= signed_max and signed_min <= value <= signed_max:
                            verify(value, baseline)
    stats["case_groups"]["basis_point_boundaries"] = stats["cases"] - before

    before = stats["cases"]
    rng = random.Random(parameters["seed"])
    for _ in range(parameters["random_pairs"]):
        verify(
            rng.randrange(signed_min, signed_max + 1),
            rng.randrange(signed_min, signed_max + 1)
        )
    stats["case_groups"]["seeded_random_pairs"] = stats["cases"] - before

    for name, expected in parameters["expected_results"].items():
        assert stats[name] == expected, (name, stats[name], expected)
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parameters", type=Path, default=Path(__file__).with_name("parameters.json"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--oracle-source", type=Path, help="Optional reviewed source hash verification; source is not executed.")
    args = parser.parse_args()
    parameters_bytes = args.parameters.read_bytes()
    parameters = json.loads(parameters_bytes)
    source_checked = False
    if args.oracle_source:
        actual_hash = hashlib.sha256(args.oracle_source.read_bytes()).hexdigest()
        assert actual_hash == parameters["reviewed_source"]["sha256"], actual_hash
        source_checked = True
    result = {
        "schema": "independent-oracle-integer-differential-result-v1",
        "result": "PASS",
        "scope": parameters["scope"],
        **run(parameters),
        "seed": parameters["seed"],
        "python_version": platform.python_version(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "parameters_sha256": hashlib.sha256(parameters_bytes).hexdigest(),
        "reviewed_source": parameters["reviewed_source"],
        "reviewed_source_hash_checked": source_checked,
        "reference": "min(10000, abs(value-baseline)*10000//abs(baseline)) with equal-input and zero-baseline rules",
        "crate_compiled_or_executed": False
    }
    rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(rendered)
    print(rendered, end="")


if __name__ == "__main__":
    main()
