"""Independent scalar plan checks; no producer KKT, gate generator or Neumann replay."""
from fractions import Fraction

from common_dyadic_heat_v1.heat_independent_budget import require_budget
from common_dyadic_heat_v1.heat_reference_log_bounds import qadd, qsub, qmul, qdiv
from heat_gate_origin_v1.origin_rational_exp import qcmp, qmin, qmax
from .reader_origin import squared_distance


def verify_solver_plan(task, rebuilt, budget):
    """Check the declared sufficient plan; actual acceptance uses separate source/residual."""
    b = require_budget(budget)
    states, target = rebuilt["positive_states"], rebuilt["target"]
    count, vocabulary = len(states), task["vocabulary"]
    plan, delta, epsilon = task["plan"], task["delta"], task["epsilon"]
    tau, tolerance = plan["tau"], plan["t"]
    b.require(count >= 1 and rebuilt["mean_objective_defined"] is True,
              "reader_plan_positive_data", "data", "defined original mean objective")
    b.require(qcmp(tau, Fraction(1, 2), b) <= 0 and
              qcmp(tau, qdiv(epsilon, Fraction(4), b), b) <= 0,
              "reader_plan_tau", "tau", "smoothing budget")
    margin = qmul(tau, qsub(qdiv(Fraction(1), Fraction(vocabulary), b), delta, b), b)
    b.require(qcmp(tolerance, qdiv(margin, Fraction(2), b), b) <= 0 and
              qcmp(tolerance, qdiv(qmul(delta, epsilon, b), Fraction(2), b), b) <= 0,
              "reader_plan_t", "t", "positive-margin and original-label budgets")
    qg, qb = b.power_two(plan["gate_bits"]), b.power_two(plan["readout_bits"])
    floor_units, remainder = b.divmod(b.mul(qb, delta.numerator), delta.denominator)
    b.require(remainder == 0, "reader_plan_floor_grid", "delta", "QB delta is an integer")
    b.require(qcmp(b.ratio(1, qb), qdiv(tolerance, Fraction(3), b), b) <= 0,
              "reader_plan_readout_grid", "QB", "one grid unit <= planned t/3")
    common = {"margin": margin, "planned_error_t": tolerance,
              "gate_denominator": qg, "readout_denominator": qb,
              "floor_units": floor_units, "neumann_iteration_executed": False,
              "planned_gate_error_used_for_actual_risk": False}
    if count == 1:
        b.require(plan["k"] == 0 and plan["neumann_order"] == 0,
                  "reader_constant_plan", "solver_plan", "one-state k=L=0")
        return dict(common, branch="one_state_constant_readout", scale=Fraction(1),
                    separation_squared=None, target_span=Fraction(0),
                    conditional_gate_recipe_error=Fraction(0), m_bar=None, g0=None)
    b.require(plan["k"] >= 1, "reader_plan_k", "k", "positive for separated states")
    separation = None
    for i in range(count):
        for j in range(i):
            distance = squared_distance(states[i], states[j], b)
            b.require(distance.numerator > 0, "reader_distinct_states", "separation",
                      "collision reconstruction removed equal positive states")
            separation = distance if separation is None else qmin(separation, distance, b)
    scale = qdiv(Fraction(plan["k"]), separation, b)
    b.require(max(abs(scale.numerator).bit_length(), scale.denominator.bit_length()) <= 8192 and
              max(abs(separation.numerator).bit_length(), separation.denominator.bit_length()) <= 8192,
              "reader_derived_width", "scale/separation", "saved artifact profile")
    span = Fraction(0)
    for v in range(vocabulary):
        lower, upper = target[0][v], target[0][v]
        for i in range(1, count):
            lower, upper = qmin(lower, target[i][v], b), qmax(upper, target[i][v], b)
        span = qmax(span, qsub(upper, lower, b), b)
    m_bar = b.ratio(count - 1, b.power_two(plan["k"]))
    threshold = qdiv(margin, qadd(qmul(Fraction(2), span, b), margin, b), b)
    b.require(qcmp(m_bar, threshold, b) <= 0 and qcmp(m_bar, Fraction(1, 7), b) <= 0,
              "reader_plan_near_identity", "Mbar", "positive-interpolation sufficient bound")
    g0 = qsub(Fraction(1), qdiv(qmul(Fraction(2), m_bar, b),
                              qadd(Fraction(1), m_bar, b), b), b)
    gate_recipe_error = qadd(b.ratio(count - 1, b.power_two(plan["exp_bits"])),
                            b.ratio(count, qg), b)
    bounds = (qdiv(g0, Fraction(2), b),
              qdiv(qmul(g0, tolerance, b), Fraction(6), b), Fraction(1, 12))
    for bound in bounds:
        b.require(qcmp(gate_recipe_error, bound, b) <= 0,
                  "reader_plan_gate_precision", "solver_plan", "declared recipe precision")
    power = 1
    for _ in range(plan["neumann_order"] + 1):
        power = b.mul(power, 3)
    b.require(qcmp(Fraction(power), qdiv(Fraction(3), tolerance, b), b) >= 0,
              "reader_plan_neumann_order", "L", "fixed scalar tail inequality")
    return dict(common, branch="separated_states_neumann_plan", scale=scale,
                separation_squared=separation, target_span=span, m_bar=m_bar, g0=g0,
                conditional_gate_recipe_error=gate_recipe_error)
