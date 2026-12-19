#!/usr/bin/env python3
"""Finite-field noise reference: exact formulas and exhaustive small instances.

This is a conditional mathematical observation. It executes no PoN node, SHA-256
security game, mining benchmark, consensus protocol, or production activation.
"""
from collections import Counter
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path
import sys
import time

def full_rank_probability(q, r):
    result = Fraction(1)
    for j in range(1, r + 1):
        result *= 1 - Fraction(1, q ** j)
    return result

def invertible(values, q, r):
    rows = [list(values[i*r:(i+1)*r]) for i in range(r)]
    for col in range(r):
        pivot = next((i for i in range(col, r) if rows[i][col] % q), None)
        if pivot is None:
            return False
        rows[col], rows[pivot] = rows[pivot], rows[col]
        inv = pow(rows[col][col], -1, q)
        for i in range(col + 1, r):
            factor = rows[i][col] * inv % q
            for j in range(col, r):
                rows[i][j] = (rows[i][j] - factor * rows[col][j]) % q
    return True

def enumerate_case(q, r):
    matrices = list(itertools.product(range(q), repeat=r*r))
    total = len(matrices)
    inverse_flags = {matrix: invertible(matrix, q, r) for matrix in matrices}
    columns = [tuple(tuple(matrix[k*r+j] for k in range(r)) for j in range(r))
               for matrix in matrices]
    counts = Counter()
    for left in matrices:
        rows = [left[i*r:(i+1)*r] for i in range(r)]
        for right_columns in columns:
            product = tuple(sum(x*y for x, y in zip(row, col)) % q
                            for row in rows for col in right_columns)
            counts[product] += 1
    assert sum(counts.values()) == total*total
    uniform_full_rank = Fraction(sum(inverse_flags.values()), total)
    product_full_rank = Fraction(sum(count for matrix, count in counts.items()
                                     if inverse_flags[matrix]), total*total)
    phi = full_rank_probability(q, r)
    lower = phi*(1-phi)
    tv = Fraction(sum(abs(counts[matrix]-total) for matrix in matrices),
                  2*total*total)
    assert uniform_full_rank == phi
    assert product_full_rank == phi*phi
    assert tv >= lower
    return {"q": q, "r": r, "matrices": total, "matrix_pairs": total*total,
            "uniform_full_rank": str(uniform_full_rank),
            "product_full_rank": str(product_full_rank),
            "full_rank_event_tv_lower_bound": str(lower),
            "enumerated_total_variation": str(tv),
            "all_exact_equalities_checked": True}

def main():
    output = Path(sys.argv[1])
    prereg_path = Path(sys.argv[2])
    source = Path(__file__).read_bytes()
    prereg_bytes = prereg_path.read_bytes()
    prereg = json.loads(prereg_bytes)
    assert hashlib.sha256(source).hexdigest() == prereg["reference_source_sha256"]
    cases = [tuple(case) for case in prereg["exhaustive_cases"]]
    assert cases == [(2,1),(3,1),(5,1),(2,2),(3,2),(5,2),(2,3)]
    wall = time.perf_counter_ns()
    cpu = time.process_time_ns()
    observations = [enumerate_case(q, r) for q, r in cases]
    cpu_elapsed = time.process_time_ns() - cpu
    wall_elapsed = time.perf_counter_ns() - wall
    q, r = 4294967291, 8
    phi = full_rank_probability(q, r)
    lower = phi*(1-phi)
    with localcontext() as ctx:
        ctx.prec = 80
        dphi = Decimal(phi.numerator)/Decimal(phi.denominator)
        dlower = Decimal(lower.numerator)/Decimal(lower.denominator)
        approximate_negative_log2 = -(dlower.ln()/Decimal(2).ln())
    assert Path(__file__).read_bytes() == source
    assert prereg_path.read_bytes() == prereg_bytes
    result = {
        "schema": "trnm.pon-finite-noise-math-observation.v1",
        "status": "CONDITIONAL_EXACT_FORMULA_AND_SMALL_ENUMERATIONS_PASS",
        "reference_source_sha256": hashlib.sha256(source).hexdigest(),
        "preregistration_sha256": hashlib.sha256(prereg_bytes).hexdigest(),
        "production_source": prereg["production_source"],
        "source_unchanged": True,
        "cases": observations,
        "total_enumerated_pairs": sum(row["matrix_pairs"] for row in observations),
        "enumeration_process_cpu_ns": cpu_elapsed,
        "enumeration_wall_ns": wall_elapsed,
        "current_parameter_formula": {
            "q": q, "r": r,
            "phi_formula": "product(j=1..r, 1-q^(-j))",
            "uniform_tile_full_rank_probability_exact": str(phi),
            "uniform_tile_full_rank_probability_decimal": str(dphi),
            "product_tile_full_rank_probability_exact": str(phi*phi),
            "statistical_tv_lower_bound_exact": str(lower),
            "statistical_tv_lower_bound_decimal": str(dlower),
            "negative_log2_of_statistical_lower_bound_approx": str(approximate_negative_log2)
        },
        "assumptions": prereg["assumptions"],
        "interpretation": [
            "For independent uniform square factors L,R, invertibility of LR is equivalent to invertibility of both factors.",
            "The full-rank event witnesses total variation at least phi*(1-phi) from a uniform square matrix.",
            "This is a marginal-noise refinement obligation; it is not a PoN forgery, a profitable shortcut, or a whole-system security-bit estimate.",
            "The small enumerations validate the finite reference independently of the closed-form event calculation; they do not establish an adversarial SHA-256 model."
        ],
        "whole_chain_security_bits": None,
        "hardness_qualified": False,
        "production_activation": False
    }
    with output.open("x") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps({"status": result["status"],
                      "total_enumerated_pairs": result["total_enumerated_pairs"],
                      "tv_lower_bound_decimal": str(dlower),
                      "source_sha256": result["reference_source_sha256"],
                      "output_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
                      "wall_seconds": wall_elapsed/1e9}))

if __name__ == "__main__":
    main()
