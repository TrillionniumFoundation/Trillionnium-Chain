"""Finite admission for original-label error, Gaussian scale and fixed L."""
from fractions import Fraction

from common_dyadic_heat_v1.heat_independent_budget import require_budget
from common_dyadic_heat_v1.heat_reference_log_bounds import qadd, qsub, qmul, qdiv
from heat_gate_origin_v1.origin_rational_exp import qcmp, qmin, qmax
from .sparse_types import ParsedInput
from .sparse_arithmetic import dyadic, artifact_fraction


def admit_basic(request, budget):
    b = require_budget(budget)
    b.require(type(request) is ParsedInput, "sparse_request_type", "request", "decoded originals")
    delta, epsilon, plan = request.delta, request.epsilon, request.plan
    for name, value in (("delta", delta), ("tau", plan.tau), ("t", plan.tolerance)):
        dyadic(value, b, name)
    b.require(qcmp(qmul(Fraction(request.vocabulary_size), delta, b), Fraction(1), b) < 0,
              "sparse_floor", "delta", "strict interior probability domain")
    b.require(epsilon.numerator > 0, "sparse_epsilon", "epsilon", "positive")
    b.require(qcmp(plan.tau, Fraction(1, 2), b) <= 0 and
              qcmp(plan.tau, qdiv(epsilon, Fraction(4), b), b) <= 0,
              "sparse_smoothing_plan", "tau", "tau <= min(1/2,epsilon/4)")
    margin = qmul(plan.tau, qsub(b.ratio(1, request.vocabulary_size), delta, b), b)
    b.require(margin.numerator > 0 and
              qcmp(plan.tolerance, qdiv(margin, Fraction(2), b), b) <= 0 and
              qcmp(plan.tolerance, qdiv(qmul(delta, epsilon, b), Fraction(2), b), b) <= 0,
              "sparse_tolerance_plan", "t", "t <= min(m/2,delta epsilon/2)")
    denominator_exponents = b.add(delta.denominator.bit_length() - 1,
                                 plan.tau.denominator.bit_length() - 1)
    b.require(plan.readout_scale_bits >= denominator_exponents,
              "sparse_grid_integrality_plan", "p", "p >= d_delta + d_tau")
    qb = b.mul(request.vocabulary_size, b.power_two(plan.readout_scale_bits))
    beta = artifact_fraction(qadd(qmul(qsub(Fraction(1), plan.tau, b), delta, b),
                                 qdiv(plan.tau, Fraction(request.vocabulary_size), b), b), b, "beta")
    z0, inactive_rem = b.divmod(b.mul(qb, beta.numerator), beta.denominator)
    b.require(inactive_rem == 0, "sparse_constant_grid", "QB beta", "exact inactive column")
    floor, remainder = b.divmod(b.mul(qb, delta.numerator), delta.denominator)
    b.require(remainder == 0, "sparse_floor_grid", "QB delta", "integer grid anchor")
    b.require(qcmp(b.ratio(1, qb), qdiv(plan.tolerance, Fraction(3), b), b) <= 0,
              "sparse_readout_precision", "QB", "one grid step <= t/3")
    risk = qadd(qmul(Fraction(2), plan.tau, b), qdiv(plan.tolerance, delta, b), b)
    b.require(qcmp(risk, epsilon, b) <= 0,
              "sparse_original_risk_allocation", "epsilon", "linear original-label transfer")
    return {"margin": margin, "readout_denominator": qb, "floor_numerator": floor,
            "inactive_readout_numerator": z0, "beta": beta,
            "original_risk_sufficient_upper": risk, "linear_original_label_bound": True}


