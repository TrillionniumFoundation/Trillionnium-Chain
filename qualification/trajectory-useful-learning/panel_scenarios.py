"""Arithmetic sensitivity of one frozen historical panel. Never creates groups.

A multiplier scales statistics of an empirical distribution. It adds no data,
makes no independence claim, and cannot be supplied as a gate receipt.
"""
import argparse
from decimal import Decimal, localcontext
from fractions import Fraction
import json
from math import prod

import replay_cell_panel as panel_io
import useful_learning_gate as gate


HISTORICAL_PANEL = "06c71ef75ca75dd7593a7263d5c3db45caa6656e292266ab6dffaed77cbe8128"
ALPHA = Fraction(1, 160)


def paired_ppm(row, reference):
    """Independent calculation from hit counts, with exact and adverse rounding."""
    n = len(row["target"])
    accuracy = {}
    for model in (reference, "candidate"):
        hits = sum(x == y for x, y in zip(row[model], row["target"], strict=True))
        accuracy[model] = Fraction(gate.SCALE * hits, n)
    exact = accuracy["candidate"] - accuracy[reference]
    conservative = int(accuracy["candidate"] // 1 + (-accuracy[reference]) // 1)
    gate.require(0 <= exact - conservative < 2, "invalid paired quantization")
    return exact, conservative


def minimum_hoeffding_n(mean_ppm, floor_ppm):
    """Group count at a fixed hypothetical mean, ignoring all capacity limits."""
    margin = Fraction(mean_ppm - floor_ppm, gate.SCALE)
    if margin <= 0:
        return None
    # Decimal.ln is correctly rounded. Enclose it, then finish in exact arithmetic.
    with localcontext() as ctx:
        ctx.prec = 80
        logarithm = Decimal(160).ln()
        lo, hi = logarithm.next_minus(), logarithm.next_plus()
        left, right = (2 * Fraction(x) // (margin * margin) for x in (lo, hi))
    gate.require(left == right, "ambiguous count threshold")
    return max(2, left + 1)


def component_products(changes, floor_ppm):
    """One empirical block per predeclared component. No synthetic observations."""
    gate.integer(floor_ppm, 1 - gate.SCALE, gate.SCALE, "invalid floor")
    gate.require(len(changes) >= 2, "at least two paired groups")
    for change in changes:
        gate.integer(change, -gate.SCALE, gate.SCALE, "invalid difference")
    return tuple(
        prod(1 + Fraction(d - floor_ppm, b * (gate.SCALE + floor_ppm)) for d in changes)
        for b in (1, 2, 4, 8, 16, 32, 64, 128)
    )


def minimum_mixture_blocks(components, limit):
    """First strict crossing within a finite search. Compare exact rationals."""
    gate.integer(limit, 0, gate.MAX_GROUPS_PER_TRIAL, "invalid block limit")
    gate.require(len(components) == 8 and min(components) >= 0, "invalid mixture")

    def above(k):
        return sum(value ** k for value in components) * ALPHA > len(components)

    if limit == 0 or max(components) <= 1:
        return None
    # The sum of powers is discretely convex and starts below the threshold.
    lo, hi = 0, 1
    while not above(hi):
        if hi == limit:
            return None
        lo, hi = hi, min(limit, hi * 2)
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if above(mid):
            hi = mid
        else:
            lo = mid
    gate.require(above(hi) and not above(hi - 1), "nonminimal crossing")
    return hi


def group_capacity(known_sources):
    gate.integer(known_sources, 0, gate.MAX_EXPOSURE_ROOTS, "invalid exposure count")
    return min(gate.MAX_GROUPS_PER_TRIAL, (gate.MAX_EXPOSURE_ROOTS - known_sources) // 2)


def _joint(rows, key):
    strata = {}
    for row in rows:
        if row[key] is None:
            return None
        name = row["stratum"]
        count, blocks = strata.get(name, (row["observed_groups"], 0))
        strata[name] = (count, max(blocks, row[key]))
    separate = sum(count * blocks for count, blocks in strata.values())
    shared = max(blocks for _, blocks in strata.values())
    return dict(separate_stratum_groups=separate, same_multiplier=shared,
                same_multiplier_groups=shared * sum(count for count, _ in strata.values()))


def describe(panel):
    # The unchanged original panel alone is validated. No scaled data enter this call.
    original = panel_io.replay(panel, {"panel": HISTORICAL_PANEL})
    known = len(panel["training"]) + len(panel["calibration"])
    capacity = group_capacity(known)
    results = []
    for check in original["checks"]:
        name = check["stratum"]
        floor = check["minimum_gain_ppm"]
        arm = check["reference"]
        pairs = [paired_ppm(g, arm) for g in panel["groups"] if g["stratum"] == name]
        n = len(pairs)
        exact, changes = zip(*pairs, strict=True)
        mean = Fraction(sum(changes), n)
        gate.require(Fraction(check["alpha"]) == ALPHA and n == check["groups"],
                     "comparison context changed")
        gate.require(abs(mean - Fraction(check["mean_gain_ppm"])) < Fraction(1, 10**50),
                     "independent group mean mismatch")
        minimum = minimum_hoeffding_n(mean, floor)
        k = minimum_mixture_blocks(component_products(changes, floor), capacity // n)
        results.append(dict(stratum=name, reference=arm, observed_groups=n,
                            wins=sum(x > 0 for x in exact), ties=sum(x == 0 for x in exact),
                            losses=sum(x < 0 for x in exact),
                            mean_ppm_fraction=str(mean), exact_mean_ppm_fraction=str(sum(exact) / n),
                            minimum_gain_ppm=floor, hoeffding_groups_at_constant_mean=minimum,
                            hoeffding_blocks=None if minimum is None else (minimum + n - 1) // n,
                            mixture_blocks_within_individual_cap=k))
    return dict(schema="chain.cell-panel-sensitivity.v1", source_panel=HISTORICAL_PANEL,
                alpha=str(ALPHA), groups_reported=len(panel["groups"]), known_sources=known,
                new_groups_observed=0, group_capacity_before_challenge=capacity,
                comparisons=results, joint_hoeffding=_joint(results, "hoeffding_blocks"),
                joint_mixture=_joint(results, "mixture_blocks_within_individual_cap"),
                scope="descriptive arithmetic only; no independent evidence or gate decision")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel")
    args = parser.parse_args()
    try:
        report = describe(panel_io.load_json(args.panel))
    except (ValueError, OSError, RecursionError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, sort_keys=True, indent=2))
