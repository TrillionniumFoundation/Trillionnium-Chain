#!/usr/bin/env python3
"""Finite exact-arithmetic sanity check for an assumed adaptive Bernoulli model.

No node, chain, cryptographic ticket, adversarial strategy, network, or resource
cost is executed. This is not the proof of the infinite-horizon theorem.
"""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

DEPTH = 12
PROBABILITIES = (F(1, 2), F(1, 4), F(3, 8), F(5, 16), F(7, 32))
Z = (F(3, 2), F(2), F(2, 3), F(1, 2))
WEIGHTS = (F(1, 4),) * 4
DELTA = F(1, 20)
N = 1 << 256

def ratio(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator)}

def run():
    # The next probability uses only depth and already observed history.
    # This is deliberately not claimed to implement the chain retarget rule.
    levels = [{"mass": F(0), "means": [F(0) for _ in Z], "nodes": 0}
              for _ in range(DEPTH + 1)]
    hit_mass = [F(0) for _ in Z]
    stopped_means = [F(0) for _ in Z]
    union_mass = F(0)
    mix_hit_mass = F(0)
    mix_stopped_mean = F(0)
    normalizations = 0
    target_arithmetic_checks = 0

    def visit(depth, ones, last, mass, values, stopped, union_hit, mix_stopped):
        nonlocal union_mass, mix_hit_mass, mix_stopped_mean
        nonlocal normalizations, target_arithmetic_checks
        level = levels[depth]
        level["mass"] += mass
        level["nodes"] += 1
        for j, value in enumerate(values):
            level["means"][j] += mass * value
        stopped = tuple(old if old is not None else
                        (v if v >= 1 / DELTA else None)
                        for old, v in zip(stopped, values))
        union_hit = union_hit or any(
            v >= 1 / (DELTA * w) for v, w in zip(values, WEIGHTS))
        mixture = sum(w * v for w, v in zip(WEIGHTS, values))
        if mix_stopped is None and mixture >= 1 / DELTA:
            mix_stopped = mixture
        if depth == DEPTH:
            for j, (v, stop) in enumerate(zip(values, stopped)):
                if stop is not None:
                    hit_mass[j] += mass
                stopped_means[j] += mass * (v if stop is None else stop)
            if union_hit:
                union_mass += mass
            if mix_stopped is not None:
                mix_hit_mass += mass
            mix_stopped_mean += mass * (
                mixture if mix_stopped is None else mix_stopped)
            return
        p = PROBABILITIES[(depth + ones + 2 * last) % len(PROBABILITIES)]
        w = p.denominator // p.numerator
        d = N * p.numerator // p.denominator
        assert F(d, N) == p and 1 <= d - 1 <= (N // 2 - 1)
        assert N // d == w
        target_arithmetic_checks += 1
        factors = []
        for z in Z:
            denom = 1 - p + p * z ** w
            failure, success = 1 / denom, z ** w / denom
            assert (1 - p) * failure + p * success == 1
            factors.append((failure, success))
            normalizations += 1
        for x, chance in ((0, 1 - p), (1, p)):
            child = tuple(v * factors[j][x] for j, v in enumerate(values))
            visit(depth + 1, ones + x, x, mass * chance, child,
                  stopped, union_hit, mix_stopped)

    visit(0, 0, 0, F(1), (F(1),) * len(Z),
          (None,) * len(Z), False, None)
    assert sum(WEIGHTS) == 1
    assert all(row["mass"] == 1 and all(x == 1 for x in row["means"])
               for row in levels)
    assert all(x == 1 for x in stopped_means) and mix_stopped_mean == 1
    assert all(x <= DELTA for x in hit_mass)
    assert union_mass <= DELTA and mix_hit_mass <= DELTA
    assert levels[-1]["nodes"] == 2 ** DEPTH
    assert target_arithmetic_checks == 2 ** DEPTH - 1
    return {
        "schema": "TRNM-CONDITIONAL-CREDIT-TIMEUNIFORM-EXACT-CONTROL-V1",
        "result": "PASS",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "depth": DEPTH,
        "leaf_paths": levels[-1]["nodes"],
        "all_nodes": sum(x["nodes"] for x in levels),
        "nodewise_factor_normalizations": normalizations,
        "target_arithmetic_checks": target_arithmetic_checks,
        "probabilities": [ratio(p) for p in PROBABILITIES],
        "z_grid": [ratio(z) for z in Z],
        "weights": [ratio(w) for w in WEIGHTS],
        "delta": ratio(DELTA),
        "each_level_probability_mass_and_each_martingale_mean_exactly_one": True,
        "component_stopped_means_exactly_one": True,
        "mixture_stopped_mean_exactly_one": True,
        "component_crossing_probabilities": [ratio(x) for x in hit_mass],
        "allocated_grid_union_crossing_probability": ratio(union_mass),
        "mixture_crossing_probability": ratio(mix_hit_mass),
        "finite_model_only": True,
        "infinite_horizon_theorem_proved_by_enumeration": False,
        "actual_retarget_reachability_validated": False,
        "actual_ticket_distribution_validated": False,
        "physical_cost_or_delivered_progress_validated": False,
        "network_or_adversarial_execution_performed": False,
        "quantum_claim": False,
        "production_qualification_changed": False,
    }

if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