def squared_distances(states, b):
    count = len(states)
    matrix = [[Fraction(0) for _ in range(count)] for _ in range(count)]
    minimum = None
    for i in range(count):
        for j in range(i + 1, count):
            distance = Fraction(0)
            for left, right in zip(states[i], states[j]):
                difference = qsub(left, right, b)
                distance = qadd(distance, qmul(difference, difference, b), b)
            b.require(distance.numerator > 0,
                      "sparse_distinct_states", "xi", "exact positive-state deduplication")
            matrix[i][j] = matrix[j][i] = distance
            minimum = distance if minimum is None else qmin(minimum, distance, b)
    return tuple(tuple(row) for row in matrix), minimum


def admit_matrix_plan(request, targets, basic, budget):
    b = require_budget(budget)
    plan, states, target = request.plan, targets["states"], targets["target"]
    count, margin = len(states), basic["margin"]
    distances, separation = squared_distances(states, b)
    qg = b.power_two(plan.gate_bits)
    qt = targets["target_denominator"]
    span = Fraction(0)
    for v in range(len(target[0])):
        smallest = largest = target[0][v]
        for row in target[1:]:
            smallest, largest = qmin(smallest, row[v], b), qmax(largest, row[v], b)
        span = qmax(span, qsub(largest, smallest, b), b)
    if count == 1:
        b.require(plan.separation_k == 0 and plan.neumann_order == 0,
                  "sparse_constant_plan", "k/L", "one state uses fixed constant readout")
        scale, bar_m, eta0, g0, error = Fraction(1), Fraction(0), Fraction(0), Fraction(1), Fraction(0)
    else:
        b.require(plan.separation_k >= 1, "sparse_separation_plan", "k", "multi-state k>=1")
        scale = artifact_fraction(qdiv(Fraction(plan.separation_k), separation, b), b, "a")
        artifact_fraction(separation, b, "Delta_squared")
        bar_m = b.ratio(count - 1, b.power_two(plan.separation_k))
        limit = qdiv(margin, qadd(qmul(Fraction(2), span, b), margin, b), b)
        b.require(qcmp(bar_m, limit, b) <= 0 and qcmp(bar_m, Fraction(1, 7), b) <= 0,
                  "sparse_separation_plan", "barM", "positive interpolation sufficient scale")
        eta0 = qdiv(qmul(Fraction(2), bar_m, b), qadd(Fraction(1), bar_m, b), b)
        g0 = qsub(Fraction(1), eta0, b)
        zeta = b.ratio(1, b.power_two(plan.exp_bits))
        error = qadd(qmul(Fraction(count - 1), zeta, b), b.ratio(count, qg), b)
        gate_limit = qdiv(qmul(g0, plan.tolerance, b), Fraction(6), b)
        b.require(qcmp(error, qdiv(g0, Fraction(2), b), b) <= 0 and
                  qcmp(error, gate_limit, b) <= 0 and qcmp(error, Fraction(1, 12), b) <= 0,
                  "sparse_gate_precision", "ePhi", "midpoint-and-LR sufficient source bound")
        power = 1
        for unused in range(plan.neumann_order + 1):
            power = b.mul(power, 3)
        b.require(b.compare(b.mul(power, plan.tolerance.numerator),
                            b.mul(3, plan.tolerance.denominator)) >= 0,
                  "sparse_neumann_order", "L", "3^(L+1) >= 3/t")
    exponent = b.mul(plan.neumann_order, plan.gate_bits)
    core_bits = max(plan.gate_bits + 4, qt.bit_length() + exponent + basic["readout_denominator"].bit_length() + 3)
    b.require(core_bits <= b.temporary_bits,
              "sparse_neumann_bits", "Qt/L/pg/QB", "preallocation core width including guards")
    return {"distances": distances, "separation_squared": separation, "scale": scale,
            "span": span, "barM": bar_m, "eta0": eta0, "g0": g0,
            "gate_l1_sufficient_upper": error, "gate_denominator": qg,
            "core_amplitude_bits_required": core_bits,
            "core_bound_excludes_gate_and_contract_arithmetic": True,
            "constant_readout_branch": count == 1}
