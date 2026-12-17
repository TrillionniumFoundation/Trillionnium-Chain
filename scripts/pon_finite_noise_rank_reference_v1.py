#!/usr/bin/env python3
"""Standalone exact rank-stratified product-noise reference.

Only Python standard-library arithmetic and caller-owned output files are used.
No workspace import, node, network, load test or matrix-pair enumeration occurs.
The embedded count functions preserve the prior independent rank-count method.
"""
import argparse
import hashlib
import json
import sys
import time
from decimal import Decimal, localcontext
from fractions import Fraction
from math import prod
from pathlib import Path

PRIOR_INDEPENDENT_SOURCE_SHA256 = "fbac86e65e3bc82256a00762106087c3a39c9c98b1ea3bc90c82c495c374d2c9"
FIELD_ORDERS = (2, 3, 5, 7, 4_294_967_291)
DIMENSIONS = (1, 2, 3, 4, 8, 12)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def decode_fraction(value):
    return Fraction(int(value["numerator"]), int(value["denominator"]))


def gaussian_binomial(n, k, q):
    if k < 0 or k > n:
        return 0
    value = Fraction(1)
    for j in range(k):
        value *= Fraction(q ** (n - j) - 1, q ** (k - j) - 1)
    assert value.denominator == 1
    return value.numerator


def row_surjections(k, r, q):
    return prod(q**r - q**j for j in range(k))


