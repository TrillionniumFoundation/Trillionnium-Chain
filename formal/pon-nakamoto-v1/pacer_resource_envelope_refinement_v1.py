#!/usr/bin/env python3
"""Exact abstract checks for the clipped-progress resource envelope.

This is a finite probability calculation using hypothetical conditional laws,
not native consensus execution or a physical/quantum security qualification.
"""
from __future__ import annotations

import argparse
from decimal import Decimal, localcontext
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import time

import pacer_resource_bridge_v1 as original


def refined_bound(model: original.Model, deficit: int) -> dict:
    _, gamma = model.validate()
    original.need(type(deficit) is int and deficit > 0, "positive deficit")
    original.need(gamma > 1, "finite search requires positive priced rate")
    z, y, pace = (model.honest_exponential_base,
                   model.credit_exponential_base, model.pace_slots)
    candidates = []
    b = 0
    while True:
        honest = z ** (-pace*b)
        resource = y ** (-deficit) * gamma ** (pace*(b+1))
        old_resource = y ** (-(deficit-b-1))
        original.need(resource <= old_resource, "refinement weakened fixed-buffer bound")
        candidates.append((min(F(1), honest+resource), b, honest, resource))
        if resource >= 1:
            break
        b += 1
    value, buffer, honest, resource = min(candidates)
    return {"bound": value, "buffer_slots": pace*buffer,
            "honest_tail": honest, "resource_tail": resource,
            "integer_buffers_checked": len(candidates),
            "first_resource_term_at_least_one": b,
            "termination_resource_term": candidates[-1][3]}


def exact_piecewise_checks() -> dict:
    """Rational boundary and interior checks of the independently proved maximum."""
    count = 0
    for a in (F(1,4), F(1), F(7,3)):
        for rho in (F(0), a/3, 2*a/3, a):
            for beta in (F(0), F(2,7)):
                for nu in (F(1,10), F(2,3), F(3)):
                    for buffer in (F(0), F(1,7), F(9)):
                        c = buffer+1/nu
                        expected = beta+rho*c
                        points = [c*F(i,8) for i in range(25)]
                        values = [beta+rho*t-a*max(F(0),t-c) for t in points]
                        original.need(max(values) == expected, "clipped envelope maximum")
                        original.need(expected <= beta+a*c, "old envelope comparison")
                        original.need(expected == beta+a*c if rho == a else
                                      expected < beta+a*c, "strictness boundary")
                        count += len(points)
    # A slope larger than a is outside the theorem's premise. This concerns
    # only the abstract envelope function, not a network or an implementation.
    a, rho, c = F(2), F(3), F(5)
    original.need(rho*(c+2)-a*2 > rho*(c+1)-a, "invalid positive late slope")
    return {"rational_time_points": count,
            "zero_rate_and_equal_rate_boundaries_included": True,
            "outside_rate_premise_positive_slope_checked": True}


def decimal_calibration() -> dict:
    with localcontext() as ctx:
        ctx.prec = 70
        theta = Decimal(2).ln()
        eta, rho, nu = Decimal(3)/100, Decimal(1)/50, Decimal(2)/25
        a = theta*nu
        rows = []
        for deficit in (6, 32, 64, 96):
            d = Decimal(deficit)
            coefficient = (-theta*d+rho/nu).exp()
            buffer = max(Decimal(0), (eta/(rho*coefficient)).ln()/(eta+rho))
            honest, resource = (-eta*buffer).exp(), coefficient*(rho*buffer).exp()
            old_coefficient = (-theta*d+theta).exp()
            old_buffer = max(Decimal(0), (eta/(a*old_coefficient)).ln()/(eta+a))
            old_value = (-eta*old_buffer).exp()+old_coefficient*(a*old_buffer).exp()
            value = honest+resource
            original.need(value < old_value, "hypothetical optimization improvement")
            original.need(abs(eta*honest-rho*resource) < Decimal('1e-60'),
                          "hypothetical optimum stationarity")
            rows.append({"deficit": deficit, "buffer_seconds": str(buffer),
                         "honest_tail": str(honest), "resource_tail": str(resource),
                         "sum": str(value), "previous_optimized_sum": str(old_value)})
        requirements = []
        for budget in ('1e-3', '1e-6', '1e-9'):
            delta = Decimal(budget)
            d = (rho/nu-(eta/rho).ln()-(eta+rho)/eta*
                 (delta*rho/(eta+rho)).ln())/theta
            coefficient = (-theta*d+rho/nu).exp()
            buffer = (eta/(rho*coefficient)).ln()/(eta+rho)
            achieved = (-eta*buffer).exp()+coefficient*(rho*buffer).exp()
            original.need(buffer > 0 and coefficient < eta/rho, "interior deficit solution")
            original.need(abs(achieved-delta) < Decimal('1e-60'), "deficit inversion")
            requirements.append({"residual_budget": budget, "normalized_deficit": str(d),
                                 "buffer_seconds": str(buffer), "substitution_value": str(achieved)})
        return {"scope": "hypothetical, high-precision display; not outward-rounded physical acceptance",
                "lambda_per_second": "0.1", "dead_period_seconds": "0.5",
                "nu_per_second": str(nu), "eta_per_second": str(eta),
                "rho_per_second": str(rho), "g": 1, "theta": str(theta),
                "beta": 0, "residual_potential": 1,
                "cases": rows, "required_deficits": requirements}


def run() -> dict:
    started = time.perf_counter()
    cases = []
    for ell in (0, 2, 4):
        model = original.Model(F(1,4), F(1,16), ell, ell+6, F(9,8), F(2))
        for horizon in (8, 24, 48):
            for deficit in (2, 4, 8, 12):
                upper = refined_bound(model, deficit)
                previous = original.bound(model, deficit)
                actual = original.worst_finite_crossing(model, horizon, deficit)
                original.need(actual <= upper["bound"], "finite exact law exceeds refined bound")
                original.need(upper["bound"] <= previous["bound"], "optimized refinement weakened bound")
                cases.append({"dead_slots": ell, "pace_slots": ell+6, "horizon": horizon,
                              "deficit": deficit, "worst_finite_probability": actual,
                              "previous_bound": previous["bound"], **upper})
    sources = [Path(__file__), Path(original.__file__),
               Path(__file__).with_name('PACER_RESOURCE_ENVELOPE_REFINEMENT_V1.md'),
               Path(__file__).with_name('PACER_RESOURCE_BRIDGE_V1.md')]
    return original.wire({
        "schema": "trnm-pacer-resource-envelope-refinement-experiment-v1",
        "status": "EXACT_FINITE_ABSTRACT_CHECKS_PASS",
        "source_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
        "finite_joint_case_count": len(cases), "finite_joint_cases": cases,
        "piecewise_envelope": exact_piecewise_checks(),
        "decimal_calibration": decimal_calibration(),
        "elapsed_seconds": time.perf_counter()-started,
        "qualification": "HOLD_NO_GO", "native_execution": False,
        "quantum_cost_model_calibrated": False, "physical_parameters_measured": False,
        "native_common_prefix_proved": False, "production_activation": False,
    })


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = json.dumps(run(), sort_keys=True, indent=2)+'\n'
    if args.output:
        with args.output.open('x', encoding='utf-8') as target:
            target.write(result)
    else:
        print(result, end='')


if __name__ == '__main__':
    main()