def rational(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def decimal(value):
    with localcontext() as ctx:
        ctx.prec = 110
        return str(Decimal(value.numerator) / Decimal(value.denominator))


def exact_distribution(q, r):
    matrix_count = q ** (r * r)
    uniform = Fraction(1, matrix_count)
    phi = prod(Fraction(q**j - 1, q**j) for j in range(1, r + 1))
    rows = []
    for t in range(r + 1):
        outcomes = gaussian_binomial(r, t, q) * row_surjections(t, r, q)
        factorizations = sum(
            gaussian_binomial(r - t, k - t, q)
            * row_surjections(k, r, q)
            * q ** (r * (r - k))
            for k in range(t, r + 1)
        )
        point_probability = Fraction(factorizations, matrix_count**2)
        rows.append((t, outcomes, factorizations, point_probability))
    assert sum(row[1] for row in rows) == matrix_count
    assert sum(row[1] * row[3] for row in rows) == 1
    invertible_product = rows[-1][1] * rows[-1][3]
    assert invertible_product == phi**2
    lower_bound = phi - phi**2
    total_variation = sum(row[1] * abs(row[3] - uniform) for row in rows) / 2
    assert total_variation >= lower_bound
    return {
        "q": q,
        "r": r,
        "theoretical_matrix_pairs": str(matrix_count**2),
        "pairs_actually_enumerated": 0,
        "method": "exact rank-stratified factorization count",
        "phi": rational(phi),
        "phi_decimal": decimal(phi),
        "invertible_product_probability": rational(invertible_product),
        "invertibility_witness_tv_lower_bound": rational(lower_bound),
        "lower_bound_decimal": decimal(lower_bound),
        "exact_total_variation": rational(total_variation),
        "exact_total_variation_decimal": decimal(total_variation),
        "tv_equals_this_lower_bound": total_variation == lower_bound,
        "rank_rows": [
            {"rank": t, "outcomes": str(n), "factorizations_per_outcome": str(f)}
            for t, n, f, _ in rows
        ],
    }


def check_case(q, r):
    original = exact_distribution(q, r)
    matrices = q ** (r * r)
    phi = decode_fraction(original["phi"])
    tv_from_existing_implementation = decode_fraction(original["exact_total_variation"])
    witness = decode_fraction(original["invertibility_witness_tv_lower_bound"])
    rows = []
    for row in original["rank_rows"]:
        count = int(row["outcomes"])
        factorization_count = int(row["factorizations_per_outcome"])
        # P(M) = factorization_count / matrices**2; U(M) = 1 / matrices.
        density = Fraction(factorization_count, matrices)
        rows.append({
            "rank": row["rank"],
            "matrix_count_of_this_rank": str(count),
            "factorizations_per_matrix": str(factorization_count),
            "density_relative_to_uniform_exact": str(density),
            "density_comparison_with_one": (density > 1) - (density < 1),
        })
    densities = [Fraction(row["density_relative_to_uniform_exact"]) for row in rows]
    counts = [int(row["matrix_count_of_this_rank"]) for row in rows]
    uniform_mass = Fraction(sum(counts), matrices)
    product_mass = sum(Fraction(n, matrices) * d for n, d in zip(counts, densities))
    exact_tv = sum(Fraction(n, matrices) * abs(d - 1) for n, d in zip(counts, densities)) / 2
    rank_r_minus_one_formula = phi * Fraction(2 * q - 1, q - 1)
    assert uniform_mass == product_mass == 1
    assert exact_tv == tv_from_existing_implementation
    assert densities[-1] == phi
    assert densities[-2] == rank_r_minus_one_formula
    assert witness == phi * (1 - phi)
    assert all(densities[i] > densities[i + 1] for i in range(r))
    return {
        "q": q,
        "r": r,
        "uniform_probability_mass_exact": str(uniform_mass),
        "product_probability_mass_exact": str(product_mass),
        "exact_total_variation": str(exact_tv),
        "invertibility_event_lower_bound_exact": str(witness),
        "tv_minus_lower_bound_exact": str(exact_tv - witness),
        "tv_equals_lower_bound": exact_tv == witness,
        "phi_exact": str(phi),
        "rank_r_density_equals_phi": densities[-1] == phi,
        "rank_r_minus_one_density_matches_formula": densities[-2] == rank_r_minus_one_formula,
        "density_strictly_decreases_with_rank": True,
        "all_singular_rank_densities_exceed_one": all(d > 1 for d in densities[:-1]),
        "invertible_rank_density_below_one": densities[-1] < 1,
        "rankwise_densities": rows,
        "actual_matrix_pairs_enumerated": 0,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    assert args.output.absolute() != args.receipt.absolute()
    assert not args.output.exists() and not args.receipt.exists()
    source = Path(__file__).read_bytes()
    wall_start, cpu_start = time.perf_counter_ns(), time.process_time_ns()
    cases = [check_case(q, r) for q in FIELD_ORDERS for r in DIMENSIONS]
    elapsed_wall = time.perf_counter_ns() - wall_start
    elapsed_cpu = time.process_time_ns() - cpu_start
    assert Path(__file__).read_bytes() == source
    failures = [{"q": c["q"], "r": c["r"]} for c in cases
                if c["q"] >= 3 and not c["tv_equals_lower_bound"]]
    actual = next(c for c in cases if (c["q"], c["r"]) == (4_294_967_291, 8))
    projection = {"field_orders": list(FIELD_ORDERS),
                  "dimensions": list(DIMENSIONS), "cases": cases}
    projection_bytes = json.dumps(projection, sort_keys=True,
                                  separators=(",", ":")).encode()
    result = {
        "schema": "trnm.audit.standalone-exact-noise-tv-grid.v1",
        "status": "Q_GE_3_EXACT_EQUALITY_GRID_PASS" if not failures else "Q_GE_3_COUNTEREXAMPLE_FOUND",
        "reference_source_sha256": digest(source),
        "algorithm_provenance": {
            "prior_independent_source_sha256": PRIOR_INDEPENDENT_SOURCE_SHA256,
            "embedded_rank_count_functions": True,
            "external_source_import_required": False,
        },
        "field_orders": list(FIELD_ORDERS),
        "dimensions": list(DIMENSIONS),
        "case_count": len(cases),
        "q_ge_3_case_count": sum(c["q"] >= 3 for c in cases),
        "q_ge_3_counterexamples": failures,
        "all_normalizations_exact": True,
        "all_rank_densities_strictly_decreasing": True,
        "actual_q_r8_huge_fraction_equal": actual["tv_equals_lower_bound"],
        "actual_q_r8_tv_minus_witness_exact": actual["tv_minus_lower_bound_exact"],
        "mathematical_projection_sha256": digest(projection_bytes),
        "cases": cases,
        "matrix_pairs_actually_enumerated": 0,
        "root_enumerator_executed": False,
        "node_started": False,
        "network_requests_sent": 0,
        "production_source_modified": False,
        "whole_chain_qualified": False,
        "interpretation": "Finite grid validation by exact rank-stratified counts. A separate algebraic proof establishes the statement for all finite fields q >= 3 and r >= 1. This is a fixed-tile marginal distribution statement, not a joint/adaptive security-reduction bound, PoN security-bit estimate, mining-cost or network-service result.",
    }
    output_bytes = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode()
    with args.output.open("xb") as handle:
        handle.write(output_bytes)
    receipt = {
        "schema": "trnm.audit.standalone-exact-noise-tv-receipt.v1",
        "status": result["status"],
        "argv": sys.argv,
        "reference_source_sha256": digest(source),
        "output_bytes": len(output_bytes),
        "output_sha256": digest(output_bytes),
        "elapsed_wall_ns": elapsed_wall,
        "elapsed_process_cpu_ns": elapsed_cpu,
        "source_before_after_identical": True,
        "external_workspace_dependencies": False,
        "scope": "Standard-library rational arithmetic only. Elapsed time is execution bookkeeping, not a PoN or matrix-throughput benchmark.",
    }
    with args.receipt.open("x") as handle:
        json.dump(receipt, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps({"status": result["status"], "cases": len(cases),
                      "actual_q_r8_huge_fraction_equal": actual["tv_equals_lower_bound"],
                      "source_sha256": digest(source),
                      "output_bytes": len(output_bytes),
                      "output_sha256": digest(output_bytes),
                      "mathematical_projection_sha256": digest(projection_bytes)}))


if __name__ == "__main__":
    main()
